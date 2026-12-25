"""Fake shops a judge can add to the case. The last one beats us, and the screen says so."""
import random

TRICKS = {
    "bill": ("Made-up bill, made-up parcel number", "The courier is asked, not the shop."),
    "borrow": ("Another shop's real parcel number", "Two shops cannot send the same parcel."),
    "twin": ("Two fake shops, one owner", "Each looks fine alone. Together they share a bank account."),
    "patient": ("Real parcels and a month of fake sales", "This one gets past us."),
}
DAY = 86400


def add(data, trick, n):
    r = random.Random(f"{trick}{n}")
    now = data["now"]

    def shop(sid, name, **k):
        data["shops"][sid] = {"name": name, "fake": trick, "account": f"AC{r.getrandbits(40)}", "phone": f"8{r.randint(10**8, 10**9 - 1)}", "device": f"D{r.getrandbits(32)}",
                              "pickup": f"H.No {r.randint(1, 400)}, Gali No {r.randint(1, 18)}, Test Nagar", "pickup_pin": f"4{r.randint(10000, 99999)}", **k}

    def sale(sid, amount, days, **k):
        t = round(now - days * DAY)
        p = {"rrn": f"9{r.randint(10**10, 10**11 - 1)}", "shop": sid, "amount": amount, "time": t, "payer": f"m{r.getrandbits(24)}",
             "order": {"id": f"order_{r.getrandbits(40):010x}", "created": t - 200, "amount": amount, "pin": f"5{r.randint(10000, 99999)}", "address": f"H.No {r.randint(1, 400)}, Gali No {r.randint(1, 18)}, Sample Vihar", "name": "R. Kumar", "open": False}}
        p["order"].update(k.pop("order", {}))
        p.update(k)
        data["payments"].append(p)
        return p

    def parcel(p, shop_pin, sender=None):
        awb = f"PX{r.randint(10**9, 10**10 - 1)}"
        data["couriers"][awb] = {"sender": sender, "picked": p["time"] + DAY // 2, "delivered": p["time"] + 2 * DAY, "pin": p["order"]["pin"], "origin": shop_pin}
        p["awb"] = awb

    def buyers(sid, k):
        data["other_sales"][sid] = [{"rrn": f"f{sid}{i}", "amount": r.randint(3, 90) * 100, "time": round(now - r.uniform(6, 34) * DAY), "payer": f"fake{i}"} for i in range(k)]

    if trick == "bill":
        shop(f"F{n}", "Galaxy Mobiles")
        buyers(f"F{n}", 6)
        sale(f"F{n}", 18999, 4, awb=f"PX{r.randint(10**9, 10**10 - 1)}")
    elif trick == "borrow":
        shop(f"F{n}", "Metro Traders")
        buyers(f"F{n}", 9)
        real = next(p for p in data["payments"] if p.get("awb") in data["couriers"] and not data["couriers"][p["awb"]]["sender"])
        c = data["couriers"][real["awb"]]
        sale(f"F{n}", 12499, (now - c["picked"]) / DAY + .5, awb=real["awb"], order={"pin": c["pin"]})
    elif trick == "twin":
        for k, name in ((f"F{n}a", "Sunrise Gifts"), (f"F{n}b", "City Electronics")):
            shop(k, name)
            buyers(k, 8)
            parcel(sale(k, 9499, 4), data["shops"][k]["pickup_pin"], k)
        data["shops"][f"F{n}b"]["account"] = data["shops"][f"F{n}a"]["account"]
    elif trick == "patient":
        shop(f"F{n}", "Patient Traders")
        buyers(f"F{n}", 40)
        parcel(sale(f"F{n}", 14999, 4), data["shops"][f"F{n}"]["pickup_pin"], f"F{n}")
