# Example resumable render watcher (Windows/Linux). QUALITY renderer. Renders every chapter that has script/chN.json, in order, skipping ones already in the Recap folder.
# Keeps waiting for new chapters (pushed later) until all N exist or a STOP file appears. Runs _join/*.job concat jobs. Leave open. Resumable.
import os, subprocess, sys, time, shutil, glob
os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(RECAP_UPSCALER="cugan", RECAP_COLOR_PROFILE="adaptive", RECAP_COLOR_STRENGTH="0.6",
                  CUGAN_MODEL=os.path.abspath("models/pro-conservative-up3x.onnx"), SR_MODELS="models")
REC = ".."
N = int(os.environ.get('CHAPTERS', '112'))
def done(c): return os.path.exists(os.path.join(REC, f"Ch{c:03d}.mp4"))
def joins():
    for job in sorted(glob.glob(os.path.join(REC, "_join", "*.job"))):
        out = open(job, encoding="utf-8").read().strip(); lst = job[:-4] + ".txt"
        if os.path.exists(job[:-4] + ".done") or not os.path.exists(lst): continue
        names = [l.split("'")[1] for l in open(lst, encoding="utf-8") if l.startswith("file")]
        if not all(os.path.exists(os.path.join(REC, "_join", n)) for n in names): continue
        print(f"=== joining {out} ===", flush=True)
        o = os.path.join(REC, out)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", o + ".tmp.mp4"])
        if r.returncode == 0: os.replace(o + ".tmp.mp4", o); open(job[:-4] + ".done", "w").write("ok")
        else: print("!! join failed", flush=True)
while not os.path.exists("STOP"):
    joins()
    todo = [c for c in range(1, N + 1) if os.path.exists(f"script/ch{c}.json") and not os.path.exists(f"skip/ch{c}") and not done(c)]
    if not todo:
        if all(done(c) for c in range(1, N + 1)) and os.path.exists(os.path.join(REC, "_join", "ALLDONE")): break
        time.sleep(60); continue
    c = todo[0]
    print(f"=== rendering chapter {c} (quality) ===", flush=True)
    if not os.path.isdir(f"stage0/ch{c}/panels"):
        env = dict(os.environ, GAP="12")
        subprocess.run([sys.executable, "tools2/stack.py", str(c)], check=True)
        subprocess.run([sys.executable, "tools2/split_col.py", str(c)], check=True, env=env)
        shutil.rmtree(f"raw/ch{c}col", ignore_errors=True)
    if not os.path.exists(f"final/ch{c}/panels.json") or os.path.getmtime(f"final/ch{c}/panels.json") < os.path.getmtime(f"script/ch{c}.json"):
        subprocess.run([sys.executable, "tools/finalize.py", str(c)], check=True)
    os.makedirs(f"work2/ch{c}", exist_ok=True)
    args = [sys.executable, "tools/render2.py", str(c), "--quality", "--native", "--native-pairs"]
    if os.path.exists(f"work2/quality-v3/ch{c}/render_manifest.json"): args.append("--resume")
    r = subprocess.run(args)
    if r.returncode != 0 and "--resume" in args:
        r = subprocess.run(args[:-1])
    src = f"out/quality-v3/ch{c}.mp4"
    if r.returncode != 0 or not os.path.exists(src):
        print(f"!! chapter {c} failed, retrying in 60s"); time.sleep(60); continue
    shutil.copyfile(src, os.path.join(REC, f"Ch{c:03d}.tmp.mp4")); os.replace(os.path.join(REC, f"Ch{c:03d}.tmp.mp4"), os.path.join(REC, f"Ch{c:03d}.mp4"))
    shutil.rmtree(f"work2/quality-v3/ch{c}", ignore_errors=True)
    shutil.rmtree(f"stage0/ch{c}", ignore_errors=True)
    try: os.remove(src)
    except OSError: pass
print("ALL DONE")
