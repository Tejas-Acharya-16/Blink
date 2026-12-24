#!/usr/bin/env python3
"""SIMULATED test of blink.py. Flat surfaces, drawn cracks, computer-made second views.
It shows the code path works and where it breaks. It is NOT accuracy on real claims."""
import sys as _s; from pathlib import Path as _P; _s.path.insert(0, str(_P(__file__).resolve().parent.parent))
import sys, collections
import cv2, numpy as np
from skimage import data
from blink import check

S = 640
def scene(name):
    im = getattr(data, name)()
    if im.ndim == 2: im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    else: im = cv2.cvtColor(im[..., :3], cv2.COLOR_RGB2BGR)
    return cv2.resize(im, (S, S), interpolation=cv2.INTER_CUBIC)

def crack(rng, center, length=110):
    p = np.array(center, float) - [length / 2, 0]
    pts = [p.copy()]
    for _ in range(9):
        p += [length / 9, rng.normal(0, 11)]
        pts.append(p.copy())
    return np.array(pts, np.float32)

def draw(img, pts):
    cv2.polylines(img, [pts.astype(np.int32)], False, (20, 20, 25), 3, cv2.LINE_AA)
    cv2.polylines(img, [pts.astype(np.int32) + [2, 2]], False, (225, 225, 225), 1, cv2.LINE_AA)

def view(rng, img, jitter=45):
    q = np.float32([[0, 0], [S, 0], [S, S], [0, S]])
    H = cv2.getPerspectiveTransform(q, q + rng.uniform(-jitter, jitter, (4, 2)).astype(np.float32))
    v = cv2.warpPerspective(img, H, (S, S), borderMode=cv2.BORDER_REFLECT)
    v = v.astype(np.float32) * rng.uniform(0.85, 1.15) + rng.normal(0, 4, v.shape)
    return np.clip(v, 0, 255).astype(np.uint8), H

def move(pts, H): return cv2.perspectiveTransform(pts[None], H)[0]

def box_of(pts, pad=14):
    x0, y0 = pts.min(0) - pad; x1, y1 = pts.max(0) + pad
    return int(x0), int(y0), int(x1 - x0), int(y1 - y0)

def case(kind, name, seed):
    rng = np.random.default_rng(seed)
    base = scene(name)
    if kind == "blank": base = np.full((S, S, 3), 200, np.uint8)
    c = (rng.uniform(260, 380), rng.uniform(260, 380))
    cr = crack(rng, c)
    if kind == "real_damage":
        draw(base, cr)
    A, Ha = view(rng, base); B, Hb = view(rng, base)
    if kind == "real_damage" or kind == "blank":
        pa = move(cr, Ha)
        if kind == "blank": draw(A, pa); draw(B, move(cr, Hb))
    elif kind == "fake_two_separate_edits":     # right spot, different crack each time
        pa = move(cr, Ha); draw(A, pa)
        draw(B, move(crack(rng, c), Hb))
    elif kind == "fake_copied_shape":           # copies the shape, gets the geometry slightly wrong
        pa = move(cr, Ha); draw(A, pa)
        pb = move(cr, Hb); ctr = pb.mean(0); a = np.radians(rng.choice([-1, 1]) * rng.uniform(8, 15))
        R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]], np.float32)
        draw(B, (pb - ctr) @ R.T + ctr + rng.uniform(-10, 10, 2).astype(np.float32))
    elif kind == "fake_only_one_photo":
        pa = move(cr, Ha); draw(A, pa)
    elif kind == "fake_geometry_perfect":       # worst case: attacker gets the warp exactly right
        pa = move(cr, Ha); draw(A, pa); draw(B, move(cr, Hb))
    return A, B, box_of(pa)

KINDS = ["real_damage", "fake_two_separate_edits", "fake_copied_shape",
         "fake_only_one_photo", "fake_geometry_perfect", "blank"]
CAL_SCENES = ["camera", "moon", "text", "astronaut"]   # thresholds tuned only on these
TEST_SCENES = ["coffee", "brick", "grass", "gravel", "coins", "page", "chelsea", "rocket"]

if __name__ == "__main__":
    tally = collections.defaultdict(collections.Counter)
    cal = "--calibrate" in sys.argv
    scenes, offset = (CAL_SCENES, 500000) if cal else (TEST_SCENES, 0)
    for kind in KINDS:
        for i, name in enumerate(scenes):
            for seed in range(5):
                A, B, box = case(kind, name, offset + 1000 * i + seed)
                res, _ = check(A, B, box)
                tally[kind][res["verdict"]] += 1
    print(f"{'case':28s} {'n':>3s} {'CONSISTENT':>11s} {'INCONSISTENT':>13s} {'CANT_TELL':>10s}")
    for k in KINDS:
        t = tally[k]
        print(f"{k:28s} {sum(t.values()):3d} {t['CONSISTENT']:11d} {t['INCONSISTENT']:13d} {t['CANT_TELL']:10d}")
