"""M9 gate: do the critics find the known faults, and stay quiet on clean crops?

  python gate_critics.py make DIR            neutral names, shuffled, clean crops mixed in; key.json stays outside what the critics are told
  python gate_critics.py score DIR           reads DIR/*.out (claude -p --output-format json)

A fault counts as caught only if its critic reports a finding of a fitting kind on that crop. Any finding on a clean crop is a false alarm.
The critics' instructions were written by someone who knew these faults: read the numbers as "can they see it", not as a blind trial.
"""
import glob, json, os, random, re, sys
import cv2
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); K = HERE + "/known_faults/"
LIGHT = {"burst_small_even", "god_no_shadow_on_gilt", "fame_no_shadow_on_gilt", "one_brown_range", "frame_sharper_than_face", "light_slide_v9", "burst_change_v17"}
ART = {"clouds_repeat", "frame_mirror_top", "frame_mirror_bottom", "title_on_busy_stadium", "accent_crowds_line", "nothing_crosses_title"}
FIT = {"missing_part": {"missing_part", "cut_edge"}, "recolour": {"recolour", "missing_part"}, "cut_edge": {"cut_edge", "missing_part", "background_kept"}, "background_kept": {"background_kept", "unreadable", "cut_edge"}, "crumbs": {"crumbs", "unreadable"},
       "unreadable": {"unreadable"}, "background_choice": {"gap", "background_kept", "crumbs"}, "repeat": {"repeat"}, "sharpness_mismatch": {"sharpness_mismatch"}, "light_shape": {"light_shape"}, "shadow": {"shadow"}, "depth": {"depth"}, "type": {"type"}, "light_loss": {"light_loss", "light_shape"}}
CLEAN = {"light": ["mbappe_face", "yamal_smile", "src_neptune", "src_cloud_top", "src_stadium", "new_yamal_head"], "art": ["src_cloud", "date_line", "src_frame", "src_angel", "barca_crest", "src_stadium"]}


def side(a, b, h=900):
    f = lambda i: cv2.resize(i, None, fx=h / i.shape[0], fy=h / i.shape[0], interpolation=cv2.INTER_AREA if i.shape[0] > h else cv2.INTER_CUBIC)
    a, b = f(a), f(b); return np.hstack([a, np.full((h, 24, 3), 255, "u1"), b])


def make(D, seed=41):
    d = json.load(open(HERE + "/faults.json")); random.seed(seed); key = {}
    who = lambda i: "light" if i in LIGHT else "art" if i in ART else "inspector"
    jobs = [(who(f["id"]), f["id"], f["kind"]) for f in d["faults"]] + [("inspector", c["id"], None) for c in d["clean"]] + [(w, c, None) for w, l in CLEAN.items() for c in l]; random.shuffle(jobs); n = {}
    for w, i, kind in jobs:
        n[w] = n.get(w, 0) + 1; im = cv2.imread(f"{K}{i}.png"); s = next((f"{K}{i}{t}.png" for t in ("_source", "_compare") if os.path.exists(f"{K}{i}{t}.png")), None)
        if s: im = side(im, cv2.imread(s))
        elif max(im.shape) < 700: im = cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        os.makedirs(f"{D}/{w}", exist_ok=True); f = f"{w}/{n[w]:02}.png"; cv2.imwrite(f"{D}/{f}", im); key[f] = dict(id=i, kind=kind, two=bool(s))
    json.dump(key, open(f"{D}/key.json", "w"), indent=1)
    for w in n:
        L = sorted(k for k in key if k.startswith(w)); size = 9
        for b in range(0, len(L), size):
            t = "\n".join(f"{D}/{f}" + {("inspector", 1): "  (left: poster, right: its source)", ("light", 1): "  (left: the crop to judge; right: another part of the same poster, or an earlier approved version of the same part)", ("art", 1): "  (left and right: two parts of the same poster)"}.get((w, int(key[f]["two"])), "") for f in L[b:b + size])
            open(f"{D}/{w}_{b // size}.txt", "w").write(f"Review these crops. Each file is separate; some are from posters, some are other pictures. Use the file name without folder, for example \"01.png\", as `crop`.\n\n{t}\n")


def score(D):
    key = json.load(open(D + "/key.json")); got, cost = {}, 0
    for o in glob.glob(D + "/*.out"):
        j = json.load(open(o)); j = j if isinstance(j, dict) else j[-1]; cost += j.get("total_cost_usd", 0); w = os.path.basename(o).split("_")[0]; m = re.findall(r"```json\s*(\{.*?\})\s*```", j["result"], re.S)
        for c in json.loads(m[-1])["crops"]: got[f'{w}/{os.path.basename(c["crop"])}'] = c["findings"]
    c = f = a = n = 0
    for k, q in sorted(key.items(), key=lambda t: (t[1]["kind"] is None, t[1]["id"])):
        r = got.get(k)
        if r is None: print("NOT ANSWERED", k, q["id"]); r = []
        if q["kind"]: ok = any(x["kind"] in FIT[q["kind"]] for x in r); f += 1; c += ok; print("caught" if ok else "MISSED", q["id"], [] if ok else [(x["kind"], x["evidence"][:90]) for x in r])
        else:
            n += 1; a += bool(r)
            if r: print("FALSE ALARM", q["id"], [(x["kind"], x["severity"], x["evidence"][:140]) for x in r])
    print(f"caught {c}/{f} = {c / f:.0%}; false alarms {a}/{n} = {a / n:.0%}; list price ${cost:.2f}")


if __name__ == "__main__": {"make": make, "score": score}[sys.argv[1]](os.path.abspath(sys.argv[2]), *map(int, sys.argv[3:]))
