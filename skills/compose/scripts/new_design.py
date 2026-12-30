"""Start a poster in its own folder. Nothing in it is shared with any other design, so several agents can work at once.

  python new_design.py NAME [--in DIR] [--size 2400x3000]
"""
import argparse, os, re, sys
import dials
from plan import store

BRIEF = "# {n}\n\nIdea in one sentence:\n\nPhotos supplied by the user:\n\nWords, spelled exactly:\n\nRecipe:\n\nAssumptions I made:\n"


def make(name, folder=".", size=(2400, 3000)):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]*", name): raise SystemExit("use letters, digits, spaces and dashes in the name")
    p = os.path.join(os.path.abspath(os.path.expanduser(folder)), re.sub(r"[ _]+", "-", name.lower()))
    try: os.makedirs(p)                                          # fails if it exists: two agents can never get the same folder
    except FileExistsError: raise SystemExit(f"{p} is already there; choose another name")
    for d in ("assets/src", "assets/fonts", "work", "out", "handoff"): os.makedirs(os.path.join(p, d))
    open(os.path.join(p, "brief.md"), "w").write(BRIEF.format(n=name)); open(os.path.join(p, "lessons.md"), "w").write(f"# Lessons from {name}\n"); dials.init(p)
    w, h = size; L = lambda **k: dict({n: round(v * h / 3000) if n in ("z", "size", "reach") else v for n, v in k.items()}, x=w // 2, y=round(h * .31), colour=[1, .85, .6])       # distances follow the canvas
    store(p, "scene.json", {"canvas": [w, h], "base": [20, 30, 52], "looks": {}, "type": [], "elements": [], "lights": {
        "key": L(z=330, size=150, reach=1300, strength=3.2, dial="light_source_brightness"),
        "faces": L(z=1250, size=900, reach=1500, strength=.9, dial="light_on_faces", on=["heroes"], shadows=False),
        "clouds": L(z=1000, size=800, reach=1300, strength=1.5, dial="light_on_clouds", on=["clouds", "figures", "effects"], shadows=False)}})
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("name"); ap.add_argument("--in", dest="folder", default="."); ap.add_argument("--size", default="2400x3000"); v = ap.parse_args()
    print(make(v.name, v.folder, tuple(int(x) for x in v.size.split("x"))))
