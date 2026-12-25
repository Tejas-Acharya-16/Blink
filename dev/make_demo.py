"""Picks one test case for the demo, moves it to this week, and draws its letters."""
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import cv2

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
import make_letters as M  # noqa: E402
import world  # noqa: E402
from gawah import engine as E, letters as L  # noqa: E402
from gawah.records import Records  # noqa: E402

NOW = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc).timestamp()


def pick(gw, pool):
    for seed in range(10000, 12000):
        c = world.Case(gw, pool, seed, ["lazy", "forger", "borrower", "ring", "careful"])
        kinds = list(c.bad.values())
        big = [d for d in c.drops if len(d["shops"]) >= 5]
        n = len({p["shop"] for p in c.pay.values()})
        if 26 <= n <= 46 and len(c.drops) == 1 and big and "careful" not in kinds and "ring" in kinds and {"borrower", "forger"} & set(kinds) and len(kinds) <= 6:
            s = E.sort_case(c.rrns, c, c.now)
            typo = [r for r in s["rows"] if r.group == E.ASK and any(p.get("awb") and not c.courier(p["awb"]) and p.get("real_awb") for p in r.payments)]
            if typo and len(s["leads"]) == 1 and sum(r.group == E.STOP for r in s["rows"]) >= 2:
                return c


def main():
    orders, pins = world.load()
    gw = world.Gateway(orders, pins)
    gw.finish()
    c = pick(gw, [o for o in orders if 1517443200 <= o[2] < 1535760000])
    off = NOW - c.now
    names, ids, pays = set(), {}, []
    shops = list(dict.fromkeys(c.payment(r)["shop"] for r in c.rrns))
    r = random.Random(5)
    for i, s in enumerate(shops):
        ids[s] = f"S{i+1:02d}"
    rr = lambda t, n: f"{datetime.fromtimestamp(t, timezone.utc):%y%j%H}"[1:] + f"{n:06d}"
    out = {"case_no": f"3{r.randint(10**12, 10**13-1)}", "now": NOW, "payments": [], "shops": {}, "couriers": {}, "other_sales": {}}
    for s in shops:
        d = {k: v for k, v in c.shop(s).items() if k != "id"}
        while d["name"] in names:
            q = random.Random(r.random())
            d["name"] = f"{q.choice(world.FIRST)} {q.choice(world.TRADE)}"
        names.add(d["name"])
        out["shops"][ids[s]] = d
        first = min(p["time"] for p in c.pay.values() if p["shop"] == s)
        mine = {p["rrn"] for p in c.pay.values() if p["shop"] == s}
        out["other_sales"][ids[s]] = [{"rrn": f"o{ids[s]}{j}", "amount": int(x["amount"]), "time": round(x["time"] + off), "payer": f"b{j}" if x["payer"].startswith("fake") else x["payer"][:8]}
                                      for j, x in enumerate(c.takings(s, first - 30 * 86400, first + 1)) if x["rrn"] not in mine]
    for n, k in enumerate(c.rrns):
        p, o = c.payment(k), c.payment(k)["order"]
        q = {"rrn": rr(p["time"] + off, 104200 + n * 37 + r.randint(0, 30)), "shop": ids[p["shop"]], "amount": int(p["amount"]), "time": round(p["time"] + off), "payer": p["payer"][:10],
             "order": o and {"id": f"order_{r.getrandbits(40):010x}", "created": round(o["created"] + off), "amount": int(o["amount"]), "pin": o["pin"], "address": o["address"], "name": o["name"], "open": bool(o["open"])}}
        if p.get("refund"):
            q["refund"] = {"to": p["refund"]["to"][:10]}
        if p.get("awb"):
            q["awb"] = p["awb"]
            if p.get("real_awb") and not c.courier(p["awb"]):
                q["right_awb"] = p["real_awb"]  # what the shop finds when it checks the label again
        out["payments"].append(q)
    for k, v in c.awb.items():
        out["couriers"][k] = {**v, "sender": ids.get(v["sender"]) if v["sender"] else None, "picked": round(v["picked"] + off), "delivered": v["delivered"] and round(v["delivered"] + off)}
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data/case.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    rec = Records(out)
    pays, jobs, i = list(out["payments"]), [], 0
    while pays:
        k = min(len(pays), r.randint(4, 6))
        jobs.append((M.html(r, pays[:k], out["case_no"], hindi=i % 3 == 1, table=i % 2 == 0), 1 if i % 4 else 2, r))
        pays, i = pays[k:], i + 1
    say = {}
    for j, im in enumerate(M.draw([(h.replace("/2018<", "/2026<"), lv, q) for h, lv, q in jobs])):
        f = ROOT / f"data/letter{j+1}.jpg"
        cv2.imwrite(str(f), im, [cv2.IMWRITE_JPEG_QUALITY, 82])
        say[f.name] = L.read_image(f)
        got = L.match(say[f.name], rec, rec.by_amount())
        print(f.name, [g["status"] for g in got])
    (ROOT / "data/readings.json").write_text(json.dumps(say, ensure_ascii=False, indent=1), encoding="utf-8")
    sheet = E.sort_case(list(rec.pay), rec, rec.now)
    print(len(out["shops"]), "shops", {g: sum(x.group == g for x in sheet["rows"]) for g in "WITNESS STOP ASK CHECK".split()}, "bad:", [(ids[s], k) for s, k in c.bad.items()])
    for l in sheet["leads"]:
        print(l["pin"], l["names"], l["addresses"], l["shops"])


main()
