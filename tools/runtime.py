"""Project-relative assets; optional explicit locations for shared local assets."""
import os
from pathlib import Path

VOICE = os.environ.get("RECAP_VOICE", "am_liam")
SPEED = float(os.environ.get("RECAP_SPEED", "1.2"))
LANG = os.environ.get("RECAP_LANG", "en-us")

def voice_files():
    root = Path(os.environ.get("RECAP_VOICES", "voices"))
    paths = (root / "kokoro.onnx", root / "voices.bin")
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError("Missing voice assets: " + ", ".join(missing))
    return tuple(str(p) for p in paths)

def font_path(name):
    return str(Path(os.environ.get("RECAP_FONTS", "fonts")) / name)

def voice_cache_key():
    # Changing model/voices, voice, rate or language invalidates narration cache.
    files = [Path(p) for p in voice_files()]
    stamp = [(str(p.resolve()), p.stat().st_size, p.stat().st_mtime_ns) for p in files]
    return repr((VOICE, SPEED, LANG, stamp))

def concat_line(path):
    value = Path(path).resolve().as_posix().replace("'", "'\\''")
    return "file '" + value + "'\n"
