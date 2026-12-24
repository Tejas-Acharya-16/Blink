#!/usr/bin/env python3
"""SIMULATED test of blink.py under phone-like problems. Drawn marks on 10 pictures bundled with scikit-image.
  python dev/stress.py          the 4 scenes the limits were tuned on
  python dev/stress.py --held   6 other scenes, new random cases
"""
import collections, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import blink
from simtest import S, scene, crack, draw, view, move, box_of
import os
from multiprocessing import Pool
SC = ["grass", "gravel", "coins", "page", "chelsea", "rocket"] if "--held" in sys.argv else ["camera", "moon", "text", "astronaut"]
SEED = 77000 if "--held" in sys.argv else 9000
cv2.setNumThreads(1)
def light(im, rng, k):
    yy, xx = np.mgrid[0:S, 0:S] / S; a = rng.uniform(0, 6.28)
    return np.clip(im * (1 + k * ((xx - .5) * np.cos(a) + (yy - .5) * np.sin(a)))[..., None], 0, 255).astype(np.uint8)
def shadow(im, rng):
    m = np.zeros((S, S), np.float32); x = int(rng.uniform(250, 390)); cv2.rectangle(m, (x, 0), (S, S), 1, -1)
    m = cv2.GaussianBlur(m, (0, 0), 6); return (im * (1 - .35 * m)[..., None]).astype(np.uint8)
def cloth(im, rng, amp):
    dx = cv2.GaussianBlur(rng.normal(0, 1, (S, S)).astype(np.float32), (0, 0), 45); dy = cv2.GaussianBlur(rng.normal(0, 1, (S, S)).astype(np.float32), (0, 0), 45)
    dx *= amp / np.abs(dx).max(); dy *= amp / np.abs(dy).max(); yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    return cv2.remap(im, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
jpg = lambda im, q: cv2.imdecode(cv2.imencode(".jpg", im, [1, q])[1], 1)
R = {"plain": lambda i, r: i, "jpeg 60": lambda i, r: jpg(i, 60), "uneven light 0.6": lambda i, r: light(i, r, .6),
     "hard shadow edge": shadow, "blur 1.5": lambda i, r: cv2.GaussianBlur(i, (0, 0), 1.5), "blur 2.5": lambda i, r: cv2.GaussianBlur(i, (0, 0), 2.5),
     "cloth moved 3px": lambda i, r: cloth(i, r, 3), "cloth moved 6px": lambda i, r: cloth(i, r, 6),
     "phone mix": lambda i, r: jpg(cv2.GaussianBlur(light(cloth(i, r, 3), r, .4), (0, 0), 1.0), 75)}
def one(job):
    name, i, k, kind = job; f = R[name]
    rng = np.random.default_rng(SEED + 100 * i + k); base = scene(SC[i]); c = (rng.uniform(270, 370), rng.uniform(270, 370)); cr = crack(rng, c)
    if kind == "h": draw(base, cr)
    (A, Ha), (B, Hb) = view(rng, base), view(rng, base); p = move(cr, Ha)
    if kind == "f": draw(A, p); draw(B, move(crack(rng, c), Hb))
    if kind == "o": draw(A, p)
    r = blink.check(A, f(B, rng), box_of(p))[0]
    return name, kind + r["verdict"], SC[i], r
if __name__ == "__main__":
    jobs = [(n, i, k, kind) for n in R for i in range(len(SC)) for k in range(4) for kind in "hfo"]
    LOG = []; T = collections.defaultdict(collections.Counter)
    with Pool(2) as p:
        for name, key, sc, r in p.imap_unordered(one, jobs, 8):
            T[name][key] += 1
            if "-v" in sys.argv: LOG.append((key, name, sc, r.get("noise"), r.get("changed"), r.get("ring")))
    print(f"{'photo 2 has':18s} | honest: ok wrong unsure | two fakes: caught passed unsure | one-photo fake: caught passed unsure")
    for n in R:
        t = T[n]; g = lambda k: t[k]
        print(f"{n:18s} |        {g('hCONSISTENT'):3d} {g('hINCONSISTENT'):4d} {g('hCANT_TELL'):5d}  |            {g('fINCONSISTENT'):3d} {g('fCONSISTENT'):5d} {g('fCANT_TELL'):5d}   |                 {g('oINCONSISTENT'):3d} {g('oCONSISTENT'):5d} {g('oCANT_TELL'):5d}")

    if "-v" in sys.argv:
        for x in sorted(l for l in LOG if l[0] in ("fCONSISTENT","oCONSISTENT","hINCONSISTENT")): print(x)
        for sc in SC:
            h=[l for l in LOG if l[0][0]=="h" and l[2]==sc and l[3]]; print(sc,"honest noise max",max(l[3] for l in h),"changed max",max(l[4] or 0 for l in h if l[4] is not None))
