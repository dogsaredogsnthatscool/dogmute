"""The Windows paths. The first half runs on any OS; the rest needs Windows: Discord's named pipe, and (with
DOGMUTE_WIN_AUDIO=1 and a sound device, as the GitHub check sets up) speech heard through bin/dogmute-listen.exe."""
import asyncio
import concurrent.futures
import itertools
import json
import os
import struct
import subprocess
import sys
import time
import xml.dom.minidom

import numpy as np
import pytest

from dogmute import audio, rpc, windows

WIN = sys.platform == "win32"
on_windows = pytest.mark.skipif(not WIN, reason="Windows only")


def test_sources_put_discord_first_and_skip_ourselves():
    info = {"app_capture": True, "apps": [{"exe": "Discord.exe", "name": "Discord", "pid": 4},
                                          {"exe": "python.exe", "name": "Python", "pid": 5},
                                          {"exe": "Spotify.exe", "name": "Spotify", "pid": 6}],
            "devices": ["Speakers (Realtek)"]}
    got = {s["key"]: s["discord"] for s in audio.win_streams(info)}
    assert got == {"app:discord.exe": True, "app:spotify.exe": False, "all": False, "device:Speakers (Realtek)": False}


def test_old_windows_offers_only_whole_device_sound():
    got = [s["key"] for s in audio.win_streams({"app_capture": False, "apps": [{"exe": "Discord.exe"}], "devices": []})]
    assert got == ["all"]


def test_source_arguments():
    assert audio.win_source("") == ["app", "discord"]
    assert audio.win_source("app:spotify.exe") == ["app", "spotify.exe"]
    assert audio.win_source("device:Speakers (Realtek)") == ["device", "Speakers (Realtek)"]
    assert audio.win_source("all") == ["all"]
    assert audio.win_source("pw:stream") is None


def test_too_old_windows_is_said_plainly(monkeypatch):
    monkeypatch.setattr(audio, "WIN", True)
    msg, wait = audio.Capture(lambda x, t: None)._helper_status(4, "", "")
    assert "Windows 10 version 2004" in msg and wait == 10


def test_discord_pipe_is_found(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(os, "listdir", lambda d: ["mojo.123", "discord-ipc-1", "discord-ipc-0", "discord-ipc-x"])
    assert rpc.find_socket() == r"\\.\pipe\discord-ipc-0"
    monkeypatch.setattr(os, "listdir", lambda d: ["mojo.123"])
    assert rpc.find_socket() is None


def test_toast_text_is_escaped():
    x = windows.toast_xml('DogMute muted <b>&"x"', 'said "k*******"', "http://127.0.0.1:8853/")
    doc = xml.dom.minidom.parseString(x)
    assert [t.firstChild.data for t in doc.getElementsByTagName("text")] == ['DogMute muted <b>&"x"', 'said "k*******"']
    assert doc.documentElement.getAttribute("launch") == "http://127.0.0.1:8853/"


def test_cuda_folders_from_pip_and_the_installer(tmp_path, monkeypatch):
    site = tmp_path / "site-packages"
    for d in ("nvidia/cublas/bin", "nvidia/cudnn/bin", "nvidia/cudnn/include"):
        (site / d).mkdir(parents=True)
    monkeypatch.setattr(sys, "path", [str(site)])
    assert [p.parent.name for p in windows.cuda_dirs()] == ["cublas", "cudnn"]


# ---- on Windows ----

def _frame(op, obj):
    b = json.dumps(obj).encode()
    return struct.pack("<II", op, len(b)) + b


@on_windows
def test_rpc_over_a_named_pipe():
    name = rf"\\.\pipe\dogmute-test-{os.getpid()}"
    seen = []

    class Discord(asyncio.Protocol):   # what the Discord app does: READY after the handshake
        def connection_made(self, t):
            self.t = t

        def data_received(self, data):
            op, n = struct.unpack("<II", data[:8])
            seen.append((op, json.loads(data[8:8 + n])))
            self.t.write(_frame(rpc.OP_FRAME, {"cmd": "DISPATCH", "evt": "READY", "data": {"user": {"id": "1", "username": "me"}}}))

    async def go():
        loop = asyncio.get_running_loop()
        [server] = await loop.start_serving_pipe(Discord, name)
        try:
            r = rpc.RPC("123", lambda e, d: None)
            await r.connect(name)
            r.close()
            await asyncio.sleep(0.1)   # let the pipe close before the loop does
            return r.user
        finally:
            server.close()

    assert asyncio.run(go()) == {"id": "1", "username": "me"}
    assert seen[0] == (rpc.OP_HANDSHAKE, {"v": 1, "client_id": "123"})   # then our goodbye (OP_CLOSE)


def test_the_page_window_fits_the_screen():
    w, h = map(int, windows._window_size().split(","))
    assert w == 580 and 480 <= h <= 900


# A program that says a text. It loads first and says so (the `ready` file), then waits for the `go` file: PowerShell and
# the speech engine load in 1 s on one machine and in 6 s on another, and the words must fall inside the time a test listens.
SAY = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = -2; "
       "New-Item -ItemType File '{ready}' | Out-Null; while (-not (Test-Path '{go}')) {{ Start-Sleep -Milliseconds 20 }}; "
       "Start-Sleep -Milliseconds {wait}; $s.Speak('{text}'); Start-Sleep 8")   # stays open, like Discord
needs_sound = pytest.mark.skipif(not (WIN and os.environ.get("DOGMUTE_WIN_AUDIO") and audio.HELPER.exists()),
                                 reason="needs Windows, a sound device and bin/dogmute-listen.exe")


_talker = itertools.count()


def _speak(tmp, text, wait_ms):
    """Start a program that says `text` `wait_ms` after _go()."""
    ready = tmp / f"ready{next(_talker)}"
    p = subprocess.Popen(["powershell.exe", "-NoProfile", "-Command",
                          SAY.format(text=text, wait=wait_ms, ready=ready, go=tmp / "go")])
    p.ready = ready
    return p


def _go(tmp, *talkers):
    """Wait until every talker has loaded, then start their clocks together."""
    t = time.monotonic()
    while not all(p.ready.exists() for p in talkers):
        assert time.monotonic() - t < 90, "the speech programs didn't load"
        time.sleep(0.05)
    print("speech programs loaded in %.1f s" % (time.monotonic() - t))
    (tmp / "go").write_text("")


def _loud(x):
    """Loudness per second, for the test output: it shows when the words came, or that none did."""
    return " ".join("%.3f" % float(np.sqrt(np.mean(x[i:i + audio.RATE] ** 2))) for i in range(0, len(x), audio.RATE))


def _listen(args, seconds):
    p = subprocess.Popen([str(audio.HELPER), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    want = int(seconds * audio.RATE) * 4
    data = b""
    t = time.monotonic()
    while len(data) < want and time.monotonic() - t < seconds + 20:
        chunk = p.stdout.read(min(65536, want - len(data)))
        if not chunk:
            break
        data += chunk
    p.kill()
    err = p.stderr.read().decode(errors="replace")
    p.wait()
    print(" ".join(args), "->", err.strip())
    return np.frombuffer(data[:len(data) // 4 * 4], np.float32), err


def _words(x):
    from faster_whisper import WhisperModel
    segs, _ = WhisperModel("base.en", device="cpu", compute_type="int8").transcribe(x, language="en")
    return " ".join(s.text for s in segs).lower()


@needs_sound
def test_helper_lists_programs_and_devices():
    info = json.loads(subprocess.run([str(audio.HELPER), "list"], capture_output=True, timeout=20).stdout)
    print(info)
    assert info["build"] > 0 and isinstance(info["apps"], list) and info["devices"]


@needs_sound
def test_one_program_is_heard_and_not_the_other(tmp_path):
    """What DogMute relies on: listening to one program (Discord) hears it, and not another one playing too."""
    a = _speak(tmp_path, "kangaroo. The word is kangaroo.", 2000)
    b = _speak(tmp_path, "elephant. The word is elephant.", 6000)
    try:
        _go(tmp_path, a, b)
        x, err = _listen(["pid", str(a.pid)], 10)
    finally:
        a.wait(30)
        b.wait(30)
    print("loudness per second:", _loud(x))
    assert len(x) >= 9 * audio.RATE, err
    assert float(np.sqrt(np.mean(x ** 2))) > 1e-3, "silence"
    heard = _words(x)
    print("heard:", heard)
    assert "kangaroo" in heard and "elephant" not in heard


@needs_sound
def test_every_apps_sound_hears_both(tmp_path):
    names = json.loads(subprocess.run([str(audio.HELPER), "list"], capture_output=True, timeout=20).stdout)["devices"]
    a = _speak(tmp_path, "kangaroo.", 2000)
    b = _speak(tmp_path, "elephant.", 4500)
    try:
        _go(tmp_path, a, b)
        with concurrent.futures.ThreadPoolExecutor() as pool:   # each output on its own too: it shows where the words went
            each = {n: pool.submit(_listen, ["device", n], 9) for n in names}
            x, err = _listen(["all"], 9)
            each = {n: f.result()[0] for n, f in each.items()}
    finally:
        a.wait(30)
        b.wait(30)
    print("loudness per second:", _loud(x))
    for n, y in each.items():
        print("  on", n, ":", _loud(y))
    heard = _words(x)
    print("heard:", heard)
    assert "kangaroo" in heard and "elephant" in heard


@needs_sound
def test_a_program_that_isnt_running_is_exit_2():
    r = subprocess.run([str(audio.HELPER), "app", "no-such-program"], capture_output=True, timeout=20)
    assert r.returncode == 2
