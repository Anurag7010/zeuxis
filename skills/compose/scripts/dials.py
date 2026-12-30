"""Named dials, so a note changes what it names and nothing else.

  python dials.py PROJECT init                             write dials.json with the standard dials
  python dials.py PROJECT set NAME VALUE --note "the user's words"
  python dials.py PROJECT show                             values, and every change with its note

A build reads them with dials.get(project, "light_on_faces"). Each dial lists the plan regions it may move; drift.py
reports any other region that moved. Brightness of the light source and its effect on faces are separate on purpose.
"""
import argparse, datetime
from plan import load, store

STANDARD = {
    "light_source_brightness": (1.0, 0, 2, "how bright and wide the light source itself is", ["key", "opening", "whole", "contrast"]),
    "light_on_faces": (.35, 0, 1, "how strongly that light falls on faces; subtle by default, skin texture must stay visible", ["faces"]),
    "light_on_clouds": (.8, 0, 1.5, "how strongly the light models clouds and the midground", ["midground", "whole"]),
    "light_on_figures": (.7, 0, 1.5, "how strongly the light models small figures", ["midground"]),
    "light_on_frame": (.7, 0, 1.5, "highlights on the frame", ["frame", "whole"]),
    "falloff": (.4, 0, 1, "how much the scene darkens away from the source", ["midground", "frame", "corners", "whole", "contrast"]),
    "shadow_strength": (.7, 0, 1, "contact and cast shadows", ["frame", "midground"]),
    "vignette": (.35, 0, 1, "darkening of the outer edge", ["frame", "corners", "whole", "contrast"]),
    "haze": (.3, 0, 1, "air between the depth bands", ["midground", "contrast"]),
    "finish": (.5, 0, 1, "grain, glow, paper texture and fringing together", []),
}


def init(project):
    store(project, "dials.json", {"dials": {k: dict(value=v, min=a, max=b, what=w, moves=m) for k, (v, a, b, w, m) in STANDARD.items()}, "history": []})


def get(project, name):
    d = load(project, "dials.json")["dials"]
    if name not in d:
        raise KeyError(f"no dial called {name}; there are {', '.join(d)}")
    return d[name]["value"]


def turn(project, name, value, note):
    d = load(project, "dials.json")
    if name not in d["dials"]:
        raise SystemExit(f"no dial called {name}; there are {', '.join(d['dials'])}")
    q = d["dials"][name]
    if not q["min"] <= value <= q["max"]:
        raise SystemExit(f"{name} goes from {q['min']} to {q['max']}")
    old, q["value"] = q["value"], value
    d["history"].append({"dial": name, "from": old, "to": value, "note": note, "at": datetime.datetime.now().isoformat(timespec="seconds")})
    store(project, "dials.json", d)
    return f"{name}: {old} -> {value} ({value - old:+.2f}). Nothing else moved."


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); s = ap.add_subparsers(dest="c", required=True)
    s.add_parser("init"); s.add_parser("show")
    t = s.add_parser("set"); t.add_argument("name"); t.add_argument("value", type=float); t.add_argument("--note", required=True)
    a = ap.parse_args()
    if a.c == "init":
        init(a.project)
    elif a.c == "set":
        print(turn(a.project, a.name, a.value, a.note))
    if a.c != "set":
        d = load(a.project, "dials.json")
        for k, q in d["dials"].items(): print(f'{k:26}{q["value"]:5}   {q["what"]}')
        for h in d["history"]: print(f'{h["at"]}  {h["dial"]}: {h["from"]} -> {h["to"]}  "{h["note"]}"')
