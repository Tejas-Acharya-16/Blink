#!/usr/bin/env python3
"""Measure the photo checks on your own pairs.

  dataset/genuine/001/{a.jpg,b.jpg,box.txt}
  dataset/fake-ai/001/...   dataset/fake-copy/001/...   dataset/fake-screen/001/...
box.txt = x y w h as fractions of photo A (the claim page shows it with ?upload=1).
Folders whose name starts with "genuine" are honest claims; all others are attacks.
"""
import sys as _s; from pathlib import Path as _P; _s.path.insert(0, str(_P(__file__).resolve().parent.parent))
import sys
from collections import Counter
from pathlib import Path

import blink
from gate import decode, same_picture


def run(root, minutes_per_review=3.0):
    totals = Counter()
    print(f"{'folder':20s} {'n':>4s} {'consistent':>10s} {'inconsistent':>12s} {'cant_tell':>9s} {'same_pic':>8s}")
    for group in sorted(p for p in Path(root).iterdir() if p.is_dir()):
        seen = Counter()
        kind = "genuine" if group.name.startswith("genuine") else "fake"
        for case in sorted(p for p in group.iterdir() if p.is_dir()):
            a, b = decode((case / "a.jpg").read_bytes()), decode((case / "b.jpg").read_bytes())
            x, y, w, h = map(float, (case / "box.txt").read_text().split())
            box = (int(x * a.shape[1]), int(y * a.shape[0]), int(w * a.shape[1]), int(h * a.shape[0]))
            verdict, copy = blink.check(a, b, box)[0]["verdict"], same_picture(a, b)
            seen.update(["n", verdict] + (["same"] if copy else []))
            totals.update([kind] + ([kind + "_held"] if copy or verdict != "CONSISTENT" else [])
                          + ([kind + "_disagree"] if verdict == "INCONSISTENT" else []))
        print(f"{group.name:20s} {seen['n']:4d} {seen['CONSISTENT']:10d} {seen['INCONSISTENT']:12d} "
              f"{seen['CANT_TELL']:9d} {seen['same']:8d}")
    print()
    for label, key in (("Held for a person (any reason)", "_held"), ("Disagreement only (strict)", "_disagree")):
        tp, fp = totals["fake" + key], totals["genuine" + key]
        print(f"{label}: recall {tp}/{totals['fake']}, precision {tp}/{tp + fp}, "
              f"honest claims flagged {fp}/{totals['genuine']}")
    held = totals["genuine_held"]
    print(f"False-positive cost: {held} honest claims held = {held * minutes_per_review:.0f} reviewer minutes, none refused.")
    return totals


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "dataset")
