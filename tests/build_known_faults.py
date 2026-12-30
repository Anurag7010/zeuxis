"""Cut the known-faults set out of the El Clasico project (read only) into tests/known_faults/, which git ignores.

Each fault gets ID.png (what version 1 shipped), ID_source.png (the untouched source, warped onto the same pixels),
ID_mask.png (alpha of the element's layer) and, for before/after faults, ID_compare.png. sheet.png shows everything.
"""
import json, os
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from recover_players import E1, OUT, recover

HERE = os.path.dirname(os.path.abspath(__file__))
FINAL = "handoff/el-clasico.png"
# version 1 placement, from edit-1/work/scene.py figures(): photo, crop origin, crop size, then x, y, scale, turn, flip
FIG = {"blue": ("t_barbaro", (980, 1163), (840, 762), 2165, 2580, .82, 0, 0), "angel": ("t_barbaro", (1635, 938), (540, 604), 315, 2560, .92, 0, 1),
       "god": ("t_neptune", (2268, 1540), (924, 845), 1905, 520, .52, 0, 0), "flyer": ("t_neptune", (1465, 2702), (1345, 803), 2090, 2170, .42, -6, 0)}
PLAYER = {"mbappe": (2.2, -188, 532), "yamal": (1.6, 807, 310)}


def to_canvas(name):
    """2x3 matrix taking source-photo pixels to canvas pixels."""
    if name in PLAYER:
        s, ox, oy = PLAYER[name]
        return np.array([[s, 0, ox], [0, s, oy]], "f8")
    _, (x0, y0), (w, h), x, y, s, rot, fl = FIG[name]
    M = np.vstack([cv2.getRotationMatrix2D((w / 2, h / 2), rot, s), [0, 0, 1]])
    M[:2, 2] += [x - w / 2, y - h / 2]
    A = np.array([[-1, 0, w - 1 + x0], [0, 1, -y0], [0, 0, 1]] if fl else [[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], "f8")
    return (M @ A)[:2]


def source_crop(src, name, box):
    M = to_canvas(name)
    M[:, 2] -= box[:2]
    s = np.sqrt(abs(np.linalg.det(M[:, :2])))
    if s < 1:                                             # shrink with area sampling first, so the crop is not aliased
        src = cv2.resize(src, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        M[:, :2] /= s
    return cv2.warpAffine(src, M, (box[2] - box[0], box[3] - box[1]), flags=cv2.INTER_CUBIC)


def main():
    os.makedirs(OUT, exist_ok=True)
    d = json.load(open(f"{HERE}/faults.json"))
    for n in PLAYER:
        if not os.path.exists(f"{OUT}/photo_{n}.png"):
            cv2.imwrite(f"{OUT}/photo_{n}.png", recover(n)[0])
    need = {FINAL} | {f[k] for f in d["faults"] for k in ("image", "compare") if k in f} | {c["file"] for c in d["clean"] if "file" in c}
    need |= {f"assets/src/{FIG[n][0]}.jpg" for n in FIG} | {f'work/L/{x["layer"]}.png' for x in d["faults"] + d["clean"] if x.get("layer")}
    need |= {"@photo_yamal", "@photo_mbappe", "assets/src/cl_congestus.jpg"}
    path = lambda f: f"{OUT}/{f[1:]}.png" if f[0] == "@" else E1 + f
    with ThreadPoolExecutor(4) as ex:
        I = dict(zip(need, ex.map(lambda f: cv2.imread(path(f), -1 if "/L/" in f else 1), need)))
    missing = [k for k, v in I.items() if v is None]
    if missing:
        raise SystemExit(f"missing: {missing}")
    cut = lambda im, b: im[b[1]:b[3], b[0]:b[2]]
    cells = []

    def one(x, clean):
        b, out = x["box"], []
        im = cut(I[x.get("file") or x.get("image") or FINAL], b)
        assert im.shape[:2] == (b[3] - b[1], b[2] - b[0]), x["id"]
        cv2.imwrite(f'{OUT}/{x["id"]}.png', im); out.append(im)
        if x.get("layer"):
            cv2.imwrite(f'{OUT}/{x["id"]}_mask.png', cut(I[f'work/L/{x["layer"]}.png'], b)[..., 3])
        if x.get("source"):
            n = x["source"]
            s = I["assets/src/cl_congestus.jpg"] if n == "cl_congestus" else \
                source_crop(I[f"@photo_{n}" if n in PLAYER else f"assets/src/{FIG[n][0]}.jpg"], n, b)
            cv2.imwrite(f'{OUT}/{x["id"]}_source.png', s); out.append(s)
        if x.get("compare") or x.get("box_b"):
            s = cut(I[x["compare"]], b) if x.get("compare") else cut(I[FINAL], x["box_b"])
            cv2.imwrite(f'{OUT}/{x["id"]}_compare.png', s); out.append(s)
        return x["id"], clean, out

    with ThreadPoolExecutor(4) as ex:
        cells = list(ex.map(lambda t: one(*t), [(f, False) for f in d["faults"]] + [(c, True) for c in d["clean"]]))
    tiles = []
    for name, clean, ims in cells:
        t = np.full((250, 400, 3), 35, "u1")
        for k, im in enumerate(ims[:2]):
            s = min(198 / im.shape[1], 220 / im.shape[0]); q = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            t[:q.shape[0], k * 200:k * 200 + q.shape[1]] = q
        cv2.putText(t, name, (4, 243), 0, .5, (120, 255, 120) if clean else (110, 170, 255), 1, cv2.LINE_AA); tiles.append(t)
    while len(tiles) % 6:
        tiles.append(np.full_like(tiles[0], 35))
    cv2.imwrite(f"{OUT}/sheet.png", np.vstack([np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]))
    print(f'{len(d["faults"])} faults, {len(d["clean"])} clean crops -> {OUT}')


if __name__ == "__main__":
    main()
