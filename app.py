"""Run:  python app.py   then open http://127.0.0.1:8000"""
import hmac
import logging
import os
import re
import secrets
import threading
import webbrowser
from pathlib import Path

import requests
from flask import Flask, abort, jsonify, request, send_file

import payments
import reader as ai
from gate import Gate
from store import Store

HERE = Path(__file__).parent


def load_env(path=HERE / ".env"):
    """KEY=value lines from .env, without overriding real environment variables."""
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, eq, value = line.partition("=")
            if eq and value.strip() and not key.strip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip('"'))


def create_app(data_dir="data", gateway=None, reader=None, reviewer_key=None, limit_rupees=500):
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    gateway, reader = gateway or payments.from_env(), reader or ai.from_env()
    store = Store(str(Path(data_dir) / "blink.db"))
    gate = Gate(store, gateway, reader, Path(data_dir) / "photos", limit_rupees)
    key = reviewer_key or os.getenv("BLINK_REVIEWER_KEY") or secrets.token_hex(4)
    dry = isinstance(gateway, payments.DryRun)
    app = Flask(__name__, static_folder=str(HERE / "static"))
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
    app.config["REVIEWER_KEY"] = key
    app.extensions["store"] = store

    def reviewer_only():
        if not hmac.compare_digest(request.headers.get("X-Reviewer-Key", "").encode(), key.encode()):
            abort(401)

    @app.get("/")
    def claim_page():
        return app.send_static_file("claim.html")

    @app.get("/review")
    def review_page():
        return app.send_static_file("review.html")

    @app.get("/api/mode")
    def mode():
        return jsonify(payments=gateway.mode, reader=reader.mode, dry=dry, limit=limit_rupees)

    @app.post("/api/claims")
    def submit():
        f = request.form
        payment_id = f.get("paymentId", "")
        try:
            box = [float(f[k]) for k in ("x", "y", "w", "h")]
            x, y, w, h = box
            if not re.fullmatch(r"pay_[A-Za-z0-9_]{3,60}", payment_id):
                raise ValueError("check the payment ID")
            if not (x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= 1.0001 and y + h <= 1.0001):
                raise ValueError("draw the box again")
            claim = gate.submit(payment_id, request.files["photoA"].read(), request.files["photoB"].read(),
                                box, f.get("message", "")[:500])
        except KeyError as e:
            return jsonify(error=f"missing: {e.args[0]}"), 400
        except ValueError as e:
            return jsonify(error=str(e)), 400
        except requests.RequestException:
            return jsonify(error="could not read that payment"), 502
        # the buyer is never told why: that would coach a cheat
        message = ("Your refund has been started." if claim["status"] == "AUTO_REFUNDED"
                   else "Thank you. A person will look at your claim.")
        return jsonify(id=claim["id"], refunded=claim["status"] == "AUTO_REFUNDED", message=message)

    @app.get("/api/claims")
    def claims():
        reviewer_only()
        hidden = ("contact", "email", "hash_a", "hash_b")
        return jsonify([{k: v for k, v in c.items() if k not in hidden} for c in store.all()])

    @app.get("/api/claims/<int:claim_id>/photo/<name>")
    def photo(claim_id, name):
        reviewer_only()
        if name not in ("a", "b") or not gate.photo(claim_id, name).exists():
            abort(404)
        return send_file(gate.photo(claim_id, name).resolve(), mimetype="image/jpeg", max_age=0)

    @app.post("/api/claims/<int:claim_id>/decision")
    def decision(claim_id):
        reviewer_only()
        if store.get(claim_id) is None:
            abort(404)
        try:
            done = gate.person_decides(claim_id, request.args.get("approve") == "true")
        except (requests.RequestException, ValueError):
            return jsonify(error="could not reach Razorpay; nothing changed, try again"), 502
        return jsonify(status=store.get(claim_id)["status"]), 200 if done else 409

    @app.post("/api/reset")
    def reset():
        reviewer_only()
        if not dry:
            abort(403)
        gate.reset()
        return jsonify(ok=True)

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    load_env()
    port = int(os.getenv("PORT", "8000"))
    application = create_app()
    print(f"\n  Claim page    http://127.0.0.1:{port}\n  Review page   http://127.0.0.1:{port}/review")
    print("  Reviewer key ", application.config["REVIEWER_KEY"])
    print("  Payments     ", payments.from_env().mode, "\n  AI           ", ai.from_env().mode, "\n")
    if os.getenv("BLINK_OPEN"):
        threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{port}"]).start()
    application.run(host="127.0.0.1", port=port)
