"""Builds police cases on top of 100k REAL orders (Olist, Brazil, 2016 to 2018, CC BY-NC-SA 4.0).

Real:      shops, order times, amounts, buyers, when the parcel left, when it arrived, cancellations, tiny new shops.
Made up:   the scam, the dishonest shops, names, Indian-style addresses, bank and phone numbers, parcel numbers.
Assumed:   how often an honest shop does not answer or mistypes. These are the NOISE numbers below.
Amounts are shown in rupees at 1 real = Rs 15.
"""
import bisect
import os
import random
import hashlib

import pandas as pd

RAW = os.environ.get("OLIST", "/tmp/olist/raw")
DAY = 86400
NOISE = {"no_answer": .12, "typo": .04, "warehouse": .10, "two_shops": .02, "sender_shown": .5}
LOCAL = "Shaheen,Gandhi,Nehru,Shivaji,Laxmi,Ambedkar,Indira,Rajiv,Subhash,Vivekananda,Azad,Patel,Tagore,Tilak,Bose,Krishna,Ganesh,Hanuman,Saraswati,Durga,Mahavir,Ashok,Kaveri,Yamuna,Narmada,Godavari,Malviya,Jawahar,Vikas,Prem".split(",")
KIND = ["Nagar", "Colony", "Vihar", "Extension", "Layout", "Enclave", "Puram", "Bagh"]
FIRST = "Asha,Ravi,Meena,Imran,Suresh,Kavya,Arjun,Fatima,Deepak,Lakshmi,Vijay,Pooja,Manoj,Sneha,Rahul,Divya,Salim,Anita,Karthik,Neha,Rakesh,Sunita,Ajay,Priya,Naveen,Geeta,Farhan,Rekha,Mohan,Swati".split(",")
LAST = "Rao,Sharma,Khan,Gowda,Verma,Patil,Nair,Singh,Das,Reddy,Yadav,Joshi,Shetty,Gupta,Ansari,Kulkarni,Mishra,Pillai,Jain,Bhat".split(",")
TRADE = "Traders,Home Store,Electronics,Kitchenware,Fashions,Mobiles,Gifts,Sports,Furnishings,Beauty,Toys,Tools,Bags,Decor,Books".split(",")


def seeded(*key):
    return random.Random(int(hashlib.md5("|".join(map(str, key)).encode()).hexdigest()[:12], 16))


def person(r):
    return f"{r.choice(FIRST)} {r.choice(LAST)}"


def address(r):
    return (r.randint(1, 420), r.randint(1, 18), r.choice(LOCAL), r.choice(KIND))


def write(r, a, messy=False):
    """The same door written the way different people write it."""
    h, g, l, k = a
    if not messy:
        return f"H.No {h}, Gali No {g}, {l} {k}"
    l2 = l
    if r.random() < .5 and len(l) > 4:
        i = r.randrange(1, len(l) - 1)
        l2 = r.choice([l[:i] + l[i + 1:], l[:i] + l[i] + l[i:], l.replace("ee", "i").replace("sh", "s")])
    k2 = r.choice([k, {"Nagar": "Ngr", "Colony": "Cly", "Extension": "Extn"}.get(k, k)])
    return r.choice([f"House No. {h}, Street {g}, {l2} {k2}", f"{h} Gali {g} {l2} {k2}", f"Flat {h}, {g} Lane, {l2} {k2}",
                     f"{l2} {k2}, Gali no. {g}, House {h}", f"H.No {h}, Gali No {g}, {l2} {k2}", f"H.No {h}, {l2} {k2}",
                     f"{h}, near temple, {l2} {k2}", f"{l2} {k2} {h}"])


def load():
    o = pd.read_csv(f"{RAW}/olist_orders_dataset.csv", parse_dates=["order_purchase_timestamp", "order_delivered_carrier_date", "order_delivered_customer_date"])
    i = pd.read_csv(f"{RAW}/olist_order_items_dataset.csv")
    c = pd.read_csv(f"{RAW}/olist_customers_dataset.csv", dtype=str)
    s = pd.read_csv(f"{RAW}/olist_sellers_dataset.csv", dtype=str)
    g = i.groupby("order_id").agg(shop=("seller_id", "first"), n=("seller_id", "nunique"), price=("price", "sum"), fr=("freight_value", "sum"))
    o = o.join(g[g.n == 1], on="order_id", how="inner").merge(c, on="customer_id")
    ts = lambda col: [None if pd.isna(x) else x.timestamp() for x in o[col]]
    shops = {r.seller_id: "4" + r.seller_zip_code_prefix[:5] for r in s.itertuples()}
    rows = zip(o.order_id, o.shop, ts("order_purchase_timestamp"), ts("order_delivered_carrier_date"), ts("order_delivered_customer_date"),
               ((o.price + o.fr) * 15).round().astype(int), o.order_status, o.customer_unique_id, o.customer_zip_code_prefix)
    return sorted(rows, key=lambda r: r[2]), shops


class Gateway:
    """What a payment gateway can already see: payments, orders, settlement accounts, and the courier's answer."""

    def __init__(self, orders, shop_pins):
        self.pay, self.shops, self.awb, self.by_shop, self.claimed = {}, {}, {}, {}, {}
        self.doors = [address(seeded("wh", i)) for i in range(5)]
        seq = 0
        for sid, pin in shop_pins.items():
            r = seeded("shop", sid)
            wh = r.random() < NOISE["warehouse"]
            w = r.randrange(5)
            self.shops[sid] = {"id": sid, "name": f"{person(r).split()[0]} {r.choice(TRADE)}", "account": f"AC{r.getrandbits(40)}", "phone": f"9{r.randint(10**8, 10**9 - 1)}",
                               "device": f"D{r.getrandbits(32)}", "pickup": write(r, self.doors[w] if wh else address(r)), "pickup_pin": f"40000{w}" if wh else pin}
        ids = sorted(self.shops)
        r = seeded("owners")
        for a in r.sample(ids, int(len(ids) * NOISE["two_shops"])):
            self.shops[a]["phone"] = self.shops[r.choice(ids)]["phone"]
        for oid, shop, t, left, came, amt, status, buyer, z in orders:
            seq += 1
            r = seeded("order", oid)
            when = pd.Timestamp(t, unit="s")
            rrn = f"{when.year % 10}{when.dayofyear:03d}{when.hour:02d}{seq % 10**6:06d}"
            b = seeded("buyer", buyer)
            name, addr, pin = person(b), write(b, address(b)), "5" + z
            p = {"rrn": rrn, "shop": shop, "amount": amt, "time": t, "payer": buyer, "truth": "honest", "left": left, "came": came, "status": status,
                 "order": {"id": oid, "created": t - r.randint(20, 400), "amount": amt, "pin": pin, "address": addr, "name": name, "open": False}}
            if left:
                awb = f"PX{r.randint(10**9, 10**10 - 1)}"
                self.awb[awb] = {"sender": shop if r.random() < NOISE["sender_shown"] else None, "picked": left, "delivered": came, "pin": pin, "origin": self.shops[shop]["pickup_pin"]}
                p["real_awb"] = awb
            self.add(p)

    def add(self, p):
        self.pay[p["rrn"]] = p
        self.by_shop.setdefault(p["shop"], []).append(p)

    def finish(self):
        for v in self.by_shop.values():
            v.sort(key=lambda p: p["time"])
        self.times = {k: [p["time"] for p in v] for k, v in self.by_shop.items()}

    def payment(self, rrn): return self.pay.get(rrn)
    def shop(self, s): return self.shops[s]
    def courier(self, awb): return self.awb.get(awb)
    def claims(self, awb): return self.claimed.get(awb, [])

    def takings(self, s, a, b):
        t = self.times.get(s, [])
        return self.by_shop[s][bisect.bisect_left(t, a):bisect.bisect_right(t, b)] if t else []


class Case:
    """One scam. Uses copies, so cases never touch each other."""

    def __init__(self, gw, pool, seed, kinds):
        r = self.r = seeded("case", seed)
        self.base, self.seed, self.pay, self.shops, self.awb, self.extra, self.claimed = gw, seed, {}, {}, {}, {}, {}
        start = r.uniform(pool[0][2], pool[-1][2] - 12 * DAY)
        self.start, self.end = start, start + r.uniform(2, 4) * DAY
        self.now = self.end + r.uniform(1, 6) * DAY
        lo = bisect.bisect_left([o[2] for o in pool], start)
        window = []
        for o in pool[lo:]:
            if o[2] > self.end:
                break
            window.append(o)
        picked = r.sample(window, min(len(window), r.randint(15, 60)))
        rr = {p["order"]["id"]: p for s in {o[1] for o in picked} for p in gw.by_shop[s]}
        honest = [dict(rr[o[0]], order=dict(rr[o[0]]["order"])) for o in picked]
        # the scammer's own purchases: real orders, sent to one or two doors, under different names and spellings
        self.drops = []
        big = sorted(honest, key=lambda p: -p["amount"])
        for _ in range(r.choice([0, 1, 1, 2])):
            a, pin, n = address(r), r.choice(honest)["order"]["pin"], r.randint(3, 8)
            got = [big.pop(0) for _ in range(min(n, len(big)))]
            for p in got:
                p["order"].update(address=write(r, a, messy=True), pin=pin, name=person(r))
                p["drop"] = len(self.drops)
            self.drops.append({"pin": pin, "rrns": [p["rrn"] for p in got], "shops": {p["shop"] for p in got}})
            # innocent neighbours in the same lane, and someone at the same house number in the next colony
            for p in [big.pop() for _ in range(min(r.randint(0, 4), len(big)))]:
                b = (r.randint(1, 420), a[1], a[2], a[3]) if r.random() < .7 else (a[0], r.randint(1, 18), r.choice(LOCAL), a[3])
                p["order"].update(address=write(r, b, messy=True), pin=pin)
        if r.random() < .08 and len(big) > 4:  # a hostel or office where several innocent buyers live or work
            a, pin = address(r), r.choice(honest)["order"]["pin"]
            for p in [big.pop() for _ in range(r.randint(3, 4))]:
                p["order"].update(address=write(r, a, messy=True), pin=pin)
        for p in honest:
            self.honest_side(p)
        self.bad = {}
        for n in range(r.choice([0, 1, 2, 3, 4, 5])):
            self.front(n, r.choice(kinds))
        self.rrns = list(self.pay)
        r.shuffle(self.rrns)

    def counter(self, sid):
        """A shop that sells over the counter (petrol pump, kirana, restaurant): card-present, no parcel."""
        return seeded("counter", sid).random() < 0.18

    # what an honest shop's records look like on the day the notice arrives
    def honest_side(self, p):
        r, o = self.r, p["order"]
        if p["status"] == "canceled":
            p["refund"] = {"to": p["payer"]}
        if self.counter(p["shop"]) and p.get("drop") is None:
            # a counter sale: card-present at the shop's own terminal, no parcel, no delivery address
            p["pos"] = {"terminal": f"TID{seeded('term', p['shop']).getrandbits(28)}", "entry": r.choice(["chip", "chip", "tap", "tap", "swipe"])}
            p["order"] = {"id": o["id"], "created": o["created"], "amount": o["amount"], "open": False}
            self.put(p)
            return
        awb = p.get("real_awb")
        sent = p["left"] and p["left"] <= self.now
        o["open"] = not sent and p["status"] not in ("canceled", "unavailable")
        if sent:
            c = dict(self.base.awb[awb], pin=o["pin"])
            self.awb[awb] = c
            if r.random() >= NOISE["no_answer"]:
                p["awb"] = awb if r.random() >= NOISE["typo"] else awb[:-2] + str(r.randint(10, 99))
        self.put(p)

    def put(self, p):
        self.pay[p["rrn"]] = p
        if p.get("awb"):
            self.claimed.setdefault(p["awb"], []).append(p["shop"])

    def new_shop(self, n, like=None):
        r = self.r
        sid = f"bad{self.seed}_{n}"
        s = {"id": sid, "name": f"{person(r).split()[0]} {r.choice(TRADE)}", "account": f"AC{r.getrandbits(40)}", "phone": f"9{r.randint(10**8, 10**9 - 1)}", "device": f"D{r.getrandbits(32)}",
             "pickup": write(r, address(r)), "pickup_pin": f"4{r.randint(10000, 99999)}"}
        if like:
            k = r.choice(["account", "phone", "device"])
            s[k] = like[k]
            s["pickup"], s["pickup_pin"] = like["pickup"], like["pickup_pin"]
        self.shops[sid] = s
        return sid

    def front(self, n, kind):
        """A dishonest shop: takes scam money and sells nothing.
        lazy: no proof. forger: made-up parcel number. borrower: someone else's real parcel number.
        neighbour: the same, from a shop in its own PIN code. ring: real parcels with junk, but the shops share an owner. careful: all of it separate, with months of fake buyers."""
        r = self.r
        if kind == "ring":
            boss = self.shops[self.new_shop(f"{n}a")]
            ids = [boss["id"], self.new_shop(f"{n}b", like=boss)]
        else:
            ids = [self.new_shop(n)]
        for sid in ids:
            self.bad[sid] = kind
            times = []
            for k in range(r.randint(1, 5)):
                t = r.uniform(self.start, self.end)
                amt = r.randint(8, 400) * 100 - 1
                rrn = f"0{r.randint(10**10, 10**11 - 1)}"
                pin = f"5{r.randint(10000, 99999)}"
                p = {"rrn": rrn, "shop": sid, "amount": amt, "time": t, "payer": f"mule{r.getrandbits(24)}", "truth": kind,
                     "order": {"id": rrn, "created": t - r.randint(20, 400), "amount": amt, "pin": pin, "address": write(r, address(r)), "name": person(r), "open": False}}
                if kind == "pump":
                    # a fake counter merchant: scam money rung up as "counter sales" with no real fuel or goods
                    p["order"] = {"id": rrn, "created": t - r.randint(20, 400), "amount": amt, "open": False}
                    sub = r.random()
                    if sub < .55:
                        p["pos"] = {"terminal": f"TID{r.getrandbits(28)}", "entry": "online"}   # the gateway logged it as card-not-present
                    elif sub < .78:
                        p["pos"] = {"terminal": None, "entry": "chip"}                            # no terminal on the gateway's record
                    else:
                        p["pos"] = {"terminal": f"TID{r.getrandbits(28)}", "entry": r.choice(["chip", "tap"])}  # looks real; only the money tells
                elif kind == "lazy" and r.random() < .7:
                    p["order"] = None
                elif kind == "forger":
                    p["awb"] = f"PX{r.randint(10**9, 10**10 - 1)}"
                    if r.random() < .5:
                        p["order"]["created"] = self.now - r.randint(600, 40000)
                elif kind in ("borrower", "neighbour"):
                    real = r.choice([c for c in self.awb.items() if kind == "borrower" or not c[1]["sender"]] or [None])
                    if real and kind == "neighbour":  # sets up in the same PIN code as the shop it borrows from
                        self.shops[sid]["pickup_pin"] = real[1]["origin"]
                    if real:
                        p["awb"] = real[0]
                        p["order"]["pin"] = real[1]["pin"]
                elif kind in ("ring", "careful"):
                    awb = f"PX{r.randint(10**9, 10**10 - 1)}"
                    left = t + r.uniform(.3, 2) * DAY
                    self.awb[awb] = {"sender": sid if r.random() < NOISE["sender_shown"] else None, "picked": left, "delivered": left + 3 * DAY, "pin": pin, "origin": self.shops[sid]["pickup_pin"]}
                    if left <= self.now:
                        p["awb"] = awb
                    else:
                        p["order"]["open"] = True
                times.append(p)
                self.put(p)
            if kind == "careful" or r.random() < .3:  # fake buyers, to look like a real shop
                m = r.randint(12, 60) if kind == "careful" else r.randint(1, 8)
                self.extra[sid] = [{"rrn": f"x{sid}{j}", "shop": sid, "amount": r.randint(3, 200) * 100, "time": self.start - r.uniform(0, 30) * DAY, "payer": f"fake{r.getrandbits(20)}"} for j in range(m)]

    # the same questions as Gateway, answered for this case
    def payment(self, rrn): return self.pay.get(rrn)
    def shop(self, s): return self.shops.get(s) or self.base.shops[s]
    def courier(self, awb): return self.awb.get(awb)
    def claims(self, awb): return self.claimed.get(awb, [])

    def takings(self, s, a, b):
        if s in self.shops:
            return self.extra.get(s, []) + [p for p in self.pay.values() if p["shop"] == s]
        return self.base.takings(s, a, b)
