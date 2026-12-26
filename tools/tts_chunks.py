from runtime import VOICE, LANG, voice_files, font_path, concat_line
import json, os, sys, time
import soundfile as sf
os.makedirs("tts", exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chunks import make_chunks, chunk_text, wav_path, SPEED
from kokoro_onnx import Kokoro
k = Kokoro(*voice_files())
t0 = time.time()
for ch in [int(c) for c in sys.argv[1:]]:
    P = json.load(open(f"final/ch{ch}/panels.json", encoding="utf-8")); n = 0
    for c in make_chunks(P):
        t = chunk_text(P, c); out = wav_path(t)
        if os.path.exists(out): continue
        s, sr = k.create(t, voice=VOICE, speed=SPEED, lang=LANG)
        sf.write(out + ".tmp.wav", s, sr); os.replace(out + ".tmp.wav", out); n += 1
    print(f"ch{ch} done, {n} chunks, {time.time()-t0:.0f}s", flush=True)
