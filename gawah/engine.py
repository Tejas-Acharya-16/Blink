"""Gawah: one police case, every shop in it, one sheet.

AI may read a letter or an answer. This file decides, and it is plain rules, so every line on the sheet
can be traced to a record. It never lifts a hold and never blames a shop: it sorts, and the officer decides.

  WITNESS  the sale is proven from records the shop does not control, so the shop can say where the goods went
  STOP     the goods have not left yet, so the parcel can be stopped and the money kept for the victim
  ASK      one thing is missing, so the shop gets one question
  CHECK    two records contradict each other, so the officer should look here first
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .address import clean, group

DAY = 86400
WITNESS, STOP, ASK, CHECK = "WITNESS", "STOP", "ASK", "CHECK"
OK, MISSING, CONFLICT = "ok", "missing", "conflict"

# Limits. Set on the practice cases and then left alone (dev/evaluate.py).
CASE_SHARE = 0.5      # this case is half or more of what the shop took in 30 days
CASE_PAYMENTS = 3     # and it came in three or more payments
OTHER_BUYERS = 3      # a shop needs this many other buyers in 30 days to show ordinary trade
CLOCK_SLACK = 15 * 60  # clocks differ
LEAD_SHOPS = 3        # an address is a lead only when three different shops sent goods there


@dataclass
class Check:
    name: str
    state: str
    fact: str
    source: str       # Gateway, Courier, Shop


@dataclass
class Row:
    shop: str
    group: str
    rupees: int
    payments: list
    checks: list = field(default_factory=list)
    question: str = ""

    @property
    def why(self):
        bad = [c for c in self.checks if c.state == CONFLICT] or [c for c in self.checks if c.state == MISSING]
        return bad[0].fact if bad else (self.checks[-1].fact if self.checks else "")


def check_payment(p, gw, now):
    """Returns (outcome, checks, question) for one disputed payment."""
    out = []
    o = p.get("order")
    if p.get("refund"):
        r = p["refund"]
        if r["to"] == p["payer"]:
            return "RETURNED", [Check("Refund", OK, "The money already went back to the payer", "Gateway")], ""
        out.append(Check("Refund", CONFLICT, "The refund went to someone who did not pay", "Gateway"))
    pos = p.get("pos")
    if pos:
        # A counter sale (petrol pump, kirana, restaurant): goods are handed over at the counter,
        # so there is no parcel to trace. The gateway's own terminal log is the witness: a chip or
        # tap at the shop's POS terminal shows a person was physically there. The shop does not
        # control that log, so it proves the sale the way a courier does for a posted order.
        entry = pos.get("entry")
        if o and o["amount"] != p["amount"]:
            return CHECK, out + [Check("Counter", CONFLICT, "The counter bill is for a different amount than the payment", "Shop")], ""
        if entry == "online":
            return CHECK, out + [Check("Counter", CONFLICT, "Billed as a counter sale, but the gateway logged it as an online, card-not-present payment", "Gateway")], ""
        if not pos.get("terminal"):
            return ASK, out + [Check("Counter", MISSING, "No POS terminal is recorded for this counter sale", "Shop")], \
                "Send the POS terminal slip (terminal ID and time) for this payment."
        word = {"chip": "a chip", "tap": "a tap", "swipe": "a swipe"}.get(entry, "a card-present")
        out.append(Check("Counter", OK, f"The gateway's terminal log shows {word} payment at this shop's own POS terminal, so the buyer was at the counter in person", "Gateway"))
        return "SOLD", out, ""
    if not o:
        return ASK, out + [Check("Order", MISSING, "No order is linked to this payment", "Gateway")], \
            "What did you sell for this payment? Send the bill."
    if o["created"] > p["time"] + CLOCK_SLACK:
        out.append(Check("Order", CONFLICT, "The order was made after the money came in", "Gateway"))
    elif o["amount"] != p["amount"]:
        out.append(Check("Order", CONFLICT, "The order is for a different amount", "Gateway"))
    else:
        out.append(Check("Order", OK, "The order existed before the money and for the same amount", "Gateway"))
    if any(c.state == CONFLICT for c in out):
        return CHECK, out, ""
    awb = p.get("awb")
    if not awb:
        if o.get("open"):
            return STOP, out + [Check("Parcel", MISSING, "The goods have not been sent yet", "Shop")], ""
        return ASK, out + [Check("Parcel", MISSING, "The shop has not given a parcel number", "Shop")], \
            "What is the courier parcel number for this order?"
    c = gw.courier(awb)
    if not c:
        return ASK, out + [Check("Parcel", MISSING, "The courier does not know this parcel number", "Courier")], \
            "The courier cannot find this parcel number. Can you check it and send a photo of the label?"
    if c.get("sender") and c["sender"] != p["shop"]:
        out.append(Check("Parcel", CONFLICT, "The courier says another shop sent this parcel", "Courier"))
    elif c["picked"] + CLOCK_SLACK < p["time"]:
        out.append(Check("Parcel", CONFLICT, "The parcel left before the money came in", "Courier"))
    elif c["pin"] != o["pin"]:
        out.append(Check("Parcel", CONFLICT, "The parcel went to a different PIN code than the order", "Courier"))
    elif not c.get("sender") and c.get("origin") != gw.shop(p["shop"]).get("pickup_pin"):
        out.append(Check("Parcel", MISSING, "The courier picked it up from a PIN code that is not this shop's", "Courier"))
        return ASK, out, "The courier picked this parcel up from another place. Send a photo of the booking receipt."
    else:
        done = c.get("delivered") and c["delivered"] <= now
        out.append(Check("Parcel", OK, "The courier delivered it to the order's PIN code" if done
                         else "The courier has it and is taking it to the order's PIN code", "Courier"))
        return "SENT", out, ""
    return CHECK, out, ""


def check_trade(shop, pays, gw, first):
    """Does the shop have an ordinary business around these payments?"""
    other = [x for x in gw.takings(shop, first - 30 * DAY, first + 1) if x["rrn"] not in {p["rrn"] for p in pays}]
    case = sum(p["amount"] for p in pays)
    share = case / (case + sum(x["amount"] for x in other))
    buyers = len({x["payer"] for x in other})
    # share counts money, so one large order at a small shop is not enough on its own
    if share >= CASE_SHARE and len(pays) >= CASE_PAYMENTS:
        return Check("Trade", CONFLICT, f"{len(pays)} payments from this one case are {share:.0%} of what the shop took in 30 days", "Gateway")
    if buyers < OTHER_BUYERS:
        return Check("Trade", MISSING, f"Only {buyers} other buyer{'' if buyers == 1 else 's'} in 30 days, so there is little trade to compare with", "Gateway")
    return Check("Trade", OK, f"{buyers} other buyers in 30 days", "Gateway")


def check_links(shops, by_shop, gw):
    """What only the whole case can show: shops that look separate but are not."""
    found = {s: [] for s in shops}
    for key, label in (("account", "bank account"), ("phone", "owner phone"), ("device", "device")):
        seen = {}
        for s in shops:
            v = gw.shop(s).get(key)
            if v:
                seen.setdefault(v, []).append(s)
        for same in seen.values():
            if len(same) > 1:
                for s in same:
                    found[s].append(Check("Links", CONFLICT, f"Shares one {label} with {len(same) - 1} other shop{'' if len(same) == 2 else 's'} in this case", "Gateway"))
    for s in shops:
        for p in by_shop[s]:
            users = gw.claims(p["awb"]) if p.get("awb") else []
            if len(users) > 1:
                c = gw.courier(p["awb"]) or {}
                mine = c.get("sender") == s or (not c.get("sender") and c.get("origin") == gw.shop(s).get("pickup_pin"))
                if not mine or sum(u == s for u in users) > 1:
                    found[s].append(Check("Links", CONFLICT, "The same parcel is used as proof for another payment", "Courier"))
                elif not c.get("sender") and sum(gw.shop(u).get("pickup_pin") == c.get("origin") for u in set(users)) > 1:
                    found[s].append(Check("Links", MISSING, "Another shop in the same PIN code claims this parcel, and the courier does not say who sent it", "Courier"))
    doors = group([(s, gw.shop(s)["pickup"], gw.shop(s)["pickup_pin"]) for s in shops if gw.shop(s).get("pickup")], 0.8)
    for same in doors:
        if len(same) > 1:
            for s in same:
                found[s].append(Check("Links", MISSING, f"Parcels are picked up from the same door as {len(same) - 1} other shop{'' if len(same) == 2 else 's'} in this case", "Courier"))
    return found


def sort_case(rrns, gw, now, whole_case=True):
    """rrns: the payment numbers the police listed. Returns the sheet as a dict."""
    by_shop, unknown = {}, []
    for r in dict.fromkeys(rrns):
        p = gw.payment(r)
        if p:
            by_shop.setdefault(p["shop"], []).append(p)
        else:
            unknown.append(r)
    links = check_links(list(by_shop), by_shop, gw) if whole_case else {}
    rows = []
    for s, pays in by_shop.items():
        res = [check_payment(p, gw, now) for p in pays]
        outcomes = {r[0] for r in res}
        checks = [c for r in res for c in r[1]]
        question = next((r[2] for r in res if r[2]), "")
        if outcomes != {"RETURNED"}:
            checks.append(check_trade(s, pays, gw, min(p["time"] for p in pays)))
        checks += links.get(s, [])
        states = {c.state for c in checks if not (c.state == MISSING and c.name == "Parcel" and outcomes <= {STOP, "SENT", "SOLD", "RETURNED"})}
        if CONFLICT in states:
            g = CHECK
        elif STOP in outcomes and ASK not in outcomes:
            g = STOP
        elif MISSING in states or ASK in outcomes:
            g = ASK
            question = question or "You are new or quiet on our records. Send one photo of the goods and the bill for this order."
        else:
            g = WITNESS
        rows.append(Row(s, g, sum(p["amount"] for p in pays), pays, checks, question if g == ASK else ""))
    return {"rows": rows, "leads": leads(rows), "unknown": unknown}


def leads(rows):
    """Doors that several shops sent goods to. Shops under CHECK are left out: their word is what is in doubt."""
    items, info = [], {}
    for r in rows:
        if r.group == CHECK:
            continue
        for p in r.payments:
            o = p.get("order")
            if o and o.get("address"):
                items.append((p["rrn"], o["address"], o["pin"]))
                info[p["rrn"]] = (r.shop, p, o)
    out = []
    for g in group(items):
        shops = {info[k][0] for k in g}
        if len(shops) >= LEAD_SHOPS:
            written = sorted({info[k][2]["address"] for k in g}, key=lambda a: -len(clean(a)))
            out.append({"pin": info[g[0]][2]["pin"], "addresses": written,
                        "names": sorted({info[k][2]["name"] for k in g}), "shops": sorted(shops), "rrns": g,
                        "rupees": sum(info[k][1]["amount"] for k in g)})
    return sorted(out, key=lambda x: -x["rupees"])


def report(result, gw, case_no="", now=None):
    """Render the case as a plain record an officer can file.

    It reads only what sort_case already decided, so it adds nothing to the decision and every
    line traces back to a gateway, courier or shop record. Most urgent first: check, ask, stop, proven."""
    rows = result.get("rows", [])
    titles = {
        CHECK: "CHECK FIRST  (two records disagree)",
        ASK: "ONE QUESTION  (one thing missing)",
        STOP: "STOP AND HOLD  (goods not sent; money can be kept for the victim)",
        WITNESS: "PROVEN  (the sale is shown from records the shop does not control)",
    }
    lines = ["GAWAH  —  CASE RECORD"]
    head = f"Case {case_no}".rstrip()
    if now:
        head += f"      prepared {datetime.fromtimestamp(now, timezone.utc).strftime('%d %b %Y')}"
    lines.append(head)
    lines.append(f"{len(rows)} frozen shops in this case. This sheet only sorts them from records. "
                 "It lifts no hold and blames no one; the officer decides.")
    lines.append("Summary: " + ", ".join(f"{sum(1 for r in rows if r.group == g)} {g.lower()}" for g in (CHECK, ASK, STOP, WITNESS)))
    for g in (CHECK, ASK, STOP, WITNESS):
        grp = sorted((r for r in rows if r.group == g), key=lambda r: -r.rupees)
        if not grp:
            continue
        lines += ["", "== " + titles[g] + " =="]
        for r in grp:
            n = len(r.payments)
            lines.append(f"- {gw.shop(r.shop)['name']}  —  Rs {r.rupees:,}  ({n} payment{'' if n == 1 else 's'})")
            if r.question:
                lines.append(f"    question for the shop: {r.question}")
            seen = {}
            for c in r.checks:                                  # collapse the same check repeated per payment
                seen[(c.state, c.fact, c.source)] = seen.get((c.state, c.fact, c.source), 0) + 1
            for (state, fact, source), k in seen.items():
                lines.append(f"    [{state}] {fact}{f' [x{k}]' if k > 1 else ''} ({source})")
    leads_ = result.get("leads", [])
    if leads_:
        lines += ["", "== SHARED DOORS  (leads to trace, never proof on their own) =="]
        for L in leads_:
            where = L["addresses"][0] if L.get("addresses") else ""
            lines.append(f"- PIN {L['pin']}: {len(L['shops'])} shops sent goods to the same door  —  Rs {L['rupees']:,}"
                         + (f"  —  {where}" if where else ""))
    unknown = result.get("unknown", [])
    if unknown:
        lines += ["", "Numbers in the notice not found in our records: " + ", ".join(unknown)]
    lines += ["", "Every line above traces to one record. Gawah sorts; it does not decide."]
    return "\n".join(lines)
