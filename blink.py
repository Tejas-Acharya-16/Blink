#!/usr/bin/env python3
"""Blink: do two photos agree on where the damage is?
Usage: python blink.py A.jpg B.jpg x y w h [--out blink.gif]
(x y w h = box around the damage in photo A, in pixels)
Verdicts: CONSISTENT / INCONSISTENT / CANT_TELL. It never says "fraud".
It checks agreement between two photos, NOT whether damage exists."""
import sys, json, argparse
import cv2, numpy as np

MIN_INLIERS = 12      # fewer matches around the box -> cannot align
RING_MIN    = 0.55    # alignment quality needed outside the box
NOISE_MAX   = 32      # surroundings differ this much -> a mark could hide: CANT_TELL
ODD_FRACTION = 0.012  # share of box pixels that changed between photos -> INCONSISTENT

def _grad(g):
    g = cv2.GaussianBlur(g, (0, 0), 1.2).astype(np.float32)
    return cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))

def _ncc(a, b, m):
    a, b = a[m], b[m]
    if a.size < 100: return 0.0
    a = a - a.mean(); b = b - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 0 else 0.0

def _residual(a, b, r=2):
    """Per-pixel difference, forgiving misalignment of up to r pixels, both directions."""
    def one(p, q):
        best = np.full(p.shape, 1e9, np.float32)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                best = np.minimum(best, np.abs(p - np.roll(q, (dy, dx), (0, 1))))
        return best
    return np.maximum(one(a, b), one(b, a))

def _flatten(g):
    """Remove lighting: subtract the local mean, divide by the local contrast (softly)."""
    g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 0.8)
    mean = cv2.GaussianBlur(g, (0, 0), 20)
    return (g - mean) / (mean + 20) * 130

def _refine(ga, gb, H, ring):
    """Sharpen the alignment to a fraction of a pixel, still using only the surroundings."""
    try:
        inv = np.linalg.inv(H).astype(np.float32)
        ring_on_b = cv2.warpPerspective(ring, inv, (gb.shape[1], gb.shape[0]), flags=cv2.INTER_NEAREST)
        _, inv = cv2.findTransformECC(ga, gb, inv / inv[2, 2], cv2.MOTION_HOMOGRAPHY,
                                      (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 25, 1e-4), ring_on_b, 5)
        return np.linalg.inv(inv.astype(np.float64))
    except (cv2.error, np.linalg.LinAlgError):
        return H

def _match_blur(a, b, mask):
    """Blur the sharper photo until the surroundings agree best."""
    best = (np.abs(a - b)[mask].mean(), a, b)
    for s in (0.8, 1.2, 1.6, 2.0, 2.5, 3.0):
        for x, y in ((cv2.GaussianBlur(a, (0, 0), s), b), (a, cv2.GaussianBlur(b, (0, 0), s))):
            k = x[mask].std() / (y[mask].std() + 1e-6)
            d = np.abs(x - y * k)[mask].mean() / (x[mask].std() + 1e-6) * a[mask].std()
            if d < best[0] * 0.97:
                best = (d, x, y)
    return best[1], best[2]

def check(A, B, box):
    """A, B: BGR images. box: (x, y, w, h) on A. Returns (result dict, B aligned to A or None)."""
    ga, gb = cv2.cvtColor(A, cv2.COLOR_BGR2GRAY), cv2.cvtColor(B, cv2.COLOR_BGR2GRAY)
    x, y, w, h = box
    H_img, W_img = ga.shape
    # features in the neighbourhood of the box, never inside it
    m = int(max(w, h) * 1.5)
    ring = np.zeros_like(ga)
    ring[max(0, y - m):min(H_img, y + h + m), max(0, x - m):min(W_img, x + w + m)] = 255
    ring[y:y + h, x:x + w] = 0
    # keep only the strongest points, so a busy texture cannot make this slow
    ka, da = cv2.SIFT_create(nfeatures=1500, contrastThreshold=0.02).detectAndCompute(ga, ring)
    kb, db = cv2.SIFT_create(nfeatures=5000, contrastThreshold=0.02).detectAndCompute(gb, None)
    def out(v, why, **kw): return dict(verdict=v, why=why, **kw)
    if da is None or db is None or len(ka) < MIN_INLIERS or len(kb) < MIN_INLIERS:
        return out("CANT_TELL", "not enough texture: add a coin next to the damage and retake"), None
    good = [p[0] for p in cv2.BFMatcher().knnMatch(da, db, k=2)
            if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
    if len(good) < MIN_INLIERS:
        return out("CANT_TELL", "the two photos do not overlap enough near the damage"), None
    src = np.float32([kb[g.trainIdx].pt for g in good])
    dst = np.float32([ka[g.queryIdx].pt for g in good])
    H, inl = cv2.findHomography(src, dst, cv2.USAC_MAGSAC, 3.0, maxIters=5000, confidence=0.999)
    n = int(inl.sum()) if inl is not None else 0
    if H is None or n < MIN_INLIERS:
        return out("CANT_TELL", "could not align the photos near the damage", inliers=n), None
    H = _refine(ga, gb, H, ring)
    warped = cv2.warpPerspective(B, H, (W_img, H_img))
    valid = cv2.warpPerspective(np.full(gb.shape, 255, np.uint8), H, (W_img, H_img)) == 255
    valid = cv2.erode(valid.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    ea, eb = _grad(ga), _grad(cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY))
    inbox = np.zeros(ga.shape, bool); inbox[y:y + h, x:x + w] = True
    if (inbox & valid).sum() < 0.9 * w * h:
        return out("CANT_TELL", "the damage is not visible in the second photo", inliers=n), warped
    r = _ncc(ea, eb, (ring > 0) & valid)
    if r < RING_MIN:
        return out("CANT_TELL", "surroundings do not line up (angle too wide or surface curved)",
                   inliers=n, ring=round(r, 3)), warped
    # remove slow light changes and match blur, using the surroundings only
    rm = (ring > 0) & valid
    fa = _flatten(ga)
    fb = cv2.warpPerspective(_flatten(gb), H, (W_img, H_img))  # flatten first: the warp adds black edges
    fa, fb = _match_blur(fa, fb, rm)
    fb = fb * (fa[rm].std() / (fb[rm].std() + 1e-6))
    res = _residual(fa, fb)
    thr = float(np.percentile(res[rm], 99.5))
    if thr > NOISE_MAX:
        return out("CANT_TELL", "surroundings differ too much between photos to judge", inliers=n,
                   noise=round(thr, 1)), warped
    odd = ((res > max(thr, 18.0)) & inbox & valid).astype(np.uint8)
    odd = cv2.morphologyEx(odd, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    frac = float(odd.sum()) / float(w * h)
    v = "INCONSISTENT" if frac > ODD_FRACTION else "CONSISTENT"
    why = "both photos show the same marks in the same place" if v == "CONSISTENT" \
          else "surroundings line up but the marks in the box do not: send to a person"
    return out(v, why, inliers=n, ring=round(r, 3), noise=round(thr, 1), changed=round(frac, 4)), warped

def blink_gif(A, warped, box, path):
    from PIL import Image
    x, y, w, h = box
    m = int(max(w, h) * 1.2)
    crop = (slice(max(0, y - m), y + h + m), slice(max(0, x - m), x + w + m))
    frames = [Image.fromarray(cv2.cvtColor(f[crop], cv2.COLOR_BGR2RGB)) for f in (A, warped)]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=500, loop=0)

LONG_SIDE = 960   # phone photos are shrunk to this before checking

def load(path):
    im = cv2.imread(path)
    if im is None: sys.exit(f"could not read {path}")
    k = min(1.0, LONG_SIDE / max(im.shape[:2]))
    return (cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else im), k

def main():
    p = argparse.ArgumentParser(description="Do two photos agree on where the damage is?")
    p.add_argument("a"); p.add_argument("b")
    p.add_argument("box", type=int, nargs="*", help="x y w h on photo A; leave out to draw it with the mouse")
    p.add_argument("--out", default="blink.gif")
    args = p.parse_args()
    (A, ka), (B, _) = load(args.a), load(args.b)
    if len(args.box) == 4:
        box = tuple(int(v * ka) for v in args.box)
    elif not args.box:   # needs opencv-python (not the headless one)
        box = tuple(int(v) for v in cv2.selectROI("drag around the damage, then press Enter", A))
        cv2.destroyAllWindows()
    else:
        p.error("give four numbers (x y w h) or none")
    if box[2] < 8 or box[3] < 8: sys.exit("box too small")
    res, warped = check(A, B, box)
    if warped is not None: blink_gif(A, warped, box, args.out); res["gif"] = args.out
    print(json.dumps(res, indent=2))

if __name__ == "__main__":
    main()
