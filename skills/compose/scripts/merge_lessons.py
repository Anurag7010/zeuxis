"""Bring the lessons of finished projects together. Proposes first; writes only what the user agreed to.

  python merge_lessons.py PROJECT [PROJECT ...]                 numbered new lessons, and which look like one already known
  python merge_lessons.py PROJECT [...] --accept 1,3,4          after the user said yes: add these to ~/.zeuxis/lessons.md

~/.zeuxis/lessons.md belongs to this computer and survives plugin updates; the plugin's own references are never changed.
"""
import argparse, difflib, os, re
import net

HERE = os.path.dirname(os.path.abspath(__file__))


def lines(f): return [l.strip()[2:].strip() for l in open(f) if l.startswith("- ")] if os.path.exists(f) else []


def propose(projects):
    own = net.path("lessons.md"); known = lines(own) + lines(os.path.join(HERE, "../references/lessons.md")); out = []; norm = lambda s: re.sub(r"\W+", " ", s.lower())
    for p in projects:
        for l in lines(os.path.join(p, "lessons.md")):
            if any(l == o[0] for o in out): continue
            near = max(known + [o[0] for o in out], key=lambda k: difflib.SequenceMatcher(None, norm(k), norm(l)).ratio(), default=""); r = difflib.SequenceMatcher(None, norm(near), norm(l)).ratio(); out.append((l, os.path.basename(os.path.abspath(p)), near if r > .6 else None))
    return own, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("projects", nargs="+"); ap.add_argument("--accept"); v = ap.parse_args(); own, L = propose(v.projects)
    if not v.accept:
        for i, (l, p, n) in enumerate(L, 1): print(f"{i}. {l} ({p})" + (f"\n   already known? {n}" if n else ""))
        print("Nothing is written yet. Show this to the user and ask which to keep." if L else "no lessons yet")
    else:
        pick = [L[int(i) - 1] for i in v.accept.split(",")]
        with net.lock("lessons"):
            new = not os.path.exists(own)
            with open(own, "a") as f: f.write("# Lessons from this computer's posters\n\n" if new else ""); [f.write(f"- {l} ({p})\n") for l, p, _ in pick]
        print(f"{len(pick)} added to {own}")
