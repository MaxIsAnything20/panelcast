#!/usr/bin/env python3
"""Manhwa Recap Studio: one command line for the whole pipeline.

Run every stage from inside a project folder (create one with `recap.py init`).

    python recap.py init  PROJECT            create folders and copy the tools in
    python recap.py audit                    check every chapter's page width and compression
    python recap.py panels CH...             stack page images and split them into panels
    python recap.py crop  MODEL.pkl CH...    learned cropper -> auto/chN.json shot lists
    python recap.py review CH...             build shot-review data (rv/chN.json)
    python recap.py edits EDITS.json         apply review-page edits to script/chN.json
    python recap.py check CH...              narration copy check (fails if it reads the bubbles)
    python recap.py finalize CH...           cut approved crops into final/chN/
    python recap.py voice CH...              synthesise narration audio with Kokoro
    python recap.py render CH... [--quality] render final MP4s to out/
    python recap.py verify CH... [--quality] probe the export and save a frame sheet
    python recap.py train OUT.pkl CH... [-- extra args]   retrain the cropper on approved chapters
    python recap.py all  MODEL.pkl CH...     panels -> crop (stop for narration + review)

Narration itself is written by a person or an LLM into script/chN.json; see docs/NARRATION_GUIDE.md.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def tool(name):
    """Prefer the project's own tools/ copy, fall back to the repo's."""
    local = Path.cwd() / "tools" / name
    return str(local if local.exists() else HERE / "tools" / name)


def run(script, *args, env=None):
    cmd = [sys.executable, tool(script), *map(str, args)]
    print("$", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, env=env)


def need_chapters(args):
    if not args:
        sys.exit("give at least one chapter number")
    return args


def cmd_init(args):
    if not args:
        sys.exit("usage: recap.py init PROJECT")
    root = Path(args[0]).resolve()
    run("init_project.py", root)
    for extra in ("thumbnails", "review"):
        src, dst = HERE / extra, root / extra
        if not dst.exists():
            shutil.copytree(src, dst)
    print(f"\nProject ready at {root}\nNext: put page images in pages/chN/ (named q001.jpg, q002.jpg, ...),"
          " voices in voices/, fonts in fonts/, models in models/ (see docs/SETUP.md).")


def cmd_audit(args):
    run("source_quality.py")  # audits every chapter in pages/; writes work2/source-quality.json


def cmd_panels(args):
    for ch in need_chapters(args):
        run("stack.py", ch)
        run("split_col.py", ch, env=dict(os.environ, GAP=os.environ.get("GAP", "12")))


def cmd_crop(args):
    if len(args) < 2:
        sys.exit("usage: recap.py crop MODEL.pkl CH...")
    run("autocrop2.py", args[0], "auto", *args[1:])


def cmd_review(args):
    cmd = [sys.executable, str(Path.cwd() / "review" / "build_rv.py"), *need_chapters(args)]
    if not Path(cmd[1]).exists():
        cmd[1] = str(HERE / "review" / "build_rv.py")
    print("$", " ".join(cmd)); subprocess.run(cmd, check=True)


def cmd_edits(args):
    if not args:
        sys.exit("usage: recap.py edits EDITS.json")
    run("apply_edits.py", args[0])


def cmd_check(args):
    run("transcheck.py", *need_chapters(args))


def cmd_finalize(args):
    run("finalize.py", *need_chapters(args))


def cmd_voice(args):
    run("tts_chunks.py", *need_chapters(args))


def cmd_render(args):
    flags = [a for a in args if a.startswith("--")]
    for ch in need_chapters([a for a in args if not a.startswith("--")]):
        os.makedirs(f"work2/ch{ch}", exist_ok=True)
        extra = ["--native", "--native-pairs"] if "--quality" in flags else []
        run("render2.py", ch, *flags, *extra)


def cmd_verify(args):
    flags = [a for a in args if a.startswith("--")]
    for ch in need_chapters([a for a in args if not a.startswith("--")]):
        run("check_export.py", ch, *flags)


def cmd_train(args):
    if len(args) < 2:
        sys.exit("usage: recap.py train OUT.pkl CH... [--extra a.npz,b.npz --weight 25 --save-npz new.npz]")
    run("train_rowcrop.py", *args)


def cmd_all(args):
    if len(args) < 2:
        sys.exit("usage: recap.py all MODEL.pkl CH...")
    cmd_audit(args[1:])
    cmd_panels(args[1:])
    cmd_crop(args)
    print("\nShot lists are in auto/. Write narration into script/chN.json (tools/mkscript.py helps),\n"
          "run `recap.py check` and `recap.py review`, apply edits, then finalize -> voice -> render.")


COMMANDS = {n[4:]: f for n, f in globals().items() if n.startswith("cmd_")}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help") or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help") else 1)
    COMMANDS[sys.argv[1]](sys.argv[2:])
