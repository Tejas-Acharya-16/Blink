"""The NOISE numbers in world.py are guesses. This shows what happens to the result when they are wrong."""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent.parent), str(Path(__file__).parent)]
import evaluate as V  # noqa: E402
import world  # noqa: E402

orders, pins = world.load()
base = dict(world.NOISE)
print(f"{'change':44s}{'cheats proven':>15s}{'without careful':>17s}{'honest proven':>15s}{'honest accused':>16s}")
for name, ch in {"as assumed": {}, "courier never names the sender": {"sender_shown": 0}, "courier always names the sender": {"sender_shown": 1}, "30% of honest shops do not answer": {"no_answer": .3},
                 "30% of shops use a shared warehouse": {"warehouse": .3}, "10% of owners run two shops": {"two_shops": .1}}.items():
    world.NOISE.clear()
    world.NOISE.update(base, **ch)
    gw = world.Gateway(orders, pins)
    gw.finish()
    pool = [o for o in orders if V.SPLIT <= o[2] < 1535760000]
    r = V.run([world.Case(gw, pool, s, V.KNOWN + ["careful", "neighbour"]) for s in range(30000, 30100)])["Gawah, whole case"]
    b, h, a = r["bad_cleared"], r["honest_cleared"], r["honest_accused"]
    c = r["bad_cleared_by_kind"].get("careful", [0, 0])
    print(f"{name:44s}{b[0]:7d}/{b[1]:<7d}{b[0]-c[0]:9d}/{b[1]-c[1]:<7d}{h[0]/h[1]:12.1%}{a[0]/a[1]:15.1%}")
