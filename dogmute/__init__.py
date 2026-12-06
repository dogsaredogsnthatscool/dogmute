"""DogMute: local-mutes people in your Discord call who say listed words or spam their mic."""
import threading

# One thread at a time imports the big libraries (faster-whisper, onnxruntime). The speech thread imports faster_whisper
# while the voice thread imports faster_whisper.vad: when the two overlap, Python's import system sees a deadlock and
# fails one of them ("deadlock detected by _ModuleLock"), which left DogMute without its speech model until a restart.
heavy = threading.RLock()
