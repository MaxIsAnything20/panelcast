import hashlib
MAXW = 48
def make_chunks(P):
    """Group consecutive shots into spoken chunks that end at a sentence end, so the
    voice reads whole sentences in one breath instead of restarting on every shot."""
    out, cur, w = [], [], 0
    for i, p in enumerate(P):
        cur.append(i); w += len(p["t"].split())
        t = p["t"].rstrip()
        nxt = len(P[i + 1]["t"].split()) if i + 1 < len(P) else 0
        if t[-1:] in ".!?" or (w + nxt > MAXW and t[-1:] in ",;:") or w + nxt > MAXW + 20:
            out.append(cur); cur, w = [], 0
    if cur: out.append(cur)
    return out
def chunk_text(P, c):
    return " ".join(P[i]["t"].strip() for i in c)
from runtime import SPEED, voice_cache_key
def wav_path(text):
    return "tts/c_" + hashlib.md5((text + "|" + voice_cache_key()).encode()).hexdigest()[:12] + ".wav"
