# DogMute

Automatic **local mute** for Discord voice calls. When someone in your call says a slur or blasts mic spam, DogMute
mutes them **for you only**, using Discord's own per-user mute (right-click someone > Mute). You don't need to be a moderator.
No bot joins the server, and nobody else can see anything.

It runs on your computer (Linux, macOS or Windows): it listens to the call audio Discord plays to you, turns speech into text
offline, and asks the Discord app to mute the person who said a word on your list, or who is blasting noise.

<img src="dogmute/static/icon.png" width="96" alt="DogMute icon">

## Download

Pick your computer. Each one has its own steps below.

| Your computer | Download | Then |
| --- | --- | --- |
| **Windows** 10 (version 2004+) or 11, 64-bit | [**DogMute-Setup.exe**](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest/download/DogMute-Setup.exe) | Run it. [Windows steps](#on-windows) |
| **Linux** (with PipeWire) | [**DogMute.flatpak**](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest/download/DogMute.flatpak) | Open it. [Linux steps](#on-linux) |
| **Mac** with Apple Silicon (M1 or newer), macOS 14+ | [**DogMute-AppleSilicon.dmg**](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest/download/DogMute-AppleSilicon.dmg) | Open it, drag DogMute to Applications. [Mac steps](#on-a-mac) |
| **Mac** with Intel, macOS 14+ | [**DogMute-Intel.dmg**](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest/download/DogMute-Intel.dmg) | Same. [Mac steps](#on-a-mac) |

All of them need the **Discord desktop app** (not Discord in a browser). Every release is on the
[releases page](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest).

## Quick start

### On Windows

Windows 10 version 2004 or newer, or Windows 11 (64-bit). No admin rights, no Python, no driver.

1. Open the **Discord desktop app** and log in.
2. Download [**`DogMute-Setup.exe`**](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest/download/DogMute-Setup.exe) and run it. The installer isn't code-signed, so you may get two warnings:
   - Edge may say *"DogMute-Setup.exe isn't commonly downloaded"*. In the **Downloads** box, point at the file, click
     **… → Keep**, then the arrow next to **Delete → Keep anyway**. Then click **Open file**.
   - Windows may say *"Windows protected your PC"*: click **More info → Run anyway**.
3. Got an NVIDIA graphics card? Leave **Use my NVIDIA graphics card** ticked: it downloads NVIDIA's speech libraries once
   (about 1.2 GB), so speech runs on the card and you can pick the most accurate model, `large-v3-turbo`, under
   **Settings → Words → Speech model**. The default model is `small.en`, which runs on any computer.
   Got OBS Studio? Leave **Add the quickscope overlay to OBS Studio** ticked (see [OBS overlay](#obs-overlay)).
4. The page opens in its own window. Follow the 5 steps. DogMute sits in the tray (by the clock): click its icon to
   open the page again, right-click it to restart or quit. It starts by itself when you sign in.

Want a quickscope on your camera each time someone gets muted? See [OBS overlay](#obs-overlay).

**Updates install themselves on Windows.** Every 6 hours DogMute asks GitHub whether there is a newer release. If there is,
you get a notification and a bar at the top of the page. Once you're not in a voice call, DogMute downloads the new
`DogMute-Setup.exe`, checks it against the SHA-256 GitHub lists for it, installs it silently and restarts. Your settings,
words and models stay, and the graphics card files aren't downloaded again. **Install now** on the bar does it right
away. To only be told, untick **Settings → DogMute → Install updates by itself**. Updating by hand works the same way: open the new
`DogMute-Setup.exe` and it updates without asking anything (the boxes you ticked last time stay ticked), then opens
DogMute again.

DogMute hears only the Discord app, through Windows' own per-app sound capture (the same one OBS uses for
*Application Audio Capture*). Other apps, games and your microphone are never heard.

### On Linux

**With the Flatpak (one file):**

1. Download [**`DogMute.flatpak`**](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest/download/DogMute.flatpak) and open it (GNOME
   Software or KDE Discover install it), or run `flatpak install --user DogMute.flatpak`. Flathub must be set up, for
   the runtime it uses.
2. Open **DogMute** from your app menu. It starts, asks to run in the background when you log in (say yes), and opens
   **http://127.0.0.1:8853** in your browser. Follow the 5 steps.
3. To update, download the new `DogMute.flatpak` and open it. Your settings stay (in
   `~/.var/app/com.dogmosh.DogMute`). The page tells you when a new version is out.

The Flatpak runs speech on the CPU with `small.en` (the NVIDIA speech libraries aren't in it), and it can't see other
programs, so it adds its overlay to OBS once OBS 31 or newer has been closed. It may read and write only what it needs:
PipeWire (to hear Discord, never a microphone), Discord's local socket, OBS's settings folder, cameras (the killfeed
camera) and notifications. To build it yourself: `flatpak/build.sh 1.3.0` (needs `org.flatpak.Builder` and
`org.freedesktop.Sdk//25.08` from Flathub).

**Or with the install command** (runs from a folder you can update with git; speech can use an NVIDIA card):

1. Open the **Discord desktop app** and log in.
2. Run: `curl -fsSL https://raw.githubusercontent.com/dogsaredogsnthatscool/dogmute/main/install.sh | bash`
   (or `git clone` this repo and run `./install.sh`). It checks your computer and tells you how to fix anything missing.
3. Your browser opens **http://127.0.0.1:8853**. Follow the 5 numbered steps; each gets a tick when it works.
4. Join a voice call. That's it: DogMute runs in the background and starts by itself when you log in.
5. Stuck? See [Troubleshooting](#troubleshooting).

**Updates install themselves on Linux too**, when DogMute runs as the background service `./install.sh` sets up. Once
you're not in a voice call, git gets the new release's tag from GitHub, moves your DogMute folder forward to it, and
`./install.sh` runs again on its own (its log is `~/.local/state/dogmute/update/install.log`), then the service
restarts. Your settings, words and models stay. It only does this when you haven't changed DogMute's files yourself.
To update by hand, run `./install.sh --update` in your DogMute folder.

### On a Mac

**With the app (macOS 14 Sonoma or newer):** not sure which Mac you have? Apple menu → **About This Mac**: "Chip: Apple M…"
means Apple Silicon, "Processor: Intel" means Intel.

1. Open the **Discord desktop app** and log in.
2. Download [**DogMute-AppleSilicon.dmg**](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest/download/DogMute-AppleSilicon.dmg) or [**DogMute-Intel.dmg**](https://github.com/dogsaredogsnthatscool/dogmute/releases/latest/download/DogMute-Intel.dmg),
   open it, and drag **DogMute** onto **Applications**.
3. Open **DogMute** from Applications. The app isn't signed by Apple yet, so the first time macOS says it can't check it:
   click **Done**, then go to **System Settings → Privacy & Security**, scroll down, click **Open Anyway** next to
   DogMute, and confirm. You do this once.
4. Your browser opens the page. Follow the 5 steps. At step 4 macOS asks whether **DogMute** may record the screen and
   system audio: turn it on, then click **Restart DogMute**. DogMute starts by itself when you log in.
5. To update, download the new `.dmg` and drag DogMute onto Applications again (replace it). Your settings stay.

Apple Silicon runs the accurate speech model on its GPU; Intel Macs use the CPU.

**Or with the install command** (macOS 13 or newer; runs from a folder you can update with git):

1. Install [Homebrew](https://brew.sh) and the Xcode Command Line Tools (`xcode-select --install`), then
   `brew install python@3.13`.
2. Open the **Discord desktop app** and log in.
3. In Terminal, run:
   `curl -fsSL https://raw.githubusercontent.com/dogsaredogsnthatscool/dogmute/main/install.sh | bash`
4. Follow the 5 steps on the page. At step 4 macOS asks whether **Python** may record the screen and system audio.
   That's DogMute hearing Discord (it keeps no picture and never opens your microphone). Click **Open System Settings**,
   turn on **Python** under **Privacy & Security → Screen & System Audio Recording**, then click **Restart DogMute** on
   the page.

To update, run `./install.sh --update` in your DogMute folder (`~/.local/share/dogmute` if you used the
command above); the page tells you when a new version is out.

DogMute uses Apple's ScreenCaptureKit to hear only the Discord app, so no audio driver is needed. If you'd rather not
give that permission, use [BlackHole](#blackhole-instead-of-screen-recording) instead.

<img src="docs/page.png" width="520" alt="DogMute's page during a call: who's talking, friends, mutes with Unmute buttons">

## What it catches

- **Words on your list.** Slurs by default. Stretched spellings (`wooord`), leetspeak (`w0rd`), plurals and
  `w**d`-style censoring all count. You can edit the list.
- **Earrape.** Very loud or clipping audio held for a moment (a voice gets 4 dB more room, so a laugh or a short yell is fine).
- **Screaming.** Loud audio held for several seconds (6 dB under the earrape level, 6x as long).
- **Sudden blasts.** Audio far louder than that person's own normal voice.
- **Nonstop noise or music.** A mic that stays open for 10 s with hiss, one steady whistle or tone, or none of the gaps
  speech has. It also works while others talk: only the moments when that person is alone are judged for gaps.
- **Mic on/off spam.** The mic flicking on and off 12 or more times in 10 s with short audible bursts (a quiet
  keyboard or three people flickering at once, which is Discord, doesn't count).

When the sound comes while several people talk, the one whose mic opened with it gets the blame; if that can't be told, nobody is muted.

Every rule and limit can be changed, turned off, deleted or added to on the page (see [Rules](#rules)).

## Safety valves

- **Friends:** star someone and they are never auto-muted.
- **One-click Unmute:** next to each person, and next to each entry in the log ("muted X for Y at Z").
- **Auto-unmute** after N minutes (off by default).
- **Test mode:** logs who it *would* mute and mutes nobody.
- **Bots are left alone** by default, because music bots play nonstop on purpose.
- **Unclear words mute everyone talking.** When up to 3 people talk over each other and neither the timing nor their
  voices tell who said a word, all of them are muted (friends never), each with an Unmute button. Set `slurs.unclear`
  to `"ask"` in `config.json` to be asked instead. Unclear noise is still skipped.

## How it works

| Part | What it does |
|---|---|
| Discord connection | Discord's official **local RPC** (the `discord-ipc-0` socket the desktop app opens: in `$XDG_RUNTIME_DIR` on Linux, Flatpak and Snap too, in `$TMPDIR` on macOS, or the named pipe `\\.\pipe\discord-ipc-0` on Windows), with your own Discord app and the scopes `rpc rpc.voice.read rpc.voice.write`. It gets who is in your channel and who is speaking when (`SPEAKING_START/STOP`), and mutes with `SET_USER_VOICE_SETTINGS {mute: true}`. |
| Audio | Linux: `pw-record` attached only to Discord's playback stream (`playStream`) in PipeWire. macOS: a small Swift helper (`mac/listen.swift`, built by the installer) that takes only the Discord app's sound through ScreenCaptureKit, or reads a BlackHole loopback device. Windows: a small C++ helper (`win/listen.cpp`, `dogmute-listen.exe`) that takes only Discord's sound, its child processes' included, through WASAPI process loopback (Windows 10 2004+), or the loopback of an output device. Either way it's the mix you hear, never your microphone, and it stays in a 30 s buffer in memory. |
| Speech to text | [faster-whisper](https://github.com/SYSTRAN/faster-whisper): `large-v3-turbo` with beam search on an NVIDIA GPU (about 0.5 s per pass), or `base.en` on the CPU. On Apple Silicon, [mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper) runs `large-v3-turbo` on the Mac's GPU through Metal, with faster-whisper on the CPU as the fallback. On Windows the NVIDIA GPU needs the CUDA 12 cuBLAS and cuDNN 9 DLLs, which the installer fetches (the official `nvidia-cublas-cu12` and `nvidia-cudnn-cu12` wheels from PyPI, checked against their SHA-256). While anyone talks, the last 6 s are transcribed about once a second; a list word counts once two passes heard it whole (or the last pass over talk that ended), and segments whisper itself flags as made up are dropped. On 53 real call clips `distil-large-v3` (the old default) missed the word in 5 of 25 that `large-v3` and `large-v3-turbo` both heard. |
| Who said it | Each word's timestamp is lined up with Discord's speaking events. If several people talk at once: someone with an open mic counts as background, and otherwise the voice decides. A [WeSpeaker](https://github.com/wenet-e2e/wespeaker) ResNet34 speaker embedding (ONNX, CPU) is learned from moments each person talks alone. In busy calls an online diarizer (`dogmute/diar.py`) also sorts the mix, every half second, into voices with the same model and Silero VAD, and names each voice after the Discord user whose speaking indicator was on while it was heard; the voice around the word then answers who said it (the *Voices told apart* rule, on by default). |
| Noise rules | Loudness in 50 ms slices, counted only while exactly one person is talking. |
| Page | A small local page at `http://127.0.0.1:8853` (Python's built-in HTTP server). On Windows it opens in an Edge app window, and a tray icon keeps the engine running (`dogmute/winapp.py`). Only same-origin JSON requests are accepted, so other websites can't drive it. |

## Privacy

- Audio stays in memory and is never written to disk, except for the review queue below (on by default; switch it off or
  stop the clips in Settings).
- Transcripts are checked against your list and dropped right away. They are never logged. The review queue keeps the text
  of each doubtful case.
- Voice profiles stay in memory for the current call only. They are cleared when you leave or switch channels, and when
  DogMute stops.
- The only thing written to disk is the mute log, `~/.local/state/dogmute/mutes.jsonl` (Windows: `%LOCALAPPDATA%\DogMute\mutes.jsonl`): time, person, and a reason with
  the word starred out (`said "k*******"`). The service log (the systemd journal, or `~/Library/Logs/dogmute.log` on
  macOS, `%LOCALAPPDATA%\DogMute\dogmute.log` on Windows) holds the same mute lines and errors, never what people said.
- Nothing is sent anywhere. The exceptions are Discord's own OAuth token endpoint (once, to log your app in), the
  one-time model downloads from Hugging Face, the update check (a request to GitHub's releases API every 6 hours, and the
  installer download on Windows; turn it off under **Settings → DogMute → Check for updates**), and the addresses you
  give **Send mutes to another app** if you switch it on.
- The killfeed camera's pictures go only to the virtual camera on this computer. Nothing is recorded.

Recording other people without their consent is illegal in some places (California, for example). DogMute never
records.

## Requirements

- **Linux** with **PipeWire** (`pw-record` and `pw-dump`), **macOS 13+** with Homebrew and the Xcode Command Line
  Tools (to build the sound helper), or **Windows 10 2004+ / 11** (64-bit; the installer brings everything).
- The **Discord desktop app** (on Linux: native, Flatpak or Snap).
- **Python 3.12+** (tested on 3.14 on Linux; the installer picks 3.13 on a Mac).
- Optional, for the [killfeed camera](#killfeed-camera): a webcam, and OBS Studio (Windows, macOS) or v4l2loopback (Linux).
- Optional: an **NVIDIA GPU** with the CUDA 12 cuBLAS library (`libcublas.so.12`), or an **Apple Silicon** Mac on
  macOS 14+, for the big speech model. Without one it runs on the CPU with a smaller model.
- Optional: `python3-gi` + WebKit2GTK 4.1 for the app window (otherwise use a browser), `notify-send` for pop-ups,
  `espeak-ng` for the full test suite.
- Disk: about 600 MB for the default models (small.en and voice matching), about 1.6 GB more on the GPU setup if you pick large-v3-turbo. They are downloaded on
  first start into `~/.cache/huggingface`.

## Install

```bash
git clone https://github.com/dogsaredogsnthatscool/dogmute.git
cd dogmute
./install.sh            # --desktop: also a Desktop launcher · --no-service: don't run in the background
```

The installer:
- Works out whether it's on Linux or macOS and checks what that needs (Linux: Python, PipeWire, systemd, your graphics
  card; macOS: the macOS version, Homebrew, Python, the Xcode Command Line Tools, Apple Silicon). It also checks for
  the Discord app. Anything missing gets a one-line fix.
- Makes `.venv` with pinned dependencies (plus mlx-whisper on Apple Silicon), and on macOS builds `bin/dogmute-listen`.
- Downloads the speech and voice models once.
- Starts DogMute in the background at login and waits for Discord: a systemd **user** service (`dogmute`) on Linux, a
  launchd agent (`~/Library/LaunchAgents/local.dogmute.plist`) on macOS.
- On Linux, adds **DogMute** to your app menu. Then it opens the setup page.

To remove it, run `./install.sh --remove`. Your settings stay in `~/.config/dogmute`.

On Windows, use `DogMute-Setup.exe` (above); remove it under **Settings → Apps → Installed apps → DogMute**. Settings
stay in `%APPDATA%\DogMute`. To run from a checkout instead, with Python 3.13 and Visual Studio's C++ Build Tools, in a
Developer PowerShell:

```powershell
cl /O2 /EHsc /std:c++17 win\listen.cpp /Fe:bin\dogmute-listen.exe ole32.lib shell32.lib version.lib
py -3.13 -m venv .venv; .venv\Scripts\pip install -r requirements.txt   # + -r requirements-win-gpu.txt for an NVIDIA card
.venv\Scripts\python -m dogmute.winapp                                     # tray + page; python -m dogmute for the engine alone
win\build.ps1 -Version 1.0.0                                               # or build the installer: dist\DogMute-Setup.exe
```

## Setup (the 5 steps on the page)

DogMute talks to the Discord app through your own free Discord application, so it never sees your password. The page
walks you through it:

| | |
|---|---|
| <img src="docs/setup-1.png" width="300" alt="Step 1"> | **1. Make a free Discord app.** Open the [Developer Portal](https://discord.com/developers/applications) → **New Application** → name it, tick the box, **Create** → **OAuth2** in the left menu → under **Redirects**, **Add Redirect** `http://localhost` → **Save Changes**. |
| <img src="docs/setup-2.png" width="300" alt="Step 2"> | **2. Copy its ID and secret.** On the same OAuth2 page, copy the **Client ID**, then **Reset Secret** → **Yes, do it!** → **Copy**. Paste both. DogMute checks them with Discord right away and tells you what to fix if they're wrong. |
| <img src="docs/setup-3.png" width="300" alt="Step 3"> | **3. Click Authorize in Discord.** A popup opens inside the Discord app. If you cancel it, or it never shows, the page says why and offers **Try again**. |
| <img src="docs/setup-4.png" width="300" alt="Step 4"> | **4. Pick Discord's voice output.** It's found automatically once you're in any voice channel. You can choose another app's sound if you call from somewhere else. On a Mac, this is where macOS asks to let **Python** record the screen and system audio: the step shows **Open System Settings** and **Restart DogMute** buttons until it's allowed. |
| <img src="docs/setup-5.png" width="300" alt="Step 5"> | **5. Check that it hears the call.** Press **Start the check** and ask someone in your call to say "kangaroo". Nobody gets muted during the check. |

The ID, secret and Discord tokens are saved only on your computer, in `~/.config/dogmute/discord.json` (mode 600;
Windows: `%APPDATA%\DogMute\discord.json`, in your own profile).
The RPC voice permissions work for the app's owner without Discord's review. To use one app on several accounts, add
those accounts under **App Testers** in the developer portal. **Settings → Run setup again** brings the steps back.

## Using it

Join a voice call. The page lists everyone in your channel, with a light that is on while they talk and their loudness
level. Each person has a ★ (friend) and a Mute/Unmute button. Below that is the log of mutes.

Setup step 5 is the easiest way to check it works, and you can run it again any time from **Settings → Run setup again**.

## Review queue

When DogMute is unsure it asks instead of guessing, and keeps each case as a labelled example. Sure hits still mute at once.

- **Doubtful word**: whisper's confidence in a list word is under 25% (Settings: *Doubtful below*). Nobody is muted until you answer.
- **Who said it** (only with `slurs.unclear` set to `"ask"`): several people were talking and DogMute couldn't tell. One
  button per person (up to 3), plus *Nobody*.
- **Near-miss** (off unless `review.near` is `true` in `config.json`): someone said something that nearly spells a list word
  (and only one person was talking). Mostly everyday words, so it stays off.
- **Mic spam**: a noise rule got to 80% of its limit without firing.
- **Mutes**: every sure mute is saved too, with no question. Unmute that person within 10 minutes and it is marked, but only
  answers you give with a button count as labels.

The question shows up as a desktop pop-up (Linux: `notify-send` buttons; macOS: a plain notification that points to the page)
and in the **Review** list on the page. A *Correct* mutes, but only for 30 s after the question; later answers only label.
Up to 3 pop-ups a minute, the rest wait in the list. Cases live in `review/items.jsonl` beside `mutes.jsonl`, with a 16 kHz
WAV of about 3 s around each (other people's voices, on this computer only; Settings can turn clips off) and are deleted after
30 days.

```bash
.venv/bin/python scripts/review_export.py                  # counts per kind and label
.venv/bin/python scripts/review_export.py --out ds         # ds/clips + manifest.jsonl/.csv (clip, entry, label, transcript, p)
.venv/bin/python scripts/eval_real.py DIR                  # replay DIR/*.wav through the real passes against DIR/labels.jsonl
.venv/bin/python scripts/eval_real.py DIR --silver         # no labels yet: full large-v3 labels them first (an opinion, not truth)
```

`labels.jsonl` has one line per clip you listened to: `{"clip": "x.wav", "said": true}` (a list word is spoken in it).

The manifest holds real list words and what was said, so keep it private.

## Rules

Every rule DogMute acts on is listed on the page under **Rules**, and every one of them can be changed, turned off,
deleted, or added to. Changes apply right away. They are saved in `~/.config/dogmute/rules.json` (made on first start
from your old settings and `words.txt`; that file isn't read after that).

- **Words:** one rule per word, phrase or safe phrase, each with on/off, *typos* (catch it with one letter wrong) and what it
  does: **Mute**, **Ask me** (the review queue) or **Only log**. Paste several lines at once to add many; *Find a word*
  filters a long list. *Add back the shipped words* restores the default list without touching yours.
- **Noise:** earrape, clipping, screaming, sudden blast, nonstop noise or music, mic spam, each with its numbers. Add more of
  any kind (say a second loud rule: quieter but held longer) and name them; the name is what the log says.
- **Who said it:** the steps tried in order: only one person talking, on during the word, open mics are background, voices
  told apart (diarization), voice match, and what to do when nothing decides (mute everyone talking, ask, or only log).
- **When a word counts:** one sure pass, passes agree, doubtful words asked about, near-misses asked about.

Deleted built-ins come back with **Add back** or **Restore built-ins** in their section. Word lines use this syntax:

```text
word          matches the word, stretched (wooord), leetspeak (w0rd), plural s/z, censored (w**d)
two words     matches the phrase
word*         anything starting with it
/regex/       a raw regex on the cleaned, lowercased transcript
```

The default list ships base64-encoded in `dogmute/data/words.default.b64`, so the source code doesn't display slurs. To
read it: `base64 -d dogmute/data/words.default.b64`.

## Settings

Everything else is under **Settings**, saved in `~/.config/dogmute/config.json` (Windows: `%APPDATA%\DogMute`).

- **Muting:** test mode, auto-unmute minutes, leave bots alone, desktop pop-ups.
- **Words:** listening on/off, speech model, where it runs (auto / graphics card / CPU), CPU threads.
- **Noise and mic spam:** watching on/off. The level numbers next to people in the call help you set the noise rules.
- **Killfeed camera** and **Send mutes to another app** (below), **Review queue**, **Friends**, and the **page port**
  (needs a restart, a button on the page).

### OBS overlay

The easy way to get the quickscope on your webcam in Discord. OBS keeps your webcam, and DogMute adds a **Browser**
source called **DogMute overlay** on top of every scene. Each mute plays the quickscope video with its green screen keyed
out, plus the hitmarker, "+100" and a killfeed line with the muted person's name.

1. **Install OBS Studio** (free, [obsproject.com](https://obsproject.com)) and open it once, so it has a scene with your webcam.
2. **Close OBS.** The Windows installer adds the overlay (leave **Add the quickscope overlay to OBS Studio** ticked).
   DogMute also adds it on its own whenever OBS is closed. OBS rewrites its scene files when it closes, so DogMute only
   edits them while OBS is closed. It keeps a copy next to the original (`<collection>.json.dogmute-bak`).
3. **Open OBS and click Start Virtual Camera** (the **Controls** box, bottom right).
4. **In Discord:** **User Settings** (the gear) → **Voice & Video** → **Camera** → pick **OBS Virtual Camera**.
5. **Try it:** **Settings → OBS overlay → Try it** plays one in OBS.

To add it by hand: click **Copy** under **Settings → OBS overlay → Add it to OBS by hand**. In OBS, in the **Sources** box
at the bottom, click **+** → **Browser** → **OK**. Click in the **URL** box, select what's there and paste
(<kbd>Ctrl</kbd>+<kbd>V</kbd>). Set **Width** and **Height** to your canvas (OBS **Settings → Video → Base Resolution**)
and click **OK**. Then drag it to the top of **Sources**.

The overlay plays your own clip instead when you pick one under **Clip** (with its **Clip background** and **Hitmarker at**).
If you delete the overlay in OBS, DogMute doesn't add it back to that scene collection. **Add to OBS now** does.
Leave **Quickscope on my camera** off when you use the overlay: OBS already has your webcam, and Windows lets only one app
use a webcam at a time.

### Killfeed camera

Turn on **Settings → Killfeed camera → Quickscope on my camera** and every mute plays a quickscope over your webcam:
scope in, the shot with recoil, a hitmarker, "+100", and the muted person's name in a killfeed line. It is all drawn on
your own computer, and it goes out as a virtual camera:

1. **Get a virtual camera once.** Windows and macOS: install [OBS Studio](https://obsproject.com) (free). DogMute uses
   its virtual camera; OBS doesn't have to be running. Linux:
   `sudo apt install v4l2loopback-dkms`, then
   `sudo modprobe v4l2loopback exclusive_caps=1 card_label="DogMute camera"` (DogMute only writes to a loopback
   labelled DogMute, never to another app's).
2. **In Discord**, **User Settings → Voice & Video → Camera**: pick **OBS Virtual Camera** (Linux: **DogMute camera**).
3. **Try it** on the page plays one right away; Discord's **Test Video** shows it.

DogMute films the default webcam (pick another under **Webcam**; virtual cameras are never picked, so it can't film
itself). The webcam is only on while you're in a voice channel, and for a few seconds after **Try it**. Pictures are never
saved or sent anywhere except to the virtual camera.

Want your own animation instead of the built-in one? Set a **Clip folder**, then **Add a clip…** and pick it under
**Clip**. It plays once over your camera: **green** drops a green screen out, **black** drops black out, **full** covers
the picture. **Hitmarker at** is when the shot lands (seconds; 0 = when the clip ends).

### Send mutes to another app

For your own stream overlay or bot: with **Send each mute** on, every mute is POSTed as JSON to the address you set
(for example `http://127.0.0.1:9000/mute`; several addresses can be given, space separated):

```json
{"cmd": "killfeed", "event": "mute", "name": "SomeUser", "by": "you", "reason": "said \"k*******\"",
 "clip": "", "key": "green", "hit_at": 0.0}
```

`clip`, `key` and `hit_at` are the killfeed camera's clip settings, for apps that play the clip themselves.

### BlackHole instead of screen recording

On a Mac you can skip the screen-recording permission with the free [BlackHole](https://github.com/ExistentialAudio/BlackHole)
loopback driver:

1. `brew install blackhole-2ch`, then restart the Mac.
2. Open **Audio MIDI Setup**, click **+** → **Create Multi-Output Device**, and tick your speakers or headphones and
   **BlackHole 2ch**.
3. In Discord, **User Settings → Voice & Video → Output Device**: pick that Multi-Output Device.
4. On DogMute's page, step 4 (or **Settings → Run setup again**): **Listen to** → **BlackHole 2ch (loopback device)**.
   macOS asks to let Python use the microphone, because it treats BlackHole as one. DogMute only opens loopback
   devices (BlackHole, Loopback, Soundflower), never a real microphone.

## Limits

- Discord gives DogMute **one mixed audio stream**, not one per person, so it works out who said a word from timing
  and voice. When several open mics overlap and it isn't sure, nobody gets muted and the log says why.
- English only. Speech-to-text mistakes happen: words can be misheard, or not heard at all.
- Local mutes are stored by Discord. Someone stays muted until you unmute them (DogMute's Unmute button, or Discord's
  right-click menu) or until auto-unmute kicks in.
- macOS 15+ asks again every month whether Python may keep recording the screen and system audio. Allow it again.

## Troubleshooting

| What you see | What to do |
|---|---|
| Step 3 says **"Open the Discord desktop app"** and never moves on | DogMute looks for Discord's local socket, `discord-ipc-0`, in `$XDG_RUNTIME_DIR` (native app), `$XDG_RUNTIME_DIR/app/com.discordapp.Discord/` (Flatpak) or `$XDG_RUNTIME_DIR/snap.discord/` (Snap). Make sure Discord is open and logged in. Discord in a web browser has no socket. Check with `ls $XDG_RUNTIME_DIR/discord-ipc-* $XDG_RUNTIME_DIR/app/*/discord-ipc-*`. |
| **Flatpak vs .deb** | Both work. If you have both installed, run only one. When both run, DogMute talks to the .deb (native) one. |
| **The Authorize popup never appears** | Bring the Discord window to the front: the popup opens inside it. Then press **Try again**. If it still doesn't appear, fully quit Discord (tray icon → Quit), start it again, and press **Try again**. |
| **"Discord wants a redirect"** | Your app's OAuth2 page needs `http://localhost` under **Redirects**. Remember **Save Changes**. |
| **"Discord doesn't know that Client ID + secret pair"** | Copy the Client ID again, press **Reset Secret** for a new secret, and paste both. Secrets only show once. |
| Step 4 says **"Join any voice channel"** | Discord only opens its voice output while you're in a call. Join one. If it still isn't found, run `pw-dump \| grep -i playStream`. If that's empty, Discord isn't using PipeWire: install `pipewire-pulse`, then restart Discord. |
| It **missed a word** | The default `small.en` misses more slang than `large-v3-turbo`: with an NVIDIA card, pick that under **Settings → Words → Speech model** (the footer then says `large-v3-turbo, GPU`). The word may also be spelled differently in the transcript, so add a variant to your list (a `/regex/` line works too). |
| It says **"couldn't tell who"** | Several mics were open at once. It learns voices from moments people talk alone, so it gets better during a call. Until then, the log shows a Mute button for each candidate. |
| **Speech runs on the CPU** although you have an NVIDIA card | It needs the CUDA 12 cuBLAS library (`libcublas.so.12`): `sudo apt install libcublas12` or the CUDA 12 toolkit. Then run `./install.sh` again. |
| **Port 8853 is taken** | Set `"port"` in `~/.config/dogmute/config.json`, then `systemctl --user restart dogmute` (macOS: `launchctl kickstart -k gui/$(id -u)/local.dogmute`; Windows: `%APPDATA%\DogMute\config.json`, then tray icon → **Restart DogMute**). |
| The bottom line says **Speech: speech model failed** | DogMute keeps trying on its own. The reason is in that line and in the log (Windows: tray icon → **Open the log folder**, `dogmute.log`). "Permission denied" means antivirus or another program holds the model file: DogMute then keeps its own copy, and you can allow `%USERPROFILE%\.cache\huggingface` in the antivirus. With no internet at the first start, the model (about 460 MB) downloads once you are online. |
| **Windows: step 3 never finds Discord** | DogMute looks for the pipe `\\.\pipe\discord-ipc-0`. Check in PowerShell: `ls \\.\pipe\ \| findstr discord`. If it's missing, quit Discord from its tray icon (not just the window's ×) and open it again. Discord in a browser has no pipe. |
| **Windows: step 4 says it needs Windows 10 version 2004** | Older Windows can't hear one program on its own. Update Windows, or pick **Every app's sound on this PC** (then other apps' sound is heard too). |
| **Windows: speech runs on the CPU** although you have an NVIDIA card | Run `DogMute-Setup.exe` again and tick **Use my NVIDIA graphics card**. The footer should then say `GPU`. If the log says `CUDA driver version is insufficient`, update your NVIDIA driver. |
| **Camera: couldn't open the webcam** | Another app has the webcam, usually OBS or Discord itself. Use the [OBS overlay](#obs-overlay) instead and turn **Quickscope on my camera** off. |
| **The overlay doesn't show in OBS** | Close OBS, then **Settings → OBS overlay → Add to OBS now**. Open OBS: **DogMute overlay** should be at the top of **Sources** with its eye on. **Try it** plays one. DogMute must be running. |
| **Windows: no pop-ups** | **Settings → System → Notifications**: turn on notifications, and DogMute's under the app list. Focus assist / Do not disturb hides them too. |
| **macOS: step 4 says "macOS needs your OK"** | Click **Open System Settings**, turn on **Python** under **Screen & System Audio Recording** (or **Microphone** for BlackHole), then **Restart DogMute**. If Python isn't in the list, click **+** and pick it, or press **Restart DogMute** once so macOS asks again. After a Python update macOS may ask again. |
| **macOS: step 3 never finds Discord** | DogMute looks for `discord-ipc-0` in `$TMPDIR`. Check with `ls $TMPDIR/discord-ipc-*`. If it's empty, fully quit Discord (⌘Q) and open it again. |
| **macOS: Discord found but silent** | Join a voice channel: Discord only plays call audio while you're in one. If it still doesn't hear anything, pick **Every app's sound on this Mac**, or use [BlackHole](#blackhole-instead-of-screen-recording). |
| Anything else | `journalctl --user -u dogmute -n 50` (macOS: `tail -50 ~/Library/Logs/dogmute.log`; Windows: `%LOCALAPPDATA%\DogMute\dogmute.log`) shows what DogMute is doing (mute events only, never what people said). |

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

No Discord is needed: the RPC and speaking events are mocked, and `tests/test_web.py` drives the page's API.
`python3 scripts/screens.py` re-renders the screenshots in `docs/` from made-up states (it needs `python3-gi` +
WebKit2GTK 4.1). `tests/test_pipeline.py` uses `espeak-ng` to stand in for
people talking and downloads the speech models. It is skipped when `espeak-ng` is missing.

On Windows, `tests/test_windows.py` also talks to a stand-in Discord over a real named pipe, and (with
`DOGMUTE_WIN_AUDIO=1`) has two programs speak at once and checks that listening to one hears its word and not the
other's. The [windows workflow](.github/workflows/windows.yml) runs all of it on GitHub's Windows machines with a
virtual sound card, then builds the installer, installs it, checks the tray restarts the engine, and uninstalls it.

## License

MIT. See [LICENSE](LICENSE).

Third-party parts, downloaded or used at runtime:
- faster-whisper and Whisper: MIT.
- The WeSpeaker ResNet34 voice model (`Wespeaker/wespeaker-voxceleb-resnet34-LM`): CC BY 4.0.
- The icon uses the dog and muted-speaker glyphs from Noto Color Emoji (SIL OFL 1.1).
- The page loads the VT323 font from Google Fonts (SIL OFL 1.1).
