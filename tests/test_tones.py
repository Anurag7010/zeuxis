"""Lettering is judged by its letters, and a weak title still fails."""
import os, sys
import cv2, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../skills/compose/scripts"))
import tones


def poster(title):
    im = np.full((3000, 2400, 3), 40, "u1"); im[700:1200, 1000:1400] = 250; im[700:1200, 300:800] = 130
    cv2.putText(im, "TITLE", (500, 2500), 0, 11, (title,) * 3, 50, cv2.LINE_AA); return im


P = {"light": (1050, 750, 1350, 1150), "face": (350, 750, 750, 1150), "title": (480, 2200, 1900, 2520), "bed": (480, 2600, 1900, 2800)}


def test_a_clear_title_passes_and_a_weak_one_fails():
    pairs = [("light", "face"), ("title", "bed")]
    assert [ok for *_, ok in tones.tones(poster(235), P, pairs)[2]] == [True, True] and [ok for *_, ok in tones.tones(poster(52), P, pairs)[2]] == [True, False]
