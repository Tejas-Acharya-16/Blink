"""Finds the payments a police letter names inside a Razorpay account. Read-only, TEST keys only.

Razorpay returns the bank's reference number with every UPI payment (acquirer_data.rrn), plus the order id.
That is the link from "a 12-digit number on a letter" to "this order, this shop".
"""
import base64
import json
import os
import urllib.request
from urllib.error import URLError

API = "https://api.razorpay.com/v1"


class NotTestKey(ValueError):
    pass


def _get(path, key, secret, api):
    req = urllib.request.Request(api + path, headers={"Authorization": "Basic " + base64.b64encode(f"{key}:{secret}".encode()).decode()})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def payments(start, end, key=None, secret=None, api=API):
    """Every payment between two times, by reference number."""
    key, secret = key or os.environ.get("RAZORPAY_KEY_ID", ""), secret or os.environ.get("RAZORPAY_KEY_SECRET", "")
    if not key.startswith("rzp_test_"):
        raise NotTestKey("Only Razorpay test keys are accepted (they start with rzp_test_).")
    out, skip = {}, 0
    while True:
        page = _get(f"/payments?from={int(start)}&to={int(end)}&count=100&skip={skip}", key, secret, api)["items"]
        for p in page:
            rrn = (p.get("acquirer_data") or {}).get("rrn")
            if rrn:
                out[rrn] = {"rrn": rrn, "id": p["id"], "order_id": p.get("order_id"), "amount": p["amount"] // 100, "time": p["created_at"], "payer": p.get("vpa") or p.get("contact") or "",
                            "status": p["status"], "refunded": p.get("amount_refunded", 0) // 100}
        if len(page) < 100:
            return out
        skip += 100


if __name__ == "__main__":
    import time
    try:
        found = payments(time.time() - 30 * 86400, time.time())
        print(f"{len(found)} UPI payments with a reference number in the last 30 days")
        for p in list(found.values())[:10]:
            print(p["rrn"], p["id"], p["order_id"], f"Rs {p['amount']}", p["status"])
    except (NotTestKey, URLError) as e:
        print(e)
