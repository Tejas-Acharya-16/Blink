#!/usr/bin/env python3
"""Draws the three sample claims used in the demo (static/samples). Computer-drawn items, no real photos."""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import blink  # noqa: E402

BIG, OUT = 1500, 1000


def cloth(rng, bgr, angle, strength):
    noise = rng.normal(0, 1, (BIG, BIG)).astype(np.float32)
    k = np.zeros((31, 31), np.float32)
    dx, dy = np.cos(np.radians(angle)) * 15, np.sin(np.radians(angle)) * 15
    cv2.line(k, (int(15 - dx), int(15 - dy)), (int(15 + dx), int(15 + dy)), 1, 1)
    weave = cv2.filter2D(noise, -1, k / k.sum())
    slow = cv2.GaussianBlur(rng.normal(0, 1, (BIG, BIG)).astype(np.float32), (0, 0), 60)
    tone = 1 + strength * weave / weave.std() + 0.06 * slow / slow.std()
    return np.clip(np.array(bgr, np.float32) * tone[..., None], 0, 255).astype(np.uint8)


def stitches(im, pts, color, gap=16):
    for p, q in zip(pts, pts[1:]):
        p, q = np.array(p, float), np.array(q, float)
        n = int(np.linalg.norm(q - p) // gap)
        for i in range(n):
            a, b = p + (q - p) * i / n, p + (q - p) * (i + .6) / n
            cv2.line(im, tuple(map(int, a + 2)), tuple(map(int, b + 2)), (25, 25, 25), 4, cv2.LINE_AA)
            cv2.line(im, tuple(map(int, a)), tuple(map(int, b)), color, 4, cv2.LINE_AA)


def jeans(rng):
    im = cloth(rng, (104, 72, 46), 60, .13)
    pocket = [(430, 480), (1080, 480), (1080, 1020), (755, 1160), (430, 1020), (430, 480)]
    for inset in (0, 16):
        c = np.array([755, 800])
        stitches(im, [tuple((np.array(p) - c) * (1 - inset / 330) + c) for p in pocket], (40, 140, 215))
    cv2.rectangle(im, (800, 290), (1090, 410), (52, 92, 146), -1)
    cv2.rectangle(im, (812, 302), (1078, 398), (30, 58, 98), 3, cv2.LINE_AA)
    cv2.putText(im, "W32 L34", (840, 365), cv2.FONT_HERSHEY_DUPLEX, 1.25, (24, 44, 80), 3, cv2.LINE_AA)
    for x in (430, 1080):
        cv2.circle(im, (x, 480), 15, (60, 110, 165), -1, cv2.LINE_AA)
        cv2.circle(im, (x - 4, 476), 5, (150, 190, 230), -1, cv2.LINE_AA)
    return im


def checked_shirt(rng):
    im = cloth(rng, (205, 210, 214), 0, .04).astype(np.float32)
    for i in range(0, BIG, 110):
        im[i:i + 44] *= (.62, .50, .74)
        im[:, i:i + 44] *= (.62, .50, .74)
        im[i + 70:i + 76] *= (.5, .4, .95)
        im[:, i + 70:i + 76] *= (.5, .4, .95)
    im = np.clip(im, 0, 255).astype(np.uint8)
    cv2.rectangle(im, (980, 380), (1140, 470), (238, 238, 238), -1)
    cv2.putText(im, "M  COTTON", (988, 435), cv2.FONT_HERSHEY_SIMPLEX, .8, (40, 40, 40), 2, cv2.LINE_AA)
    for y in (330, 760, 1190):
        cv2.circle(im, (420, y), 26, (225, 225, 222), -1, cv2.LINE_AA)
        cv2.circle(im, (420, y), 26, (120, 120, 118), 2, cv2.LINE_AA)
        for d in ((-7, -7), (7, -7), (-7, 7), (7, 7)):
            cv2.circle(im, (420 + d[0], y + d[1]), 4, (70, 70, 70), -1, cv2.LINE_AA)
    return im


def shoe_box(rng):
    im = cloth(rng, (92, 128, 164), 0, .035)
    cv2.rectangle(im, (400, 360), (1120, 1080), (240, 240, 240), -1)
    for t, y, k in (("RUNNER 2", 470, 2.3), ("UK 8   EUR 42", 560, 1.4), ("Colour: Slate", 1010, 1.1)):
        cv2.putText(im, t, (440, y), cv2.FONT_HERSHEY_DUPLEX, k, (35, 35, 35), 3, cv2.LINE_AA)
    x = 440
    while x < 1060:
        w = int(rng.integers(3, 13))
        cv2.rectangle(im, (x, 640), (x + w, 790), (20, 20, 20), -1)
        x += w + int(rng.integers(4, 13))
    for i in range(3):
        cv2.line(im, (440, 850 + 40 * i), (1000 - 90 * i, 850 + 40 * i), (150, 150, 150), 9, cv2.LINE_AA)
    return im


def _dim(color, k):
    return tuple(float(v * k) for v in color)


def tear(im, rng, c, hole=(30, 22, 18), thread=(205, 214, 222), n_threads=26):
    """A frayed rip: dark hole, loose threads across it, short fibres along the edge. Returns its outline."""
    n, L, up = 26, 230, 4
    xs = np.linspace(-L / 2, L / 2, n)
    mid = cv2.GaussianBlur(np.cumsum(rng.normal(0, 9, n)).astype(np.float32)[None], (0, 0), 1.6)[0]
    mid -= mid.mean()
    half = 30 * np.sin(np.linspace(0, np.pi, n)) ** .7 + rng.uniform(0, 7, n)
    top = np.stack([xs + c[0], mid - half * rng.uniform(.8, 1.1, n) + c[1]], 1)
    low = np.stack([xs + c[0], mid + half * rng.uniform(.8, 1.1, n) + c[1]], 1)[::-1]
    shape = np.concatenate([top, low]).astype(np.float32)
    x0, y0 = (shape.min(0) - 45).astype(int)
    x1, y1 = (shape.max(0) + 45).astype(int)
    big = cv2.resize(im[y0:y1, x0:x1], None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC)
    P = ((shape - (x0, y0)) * up).astype(np.int32)
    mask = cv2.fillPoly(np.zeros(big.shape[:2], np.uint8), [P], 255, cv2.LINE_AA)
    # soft shadow around the hole, then the hole itself, lighter towards its lower edge
    shade = cv2.GaussianBlur(mask, (0, 0), 9 * up / 2).astype(np.float32)[..., None] / 255
    big = big * (1 - .45 * shade)
    depth = cv2.GaussianBlur(np.roll(mask, -7 * up, 0), (0, 0), 5 * up / 2).astype(np.float32)[..., None] / 255
    m = mask.astype(np.float32)[..., None] / 255
    big = big * (1 - m) + (np.array(hole, np.float32) * (2.1 - 1.3 * depth)) * m
    layer = big.copy()
    for _ in range(n_threads):  # loose threads across the hole
        i = int(rng.integers(3, n - 3))
        a, b = P[i] + rng.integers(-6, 7, 2), P[2 * n - 1 - np.clip(i + rng.integers(-3, 4), 0, n - 1)] + rng.integers(-6, 7, 2)
        bend = (a + b) // 2 + rng.integers(-5 * up, 5 * up + 1, 2)
        t = np.linspace(0, 1, 14)[:, None]
        curve = ((1 - t) ** 2 * a + 2 * t * (1 - t) * bend + t ** 2 * b).astype(np.int32)
        cv2.polylines(layer, [curve], False, _dim(thread, rng.uniform(.68, 1)), int(rng.integers(3, 7)), cv2.LINE_AA)
    for k in range(len(P)):  # fibres along the edge
        a, b = P[k], P[(k + 1) % len(P)]
        for _ in range(9):
            q = a + (b - a) * rng.uniform()
            v = rng.normal(0, 1, 2)
            v = v / (np.linalg.norm(v) + 1e-6) * rng.uniform(3, 12) * up
            cv2.line(layer, tuple(map(int, q)), tuple(map(int, q + v)), _dim(thread, rng.uniform(.68, 1)), int(rng.integers(2, 5)), cv2.LINE_AA)
    big = np.clip(big * .12 + layer * .88, 0, 255).astype(np.uint8)
    im[y0:y1, x0:x1] = cv2.resize(big, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
    return shape


def shoot(im, rng, spread=70):
    """A phone-like view: angle, uneven light, slight blur, sensor noise."""
    edge = (BIG - OUT) / 2
    q = np.float32([[edge, edge], [BIG - edge, edge], [BIG - edge, BIG - edge], [edge, BIG - edge]])
    H = cv2.getPerspectiveTransform(q + rng.uniform(-spread, spread, (4, 2)).astype(np.float32),
                                    np.float32([[0, 0], [OUT, 0], [OUT, OUT], [0, OUT]]))
    v = cv2.warpPerspective(im, H, (OUT, OUT), flags=cv2.INTER_AREA).astype(np.float32)
    yy, xx = np.mgrid[0:OUT, 0:OUT] / OUT - .5
    a = rng.uniform(0, 6.28)
    v *= (rng.uniform(.92, 1.08) * (1 + .28 * (xx * np.cos(a) + yy * np.sin(a))))[..., None]
    v = cv2.GaussianBlur(v, (0, 0), rng.uniform(.6, 1.0)) + rng.normal(0, 3, v.shape)
    return np.clip(v, 0, 255).astype(np.uint8), H


def move(pts, H):
    return cv2.perspectiveTransform(pts[None], H)[0]


def main():
    out = ROOT / "static" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    items = []

    def save(name, title, pay, message, a, b, pts, expect):
        (x0, y0), (x1, y1) = pts.min(0) - 26, pts.max(0) + 26
        box = tuple(int(v) for v in (x0, y0, x1 - x0, y1 - y0))
        k = 960 / OUT
        small = [cv2.resize(i, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) for i in (a, b)]
        got, aligned = blink.check(*small, tuple(int(v * k) for v in box))
        print(name, got["verdict"], got.get("noise"), got.get("changed"))
        assert got["verdict"] == expect, got
        for side, im in (("a", a), ("b", b)):
            cv2.imwrite(str(out / f"{name}-{side}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 90])
        # the two photos lined up and cropped, as the first screen shows them
        W, H, (cx, cy) = 720, 480, ((x0 + x1) / 2 * k, (y0 + y1) / 2 * k)
        l, t = int(np.clip(cx - W / 2, 0, 960 - W)), int(np.clip(cy - H / 2, 0, 960 - H))
        for side, im in (("1", small[0]), ("2", aligned)):
            cv2.imwrite(str(out / f"{name}-lined-up-{side}.jpg"), im[t:t + H, l:l + W], [cv2.IMWRITE_JPEG_QUALITY, 88])
        shown = [(box[0] * k - l) / W, (box[1] * k - t) / H, box[2] * k / W, box[3] * k / H]
        items.append(dict(shown=[round(v, 4) for v in shown], name=name, title=title, pay=pay, message=message, box=[v / OUT for v in box]))

    c = (760, 780)
    rng = np.random.default_rng(3)
    im = jeans(rng)
    t = tear(im, rng, c)
    (a, H), (b, _) = shoot(im, rng), shoot(im, rng)
    save("honest", "Honest, ₹399", "pay_demo_399_asha1", "The back pocket was torn when I opened the packet.", a, b, move(t, H), "CONSISTENT")

    rng = np.random.default_rng(8)
    im = checked_shirt(rng)
    one, two = im.copy(), im.copy()
    fray = dict(hole=(48, 34, 60), thread=(214, 206, 226))
    t = tear(one, rng, c, **fray)
    tear(two, rng, (c[0] + 14, c[1] - 10), **fray)
    (a, H), (b, _) = shoot(one, rng), shoot(two, rng)
    save("faked", "Faked in each photo, ₹449", "pay_demo_449_ravi1", "Shirt has a big cut in the front, refund please.", a, b, move(t, H), "INCONSISTENT")

    rng = np.random.default_rng(21)
    im = shoe_box(rng)
    t = tear(im, rng, (760, 920), hole=(52, 78, 104), thread=(150, 186, 214), n_threads=5)
    a, H = shoot(im, rng)
    pts = move(t, H)
    q = np.float32([[0, 0], [OUT, 0], [OUT, OUT], [0, OUT]])
    b = cv2.warpPerspective(a, cv2.getPerspectiveTransform(q, q + np.float32([[-60, -40], [50, -70], [80, 60], [-40, 70]])), (OUT, OUT))
    save("copied", "One photo reused, ₹4,999", "pay_demo_4999_karan1", "Box and shoes damaged.", a, b, pts, "CONSISTENT")

    (out / "samples.json").write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", ", ".join(i["name"] for i in items))


if __name__ == "__main__":
    main()
