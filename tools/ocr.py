import sys, glob, subprocess, json, os, re
from concurrent.futures import ThreadPoolExecutor
def ocr(f):
    r=subprocess.run(['tesseract',f,'-','--psm','11','-l','eng'],capture_output=True,text=True).stdout
    t=' '.join(w for w in r.split() if re.search(r'[A-Za-z]{2,}',w))
    return os.path.basename(f)[6:9],t
for ch in [int(c) for c in sys.argv[1:]]:
    fs=sorted(glob.glob(f'stage0/ch{ch}/panels/panel_*.png'))
    with ThreadPoolExecutor(2) as ex: R=dict(ex.map(ocr,fs))
    json.dump(R,open(f'ocr_ch{ch}.json','w'),indent=0); print(ch,'done',flush=True)
