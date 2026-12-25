"""The gateway's records for one case, loaded from a JSON file. Same questions as dev/world.py answers."""
import json
from pathlib import Path


class Records:
    def __init__(self, data):
        self.now, self.case_no = data["now"], data["case_no"]
        self.pay = {p["rrn"]: p for p in data["payments"]}
        self.shops, self.awb, self.other = data["shops"], data["couriers"], data["other_sales"]

    @classmethod
    def load(cls, path):
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def payment(self, rrn): return self.pay.get(rrn)
    def shop(self, s): return self.shops[s]
    def courier(self, awb): return self.awb.get(awb)
    def claims(self, awb): return [p["shop"] for p in self.pay.values() if p.get("awb") == awb]

    def takings(self, s, a, b):
        mine = [p for p in self.pay.values() if p["shop"] == s]
        return mine + [x for x in self.other.get(s, []) if a <= x["time"] <= b]

    def by_amount(self):
        out = {}
        for p in self.pay.values():
            out.setdefault(p["amount"], []).append(p)
        return out
