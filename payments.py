"""Razorpay, TEST keys only. With no keys set, a dry run that moves no money."""
import os
import re
from dataclasses import dataclass

import requests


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
    mode = "DRY RUN (no money moves)"

    def fetch(self, payment_id):
        m = re.fullmatch(r"pay_demo_(\d+)_([a-z]+)\d*", payment_id)
        if not m:
            raise ValueError("dry run expects pay_demo_{rupees}_{name}")
        return Payment(payment_id, int(m[1]) * 100, 0, "captured", m[2], m[2] + "@example.com")

    def refund(self, payment, key):
        return "rfnd_DRYRUN_" + key


class Razorpay:
    mode = "RAZORPAY TEST MODE"
    base = "https://api.razorpay.com/v1"

    def __init__(self, key_id, secret):
        if not key_id.startswith("rzp_test_"):
            raise ValueError("only Razorpay TEST keys (rzp_test_...) are allowed here")
        self.auth = (key_id, secret)

    def fetch(self, payment_id):
        r = requests.get(f"{self.base}/payments/{payment_id}", auth=self.auth, timeout=15)
        r.raise_for_status()
        p = r.json()
        return Payment(payment_id, p["amount"], p.get("amount_refunded") or 0, p["status"],
                       p.get("contact") or "", (p.get("email") or "").lower())

    def refund(self, payment, key):
        r = requests.post(f"{self.base}/payments/{payment.id}/refund", auth=self.auth, timeout=15,
                          headers={"X-Refund-Idempotency": key},
                          json={"amount": payment.amount_paise, "speed": "optimum"})
        r.raise_for_status()
        return r.json()["id"]


def from_env():
    key, secret = os.getenv("RAZORPAY_KEY_ID"), os.getenv("RAZORPAY_KEY_SECRET")
    return Razorpay(key, secret) if key and secret else DryRun()
