"""Practice cases: orders up to January 2018, four kinds of dishonest shop. The limits were set here.

  python dev/evaluate.py                 practice only
  python dev/evaluate.py 150 --test      first test, run once: later months, plus the "careful" kind (first_test.txt)
  python dev/evaluate.py 150 --final     final version: 300 new cases, plus the "neighbour" kind found by attacking it
"""
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
import world  # noqa: E402
from gawah import engine as E  # noqa: E402

SPLIT = 1517443200  # 1 Feb 2018
KNOWN = ["lazy", "forger", "borrower", "ring"]


def wilson(k, n, z=1.96):
    if not n:
        return (0, 0)
    p = k / n
    d = 1 + z * z / n
    m = p + z * z / (2 * n)
    s = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((m - s) / d, (m + s) / d)


def bill_only(case):
    """What happens when any order or bill is accepted as proof."""
    out = {}
    for r in case.rrns:
        p = case.payment(r)
        out.setdefault(p["shop"], []).append(bool(p["order"] and p["order"]["amount"] == p["amount"]))
    return {s: E.WITNESS if all(v) else E.ASK for s, v in out.items()}


def shop_pack(case):
    """One shop proves its own sale: payment, bill and a parcel number, with nobody asking the courier."""
    out = {}
    for r in case.rrns:
        p = case.payment(r)
        o = p["order"]
        good = o and o["amount"] == p["amount"] and o["created"] <= p["time"] and p.get("awb") or p.get("refund")
        out.setdefault(p["shop"], []).append(bool(good))
    return {s: E.WITNESS if all(v) else E.ASK for s, v in out.items()}


METHODS = {"A bill is enough": bill_only, "Each shop sends its own pack": shop_pack,
           "Gawah, one shop at a time": lambda c: {r.shop: r.group for r in E.sort_case(c.rrns, c, c.now, whole_case=False)["rows"]},
           "Gawah, whole case": lambda c: {r.shop: r.group for r in E.sort_case(c.rrns, c, c.now)["rows"]}}


def run(cases):
    res = {}
    for name, f in METHODS.items():
        n = {"honest": 0, "bad": 0}
        got = {g: {"honest": 0, "bad": 0} for g in (E.WITNESS, E.STOP, E.ASK, E.CHECK)}
        money = {"honest": 0, "bad": 0}
        kinds = {}
        for c in cases:
            total = {}
            for r in c.rrns:
                p = c.payment(r)
                total[p["shop"]] = total.get(p["shop"], 0) + p["amount"]
            for s, g in f(c).items():
                t = "bad" if s in c.bad else "honest"
                n[t] += 1
                got[g][t] += 1
                if g == E.WITNESS:
                    money[t] += total[s]
                if t == "bad":
                    k = kinds.setdefault(c.bad[s], [0, 0])
                    k[0] += g == E.WITNESS
                    k[1] += 1
        w = got[E.WITNESS]
        res[name] = {"shops": n, "groups": got, "bad_cleared": [w["bad"], n["bad"], *wilson(w["bad"], n["bad"])], "honest_cleared": [w["honest"], n["honest"], *wilson(w["honest"], n["honest"])],
                     "honest_accused": [got[E.CHECK]["honest"], n["honest"]], "precision": w["honest"] / max(1, w["honest"] + w["bad"]), "money": money, "bad_cleared_by_kind": kinds}
    return res


def lead_score(cases):
    found = drops = said = right = exact = 0
    for c in cases:
        L = E.sort_case(c.rrns, c, c.now)["leads"]
        real = [d for d in c.drops if len(d["shops"]) >= E.LEAD_SHOPS]
        drops += len(real)
        said += len(L)
        for l in L:
            right += any(len(set(l["rrns"]) & set(d["rrns"])) >= .5 * len(l["rrns"]) for d in c.drops)
        found += sum(any(len(set(l["rrns"]) & set(d["rrns"])) >= E.LEAD_SHOPS for l in L) for d in real)
        for d in real:
            t = [c.payment(r)["order"]["address"] for r in d["rrns"] if c.payment(r)["order"] and c.payment(r)["order"].get("address")]
            if not t:
                continue
            exact += max(t.count(x) for x in t) >= E.LEAD_SHOPS
    return {"doors": drops, "found": found, "leads_shown": said, "leads_right": right, "found_by_exact_text": exact}


def main():
    t0 = time.time()
    orders, pins = world.load()
    gw = world.Gateway(orders, pins)
    gw.finish()
    old = [o for o in orders if 1488326400 <= o[2] < SPLIT]
    new = [o for o in orders if SPLIT <= o[2] < 1535760000]
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 150
    out = {}
    sets = {"practice": (old, KNOWN, range(n))}
    if "--test" in sys.argv:
        sets["test"] = (new, KNOWN + ["careful"], range(10000, 10000 + 2 * n))
    if "--final" in sys.argv:
        sets["final test"] = (new, KNOWN + ["careful", "neighbour", "pump"], range(40000, 40000 + 2 * n))
    for tag, (pool, kinds, seeds) in sets.items():
        cases = [world.Case(gw, pool, s, kinds) for s in seeds]
        r = run(cases)
        g = r["Gawah, whole case"]
        stop = sum(sum(x.rupees for x in E.sort_case(c.rrns, c, c.now)["rows"] if x.group == E.STOP and x.shop not in c.bad) for c in cases)
        allm = sum(p["amount"] for c in cases for p in c.pay.values())
        shops = [len({p["shop"] for p in c.pay.values()}) for c in cases]
        look = [sum(x.group in (E.ASK, E.CHECK) for x in E.sort_case(c.rrns, c, c.now)["rows"]) for c in cases]
        out[tag] = {"cases": len(cases), "methods": r, "leads": lead_score(cases), "stoppable_rupees": stop, "disputed_rupees": allm, "shops_per_case": sum(shops) / len(shops), "rows_to_look_at": sum(look) / len(look)}
        print(f"\n== {tag}: {len(cases)} cases, {sum(shops)} shops, {g['shops']['bad']} dishonest")
        print(f"{'':32s}{'dishonest marked proven':>26s}{'honest proven':>20s}{'honest under CHECK':>20s}")
        for k, v in r.items():
            b, h, a = v["bad_cleared"], v["honest_cleared"], v["honest_accused"]
            print(f"{k:32s}{b[0]:6d}/{b[1]:<5d}{b[0]/b[1]:6.1%}{'':7s}{h[0]:6d}/{h[1]:<6d}{h[0]/h[1]:6.1%}{a[0]:12d} {a[0]/a[1]:6.1%}")
        print("   by kind, whole case:", {k: f"{a}/{b}" for k, (a, b) in g["bad_cleared_by_kind"].items()})
        print("   by kind, one at a time:", {k: f"{a}/{b}" for k, (a, b) in r["Gawah, one shop at a time"]["bad_cleared_by_kind"].items()})
        print("   groups:", {k: v for k, v in g["groups"].items()})
        print("   leads:", out[tag]["leads"], f"| money still stoppable {stop/allm:.1%} | rows to look at {out[tag]['rows_to_look_at']:.1f} of {out[tag]['shops_per_case']:.1f}")
    if "--final" in sys.argv:
        (Path(__file__).parent / "results.json").write_text(json.dumps(out, indent=1))
    print(f"{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
