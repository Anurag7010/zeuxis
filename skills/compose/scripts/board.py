"""See every poster in a folder at once, and remember what the last ones looked like.

  python board.py show DIR [OUT.png]          one sheet: newest picture of each project, its light, its open problems
  python board.py recent [N]                  the last designs, so the next one looks different
  python board.py done PROJECT --recipe R --crop C --colour C --type T        add this one to ~/.zeuxis/designs.md
"""
import argparse, glob, os, sys, time
import cv2
import numpy as np
import net
from measure import lab, read
from plan import load

HEAD = "# Designs, oldest first\n\n| Date | Design | Recipe | Crop | Colours | Type |\n|---|---|---|---|---|---|\n"


def show(folder, out):
    P = sorted(os.path.dirname(f) for f in glob.glob(os.path.join(folder, "*/scene.json"))); cells = []
    if not P: sys.exit(f"no projects in {folder}")
    for p in P:
        pics = [f for f in glob.glob(p + "/out/*.png") if not os.path.basename(f).startswith(("tones", "grey", "type"))]; c = np.full((560, 380, 3), 32, "u1"); L = [os.path.basename(p)[:28]]
        if pics:
            f = max(pics, key=os.path.getmtime); i = read(f); k = min(360 / i.shape[1], 440 / i.shape[0]); t = cv2.resize(i, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); c[10:10 + t.shape[0], 10:10 + t.shape[1]] = t; v = lab(i)[..., 0]
            L += [f"{os.path.basename(f)[:22]}  {time.strftime('%H:%M', time.localtime(os.path.getmtime(f)))}", f"light: mean {v.mean():.0f}, bright {(v > 75).mean():.0%}"]
        else: L += ["no picture yet"]
        A = load(p, "assets/ledger.json", {}); A = A.values() if isinstance(A, dict) else A; bad = sum(1 for a in A if isinstance(a, dict) and "not cleared" in str(a).lower()); L += [f"{bad} photos not cleared"] if bad else []
        for n, s in enumerate(L): cv2.putText(c, s, (12, 476 + n * 24), 0, .55, (255, 255, 255) if n == 0 else (190, 190, 190), 1, cv2.LINE_AA)
        cells.append(c); print(" | ".join(L))
    n = min(4, len(cells)); cells += [np.full_like(cells[0], 32)] * (-len(cells) % n); cv2.imwrite(out, np.vstack([np.hstack(cells[a:a + n]) for a in range(0, len(cells), n)])); print("look at", out)


def rows():
    f = net.path("designs.md"); return [l for l in open(f) if l.startswith("| 2")] if os.path.exists(f) else []


def done(p, *what):
    f = net.path("designs.md"); cell = lambda s: str(s or "").replace("|", "/").replace("\n", " ")
    with net.lock("designs"):
        if not os.path.exists(f): open(f, "w").write(HEAD)
        open(f, "a").write("| " + " | ".join([time.strftime("%Y-%m-%d"), os.path.basename(os.path.abspath(p)), *map(cell, what)]) + " |\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("do", choices=["show", "recent", "done"]); ap.add_argument("a", nargs="?"); ap.add_argument("out", nargs="?"); [ap.add_argument("--" + k) for k in ("recipe", "crop", "colour", "type")]; v = ap.parse_args()
    if v.do == "show": show(v.a or ".", v.out or os.path.join(v.a or ".", "board.png"))
    elif v.do == "recent": print("".join(rows()[-int(v.a or 5):]) or "nothing yet")
    else: done(v.a, v.recipe, v.crop, v.colour, v.type); print("noted")
