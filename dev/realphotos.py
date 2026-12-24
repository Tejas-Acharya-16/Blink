#!/usr/bin/env python3
"""Blink on REAL photo pairs: the Oxford affine set, 8 scenes, 6 camera photos each, with true alignments.
Photo 1 is paired with photos 2 to 6, which get steadily harder (angle, zoom, light, blur or JPEG).

  honest       nothing is edited: the box marks something really there, seen in both real photos
  drawn        a mark is drawn separately in each photo
  pasted       real pixels from elsewhere in the same photo are pasted in, separately in each photo
  pasted_one   the same, but only photo 1 is edited
The edits are made by code, NOT by an AI photo editor.

  python dev/realphotos.py        downloads the photos to dataset/oxford (not committed), then runs
"""
import collections
import re
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import blink  # noqa: E402
from simtest import crack, draw  # noqa: E402

BASE = ("https://raw.githubusercontent.com/opencv/opencv_extra/4.x/testdata/cv/"
        "detectors_descriptors_evaluation/images_datasets/")
SCENES = ["bark", "bikes", "boat", "graf", "leuven", "trees", "ubc", "wall"]
KINDS = ["honest", "drawn", "pasted", "pasted_one"]
BOX, BOXES_PER_PAIR = (150, 90), 3
CACHE = ROOT / "dataset" / "oxford"


def fetch(scene, name):
    path = CACHE / scene / name
    if not path.exists():
        import requests
        r = requests.get(f"{BASE}{scene}/{name}", timeout=60)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    return path


def load(scene, k):
    a, b = (cv2.imread(str(fetch(scene, f"img{i}.png"))) for i in (1, k))
    text = fetch(scene, f"H1to{k}p.xml").read_text()
    H = np.array(re.search(r"<data>(.*?)</data>", text, re.S)[1].split(), float).reshape(3, 3)
    return a, b, H


def project(pts, H):
    return cv2.perspectiveTransform(np.float32(pts)[None], H)[0]


def pick_box(rng, a, b, H):
    """A box on visible detail in photo 1 that the true alignment puts fully inside photo 2."""
    h, w = a.shape[:2]
    g = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    edge = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    options = []
    for _ in range(400):
        x, y = int(rng.integers(20, w - BOX[0] - 20)), int(rng.integers(20, h - BOX[1] - 20))
        q = project([[x, y], [x + BOX[0], y], [x + BOX[0], y + BOX[1]], [x, y + BOX[1]]], H)
        if q.min() > 10 and q[:, 0].max() < b.shape[1] - 10 and q[:, 1].max() < b.shape[0] - 10:
            options.append((edge[y:y + BOX[1], x:x + BOX[0]].mean(), x, y))
    if not options:
        return None
    options.sort()
    _, x, y = options[int(rng.integers(len(options) // 2, len(options)))]  # the busier half
    return x, y, BOX[0], BOX[1]


def mark(rng, center):
    """A drawn crack that stays inside the box."""
    pts = crack(rng, center)
    pts -= pts.mean(0) - np.float32(center)
    dy = pts[:, 1] - center[1]
    pts[:, 1] = center[1] + dy * min(1.0, 32 / np.abs(dy).max())
    return pts


def paste(rng, im, center):
    """Replace a blob with the most different of 30 random patches from the same photo."""
    r, (cx, cy) = 32, (int(center[0]), int(center[1]))
    h, w = im.shape[:2]
    cx, cy = int(np.clip(cx, r, w - r - 1)), int(np.clip(cy, r, h - r - 1))
    here = im[cy - r:cy + r, cx - r:cx + r].astype(np.float32)
    best = max((im[y - r:y + r, x - r:x + r].astype(np.float32)
                for x, y in zip(rng.integers(r, w - r, 30), rng.integers(r, h - r, 30))),
               key=lambda p: np.abs(p - here).mean())
    t = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    rad = rng.uniform(16, 28, 14)
    blob = np.stack([r + rad * np.cos(t), r + rad * np.sin(t)], 1).astype(np.int32)
    m = cv2.fillPoly(np.zeros((2 * r, 2 * r), np.float32), [blob], 1.0)
    m = cv2.GaussianBlur(m, (0, 0), 1.5)[..., None]
    im[cy - r:cy + r, cx - r:cx + r] = (best * m + here * (1 - m)).astype(np.uint8)


def one(job):
    scene, k, n, kind = job
    a, b, H = load(scene, k)
    rng = np.random.default_rng([SCENES.index(scene), k, n, 2026])
    box = pick_box(rng, a, b, H)
    if box is None:
        return scene, k, kind, "NO_BOX", None
    x, y, w, h = box
    c = (x + w / 2, y + h / 2)
    cb = project([c], H)[0]
    if kind == "drawn":
        draw(a, mark(rng, c))
        draw(b, mark(rng, cb))
    elif kind.startswith("pasted"):
        paste(rng, a, c)
        if kind == "pasted":
            paste(rng, b, cb)
    r = blink.check(a, b, box)[0]
    return scene, k, kind, r["verdict"], r["why"]


def main():
    for s in SCENES:
        for k in range(2, 7):
            load(s, k)
    jobs = [(s, k, n, kind) for s in SCENES for k in range(2, 7) for n in range(BOXES_PER_PAIR) for kind in KINDS]
    cv2.setNumThreads(1)
    with Pool() as pool:
        rows = pool.map(one, jobs, 4)
    skipped = sum(r[3] == "NO_BOX" for r in rows)
    rows = [r for r in rows if r[3] != "NO_BOX"]

    def table(title, key, values):
        print(f"\n{title:14s} " + "".join(f"| {k:^22s}" for k in KINDS))
        print(f"{'':14s} " + "| agree  differ  unsure " * len(KINDS))
        for v in values:
            line = f"{str(v):14s} "
            for kind in KINDS:
                t = collections.Counter(r[3] for r in rows if r[2] == kind and (v == "ALL" or key(r) == v))
                line += f"| {t['CONSISTENT']:5d}  {t['INCONSISTENT']:6d}  {t['CANT_TELL']:6d} "
            print(line)
    print(f"REAL photo pairs, edits made by code. {len(rows)} checks on 40 photo pairs ({skipped} had no usable box).")
    table("second photo", lambda r: r[1], [2, 3, 4, 5, 6, "ALL"])
    table("scene", lambda r: r[0], SCENES)
    print("\nwhy honest pairs were not agreed:")
    for why, n in collections.Counter(r[4] for r in rows if r[2] == "honest" and r[3] != "CONSISTENT").most_common():
        print(f"  {n:3d}  {why}")


if __name__ == "__main__":
    main()
