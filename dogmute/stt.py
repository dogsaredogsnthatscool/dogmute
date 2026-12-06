"""Offline speech-to-text on the call mix: faster-whisper (NVIDIA GPU or CPU int8), or mlx-whisper on an Apple Silicon
Mac's GPU. Audio stays in memory; text is only checked against the word list and then dropped."""
import importlib.util
from difflib import SequenceMatcher
import os
from pathlib import Path
import platform
import shutil
import sys
import threading
import time
import traceback

import numpy as np

from . import heavy
from .audio import RATE
from .words import FUZZ_SINGLE, WordList, clean

NEAR_MIN = 0.75   # a near-miss at least this similar to a list word goes to the review queue (see review.py)
NEAR_SHORT = 0.95  # ... for words under FUZZ_SINGLE letters: one letter off them is an everyday word (good, cool, like)
TEST_LIST = WordList("kangaroo")   # the setup wizard's check word (core.TEST_WORD)

WINDOW_S = 6.0   # look back this far each pass
STEP_S = 1.0     # pass every this often while someone talks
EDGE_S = 0.4     # a clipped window's first words are cut off: hits starting this close to its start don't count
TAIL_S = 0.3     # a pass only votes on a hit that ended at least this long before its end (the word may still be going)
# the rest of how a word counts is in the rulebook (count_sure, count_agree, count_doubt, count_near)
MLX_REPOS = {"tiny.en": "mlx-community/whisper-tiny.en-mlx", "base.en": "mlx-community/whisper-base.en-mlx",
             "small.en": "mlx-community/whisper-small.en-mlx", "distil-large-v3": "mlx-community/distil-whisper-large-v3",
             "large-v3-turbo": "mlx-community/whisper-large-v3-turbo"}
# beam search on the GPU: on real call clips greedy turbo missed 1 slur of 25 that beam 5 (and full large-v3) heard, for
# ~10% more time; distil-large-v3 missed 5 (heard "Nicky", "Niggins", or nothing). The CPU stays greedy: it is slow enough.
GPU_BEAM = 5
MODEL_MIN = 1 << 20   # a model.bin under 1 MB is a cut-off file (the smallest model, tiny.en, is 75 MB)
HELD_S = 15.0         # how long a model.bin that is there but won't open gets to come free (antivirus scanning it)
MODEL_FILES = ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]


def made_up(compression, no_speech, logprob):
    """whisper's own signs of text it made up: a repeat loop, or words over what it thinks is no speech."""
    return compression > 2.4 or (no_speech > 0.6 and logprob < -1.0)


def apple_gpu():
    """An Apple Silicon Mac with mlx-whisper installed (speech on its GPU through Metal)."""
    return sys.platform == "darwin" and platform.machine() == "arm64" and importlib.util.find_spec("mlx_whisper") is not None


class Passes:
    """When to transcribe what: the loop's schedule, steppable with any clock (the eval runs it on a simulated one)."""

    def __init__(self):
        self.seg_start, self.last = None, 0.0

    def step(self, now, first):
        """first: earliest start among people talking now, or None -> (t0, t1) of the audio to transcribe, or None."""
        if first is not None and self.seg_start is None:
            self.seg_start = first - 0.3
        if self.seg_start is None:
            return None
        ended = first is None
        if now - self.last < STEP_S and not ended:
            return None
        self.last = now
        t0 = max(self.seg_start, now - WINDOW_S)
        if ended:
            self.seg_start = None
        return t0, now


def file_trouble(folder, wait=0.0):
    """None when folder/model.bin opens and has a model's size, else why not. A file that is there but won't open
    (antivirus still scanning the download, another program holding it) gets `wait` seconds to come free."""
    f = Path(folder) / "model.bin"
    end = time.monotonic() + wait
    while True:
        try:
            with open(f, "rb") as h:
                h.read(1 << 16)
            size = f.stat().st_size
            return None if size >= MODEL_MIN else f"{f} is only {size} bytes"
        except FileNotFoundError as e:
            return str(e)
        except OSError as e:
            if time.monotonic() >= end:
                held = " (another program, such as antivirus, holds or blocks the file)" if isinstance(e, PermissionError) else ""
                return f"{e}{held}"
            time.sleep(1)


def own_folder(name):
    """DogMute's own place for a speech model, used when the shared Hugging Face cache can't be read."""
    from .core import STATE
    return STATE / "models" / name


class ModelFiles(Exception):
    """A model's files couldn't be got or read (no internet yet, a file another program holds): not the graphics card."""


def model_folder(name, say=lambda text: None, fresh=False):
    """The folder of the faster-whisper model `name`, with a model.bin that opens. It comes from the Hugging Face cache
    and is downloaded on first use. A copy that can't be read (a cut-off file, antivirus or another program holding it:
    ctranslate2 then fails with "Unable to open file 'model.bin'" at every start) is waited for, then downloaded again,
    and as the last resort kept in DogMute's own folder. fresh: the copy on disk opened but didn't load: get a new one."""
    with heavy:
        import huggingface_hub
        from faster_whisper import utils
    own = own_folder(name)
    if fresh:
        shutil.rmtree(own, ignore_errors=True)
    elif (own / "model.bin").exists() and file_trouble(own) is None:
        return str(own)
    try:
        folder = utils.download_model(name, local_files_only=True)   # already here: no network needed to start
    except Exception:  # noqa: BLE001  (not downloaded yet, or only part of it)
        folder = None
    if folder and not fresh:
        why = file_trouble(folder, HELD_S)
        if why is None:
            return folder
        print(f"stt: the {name} speech model on disk can't be used ({why}): downloading it again", flush=True)
    stuck = False
    if folder and Path(folder).parent.parent.name.startswith("models--"):   # the cache's folder for this one model
        shutil.rmtree(Path(folder).parent.parent, ignore_errors=True)
        stuck = os.path.lexists(Path(folder) / "model.bin")   # a held file can't be deleted, so not replaced either
    repo = utils._MODELS.get(name, name)
    why = "it can't be deleted"
    if not folder and not fresh:
        say(f"downloading {name} (first start only)")
        try:
            folder = utils.download_model(name)
            why = file_trouble(folder, HELD_S)
        except Exception as e:  # noqa: BLE001  (no internet, or a cache folder that can't be written)
            why = str(e)
    elif not stuck:   # a copy was there and was bad: trust nothing on disk (the hub reuses a stored file of the right size)
        say(f"downloading {name} again")
        try:
            folder = huggingface_hub.snapshot_download(repo, allow_patterns=MODEL_FILES, tqdm_class=utils.disabled_tqdm,
                                                       force_download=True)
            why = file_trouble(folder, HELD_S)
        except Exception as e:  # noqa: BLE001  (the cache itself is the trouble: a held file in it, no rights)
            why = str(e)
    if why is None:
        return folder
    say(f"downloading {name} again")
    print(f"stt: the {name} speech model still can't be used ({why}): keeping a copy in {own}", flush=True)
    shutil.rmtree(own, ignore_errors=True)
    huggingface_hub.snapshot_download(repo, local_dir=str(own), allow_patterns=MODEL_FILES, tqdm_class=utils.disabled_tqdm,
                                      force_download=True)
    why = file_trouble(own, HELD_S)
    if why:
        raise OSError(f"the speech model can't be read: {why}")
    return str(own)


def files_error(e):
    """ctranslate2's errors about the model's files (missing, cut off, the wrong format), not about the graphics card."""
    return isinstance(e, ModelFiles) or any(k in str(e) for k in (
        "Unable to open file", "model.bin", "model binary", "incomplete", "vocabulary", "tokenizer", "config.json"))


def gpu_type():
    """The number format for an NVIDIA card: float16 where the card is fast at it, else what it does support (a GTX 10xx
    has no fast float16, and asking for it anyway is an error that used to send the whole model to the CPU)."""
    import ctranslate2
    try:
        have = ctranslate2.get_supported_compute_types("cuda")
    except Exception:  # noqa: BLE001  (no usable CUDA: the load itself says why)
        return "int8_float16"
    return next((t for t in ("int8_float16", "int8_float32", "int8", "float32") if t in have), "int8_float16")


class Listener(threading.Thread):
    def __init__(self, core):
        super().__init__(daemon=True)
        self.core = core
        self.model = None
        self.name = None
        self.mlx = None          # the mlx-whisper model repo when speech runs on an Apple GPU
        self.loaded = None       # the (model, threads, device) setting that is running; None until a load worked
        self.tried = None        # ... that the last load was for
        self.running = None      # what transcribes now: (model, "cuda" | "apple") or (model, "cpu", threads)
        self.redone = set()      # models downloaded again this run because their files didn't load (once each)
        self.last_err = None
        self.retry_at, self.wait = 0.0, 0   # when a failed load is tried again, and the pause that led there
        self.latency_ms = None
        self.beam = 1
        self.status = "loading speech model"
        self.votes = []   # list hits being voted on by the passes over them (see check)
        self.probs = []
        self.plain, self.plain_probs, self.text = [], [], ""   # the last plain pass: words, their probabilities, as text
        self.recent_near, self.found = [], []

    def _say(self, text):
        self.status = text

    def _open(self, name, **kw):
        """The WhisperModel `name`, its files checked first. Files that open but don't load get one new download."""
        with heavy:
            from faster_whisper import WhisperModel
        for fresh in (False, True):
            try:
                folder = model_folder(name, self._say, fresh)
            except Exception as e:  # noqa: BLE001
                raise ModelFiles(f"{name}: {e}") from e
            self.status = f"loading {name}"
            try:
                return WhisperModel(folder, **kw)
            except Exception as e:  # noqa: BLE001
                if fresh or name in self.redone or not (kw.get("device") == "cpu" or files_error(e)):
                    raise   # the graphics card's trouble (not the files'), or a new copy didn't load either
                self.redone.add(name)
                print(f"stt: the {name} speech model on disk didn't load ({e}): downloading it again", flush=True)

    def _load(self):
        """Load what Settings ask for. self.loaded is set only when that runs (or its planned stand-in: no graphics
        card, so the CPU); when a model's files were the trouble it stays unset and run() tries again later."""
        with heavy:
            import ctranslate2
        c = self.core.cfg["stt"]
        want = (c["model"], c["threads"], c["device"])
        self.status = f"loading {c['model']}"
        if c["device"] != "cpu" and apple_gpu():
            try:
                repo = MLX_REPOS[c["model"]]
                self._mlx(np.zeros(RATE, np.float32), repo)   # loads the model and warms up Metal, in this thread (MLX wants that)
                self.mlx, self.name, self.loaded, self.running = repo, c["model"], want, (c["model"], "apple")
                self.status = f"ready ({c['model']}, Apple GPU)"
                return
            except Exception as e:  # noqa: BLE001
                print("stt: Apple GPU failed, using the CPU:", e, flush=True)
        final = True
        gpu = c["device"] == "gpu" or (c["device"] == "auto" and ctranslate2.get_cuda_device_count() > 0)
        if gpu:
            try:
                model = self._open(c["model"], device="cuda", compute_type=gpu_type())
                # a missing cuBLAS or cuDNN only shows on the first pass: find out now (Windows without the graphics card
                # files, the Flatpak, which sees the NVIDIA driver but has no CUDA libraries)
                list(model.transcribe(np.zeros(RATE, np.float32), language="en")[0])
                self.model, self.mlx, self.name, self.beam, self.loaded = model, None, c["model"], GPU_BEAM, want
                self.running = (c["model"], "cuda")
                self.status = f"ready ({c['model']}, GPU)"
                return
            except Exception as e:  # noqa: BLE001  (no GPU / out of memory: the CPU instead)
                if files_error(e):   # the model's files, not the card: the CPU for now only
                    final = False
                    print(f"stt: the {c['model']} speech model isn't usable yet, using the CPU for now:", e, flush=True)
                else:
                    print("stt: GPU failed, using the CPU:", e, flush=True)
        name = c["model"] if c["model"].endswith(".en") else "small.en"   # the big models are too slow on a CPU
        if self.running != (name, "cpu", c["threads"]):   # (when the big model is tried again, the stand-in already runs)
            model = self._open(name, device="cpu", compute_type="int8", cpu_threads=c["threads"])
            self.model, self.mlx, self.name, self.beam, self.running = model, None, name, 1, (name, "cpu", c["threads"])
        self.loaded = want if final else None
        self.status = f"ready ({name}, CPU)"

    def _failed(self, e):
        """A load that didn't work: on the page (the status), and once per reason in the log."""
        still = f" (still using {self.name})" if self.model is not None or self.mlx else ""
        self.status = f"speech model failed: {e}"[:200] + still
        if str(e) != self.last_err:
            self.last_err = str(e)
            print("stt: the speech model didn't load, trying again in a moment:", e, flush=True)
            traceback.print_exc()

    def _mlx(self, x, repo=None):
        import mlx_whisper
        # verbose=None: mlx-whisper prints nothing (True would print what people said)
        return mlx_whisper.transcribe(x, path_or_hf_repo=repo or self.mlx, language="en", word_timestamps=True, temperature=0.0,
                                      condition_on_previous_text=False, verbose=None)

    def transcribe(self, x, t0):
        """[(word, abs_start, abs_end)] for audio x that starts at monotonic time t0."""
        if self.mlx:
            return [(w["word"], t0 + w["start"], t0 + w["end"])
                    for s in self._mlx(x)["segments"]
                    if not made_up(s.get("compression_ratio", 0), s.get("no_speech_prob", 0), s.get("avg_logprob", 0))
                    for w in s.get("words") or []]
        segs, _ = self.model.transcribe(x, language="en", beam_size=self.beam, word_timestamps=True,
                                        condition_on_previous_text=False, vad_filter=False)
        self.probs = []   # (start, end, probability) of the words just returned
        out = []
        for s in segs:
            if made_up(s.compression_ratio, s.no_speech_prob, s.avg_logprob):
                continue
            for w in s.words or []:
                out.append((w.word, t0 + w.start, t0 + w.end))
                self.probs.append((t0 + w.start, t0 + w.end, w.probability))
        return out

    def rule(self, type, field, default):
        """A number from the rulebook (default when that rule is off, deleted, or there is no rulebook)."""
        book = getattr(self.core, "book", None)
        if book is None:
            return {"count_sure": 0.8, "count_agree": 2, "count_near": NEAR_MIN}.get(type, default)
        return book.val(type, field, default)

    def p_over(self, a, b):
        """The least sure whisper was of any word over a..b in the plain pass (None: it didn't say, e.g. on the Apple GPU)."""
        qs = [q for pa, pb, q in self.plain_probs if pa < b + 0.01 and a - 0.01 < pb]
        return min(qs) if qs else None

    def misses(self):
        """[(list line, start, end, similarity)] for runs of plain words that nearly spell a list word but weren't a hit."""
        found, near = self.found, self.rule("count_near", "similarity", NEAR_MIN)
        wl, heard, out = self.core.words, [clean(w) for w, _, _ in self.plain], []
        t = time.monotonic()
        for e in wl.entries:
            w = clean(e.line.strip("/*"))
            if e.line.startswith("/") or not w:
                continue
            m = SequenceMatcher(None)
            m.set_seq2(w)
            best = (0.0, 0, 0)
            for k in range(1, len(e.line.split()) + 2):
                for i in range(len(heard) - k + 1):
                    m.set_seq1("".join(heard[i:i + k]))
                    if m.real_quick_ratio() >= near and m.quick_ratio() >= near:
                        r = m.ratio()
                        if r > best[0]:
                            best = (r, i, i + k - 1)
            r, i, j = best
            if r < (near if len(w) >= FUZZ_SINGLE else max(near, NEAR_SHORT)):
                continue
            a, b = self.plain[i][1], self.plain[j][2]
            if any(pa < b and a < pb for _, pa, pb in found) or (wl.safe and wl._find(self.plain[i:j + 1], wl.safe)):
                continue
            if any(le == e.line and abs(a - ta) < 3.0 for le, ta in self.recent_near):
                continue
            self.recent_near.append((e.line, a))
            out.append((e.line, a, b, r))
        self.recent_near = [(le, ta) for le, ta in self.recent_near if t - ta < 30]
        return out

    def check(self, x, t0, last=False, clipped=False):
        """[(entry, a, b, p, text)] to act on. Each stretch of talk is transcribed by several overlapping passes, and whisper
        flips between them on sloppy speech ("Nicky, you literally said" in one, the slur in the next), so every pass that
        heard a hit's whole stretch votes on it: some list word there or not (any list word: one pass hears "n****r", the
        next "n***a"). count_agree's yes votes ahead of the no votes, or one at count_sure's p: it counts, with its surest
        p. Two no votes ahead: dropped.
        When no pass is left to vote (the talk ended, or the window moved past it), a tie or a lone yes after a no is
        asked about (p 0, never muted), a lone yes counts with its own p. last: the talk ended, this pass has all of it.
        clipped: the window starts mid-talk, so its first words are cut off (earlier passes heard them whole)."""
        t = time.monotonic()
        words = self.transcribe(x, t0)
        self.plain, self.plain_probs = words, list(self.probs)
        self.text = " ".join(w.strip() for w, _, _ in words)
        found = self.core.words.find(words)
        if self.core.setup_test["on"]:
            found += TEST_LIST.find(words)
        self.found = list(found)
        self.latency_ms = int((time.monotonic() - t) * 1000)
        t1, edge = t0 + len(x) / RATE, t0 + (EDGE_S if clipped else 0.0)
        sure, need = self.rule("count_sure", "p", None), self.rule("count_agree", "votes", 1)
        nxt = t1 + STEP_S - WINDOW_S                                         # where the next pass will start
        nxt_edge = nxt + EDGE_S if clipped or nxt > t0 else t0
        over = lambda c, a, b: a < c["b"] + 0.3 and c["a"] - 0.3 < b   # noqa: E731
        for e, a, b in found:
            if a >= edge and not any(over(c, a, b) for c in self.votes):
                self.votes.append({"entry": e, "a": a, "b": b, "yes": 0, "no": 0, "p": None, "text": "", "done": False, "t": t})
        hits = []
        for c in self.votes:
            if c["done"]:
                continue
            if edge <= c["a"] - 0.1 and c["b"] + (0.05 if last else TAIL_S) <= t1:   # this pass heard all of it
                same = [(e, a, b) for e, a, b in found if over(c, a, b)]
                if same:
                    e, a, b = same[0]
                    q = self.p_over(a, b)
                    if c["yes"] == 0 or (q is not None and (c["p"] is None or q > c["p"])):
                        c.update(entry=e, a=a, b=b, p=q, text=self.text)
                    c["yes"] += 1
                else:
                    c["no"] += 1
            y, n = c["yes"], c["no"]
            if (y >= need and y > n) or (y == 1 and n == 0 and c["p"] is not None and sure is not None and c["p"] >= sure):
                c["done"] = True
                hits.append((c["entry"], c["a"], c["b"], c["p"], c["text"]))
            elif n >= 2 and n > y:
                c["done"] = True
            elif last or c["a"] - 0.1 < nxt_edge:                               # the next pass starts past it
                c["done"] = True
                if y and y >= n:
                    hits.append((c["entry"], c["a"], c["b"], 0.0 if n else c["p"], c["text"]))
        self.votes = [c for c in self.votes if not c["done"] or t - c["t"] < 30]
        return hits

    def flush(self):
        """The talk ended without another pass: what the votes say so far."""
        out = [(c["entry"], c["a"], c["b"], 0.0 if c["no"] else c["p"], c["text"]) for c in self.votes
               if not c["done"] and c["yes"] and c["yes"] >= c["no"]]
        self.votes = [c for c in self.votes if c["done"]]
        return out

    def keep_loaded(self, clock=time.monotonic):
        """Load the model at the start and when Settings change. A load that failed (no internet for the first download,
        a model file another program holds) is tried again: 10 s after it ended at first, then up to 5 minutes apart.
        Until then the model that was running, if any, keeps running."""
        c = self.core.cfg["stt"]
        want = (c["model"], c["threads"], c["device"])
        if want == self.loaded or (want == self.tried and clock() < self.retry_at):
            return
        if want != self.tried:   # a new choice: no pause carried over from the last one
            self.wait, self.last_err = 0, None
        self.tried = want
        try:
            self._load()
        except Exception as e:  # noqa: BLE001
            self._failed(e)
        self.wait = 0 if self.loaded == want else min(max(2 * self.wait, 10), 300)
        self.retry_at = clock() + self.wait   # a load can take minutes (a download): count from its end

    def run(self):
        sched = Passes()
        while True:
            time.sleep(0.1)
            self.keep_loaded()
            if self.model is None and not self.mlx:   # nothing to listen with yet
                continue
            if not self.core.cfg["slurs"]["enabled"]:
                sched.seg_start = None
                continue
            now = time.monotonic()
            seg = sched.seg_start
            p = sched.step(now, self.core.talk_started(now))  # earliest start among people talking now, or None
            if p is None:
                continue
            last = sched.seg_start is None
            x, ts = self.core.ring.get(p[0], p[1])
            if len(x) < RATE * 0.3:
                for entry, a, b, q, text in self.flush() if last else []:
                    self.core.heard(entry, a, b, q, text)
                continue
            try:
                for entry, a, b, q, text in self.check(x, ts, last, clipped=seg is not None and ts > seg + 0.05):
                    self.core.heard(entry, a, b, q, text)
                if self.core.review.on and self.core.book.get("count_near"):
                    for entry, a, b, r in self.misses():
                        self.core.heard(entry, a, b, None, self.text, near=r)
            except Exception as e:
                print("stt error:", e, flush=True)
