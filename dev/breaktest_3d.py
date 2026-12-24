#!/usr/bin/env python3
"""Break test on a real stereo photo pair (real depth), with drawn cracks placed using the
pair's measured disparity. Still SIMULATED damage."""
import sys as _s; from pathlib import Path as _P; _s.path.insert(0, str(_P(__file__).resolve().parent.parent))
import collections, numpy as np, cv2
from skimage import data
from blink import check
from simtest import crack, draw, box_of

L, R, disp = data.stereo_motorcycle()
L, R = (cv2.cvtColor(i, cv2.COLOR_RGB2BGR) for i in (L, R))
rng = np.random.default_rng(7)
tally = collections.defaultdict(collections.Counter); done = 0
while done < 30:
    c = (rng.uniform(150, L.shape[1] - 150), rng.uniform(100, L.shape[0] - 100))
    pts = crack(rng, c, 80)
    xy = pts.astype(int); d = disp[xy[:, 1], xy[:, 0]]
    if not np.all(np.isfinite(d)): continue
    done += 1
    A = L.copy(); draw(A, pts); box = box_of(pts)
    for kind, p in [("real_damage", pts - np.stack([d, 0 * d], 1).astype(np.float32)),
                    ("fake_two_separate_edits", crack(rng, (c[0] - np.median(d), c[1]), 80))]:
        B = R.copy(); draw(B, p)
        tally[kind][check(A, B, box)[0]["verdict"]] += 1
for k, t in tally.items():
    print(f"{k:28s} n=30 CONSISTENT {t['CONSISTENT']:2d}  INCONSISTENT {t['INCONSISTENT']:2d}  CANT_TELL {t['CANT_TELL']:2d}")
