#!/usr/bin/env python3
"""Blink on REAL photo pairs with true alignments, downloaded from two public research sets:
  oxford   8 scenes, photo 1 paired with photos 2 to 6, which get harder (angle, zoom, light, blur or JPEG)
  homogr   14 scenes, one pair each, tested in both directions (scenes also in oxford are left out)

  honest       nothing is edited: the box marks something really there, seen in both real photos
  drawn        a mark is drawn separately in each photo
  pasted       real pixels from elsewhere in the same photo are pasted in, separately in each photo
  pasted_one   the same, but only photo 1 is edited
The edits are made by code, NOT by an AI photo editor.
With --resave, every photo is then shrunk, saved as a low-quality JPEG and enlarged, like a screenshot or a forwarded chat photo.

  python dev/realphotos.py [oxford|homogr] [--resave]      photos go to dataset/ (not committed)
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
HOMOGR = "https://raw.githubusercontent.com/danini/magsac/master/data/homography/"
PAIRS = {"Boston": "jpg", "BostonLib": "png", "BruggeSquare": "jpg", "BruggeTower": "png", "Brussels": "jpg",
         "CapitalRegion": "jpg", "Eiffel": "png", "ExtremeZoom": "png", "LePoint1": "png", "LePoint2": "png",
         "LePoint3": "png", "WhiteBoard": "jpg", "adam": "png", "city": "png"}
KINDS = ["honest", "drawn", "pasted", "pasted_one"]
BOX, BOXES_PER_PAIR = (150, 90), 3
CACHE = ROOT / "dataset"
SET = "homogr" if "homogr" in sys.argv else "oxford"
RESAVE = "--resave" in sys.argv


def fetch(url, path):
    path = CACHE / path
    if not path.exists():
        import requests
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    return path


def load(scene, k):
    """Photo A, photo B and the true alignment from A to B."""
    if SET == "homogr":
        a, b = (cv2.imread(str(fetch(f"{HOMOGR}{scene}{n}.{PAIRS[scene]}", f"homogr/{scene}{n}.{PAIRS[scene]}"))) for n in "AB")
        H = np.linalg.inv(np.loadtxt(fetch(f"{HOMOGR}{scene}_model.txt", f"homogr/{scene}_model.txt")))  # published B to A
        if k == "B to A":
            a, b, H = b, a, np.linalg.inv(H)
        ka, kb = (min(1.0, blink.LONG_SIDE / max(im.shape[:2])) for im in (a, b))  # shrink as the app does
        a, b = (cv2.resize(im, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) for im, f in ((a, ka), (b, kb)))
        return a, b, np.diag([kb, kb, 1]) @ H @ np.diag([1 / ka, 1 / ka, 1])
    a, b = (cv2.imread(str(fetch(f"{BASE}{scene}/img{i}.png", f"oxford/{scene}/img{i}.png"))) for i in (1, k))
    text = fetch(f"{BASE}{scene}/H1to{k}p.xml", f"oxford/{scene}/H1to{k}p.xml").read_text()
    return a, b, np.array(re.search(r"<data>(.*?)</data>", text, re.S)[1].split(), float).reshape(3, 3)


def resave(im):
    small = cv2.resize(im, None, fx=0.7, fy=0.7, interpolation=cv2.INTER_AREA)
    small = cv2.imdecode(cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 50])[1], cv2.IMREAD_COLOR)
    return cv2.resize(small, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR)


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


def plan():
    return (list(PAIRS), ["A to B", "B to A"]) if SET == "homogr" else (SCENES, [2, 3, 4, 5, 6])


def one(job):
    scene, k, n, kind = job
    a, b, H = load(scene, k)
    names, views = plan()
    rng = np.random.default_rng([names.index(scene), views.index(k) + 2, n, 2026])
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
    if RESAVE:
        a, b = resave(a), resave(b)
    r = blink.check(a, b, box)[0]
    return scene, k, kind, r["verdict"], r["why"]


def main():
    names, views = plan()
    for s in names:
        for k in views:
            load(s, k)
    jobs = [(s, k, n, kind) for s in names for k in views for n in range(BOXES_PER_PAIR) for kind in KINDS]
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
    pairs = len(names) * (1 if SET == "homogr" else len(views))
    print(f"REAL photos ({SET}), edits made by code{', every photo re-saved like a screenshot' if RESAVE else ''}. "
          f"{len(rows)} checks on {pairs} photo pairs ({skipped} had no usable box).")
    table("second photo", lambda r: r[1], views + ["ALL"])
    table("scene", lambda r: r[0], names)
    print("\nwhy honest pairs were not agreed:")
    for why, n in collections.Counter(r[4] for r in rows if r[2] == "honest" and r[3] != "CONSISTENT").most_common():
        print(f"  {n:3d}  {why}")


if __name__ == "__main__":
    main()
