"""Every request, with no web framework, so the server (app.py) and the browser demo (static/worker.js) run this same code."""
import base64
import hashlib
import hmac
import html
import json
import logging
import os
import re
import secrets
import time
from pathlib import Path

import payments
from gate import Gate
from store import Store

log = logging.getLogger("blink")
STATUS = {"NEEDS_PERSON": "Needs a person", "AUTO_REFUNDED": "Refunded at once", "APPROVED": "Refunded by a person",
          "REJECTED": "Rejected by a person", "REFUND_FAILED": "Refund not confirmed", "REFUNDING": "Refunding",
          "ALREADY_REFUNDED": "Already refunded"}


class Refuse(Exception):
    def __init__(self, status, error):
        self.status, self.error = status, error


def yes_or_no(query, name):
    """Money depends on this, so anything unclear is refused instead of read as "no"."""
    if query.get(name) not in ("true", "false"):
        raise ValueError(f"{name} must be true or false")
    return query[name] == "true"


def saved_secret(data_dir):
    """Signs claim links and scrambles phone numbers. Made once, kept beside the database."""
    path = Path(data_dir) / "secret"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
    return path.read_text().encode()


class Api:
    def __init__(self, data_dir, gateway, reader, reviewer_key=None, limit_rupees=500):
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        self.gateway, self.reader, self.limit = gateway, reader, limit_rupees
        self.secret = os.getenv("BLINK_SECRET", "").encode() or saved_secret(data_dir)
        self.key = reviewer_key or os.getenv("BLINK_REVIEWER_KEY") or secrets.token_hex(4)
        self.store = Store(str(Path(data_dir) / "blink.db"))
        self.gate = Gate(self.store, gateway, reader, Path(data_dir) / "photos", limit_rupees, self.secret)
        self.dry = isinstance(gateway, payments.DryRun)

    def handle(self, method, path, query=None, key="", form=None, files=None):
        """Returns (status, body, content type). A dict or list body is JSON."""
        query, form, files = query or {}, form or {}, files or {}
        routes = [
            ("GET", r"mode", False, lambda: self.mode()),
            ("POST", r"claims", False, lambda: self.submit(form, files)),
            ("GET", r"claims", True, lambda: self.claims()),
            ("GET", r"claims/(\d+)/photo/([ab])", True, lambda i, n: self.photo(int(i), n)),
            ("GET", r"claims/(\d+)/record", True, lambda i: self.record(int(i))),
            ("POST", r"claims/(\d+)/decision", True, lambda i: self.decide(int(i), yes_or_no(query, "approve"))),
            ("POST", r"links", True, lambda: self.link(form.get("paymentId", ""))),
            ("POST", r"outage", True, lambda: self.outage(yes_or_no(query, "on"))),
            ("POST", r"reset", True, lambda: self.reset()),
        ]
        try:
            for verb, pattern, reviewer_only, run in routes:
                m = re.fullmatch(pattern, path)
                if m and verb == method:
                    if reviewer_only and not hmac.compare_digest(key.encode(), self.key.encode()):
                        raise Refuse(401, "That key is not right. It is printed in the window where the app runs.")
                    status, body, kind = (*run(*m.groups()), "application/json")[:3]
                    return status, body, kind
            raise Refuse(404, "Nothing here")
        except Refuse as e:
            return e.status, {"error": e.error}, "application/json"
        except ValueError as e:
            return 400, {"error": str(e)}, "application/json"
        except payments.Unreachable:
            return 502, {"error": "Razorpay did not answer. Nothing was changed and no money moved. Try again."}, "application/json"
        except Exception:
            log.exception("request failed")
            return 500, {"error": "Something broke inside Blink. No money moved because of this request."}, "application/json"

    def mode(self):
        return 200, {"payments": self.gateway.mode, "reader": self.reader.mode, "dry": self.dry, "limit": self.limit,
                     "down": bool(getattr(self.gateway, "down", False))}

    # the buyer
    def sign(self, payment_id):
        return hmac.new(self.secret, b"claim:" + payment_id.encode(), hashlib.sha256).hexdigest()[:20]

    def submit(self, form, files):
        payment_id, token = form.get("paymentId", ""), form.get("token", "")
        if not re.fullmatch(r"pay_[A-Za-z0-9_]{3,60}", payment_id):
            raise ValueError("Check the payment ID. It starts with pay_")
        if (token or not self.dry) and not hmac.compare_digest(token.encode(), self.sign(payment_id).encode()):
            raise Refuse(403, "This claim link is not valid. Ask the shop for a new one.")
        try:
            box = [float(form[k]) for k in ("x", "y", "w", "h")]
        except (KeyError, ValueError):
            raise ValueError("Draw a box around the damage") from None
        x, y, w, h = box
        if not (x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= 1.0001 and y + h <= 1.0001):
            raise ValueError("Draw the box again, inside the photo")
        if not files.get("photoA") or not files.get("photoB"):
            raise ValueError("Two photos are needed")
        claim = self.gate.submit(payment_id, files["photoA"], files["photoB"], box, form.get("message", "")[:500])
        if "retake" in claim:
            return 200, claim
        # the buyer is told what happens next, never why: that would coach a cheat
        return 200, {"id": claim["id"], "refunded": claim["status"] == "AUTO_REFUNDED"}

    # the seller
    def claims(self):
        hidden = ("contact", "email", "hash_a", "hash_b")
        return 200, [{k: v for k, v in c.items() if k not in hidden} for c in self.store.all()]

    def one(self, claim_id):
        claim = self.store.get(claim_id)
        if claim is None:
            raise Refuse(404, "No such claim")
        return claim

    def photo(self, claim_id, name):
        self.one(claim_id)
        return 200, self.gate.photo(claim_id, name).read_bytes(), "image/jpeg"

    def decide(self, claim_id, approve):
        self.one(claim_id)
        done = self.gate.person_decides(claim_id, approve)
        return (200 if done else 409), {"status": self.store.get(claim_id)["status"]}

    def link(self, payment_id):
        """A private claim link for one payment, for the seller to send on WhatsApp."""
        if not re.fullmatch(r"pay_[A-Za-z0-9_]{3,60}", payment_id):
            raise ValueError("Check the payment ID. It starts with pay_")
        payment = self.gateway.fetch(payment_id)
        return 200, {"query": f"pay={payment_id}&t={self.sign(payment_id)}", "rupees": payment.amount_paise / 100}

    def record(self, claim_id):
        """One page the seller can keep, print or attach. Photos are inside the file."""
        c, e = self.one(claim_id), html.escape
        when = lambda t: time.strftime("%d %b %Y, %H:%M:%S", time.localtime(t))
        pics = "".join(f'<figure><img src="data:image/jpeg;base64,'
                       f'{base64.b64encode(self.gate.photo(claim_id, n).read_bytes()).decode()}" alt="Photo {i}">'
                       f"<figcaption>Photo {i}, close-up of the marked area</figcaption></figure>" for i, n in ((1, "a"), (2, "b")))
        rows = [("Payment", c["payment_id"]), ("Amount", f"₹{c['amount_paise'] / 100:,.2f}"), ("Received", when(c["created"])),
                ("Buyer's message", c["message"] or "none"), ("Photo check", {"CONSISTENT": "The two photos agree",
                 "INCONSISTENT": "The two photos disagree about the damage", "CANT_TELL": "The photos could not be compared"}[c["two_view"]]),
                ("Held because", c["reasons"] or "not held: every check passed"), ("Result", STATUS[c["status"]]),
                ("Refund", c["refund_id"] or "none"), ("Payments mode", self.gateway.mode)]
        body = f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Blink claim {claim_id}</title>
<style>body{{font:15px/1.5 Arial,sans-serif;max-width:760px;margin:32px auto;padding:0 16px}}table{{border-collapse:collapse;width:100%}}
td{{border-top:1px solid #999;padding:7px 8px 7px 0;vertical-align:top}}td:first-child{{width:150px;font-weight:bold}}
div{{display:flex;gap:16px;margin:16px 0}}figure{{margin:0;flex:1}}img{{width:100%}}</style>
<h1>Claim {claim_id}</h1><table>{''.join(f'<tr><td>{e(k)}<td>{e(str(v))}' for k, v in rows)}</table><div>{pics}</div>
<h2>History</h2><table>{''.join(f"<tr><td>{when(x['at'])}<td>{e(x['what'])}" for x in self.store.events(claim_id))}</table>
<p>This record shows what the checks saw. It does not prove that a buyer cheated.</p></html>"""
        return 200, body.encode(), "text/html; charset=utf-8"

    # the demo only
    def outage(self, on):
        if not self.dry:
            raise Refuse(403, "Only in the dry run")
        self.gateway.down = on
        return self.mode()

    def reset(self):
        if not self.dry:
            raise Refuse(403, "Only in the dry run")
        self.gateway.down = False
        self.gate.reset()
        return 200, {"ok": True}


def to_bytes(body):
    return body if isinstance(body, bytes) else json.dumps(body).encode()
