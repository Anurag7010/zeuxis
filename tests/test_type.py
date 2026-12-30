"""The lettering check finds what was wrong in version 1 and in planted mistakes, and leaves good lettering alone."""
import copy, json, os, sys
import cv2, numpy as np, pytest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "../skills/compose/scripts"))
import typecheck
from comp import letters
Q = json.load(open(HERE + "/type_v1.json")); V1 = os.path.expanduser("~/Desktop/photo-manip/edit-1/handoff/el-clasico.png")


def sheet(types, ground=None):
    im = np.full((3000, 2400, 3), 34, "u1") if ground is None else ground.copy()
    for t in types: a = letters(HERE, t, 2400, 3000)[..., None] / 255.; im = (im * (1 - a) + np.float32([208, 234, 246]) * a).astype("u1")
    return im


def good():
    t = copy.deepcopy(Q["type"][:4]); t[0]["at"][1], t[1]["at"][1], t[2]["at"][1], t[3]["at"][1] = 2150, 2592, 1850, 2740; return t


def test_a_letter_behind_a_figure_is_reported_but_a_light_crossing_is_not():
    t = good(); im = sheet(t); a = letters(HERE, t[1], 2400, 3000) > 100; x = np.nonzero(a.any(0))[0]; w = x[-1] - x[0]
    lap = im.copy(); lap[2568:2600, x[0]:x[0] + w // 3] = 60; assert not [f for f in typecheck.check(HERE, t, lap) if f["kind"] == "covered"]
    im[2350:2650, x[0]:x[0] + w // 8] = 60; assert ("covered", "CLÁSICO") in kinds(typecheck.check(HERE, t, im))


kinds = lambda r: {(f["kind"], f["line"]) for f in r}


def test_good_lettering_is_left_alone():
    t = good(); soft = cv2.resize(np.random.default_rng(0).integers(15, 60, (12, 10, 3)).astype("u1"), (2400, 3000), interpolation=cv2.INTER_CUBIC); r = typecheck.check(HERE, t, sheet(t, soft), Q["words"]); assert not r, r


@pytest.mark.skipif(not os.path.exists(V1), reason="version 1's poster is not on this machine")
def test_version_1_has_a_crowded_accent_and_a_busy_ground():
    k = kinds(typecheck.check(HERE, Q["type"], cv2.imread(V1), Q["words"])); assert {("crowded", "CLÁSICO"), ("busy", "CLÁSICO")} <= k and ("contrast", "EL") not in k, k
    assert not any(x == "spelling" for x, _ in k)


def test_planted_mistakes():
    t = good(); t[1]["text"] = "CLASICO"; t[2]["at"][0] = 260; t[3]["color"] = "#454545"; noise = np.repeat(np.random.default_rng(1).integers(0, 150, (300, 240, 1)), 3, 2).astype("u1"); g = np.full((3000, 2400, 3), 34, "u1"); g[1900:2250] = cv2.resize(noise, (2400, 3000), interpolation=cv2.INTER_CUBIC)[1900:2250]
    k = kinds(typecheck.check(HERE, t, sheet(t, g), Q["words"])); assert {("spelling", "CLASICO"), ("edge", "Santiago Bernabéu"), ("contrast", "8/9 May 2027"), ("busy", "EL")} <= k, k


def test_one_word_set_in_pieces_under_a_picture_of_it():
    t = good()[:2]; w = copy.deepcopy(t[1]); a, b = dict(w, text="CLÁ", word="CLÁSICO", opacity=0), dict(w, text="SICO", word="CLÁSICO", opacity=0); a["at"], b["at"] = [w["at"][0] - 420, w["at"][1]], [w["at"][0] + 420, w["at"][1]]
    im = sheet([dict(x, color="#8a6a20") for x in (a, b)]); clear = np.zeros((3000, 2400), "f4"); r = kinds(typecheck.check(HERE, [a, b], im, ["EL CLÁSICO"], {0: clear, 1: clear}))          # gold, not the colour of the live type
    assert not {k for k, _ in r} & {"covered", "spelling", "crowded"}, r
    assert ("covered", "CLÁ") in kinds(typecheck.check(HERE, [a, b], im, ["EL CLÁSICO"], {0: clear + 1, 1: clear}))
    assert ("spelling", "SIKO") in kinds(typecheck.check(HERE, [a, dict(b, text="SIKO")], im, ["EL CLÁSICO"], {0: clear, 1: clear}))
