"""Cloud pieces against a made sky, and the rules for placing them."""
import os, sys
import cv2, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../skills/compose/scripts"))
import clouds, pano


def test_transparency_is_solved_from_the_sky():
    w = 600; y, x = np.mgrid[0:w, 0:w].astype("f4") / w; B = np.dstack([.9 - .2 * y, .55 - .1 * y, .3 - .05 * y]).astype("f4"); r = np.hypot(x - .5, y - .5); a = np.clip((.25 - r) / .05, 0, 1)
    im = B * (1 - a[..., None]) + (1.2 - .4 * y)[..., None] * a[..., None]; k, g = clouds.key(im.astype("f4")); assert k[r < .18].min() > .95 and k[r > .3].max() < .05
    assert g[200, 300] > g[400, 300]                                                         # its own shading survives


def test_flat_view_finds_the_right_direction():
    s = np.zeros((512, 2048, 3), "f2"); s[:, :] = .1; yaw, pitch = 40, 30; s[int((1 - pitch / 90) * 512), int((yaw / 360 + .5) * 2048)] = 50
    v = pano.flat(s, yaw, pitch, 40, 300)[..., 0]; y, x = np.unravel_index(v.argmax(), v.shape); assert abs(x - 150) < 4 and abs(y - 150) < 4
    assert pano.flat(s, 175, 20, 60, 100).shape == (100, 100, 3)                             # across the seam


def test_pieces_face_the_light_are_not_enlarged_and_keep_apart():
    ix = [{"file": f"{i}", "size": [500 + 40 * i, 300], "lit": [np.cos(i), np.sin(i)], "sun": [0, 0, 0]} for i in range(12)]; used = []; rng = np.random.default_rng(0); light = [1200, 900]
    for k, y in enumerate((600, 2000)): used += clouds.arrange({"path": [[0, y], [2400, y]], "size": [400, 900], "count": 12}, ix, light, rng, used)
    assert all(u["scale"] <= clouds.MOST for u in used)
    off = []
    for u in used:
        l = np.array(ix[u["j"]]["lit"]) * [-1 if u["flip"] else 1, 1]; t = np.radians(u["rot"]); l = np.array([l[0] * np.cos(t) - l[1] * np.sin(t), l[0] * np.sin(t) + l[1] * np.cos(t)]); to = np.array(light) - [u["x"], u["y"]]; off.append(l @ to / np.linalg.norm(to))
    assert np.median(off) > .8
    near = [1 for i, u in enumerate(used) for v in used[:i] if u["j"] == v["j"] and np.hypot(u["x"] - v["x"], u["y"] - v["y"]) < 700]; assert len(near) <= 1
