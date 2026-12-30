import os, sys
import cv2
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "compose", "scripts"))
import dials, drift, plan

E1 = os.path.expanduser("~/Desktop/photo-manip/edit-1/")
REGIONS = [plan.parse_region(r) for r in (
    "gap=key:1130,850,1270,1050", "opening=opening:800,700,1600,1300", "face_left=watch:780,820,1080,1180", "face_right=watch:1320,850,1640,1250",
    "midground=watch:250,1700,2150,2050", "frame=watch:0,20,2400,300", "corners=watch:0,2700,400,3000", "type=watch:600,2120,1800,2620")]
BANDS = ["sky", "clouds far", "frame", "players", "clouds near", "type"]


def picture(gap=230, face=120, rest=80):
    im = np.full((1500, 1200, 3), rest, "u1")
    im[350:650, 400:800] = 150
    im[410:590, 390:540] = im[425:625, 660:820] = face
    im[425:525, 565:635] = gap
    im[1100:] = 20
    im[200:330] = 150                                       # sky, so the contrast figure does not hang on one small patch
    return im


@pytest.fixture
def project(tmp_path):
    p = str(tmp_path)
    cv2.imwrite(p + "/comp.png", picture())
    plan.make(p, "comp.png", REGIONS, [1200, 930], BANDS)
    dials.init(p)
    return p


def go(p, name, im, **k):
    cv2.imwrite(f"{p}/{name}", im)
    return drift.run(p, name, **k)


def test_same_light_is_on_plan(project):
    assert go(project, "v1.png", picture())[0] == "ON PLAN"
    assert os.path.exists(project + "/work/drift/v1.png")


def test_face_note_that_shrinks_the_source_is_caught(project):
    go(project, "v1.png", picture())
    dials.turn(project, "light_on_faces", .2, "the light on the faces is too strong")
    v, off, side, *_ = go(project, "v2.png", picture(gap=190, face=95))
    names = [s[0] for s in side]
    assert "SIDE EFFECT" in v and "gap" in names and "face_left" not in names and "gap" in [d[0] for d in off]


def test_face_note_done_right_passes(project):
    go(project, "v1.png", picture())
    dials.turn(project, "light_on_faces", .2, "the light on the faces is too strong")
    v, off, side, *_ = go(project, "v2.png", picture(face=100))
    assert v == "ON PLAN" and not side


def test_accept_needs_a_reason_and_moves_the_target(project):
    with pytest.raises(SystemExit):
        plan.accept(project, "gap", 70, "better")
    plan.accept(project, "gap", 77, "the user asked for a softer source")
    assert "gap" not in [d[0] for d in go(project, "v1.png", picture(gap=190))[1]]


def test_dial_limits(project):
    with pytest.raises(SystemExit):
        dials.turn(project, "light_on_faces", 3, "x")


@pytest.mark.skipif(not os.path.exists(E1 + "handoff"), reason="El Clasico project not on this machine")
def test_clasico_gate(tmp_path):
    """Must flag the slide by v9, and the burst change between v15 and v17 when only the faces were to change."""
    p = str(tmp_path)
    for d in ("out", "assets"):
        os.symlink(E1 + d, f"{p}/{d}")
    plan.make(p, "out/rough_v3.png", REGIONS, [1200, 930], BANDS, "assets/reference.png")
    r = {v: drift.run(p, f"out/{v}.png", ["faces"] if v == "v17" else ()) for v in ("v4", "v9", "v15", "v17")}
    assert "DRIFTED" not in r["v4"][0]
    assert "DRIFTED" in r["v9"][0] and "opening" in [d[0] for d in r["v9"][1]]
    assert "gap" in [s[0] for s in r["v17"][2]] and "face_left" not in [s[0] for s in r["v17"][2]]
