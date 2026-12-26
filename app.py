"""Gawah demo server. Runs on your computer; nothing leaves it."""
import json
import os
import re
import threading
import webbrowser
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

from gawah import brain, engine, letters
from gawah.records import Records
from gawah.tricks import TRICKS, add

ROOT = Path(__file__).parent


def _load_env():
    """Read a .env file next to app.py (KEY=value lines) so the AI reader can be turned on
    by dropping ANTHROPIC_API_KEY in one file, with no shell set-up. The .env is gitignored."""
    f = ROOT / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
app = Flask(__name__, static_folder=str(ROOT / "static"), static_url_path="/static")
CASE = json.loads((ROOT / "data/case.json").read_text(encoding="utf-8"))
SAVED = json.loads((ROOT / "data/readings.json").read_text(encoding="utf-8"))
LETTERS = sorted((ROOT / "data").glob("letter*.jpg"), key=lambda p: int(re.sub(r"\D", "", p.stem)))
_reading = threading.Lock()


@app.get("/")
def home():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/letters/<name>")
def letter(name):
    if name not in SAVED:
        return "No such letter", 404
    return send_from_directory(ROOT / "data", name)


@app.get("/api/case")
def case():
    return jsonify(case_no=CASE["case_no"], now=CASE["now"], letters=[p.name for p in LETTERS], shops=len(CASE["shops"]), payments=len(CASE["payments"]),
                   rupees=sum(p["amount"] for p in CASE["payments"]), tricks=[{"id": k, "label": v[0], "note": v[1]} for k, v in TRICKS.items()])


@app.post("/api/read/<name>")
def read(name):
    if name not in SAVED:
        return jsonify(error="No such letter"), 404
    how, text = "saved", SAVED[name]
    if request.args.get("live"):
        try:
            with _reading:
                text, how = letters.read_image(ROOT / "data" / name), "live"
        except Exception as e:  # the reader is optional: the saved reading still works
            how = f"saved, because the reader did not start ({type(e).__name__})"
    rec = Records(CASE)
    extra = brain.read_notice(text)  # AI reader; None when no key is set, so OCR alone is used
    found = letters.match(text, rec, rec.by_amount(), extra)
    for f in found:
        p = rec.payment(f["rrn"]) if f["rrn"] else None
        f.update(amount=p and p["amount"], shop=p and rec.shop(p["shop"])["name"])
    return jsonify(how=how, found=found, short=letters.looks_short(text, found), ai=bool(extra))


@app.post("/api/sort")
def sort():
    body = request.get_json(silent=True) or {}
    data = json.loads(json.dumps(CASE))
    tricks = body.get("tricks")
    for n, trick in enumerate((tricks if isinstance(tricks, list) else [])[:6]):
        if isinstance(trick, str) and trick in TRICKS:
            add(data, trick, n)
    replies = body.get("replies")
    for shop, text in (replies if isinstance(replies, dict) else {}).items():
        found = re.search(r"PX[\s-]?(\d{10})", str(text)[:500], re.I)
        for p in data["payments"]:
            if found and p["shop"] == shop and p.get("order"):
                p["awb"] = "PX" + found[1]
    rec = Records(data)
    s = engine.sort_case(list(rec.pay), rec, rec.now)
    rows = []
    for r in s["rows"]:
        sh = rec.shop(r.shop)
        rows.append({"id": r.shop, "name": sh["name"], "fake": sh.get("fake", ""), "group": r.group, "rupees": r.rupees, "why": r.why, "question": r.question,
                     "checks": [c.__dict__ for c in r.checks], "reply": next((p["right_awb"] for p in r.payments if p.get("right_awb")), ""),
                     "payments": [{"rrn": p["rrn"], "amount": p["amount"], "time": p["time"], "awb": p.get("awb", ""), "order": p["order"] and {k: p["order"][k] for k in ("id", "name", "pin", "address")}} for p in r.payments]})
    return jsonify(rows=rows, leads=s["leads"], record=engine.report(s, rec, case_no=CASE.get("case_no", ""), now=rec.now))


@app.get("/download/sheet")
def download_sheet():
    rec = Records(json.loads(json.dumps(CASE)))
    s = engine.sort_case(list(rec.pay), rec, rec.now)
    text = engine.report(s, rec, case_no=CASE.get("case_no", ""), now=rec.now)
    return Response(text, mimetype="text/plain",
                    headers={"Content-Disposition": "attachment; filename=gawah-case-record.txt"})


@app.post("/api/brief")
def brief():
    rec = Records(CASE)
    s = engine.sort_case(list(rec.pay), rec, rec.now)
    rows = s["rows"]
    summary = {
        "total": sum(r.rupees for r in rows),
        "shops": len(rows),
        "groups": {g: sum(1 for r in rows if r.group == g) for g in ("CHECK", "ASK", "STOP", "WITNESS")},
        "check": [{"name": rec.shop(r.shop)["name"], "why": r.why, "rupees": r.rupees} for r in rows if r.group == "CHECK"],
        "leads": [{"pin": L["pin"], "shops": len(L["shops"]), "rupees": L["rupees"],
                   "address": (L["addresses"][0] if L.get("addresses") else "")} for L in s["leads"]],
    }
    ai = brain.brief(summary)
    return jsonify(ai=bool(ai),
                   briefing=ai["briefing"] if ai else brain.brief_fallback(summary),
                   shops=ai["shops"] if ai else {})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    if os.environ.get("GAWAH_OPEN"):
        threading.Timer(1.2, webbrowser.open, [f"http://127.0.0.1:{port}/"]).start()
    app.run("127.0.0.1", port, threaded=True)
