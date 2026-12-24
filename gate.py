"""One claim, start to finish: photos -> checks -> money rule -> refund or a person."""
import hashlib
import hmac
import logging
from pathlib import Path

import cv2
import numpy as np

import blink
import policy

log = logging.getLogger("blink")
LONG_SIDE = 960
SAME_BITS = 4
RETAKES = 2  # tries to take a comparable second photo before a person looks


def decode(raw):
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) if raw else None
    if im is None:
        raise ValueError("not a readable photo")
    k = min(1.0, LONG_SIDE / max(im.shape[:2]))
    return cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else im


def dhash(im):
    """64-bit picture hash. Survives re-saving and resizing, not rotation or cropping."""
    small = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (9, 8), interpolation=cv2.INTER_AREA)
    return int("".join("1" if b else "0" for b in (small[:, :-1] > small[:, 1:]).flatten()), 2)


def near(a, b):
    return bin(a ^ b).count("1") <= SAME_BITS


def same_picture(a, b):
    if not near(dhash(a), dhash(b)):
        return False
    rb = cv2.resize(b, (a.shape[1], a.shape[0]))
    ga, gb = (cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in (a, rb))
    return float(cv2.absdiff(ga, gb).mean()) < 2.0


class Gate:
    def __init__(self, store, payments, reader, photo_dir, limit_rupees=500, secret=b"demo"):
        self.store, self.payments, self.reader, self.secret = store, payments, reader, secret
        self.limit_paise = limit_rupees * 100
        self.photos = Path(photo_dir)
        self.photos.mkdir(parents=True, exist_ok=True)

    def scramble(self, text):
        """Phone numbers and emails are kept only as codes: enough to spot a repeat, useless to read."""
        return hmac.new(self.secret, text.encode(), hashlib.sha256).hexdigest()[:24] if text else ""

    def submit(self, payment_id, raw_a, raw_b, box, message=""):
        """box = x, y, width, height on photo A, each a fraction from 0 to 1.
        Returns the claim, or {"retake": reason} when the photos cannot be compared and a try is left."""
        payment = self.payments.fetch(payment_id)
        a, b = decode(raw_a), decode(raw_b)
        h, w = a.shape[:2]
        px = (int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h))
        if px[2] < 8 or px[3] < 8:
            raise ValueError("the box is too small")
        same = same_picture(a, b)
        try:
            result, aligned = blink.check(a, b, px)
        except cv2.error:
            log.exception("photo check failed")
            result, aligned = {"verdict": "CANT_TELL", "why": "the photo check failed"}, None
        if result["verdict"] == "CANT_TELL" and not same and self.store.retakes(payment_id) < RETAKES:
            self.store.add_retake(payment_id)
            return {"retake": "texture" if "texture" in result["why"] else "angle"}
        contact, email = self.scramble(payment.contact), self.scramble(payment.email)
        reader_holds = self.reader.holds(message, a, b, px)
        ha, hb = dhash(a), dhash(b)
        with self.store.lock:  # two claims cannot both pass the once-per-customer rule
            reasons = policy.decide(
                payment_refundable=payment.refundable and not self.store.refunded(payment_id),
                customer_known=bool(payment.contact or payment.email),
                same_picture=same,
                seen_before=any(near(old, new) for old in self.store.hashes() for new in (ha, hb)),
                two_view=result["verdict"],
                amount_paise=payment.amount_paise,
                had_auto_refund=self.store.had_auto_refund(contact, email),
                limit_paise=self.limit_paise,
                reader_holds=reader_holds)
            pay = not reasons
            claim_id = self.store.add(
                payment_id=payment_id, contact=contact, email=email,
                amount_paise=payment.amount_paise, message=message, hash_a=f"{ha:016x}", hash_b=f"{hb:016x}",
                two_view=result["verdict"], auto=int(pay), status="REFUNDING" if pay else "NEEDS_PERSON",
                reasons="; ".join(reasons))
            self.store.log(claim_id, "all checks passed" if pay else "sent to a person")
            if pay:
                self.store.reserve_refund(payment_id, claim_id)
        self._save_views(claim_id, a, b, aligned, px)
        if pay:
            self._refund(claim_id, payment, "AUTO_REFUNDED")
        return self.store.get(claim_id)

    def person_decides(self, claim_id, approve):
        """Returns True if this call decided the claim. Errors reading the payment leave it undecided."""
        claim = self.store.get(claim_id)
        if claim is None or claim["status"] not in ("NEEDS_PERSON", "REFUND_FAILED"):
            return False
        if not approve:
            done = self.store.move(claim_id, claim["status"], "REJECTED")
            if done:
                self.store.log(claim_id, "a person rejected the claim")
            return done
        payment = self.payments.fetch(claim["payment_id"])  # before changing anything
        if not self.store.move(claim_id, claim["status"], "REFUNDING"):
            return False
        self.store.log(claim_id, "a person approved the refund")
        if payment.refunded_paise or not self.store.reserve_refund(payment.id, claim_id):
            self.store.finish(claim_id, "ALREADY_REFUNDED", what="nothing paid: this payment was already refunded")
            return False
        self._refund(claim_id, payment, "APPROVED")
        return True

    def _refund(self, claim_id, payment, status):
        try:  # one key per payment: a retry can never pay twice
            refund_id = self.payments.refund(payment, "blink-refund-" + payment.id)
            self.store.finish(claim_id, status, refund_id, f"refund sent: {refund_id}")
        except Exception:
            log.exception("refund failed for claim %s", claim_id)
            self.store.finish(claim_id, "REFUND_FAILED", what="Razorpay did not confirm the refund")

    def _save_views(self, claim_id, a, b, aligned, box):
        """Lined-up close-ups around the box, or both whole photos if they could not be lined up."""
        if aligned is not None:
            x, y, w, h = box
            half, cx, cy = int(max(w, h) * 1.1), x + w // 2, y + h // 2
            near_box = (slice(max(0, cy - half), cy + half), slice(max(0, cx - half), cx + half))
            a, b = a[near_box], aligned[near_box]
        for name, im in (("a", a), ("b", b)):
            cv2.imwrite(str(self.photo(claim_id, name)), im)

    def photo(self, claim_id, name):
        return self.photos / f"{claim_id}-{name}.jpg"

    def reset(self):
        """For demos only: forget every claim."""
        self.store.clear()
        for f in self.photos.glob("*.jpg"):
            f.unlink()
