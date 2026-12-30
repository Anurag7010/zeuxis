"""The last pixel of a cutout must not face the lamp just because the shape ends there: that draws a pale line all round."""
import os, sys
import cv2, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../skills/compose/scripts"))
import form


def test_no_cliff_at_the_outline(tmp_path, monkeypatch):
    monkeypatch.setattr(form.net, "HOME", str(tmp_path)); monkeypatch.setattr(form, "_figure", lambda rgb, m, n=2: np.ones(m.shape, "f4"))      # a figure that stands well in front of nothing
    a = np.full((400, 400, 4), 120, "u1"); a[..., 3] = 0; cv2.circle(a, (200, 200), 140, (120, 120, 120, 255), -1, cv2.LINE_AA)
    h, n = form.form(a, "depth"); k = a[200, 50:200, 3] > 20; x, z = n[200, 50:200][k][:, 0], n[200, 50:200][k][:, 2]
    assert abs(x[0] - x[5]) < .15 and z[0] > z[5] - .15 and x[5] < -.2          # the outermost pixel leans like its neighbours, and the edge still turns away
