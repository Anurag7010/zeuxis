"""Score version 1's checks.py on the known-faults set, by the rule written in faults.json.

Each check sees the full render (with each player as --subject, as version 1 was used) and also the crop on its own
with the element's mask, which is kinder to version 1 than real use was.
"""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
import cv2

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.expanduser("~/.claude/skills/photo-manipulation/scripts"))
import checks
from recover_players import E1, OUT

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    d = json.load(open(f"{HERE}/faults.json"))
    kinds = d["v1_checks"]
    full = {}

    def run_full(key):
        image, sub = key
        full[key] = checks.run(cv2.imread(E1 + image), cv2.imread(f"{E1}work/L/{sub}.png", -1)[..., 3])

    keys = [(i, s) for i in {f.get("image", "handoff/el-clasico.png") for f in d["faults"]} for s in ("yamal", "mbappe")]

    def run_crop(x):
        p = f'{OUT}/{x["id"]}_mask.png'
        m = cv2.imread(p, 0) if os.path.exists(p) else None
        if m is not None and not 2000 < (m > 127).sum() < m.size * .97:
            m = None
        return {k for k, v in checks.run(cv2.imread(f'{OUT}/{x["id"]}.png'), m).items() if v["result"] == "FAIL"}

    def full_hits(x):
        """Checks that fail on the full render at this place (position-free checks count for faults only)."""
        x0, y0, x1, y1 = x["box"]
        out = set()
        for s in ("yamal", "mbappe"):
            for k, v in full[(x.get("image", "handoff/el-clasico.png"), s)].items():
                here = k != "no_straight_seams" or any(y0 <= p <= y1 if a == "row" else x0 <= p <= x1 for a, p, _ in v["value"])
                if v["result"] == "FAIL" and here:
                    out.add(k)
        return out

    with ThreadPoolExecutor(3) as ex:                       # images are large; three at once is safe in 8 GB
        list(ex.map(run_full, keys))
        crops = dict(zip([x["id"] for x in d["faults"] + d["clean"]], ex.map(run_crop, d["faults"] + d["clean"])))
    on_final = [c for c in d["clean"] if "file" not in c]
    res = {}
    for mode, hits, clean in (("full render, as version 1 was used", full_hits, on_final), ("crop by crop", lambda x: crops[x["id"]], d["clean"])):
        caught = [f["id"] for f in d["faults"] if any(f["kind"] in kinds[k] for k in hits(f))]
        # on the full render only a check that names a place can accuse a clean crop
        false = [c["id"] for c in clean if (hits(c) & {"no_straight_seams"} if hits is full_hits else hits(c))]
        res[mode] = {"caught": len(caught), "faults": len(d["faults"]), "false_alarms": len(false), "clean": len(clean), "caught_ids": caught, "false_alarm_ids": false}
        print(f"{mode}: {len(caught)}/{len(d['faults'])} faults caught {caught}, {len(false)}/{len(clean)} clean crops wrongly failed")
    json.dump(res, open(f"{HERE}/v1_score.json", "w"), indent=1)


if __name__ == "__main__":
    main()
