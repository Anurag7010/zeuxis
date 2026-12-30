import os, sys
import cv2
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "compose", "scripts"))
from measure import measure, read

E1 = os.path.expanduser("~/Desktop/photo-manip/edit-1/")
TABLE = {"assets/reference.png": (36.8, 59.8, 87.1, 8.3, 21.5), "out/rough_v3.png": (40.1, 58.8, 96.5, 11.6, 22.2),
         "out/v4.png": (35.2, 57.4, 96.0, 10.9, 21.8), "out/v9.png": (33.1, 51.6, 88.0, 7.4, 18.6),
         "out/v15.png": (29.0, 54.7, 88.7, 4.0, 15.1), "out/v17.png": (29.3, 43.1, 79.7, 3.3, 16.0),
         "handoff/el-clasico.png": (29.3, 43.2, 79.8, 3.3, 16.2)}


def test_known_values():
    im = np.zeros((3000, 2400, 3), "u1")
    im[850:1050, 1130:1270] = 255                    # white gap on black
    r = measure(im)
    assert r["gap_L"] == 100 and r["chroma"] < .01
    assert abs(r["mean_L"] - 100 * 140 * 200 / (2400 * 3000)) < .02
    assert abs(r["opening_L"] - 100 * 140 * 200 / (800 * 600)) < .05


def test_region_outside_is_an_error():
    with pytest.raises(ValueError):
        measure(np.zeros((300, 240, 3), "u1"), {"x": (3000, 0, 3100, 10)})


@pytest.mark.skipif(not os.path.exists(E1 + "handoff"), reason="El Clasico project not on this machine")
@pytest.mark.parametrize("f", TABLE)
def test_clasico_table(f):
    assert np.abs(np.array(list(measure(read(E1 + f)).values())) - TABLE[f]).max() <= .5
