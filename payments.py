"""Razorpay, TEST keys only. With no keys set, a dry run that moves no money."""
import os
import re
from dataclasses import dataclass


class Unreachable(Exception):
    """Razorpay did not answer. Nothing may be assumed about the money."""


@dataclass
class Payment:
    id: str
    amount_paise: int
    refunded_paise: int
    status: str
    contact: str
    email: str

    @property
    def refundable(self):
        return self.status == "captured" and self.refunded_paise == 0


class DryRun:
    """Demo payment ids look like pay_demo_399_asha1  (rupees, then a customer name)."""
    mode = "Dry run: no money moves"
    down = False  # the "Razorpay is down" switch on the seller's page

    def fetch(self, payment_id):
        if self.down:
            raise Unreachable
        m = re.fullmatch(r"pay_demo_(\d{1,6})_([a-z]+)\d*", payment_id)
        if not m:
            raise ValueError("Demo payment IDs look like pay_demo_399_asha1")
        return Payment(payment_id, int(m[1]) * 100, 0, "captured", m[2], m[2] + "@example.com")

    def refund(self, payment, key):
        if self.down:
            raise Unreachable
        return "rfnd_DRYRUN_" + payment.id.removeprefix("pay_demo_")


class Razorpay:
    mode = "Razorpay test mode"
    base = "https://api.razorpay.com/v1"

    def __init__(self, key_id, secret):
        if not key_id.startswith("rzp_test_"):
            raise ValueError("only Razorpay TEST keys (rzp_test_...) are allowed here")
        self.auth = (key_id, secret)

    def _call(self, method, path, **kw):
        import requests  # not needed for the dry run or in the browser demo
        try:
            r = requests.request(method, self.base + path, auth=self.auth, timeout=15, **kw)
            if r.status_code in (400, 404) and method == "GET":
                raise ValueError("Razorpay does not know this payment ID")
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            raise Unreachable from e

    def fetch(self, payment_id):
        p = self._call("GET", f"/payments/{payment_id}")
        return Payment(payment_id, p["amount"], p.get("amount_refunded") or 0, p["status"],
                       p.get("contact") or "", (p.get("email") or "").lower())

    def refund(self, payment, key):
        return self._call("POST", f"/payments/{payment.id}/refund", headers={"X-Refund-Idempotency": key},
                          json={"amount": payment.amount_paise, "speed": "optimum"})["id"]


def from_env():
    key, secret = os.getenv("RAZORPAY_KEY_ID"), os.getenv("RAZORPAY_KEY_SECRET")
    return Razorpay(key, secret) if key and secret else DryRun()
