import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from app import app
from gawah import engine as E, letters as L, razorpay
from gawah.address import same_door
from gawah.records import Records

ROOT = Path(__file__).parent
DAY = 86400


def world(**k):
    """One ordinary shop with one proven sale. Each test breaks one thing."""
    now = 100 * DAY
    p = {"rrn": "600000000001", "shop": "A", "amount": 500, "time": 95 * DAY, "payer": "x", "awb": "PX1",
         "order": {"id": "o1", "created": 95 * DAY - 60, "amount": 500, "pin": "560001", "address": "H.No 1, Gali 2, Rose Nagar", "name": "N", "open": False}}
    d = {"now": now, "case_no": "3", "payments": [p], "shops": {"A": {"name": "A", "account": "a", "phone": "1", "device": "d", "pickup": "H.No 9, Gali 9, Lake Colony", "pickup_pin": "400001"}},
         "couriers": {"PX1": {"sender": "A", "picked": 96 * DAY, "delivered": 98 * DAY, "pin": "560001", "origin": "400001"}},
         "other_sales": {"A": [{"rrn": f"s{i}", "amount": 400, "time": (80 + i) * DAY, "payer": f"b{i}"} for i in range(5)]}}
    d.update(k)
    return d, p


def result(d):
    r = Records(d)
    return {x.shop: x for x in E.sort_case(list(r.pay), r, r.now)["rows"]}


def test_proven_sale_is_a_witness():
    assert result(world()[0])["A"].group == E.WITNESS


@pytest.mark.parametrize("change,want", [
    (lambda d, p: p.pop("awb"), E.ASK),
    (lambda d, p: p.update(awb="PX999"), E.ASK),
    (lambda d, p: p.update(order=None), E.ASK),
    (lambda d, p: (p.pop("awb"), p["order"].update(open=True)), E.STOP),
    (lambda d, p: p["order"].update(created=p["time"] + DAY), E.CHECK),
    (lambda d, p: p["order"].update(amount=499), E.CHECK),
    (lambda d, p: d["couriers"]["PX1"].update(sender="B"), E.CHECK),
    (lambda d, p: d["couriers"]["PX1"].update(pin="110001"), E.CHECK),
    (lambda d, p: d["couriers"]["PX1"].update(picked=p["time"] - DAY), E.CHECK),
    (lambda d, p: p.update(refund={"to": "someone else"}), E.CHECK),
    (lambda d, p: p.update(refund={"to": "x"}), E.WITNESS),
    (lambda d, p: d["other_sales"].clear(), E.ASK),
])
def test_one_broken_thing(change, want):
    d, p = world()
    change(d, p)
    assert result(d)["A"].group == want


def counter(entry="chip", terminal="TID1", **order_change):
    """A counter sale: card-present at the shop's own terminal, no parcel, no courier."""
    d, p = world()
    p.pop("awb")
    d["couriers"].clear()
    p["pos"] = {"terminal": terminal, "entry": entry}
    if order_change:
        p["order"].update(**order_change)
    return d


def test_sort_endpoint_survives_malformed_input():
    import app as appmod
    c = appmod.app.test_client()
    for body in [{"tricks": "nope", "replies": 123}, {"tricks": [{}, 42, ["x"]]},
                 {"replies": {"shop": ["x"]}}, {}, None]:
        r = c.post("/api/sort", json=body)
        assert r.status_code == 200, (body, r.status_code)
        assert r.get_json()["rows"]


def test_report_reads_as_a_filed_record():
    d, _, _ = two_shops()
    rec = Records(d)
    s = E.sort_case(list(rec.pay), rec, rec.now)
    rep = E.report(s, rec, case_no="FIR-7/2026", now=rec.now)
    assert "CASE RECORD" in rep and "FIR-7/2026" in rep
    assert "lifts no hold" in rep
    for r in s["rows"]:                                   # every shop in the case is on the record
        assert rec.shop(r.shop)["name"] in rep
    assert any(src in rep for src in ("(Gateway)", "(Courier)", "(Shop)"))   # and it is traceable


def test_counter_sale_card_present_is_a_witness():
    assert result(counter())["A"].group == E.WITNESS


@pytest.mark.parametrize("entry,terminal,order_change,want", [
    ("chip", "TID1", {}, E.WITNESS),
    ("tap", "TID1", {}, E.WITNESS),
    ("swipe", "TID1", {}, E.WITNESS),
    ("online", "TID1", {}, E.CHECK),            # the gateway logged it as card-not-present
    ("chip", None, {}, E.ASK),                  # no terminal on the gateway's record
    ("chip", "TID1", {"amount": 499}, E.CHECK),  # the counter bill is for a different amount
])
def test_counter_sale(entry, terminal, order_change, want):
    assert result(counter(entry, terminal, **order_change))["A"].group == want


def test_ai_candidate_still_needs_amount_and_date_to_agree():
    # the OCR text is empty; the AI alone proposes the real payment's number, amount and date
    d, p = world()
    rec = Records(d)
    day = L._day(p["time"]).isoformat()
    good = {"numbers": ["600000000001"], "amounts": [500], "dates": [day]}
    got = L.match("", rec, rec.by_amount(), good)
    assert any(g["status"] == L.CONFIRMED and g["rrn"] == "600000000001" and g["by"] == "ai" for g in got)


def test_ai_cannot_confirm_a_payment_that_is_not_ours():
    d, p = world()
    rec = Records(d)
    day = L._day(p["time"]).isoformat()
    bad = {"numbers": ["999999999999"], "amounts": [500], "dates": [day]}
    got = L.match("", rec, rec.by_amount(), bad)
    assert all(g["rrn"] != "999999999999" for g in got)              # never becomes a real reference
    assert not any(g["status"] == L.CONFIRMED for g in got)          # and nothing is confirmed off a made-up number


def test_ai_reader_is_off_without_a_key(monkeypatch):
    from gawah import brain
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert brain.read_notice("Notice: UTR 635114104223 Rs. 20,799 on 15/11/2026") is None


def test_ai_briefing_is_off_without_a_key(monkeypatch):
    from gawah import brain
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert brain.brief({"total": 100, "shops": 3, "groups": {"CHECK": 1}}) is None


def test_briefing_fallback_always_writes_from_the_facts():
    from gawah import brain
    text = brain.brief_fallback({"total": 248062, "shops": 27, "groups": {"CHECK": 4, "WITNESS": 12},
                                 "leads": [{"pin": "509572", "shops": 7, "rupees": 47009, "address": "x"}]})
    assert "27 shops" in text and "\u20b92,48,062" in text  # Indian digit grouping
    assert "4 need checking" in text and "509572" in text and "releases no money" in text


def test_ai_parse_pulls_triples_and_ignores_junk():
    from gawah import brain
    rows = [{"number": "6351 1410 4223", "amount": "Rs. 20,799/-", "date": "2026-11-15"},
            {"number": "", "amount": 10}, "garbage", {"number": "abc"}]
    got = brain.parse(rows)
    assert got["numbers"] == ["635114104223"]
    assert 20799 in got["amounts"]
    assert got["dates"] == ["2026-11-15"]
    assert brain.parse([]) is None
    assert brain.parse([{"amount": 5}]) is None   # no number -> nothing the checker can use


def two_shops(**extra):
    d, p = world()
    q = json.loads(json.dumps(p))
    q.update(rrn="600000000002", shop="B", awb="PX2")
    d["payments"].append(q)
    d["shops"]["B"] = {"name": "B", "account": "b", "phone": "2", "device": "e", "pickup": "H.No 77, Gali 3, Hill Vihar", "pickup_pin": "400002", **extra}
    d["couriers"]["PX2"] = dict(d["couriers"]["PX1"], sender="B", origin="400002")
    d["other_sales"]["B"] = [dict(x, rrn="t" + x["rrn"]) for x in d["other_sales"]["A"]]
    return d, p, q


def test_two_honest_shops_are_fine_together():
    r = result(two_shops()[0])
    assert r["A"].group == r["B"].group == E.WITNESS


@pytest.mark.parametrize("key,value", [("account", "a"), ("phone", "1"), ("device", "d")])
def test_shared_owner_only_shows_in_the_whole_case(key, value):
    d, *_ = two_shops(**{key: value})
    assert result(d)["B"].group == E.CHECK
    r = Records(d)
    alone = {x.shop: x.group for x in E.sort_case(list(r.pay), r, r.now, whole_case=False)["rows"]}
    assert alone["B"] == E.WITNESS


def test_borrowed_parcel_does_not_hurt_the_real_sender():
    d, p, q = two_shops()
    q["awb"] = "PX1"
    d["couriers"]["PX1"]["sender"] = None
    r = result(d)
    assert (r["A"].group, r["B"].group) == (E.WITNESS, E.CHECK)
    d["shops"]["B"]["pickup_pin"] = "400001"  # a thief from the same PIN code: nobody can tell, so both are asked
    r = result(d)
    assert (r["A"].group, r["B"].group) == (E.ASK, E.ASK)


def test_same_door():
    a = ("H.No 12, Gali No 4, Shaheen Nagar", "110025")
    assert same_door(a, ("House 12 street 4 shahin ngr", "110025"))
    assert not same_door(a, ("House 14 street 4 shahin ngr", "110025"))
    assert not same_door(a, ("H.No 12, Gali No 4, Shaheen Nagar", "110026"))


def test_a_number_alone_never_matches():
    d, p = world()
    p["time"] = 1766000000  # 17 Dec 2025
    r = Records(d)
    by = r.by_amount()
    good = "UTR 600000000001 Rs. 500/- 17/12/2025"
    assert L.match(good, r, by)[0]["status"] == L.CONFIRMED
    for bad in ("UTR 600000000001 Rs. 900/- 17/12/2025", "UTR 600000000001 Rs. 500/- 18/12/2025", "UTR 600000000071 Rs. 500/- 17/12/2025"):
        assert L.match(bad, r, by)[0]["status"] == L.CONFIRM, bad
    assert L.match("Account 712345678901", r, by)[0]["status"] == L.NOT_OURS
    glued = "17-12-20253600000000001Rs. 500/-"  # what the reader returns for a Hindi line
    assert [f["status"] for f in L.match(glued, r, by)] == [L.CONFIRMED]


def test_demo_letters_name_every_payment():
    case = json.loads((ROOT / "data/case.json").read_text(encoding="utf-8"))
    r = Records(case)
    said = json.loads((ROOT / "data/readings.json").read_text(encoding="utf-8"))
    got = {f["rrn"] for t in said.values() for f in L.match(t, r, r.by_amount()) if f["status"] == L.CONFIRMED}
    assert got == set(r.pay)


def test_tricks_and_reply_through_the_app():
    c = app.test_client()
    base = c.post("/api/sort", json={}).get_json()
    for trick, want in (("bill", E.ASK), ("borrow", E.CHECK), ("twin", E.CHECK), ("patient", E.WITNESS)):
        rows = c.post("/api/sort", json={"tricks": [trick]}).get_json()["rows"]
        assert {r["group"] for r in rows if r["fake"]} == {want}, trick
        assert [r["group"] for r in rows if not r["fake"]] == [r["group"] for r in base["rows"]], "an added shop must not change the others"
    typo = next(r for r in base["rows"] if r["reply"])
    after = c.post("/api/sort", json={"replies": {typo["id"]: f"sorry sahi number {typo['reply']} hai"}}).get_json()["rows"]
    assert next(r for r in after if r["id"] == typo["id"])["group"] == E.WITNESS
    assert c.post("/api/sort", json={"tricks": ["nope", 5], "replies": {"S01": None}}).status_code == 200
    assert c.get("/letters/case.json").status_code == 404


def test_razorpay_lookup_and_live_keys_refused():
    seen = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            skip = int(self.path.split("skip=")[1])
            items = [{"id": f"pay_{skip+i}", "order_id": "order_1", "amount": 50000, "created_at": 1, "status": "captured", "acquirer_data": {"rrn": f"{skip+i:012d}"}} for i in range(100 if skip == 0 else 3)]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"items": items}).encode())

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    got = razorpay.payments(0, 9, "rzp_test_x", "y", api=f"http://127.0.0.1:{s.server_port}")
    s.shutdown()
    assert len(got) == 103 and len(seen) == 2 and got["000000000002"]["amount"] == 500
    with pytest.raises(razorpay.NotTestKey):
        razorpay.payments(0, 9, "rzp_live_x", "y")
