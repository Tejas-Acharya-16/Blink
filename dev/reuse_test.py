#!/usr/bin/env python3
"""SIMULATED. The known limit: one marked photo sent again as the 'second angle'. The photo check cannot see this."""
import collections, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blink import check
from simtest import box_of, crack, draw, scene, view

if __name__ == "__main__":
    t = collections.Counter()
    for i, name in enumerate(["grass", "gravel", "coins", "page", "chelsea", "rocket"]):
        for k in range(4):
            rng = np.random.default_rng(88000 + 100 * i + k)
            a = scene(name); cr = crack(rng, (rng.uniform(270, 370), rng.uniform(270, 370))); draw(a, cr)
            t[check(a, view(rng, a)[0], box_of(cr))[0]["verdict"]] += 1
    print("one photo reused, n=24:", dict(t))
