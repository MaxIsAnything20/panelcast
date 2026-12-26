# Copy check: fails a chapter whose narration copies the speech bubbles (needs ocr_chN.json {panel: text} and script/chN.json)
# usage: python tools/transcheck.py CH ...
import json,re,sys
def toks(s): return re.findall(r"[a-z']+",s.lower())
for ch in sys.argv[1:]:
    o=json.load(open(f'ocr_ch{ch}.json')); ocr=set()
    for v in o.values():
        t=toks(v)
        for i in range(len(t)-3): ocr.add(tuple(t[i:i+4]))
    S=json.load(open(f'script/ch{ch}.json')); flagged=[]; words=copied=0
    for i,s in enumerate(S,1):
        t=toks(s['t']); words+=len(t); hit=set()
        for j in range(len(t)-3):
            if tuple(t[j:j+4]) in ocr: hit.update(range(j,j+4))
        copied+=len(hit)
        if len(t)>=5 and len(hit)/len(t)>0.5: flagged.append((i,s['t'][:90]))
    pct=100*copied/max(words,1)
    print(f"ch{ch}: {pct:.0f}% copied, {len(flagged)}/{len(S)} lines transcribed -> {'FAIL' if pct>12 or len(flagged)>len(S)*0.08 else 'ok'}")
    for f in flagged[:8]: print('  ',f)
