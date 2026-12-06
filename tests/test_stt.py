"""STT scheduling and the votes of overlapping passes, with whisper replaced by canned transcripts (no model, no GPU)."""
import types

from dogmute import stt
from dogmute.words import WordList


def listener(*passes):
    """A Listener whose whisper returns the given transcripts in turn: [(word, start, end, p)] relative to the window."""
    core = types.SimpleNamespace(words=WordList("kangaroo"), setup_test={"on": False})
    lis = stt.Listener(core)
    left = list(passes)

    def fake(x, t0):
        w = left.pop(0) if len(left) > 1 else left[0]
        lis.probs = [(t0 + a, t0 + b, p) for _, a, b, p in w]
        return [(t, t0 + a, t0 + b) for t, a, b, _ in w]
    lis.transcribe = fake
    return lis


X = [0.0] * 32000   # 2 s
HIT = [("kangaroo", 0.1, 0.6, 0.6)]          # unsure: waits for another pass
SURE = [("kangaroo", 0.1, 0.6, 0.95)]
SAID_ELSE = [("can", 0.1, 0.3, 0.9), ("go", 0.35, 0.6, 0.9)]


def test_passes_step_and_end():
    p = stt.Passes()
    assert p.step(100.0, None) is None
    assert p.step(101.0, 100.5) == (100.2, 101.0)       # talk starts: a pass from 0.3 s before it
    assert p.step(101.5, 100.5) is None                 # not yet a step later
    assert p.step(102.0, 100.5) == (100.2, 102.0)
    assert p.step(110.0, 100.5) == (104.0, 110.0)       # window is 6 s
    assert p.step(110.2, None) == (104.2, 110.2)        # talk ended: one last pass right away
    assert p.step(110.4, None) is None


def test_the_last_pass_over_finished_talk_counts_alone():
    lis = listener(HIT)
    assert [h[:4] for h in lis.check(X, 0.0, last=True)] == [("kangaroo", 0.1, 0.6, 0.6)]


def test_one_sure_pass_counts_at_once():
    lis = listener(SURE)
    assert [h[:4] for h in lis.check(X, 0.0)] == [("kangaroo", 0.1, 0.6, 0.95)]
    assert lis.check(X, 0.0) == []                                   # decided once


def test_two_passes_that_agree_count():
    lis = listener(HIT)
    assert lis.check(X, 0.0) == []                                   # one vote
    hits = lis.check(X, 0.0)
    assert [h[:4] for h in hits] == [("kangaroo", 0.1, 0.6, 0.6)] and hits[0][4] == "kangaroo"
    assert lis.check(X, 0.0, last=True) == []                        # decided once


def test_two_passes_that_heard_something_else_drop_it():
    lis = listener(HIT, SAID_ELSE, SAID_ELSE)
    assert lis.check(X, 0.0) == [] and lis.check(X, 0.0) == [] and lis.check(X, 0.0) == []
    assert lis.check(X, 0.0, last=True) == [] and lis.flush() == []


def test_a_tie_when_the_talk_ends_is_only_asked():
    """whisper flips on sloppy speech between windows: one yes and one no is p 0 (asked about, never muted)."""
    lis = listener(HIT, SAID_ELSE)
    assert lis.check(X, 0.0) == []
    assert [h[:4] for h in lis.check(X, 0.0, last=True)] == [("kangaroo", 0.1, 0.6, 0.0)]


def test_a_different_list_word_on_the_same_spot_agrees():
    lis = stt.Listener(types.SimpleNamespace(words=WordList("kangaroo\nwallaby"), setup_test={"on": False}))
    left = [[("kangaroo", 0.1, 0.6, 0.5)], [("wallaby", 0.12, 0.62, 0.8)]]

    def fake(x, t0):
        w = left.pop(0)
        lis.probs = [(t0 + a, t0 + b, p) for _, a, b, p in w]
        return [(t, t0 + a, t0 + b) for t, a, b, _ in w]
    lis.transcribe = fake
    assert lis.check(X, 0.0) == []
    assert [h[0] for h in lis.check(X, 0.0)] == ["wallaby"]          # its surer reading


def test_a_word_still_being_said_gets_no_vote():
    lis = listener([("kangaroo", 1.5, 1.9, 0.9)])                    # ends 0.1 s before the window does
    assert lis.check(X, 0.0) == [] and lis.votes[0]["yes"] == 0
    assert [h[0] for h in lis.check(X, 0.0, last=True)] == ["kangaroo"]


def test_a_clipped_window_ignores_its_cut_off_first_word():
    lis = listener([("kangaroo", 0.1, 0.6, 0.9)])
    assert lis.check(X, 0.0, last=True, clipped=True) == [] and lis.votes == []


def test_flush_reports_what_the_votes_say():
    lis = listener(HIT)
    assert lis.check(X, 0.0) == [] and [h[:4] for h in lis.flush()] == [("kangaroo", 0.1, 0.6, 0.6)]


def test_made_up_segments():
    assert stt.made_up(2.6, 0.0, -0.2) and stt.made_up(1.2, 0.8, -1.4)
    assert not stt.made_up(1.2, 0.8, -0.3) and not stt.made_up(1.5, 0.1, -1.4)


# --- getting the model's files and loading them (no model, no network: faster-whisper's calls are replaced) ---

import os  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

import pytest  # noqa: E402

GOOD = b"\0" * (stt.MODEL_MIN + 1)


def cache(tmp_path, data=None):
    """A Hugging Face cache folder for one model, with model.bin holding `data` (None: no model.bin)."""
    folder = tmp_path / "models--Systran--faster-whisper-small.en" / "snapshots" / "abc"
    folder.mkdir(parents=True, exist_ok=True)
    if data is not None:
        (folder / "model.bin").write_bytes(data)
    return folder


def fake_hub(monkeypatch, tmp_path, download):
    """faster_whisper.utils.download_model and the hub's snapshot_download replaced; own_folder under tmp_path."""
    import faster_whisper.utils
    import huggingface_hub
    calls = []

    def download_model(name, local_files_only=False):
        calls.append("local" if local_files_only else "download")
        return download(local_files_only)

    def snapshot_download(repo, local_dir=None, force_download=False, **kw):
        assert force_download   # only ever called to replace a bad copy
        if local_dir is None:
            calls.append("force")
            return download(False)
        calls.append(f"own:{repo}")
        os.makedirs(local_dir, exist_ok=True)
        with open(os.path.join(local_dir, "model.bin"), "wb") as f:
            f.write(GOOD)
        return local_dir
    monkeypatch.setattr(faster_whisper.utils, "download_model", download_model)
    monkeypatch.setattr(huggingface_hub, "snapshot_download", snapshot_download)
    monkeypatch.setattr(stt, "own_folder", lambda name: tmp_path / "own" / name)
    monkeypatch.setattr(stt, "HELD_S", 0.0)
    return calls


def test_file_trouble_says_why(tmp_path):
    assert "No such file" in stt.file_trouble(cache(tmp_path))
    assert "only 3 bytes" in stt.file_trouble(cache(tmp_path, b"abc"))
    assert stt.file_trouble(cache(tmp_path, GOOD)) is None


@pytest.mark.skipif(sys.platform == "win32" or os.geteuid() == 0, reason="needs a file the user can't read")
def test_a_held_model_file_is_waited_for(tmp_path):
    f = cache(tmp_path, GOOD) / "model.bin"
    f.chmod(0)   # there, but it won't open: what antivirus or another program does on Windows
    assert "Permission denied" in stt.file_trouble(f.parent)
    threading.Timer(0.3, f.chmod, [0o644]).start()
    assert stt.file_trouble(f.parent, wait=5) is None


def test_a_good_cached_model_needs_no_network(monkeypatch, tmp_path):
    folder = cache(tmp_path, GOOD)
    calls = fake_hub(monkeypatch, tmp_path, lambda local: str(folder))
    assert stt.model_folder("small.en") == str(folder) and calls == ["local"]


def test_first_start_downloads_and_says_so(monkeypatch, tmp_path):
    said = []

    def download(local):
        if local:
            raise FileNotFoundError("not in the cache")
        return str(cache(tmp_path, GOOD))
    calls = fake_hub(monkeypatch, tmp_path, download)
    assert stt.model_folder("small.en", said.append).endswith("abc")
    assert calls == ["local", "download"] and said == ["downloading small.en (first start only)"]


def test_a_cut_off_model_file_is_downloaded_again(monkeypatch, tmp_path, capsys):
    folder = cache(tmp_path, b"cut off")

    def download(local):
        if not local:
            assert not folder.exists()   # the bad copy went first: the hub would have kept it otherwise
            cache(tmp_path, GOOD)
        return str(folder)
    calls = fake_hub(monkeypatch, tmp_path, download)
    assert stt.model_folder("small.en") == str(folder) and calls == ["local", "force"]
    assert "can't be used (" in capsys.readouterr().out and stt.file_trouble(folder) is None


def test_a_model_file_that_stays_bad_moves_to_dogmutes_own_folder(monkeypatch, tmp_path, capsys):
    folder = cache(tmp_path, b"cut off")

    def download(local):   # a file another program holds: deleting and downloading leave it as it is
        cache(tmp_path, b"cut off")
        return str(folder)
    calls = fake_hub(monkeypatch, tmp_path, download)
    own = tmp_path / "own" / "small.en"
    assert stt.model_folder("small.en") == str(own)
    assert calls == ["local", "force", "own:Systran/faster-whisper-small.en"]
    assert "keeping a copy" in capsys.readouterr().out
    calls.clear()
    assert stt.model_folder("small.en") == str(own) and calls == []   # the next start goes straight to it


def test_fresh_replaces_a_copy_that_opened_but_did_not_load(monkeypatch, tmp_path):
    folder = cache(tmp_path, GOOD)
    seen = []

    def download(local):
        if not local:
            seen.append(folder.exists())
            cache(tmp_path, GOOD)
        return str(folder)
    calls = fake_hub(monkeypatch, tmp_path, download)
    assert stt.model_folder("small.en", fresh=True) == str(folder)
    assert calls == ["local", "force"] and seen == [False]


def test_gpu_type_fits_the_card(monkeypatch):
    import ctranslate2
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types", lambda d: {"float32", "int8", "int8_float32"})
    assert stt.gpu_type() == "int8_float32"   # a GTX 10xx: no fast float16
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types", lambda d: {"float16", "int8_float16", "float32"})
    assert stt.gpu_type() == "int8_float16"


def loader(monkeypatch, device="auto", model="small.en", gpus=0, whisper=None, folder=None):
    """A Listener with WhisperModel, the GPU count and model_folder replaced. whisper(folder, **kw) -> model or raise."""
    import ctranslate2
    import faster_whisper
    made = []

    class Model:
        def __init__(self, folder, **kw):
            made.append((folder, kw["device"]))
            if whisper:
                whisper(folder, made, **kw)

        def transcribe(self, x, **kw):
            return [], None
    monkeypatch.setattr(faster_whisper, "WhisperModel", Model)
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: gpus)
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types", lambda d: {"int8_float16"})
    monkeypatch.setattr(stt, "apple_gpu", lambda: False)
    monkeypatch.setattr(stt, "model_folder", folder or (lambda name, say=None, fresh=False: f"{name}{'+fresh' if fresh else ''}"))
    lis = stt.Listener(types.SimpleNamespace(cfg={"stt": {"model": model, "threads": 4, "device": device}}))
    return lis, made


def test_load_on_the_cpu(monkeypatch):
    lis, made = loader(monkeypatch)
    lis._load()
    assert lis.status == "ready (small.en, CPU)" and lis.loaded == ("small.en", 4, "auto") and made == [("small.en", "cpu")]


def test_a_gpu_failure_falls_back_to_the_cpu_and_says_gpu(monkeypatch, capsys):
    def whisper(folder, made, **kw):
        if kw["device"] == "cuda":
            raise RuntimeError("CUDA failed with error out of memory")
    lis, made = loader(monkeypatch, model="large-v3-turbo", gpus=1, whisper=whisper)
    lis._load()
    assert lis.status == "ready (small.en, CPU)" and lis.loaded == ("large-v3-turbo", 4, "auto")   # settled: no retry
    assert made == [("large-v3-turbo", "cuda"), ("small.en", "cpu")]
    assert "GPU failed, using the CPU: CUDA failed" in capsys.readouterr().out


def test_model_files_trouble_on_the_gpu_is_not_blamed_on_the_gpu(monkeypatch, capsys):
    def folder(name, say=None, fresh=False):
        if name == "large-v3-turbo":
            raise OSError("no internet")
        return name
    lis, made = loader(monkeypatch, model="large-v3-turbo", gpus=1, folder=folder)
    lis._load()
    out = capsys.readouterr().out
    assert "GPU failed" not in out and "isn't usable yet, using the CPU for now: large-v3-turbo: no internet" in out
    assert lis.status == "ready (small.en, CPU)" and lis.loaded is None   # not settled: run() tries the big one again


def test_model_files_that_do_not_load_are_downloaded_once_more(monkeypatch, capsys):
    def whisper(folder, made, **kw):
        if "+fresh" not in folder:
            raise RuntimeError("Unable to open file 'model.bin' in model 'x'")
    lis, made = loader(monkeypatch, whisper=whisper)
    lis._load()
    assert made == [("small.en", "cpu"), ("small.en+fresh", "cpu")] and lis.status == "ready (small.en, CPU)"
    assert "didn't load (Unable to open file 'model.bin'" in capsys.readouterr().out


def test_a_failed_load_is_logged_once_and_tried_again_with_longer_pauses(monkeypatch, capsys):
    fails, t = [5], [0.0]

    def whisper(folder, made, **kw):
        t[0] += 20                            # a slow failure (a held file is waited for): the pause counts from its end
        if fails[0]:
            fails[0] -= 1
            raise RuntimeError("Unable to open file 'model.bin' in model 'x'")

    def at(now):
        t[0] = now
        lis.keep_loaded(lambda: t[0])
    lis, made = loader(monkeypatch, whisper=whisper)
    at(0.0)                                   # 2 tries: the copy on disk, then a new download; ends at 40
    assert lis.status.startswith("speech model failed: Unable to open file 'model.bin'") and lis.loaded is None
    assert lis.retry_at == 50.0
    at(45.0)                                  # too soon: nothing
    assert len(made) == 2
    at(50.0)                                  # once (this model already had its new download); ends at 70, pause 20
    at(85.0)
    assert len(made) == 3 and lis.retry_at == 90.0
    at(90.0)                                  # pause 40
    at(200.0)                                 # pause 80
    assert len(made) == 5 and lis.loaded is None and lis.wait == 80
    at(400.0)                                 # the file came free
    assert lis.status == "ready (small.en, CPU)" and lis.loaded == ("small.en", 4, "auto") and lis.wait == 0
    out = capsys.readouterr()
    assert out.out.count("the speech model didn't load") == 1 and "Traceback" in out.err


def test_a_changed_setting_is_loaded_at_once_and_the_old_model_stays_until_then(monkeypatch):
    def whisper(folder, made, **kw):
        if folder.startswith("base.en"):
            raise RuntimeError("no such model")
    t = [0.0]
    lis, made = loader(monkeypatch, whisper=whisper)
    lis.keep_loaded(lambda: t[0])
    old = lis.model
    lis.core.cfg["stt"]["model"] = "base.en"
    lis.keep_loaded(lambda: t[0])
    assert lis.model is old and lis.status == "speech model failed: no such model (still using small.en)"
    assert lis.wait == 10
    lis.core.cfg["stt"]["model"] = "tiny.en"
    lis.keep_loaded(lambda: t[0])             # no wait for a new choice
    assert lis.status == "ready (tiny.en, CPU)" and lis.model is not old and lis.wait == 0


def test_the_cpu_stand_in_is_not_loaded_again_while_the_big_model_is_retried(monkeypatch):
    def folder(name, say=None, fresh=False):
        if name == "large-v3-turbo":
            raise OSError("no internet")
        return name
    t = [0.0]
    lis, made = loader(monkeypatch, model="large-v3-turbo", gpus=1, folder=folder)
    lis.keep_loaded(lambda: t[0])
    stand_in = lis.model
    t[0] = 100.0
    lis.keep_loaded(lambda: t[0])
    assert made == [("small.en", "cpu")] and lis.model is stand_in and lis.loaded is None and lis.wait == 20


def test_a_gpu_load_that_fails_on_another_model_file_is_file_trouble(monkeypatch):
    assert stt.files_error(RuntimeError("Unable to open file 'vocabulary.json' in model 'x'"))
    assert stt.files_error(stt.ModelFiles("small.en: no internet"))
    assert not stt.files_error(RuntimeError("CUDA failed with error out of memory"))
    assert not stt.files_error(ValueError("Requested int8_float16 compute type, but the target device or backend do not support efficient int8_float16 computation."))


def test_the_big_libraries_are_imported_one_thread_at_a_time(monkeypatch):
    """faster_whisper (the speech thread) and faster_whisper.vad (the voice thread) imported at once: Python fails one
    with "deadlock detected by _ModuleLock". Both take dogmute.heavy first."""
    import dogmute
    from dogmute import diar
    held = []
    monkeypatch.setitem(sys.modules, "faster_whisper.vad",
                        types.SimpleNamespace(get_vad_model=lambda: held.append(dogmute.heavy._is_owned()) or "vad"))
    d = types.SimpleNamespace(vad=None)
    seen = []

    class Watch:
        def __enter__(self):
            seen.append("in")
            return dogmute.heavy.__enter__()

        def __exit__(self, *a):
            seen.append("out")
            return dogmute.heavy.__exit__(*a)
    monkeypatch.setattr(diar, "heavy", Watch())
    diar.Diarizer._load_vad(d)
    assert d.vad == "vad" and seen == ["in", "out"]
    monkeypatch.setattr(stt, "heavy", Watch())
    lis, made = loader(monkeypatch)
    lis._load()
    assert seen.count("in") >= 3 and seen.count("in") == seen.count("out")


def test_a_model_file_that_cannot_be_deleted_is_not_downloaded_into_the_same_place(monkeypatch, tmp_path, capsys):
    folder = cache(tmp_path, b"held")   # stands for a file another program holds: there, unreadable, undeletable
    calls = fake_hub(monkeypatch, tmp_path, lambda local: str(folder))
    monkeypatch.setattr(stt.shutil, "rmtree", lambda *a, **kw: None)
    assert stt.model_folder("small.en") == str(tmp_path / "own" / "small.en")
    assert calls == ["local", "own:Systran/faster-whisper-small.en"]   # one download, not two
    assert "it can't be deleted" in capsys.readouterr().out
