"""Optional AI reader for the police notice.

An LLM reads the notice text (the same OCR text the rules see) and proposes payment
triples: a UTR/RRN number, an amount and a date. Every triple it proposes is then put
through the SAME check in letters.match: the number counts only when its amount and date
agree with one real payment in the gateway's records. So the model can raise recall,
above all on Hindi pages the small OCR reader struggles with, but it can never confirm a
payment on its own and never sees the ledger.

If no API key is set, this returns None and Gawah falls back to the OCR reader alone, so
the app always works with or without it. It is built for Anthropic's API (Razorpay builds
on Claude), and the model and endpoint are overridable by environment variable.
"""
import json
import os
import re
import urllib.request

PROMPT = (
    "You are reading OCR text from an Indian cyber-police payment-freeze notice. The page may be "
    "in English or Hindi and the OCR is noisy. List every payment it names. For each, give the "
    "UTR / RRN (a roughly 12-digit reference number), the amount in whole rupees (drop 'Rs', the "
    "rupee sign, commas and paise), and the date as YYYY-MM-DD. Ignore the victim's bank account "
    "number and any phone number. Reply with ONLY a JSON array like "
    '[{"number":"635114104223","amount":20799,"date":"2026-11-15"}]. No prose.'
)

ENDPOINT = os.environ.get("GAWAH_AI_ENDPOINT", "https://api.anthropic.com/v1/messages")
MODEL = os.environ.get("GAWAH_AI_MODEL", "claude-3-5-haiku-latest")


def read_notice(text):
    """Returns {"numbers": [...], "amounts": [int], "dates": ["YYYY-MM-DD"]} or None.

    None means the reader is off (no key) or the call failed; the caller then uses OCR alone.
    """
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key or not text or not text.strip():
        return None
    body = json.dumps({
        "model": MODEL,
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": PROMPT + "\n\nNOTICE:\n" + text[:6000]}],
    }).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
        txt = "".join(b.get("text", "") for b in data.get("content", []) if isinstance(b, dict))
        m = re.search(r"\[.*\]", txt, re.S)
        rows = json.loads(m.group(0)) if m else []
    except Exception:
        return None  # a reader that is down must never stop the app
    return parse(rows)


def _call(user_content, max_tokens):
    """One call to the model. Returns the text, or None if there is no key or the call fails."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    body = json.dumps({
        "model": MODEL,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": user_content}],
    }).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.load(r)
        return "".join(b.get("text", "") for b in data.get("content", []) if isinstance(b, dict))
    except Exception:
        return None


BRIEF_PROMPT = (
    "You are writing a short briefing for a police officer about the frozen shops in ONE online-fraud case. "
    "Use ONLY the facts in the JSON below. Do not invent names, numbers, shops or conclusions, and do not accuse "
    "beyond what the facts say. Write a 'briefing' of 3 to 4 plain sentences: the scale (money on hold and number "
    "of shops), which shops to check first and the reason given for them, where the goods appear to have gone (the "
    "shared delivery address, if any), and that the officer decides each line and no money is released automatically. "
    "Then, in 'shops', give one short plain sentence for each shop listed under 'check', keyed by its exact name, "
    'saying what contradicts in its record. Return ONLY JSON: {"briefing":"...","shops":{"Name":"..."}}.'
)


def brief(summary):
    """Writes the officer's briefing from the sorted case. Returns {"briefing", "shops"} or None.

    None means the writer is off (no key) or the call failed; the caller then uses brief_fallback."""
    if not os.environ.get("ANTHROPIC_API_KEY") or not summary:
        return None
    txt = _call(BRIEF_PROMPT + "\n\nCASE:\n" + json.dumps(summary)[:6000], 900)
    if not txt:
        return None
    m = re.search(r"\{.*\}", txt, re.S)
    try:
        out = json.loads(m.group(0)) if m else None
    except ValueError:
        return None
    if not isinstance(out, dict) or not out.get("briefing"):
        return None
    shops = out.get("shops") if isinstance(out.get("shops"), dict) else {}
    return {"briefing": str(out["briefing"]).strip(), "shops": {str(k): str(v) for k, v in shops.items()}}


def _inr(n):
    """Indian digit grouping: 248062 -> 2,48,062; 47009 -> 47,009."""
    s = str(int(n))
    if len(s) <= 3:
        return s
    head = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", s[:-3])
    return head + "," + s[-3:]


def brief_fallback(summary):
    """A plain briefing from the same facts, with no model. Always works, so the sheet is never empty."""
    g = summary.get("groups", {})
    money = "\u20b9" + _inr(summary.get("total", 0))
    parts = [f"{summary.get('shops', 0)} shops are frozen in this case, with {money} on hold."]
    if g.get("CHECK"):
        parts.append(f"{g['CHECK']} need checking first, where two records disagree.")
    if g.get("WITNESS"):
        parts.append(f"{g['WITNESS']} are proven sales that can be cleared.")
    leads = summary.get("leads") or []
    if leads:
        parts.append(f"{leads[0]['shops']} shops sent goods to one address (PIN {leads[0]['pin']}) \u2014 a lead to where the goods went.")
    parts.append("The officer decides each line; Gawah releases no money.")
    return " ".join(parts)


def parse(rows):
    """Pulls numbers, amounts and dates out of the model's rows. Kept apart so it can be tested."""
    nums, amts, dates = [], [], []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        n = re.sub(r"\D", "", str(row.get("number", "")))
        if n:
            nums.append(n)
        a = row.get("amount")
        if a is not None:
            digits = re.sub(r"\D", "", str(a))
            if digits:
                amts.append(int(digits))
        d = str(row.get("date", ""))[:10]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            dates.append(d)
    return {"numbers": nums, "amounts": amts, "dates": dates} if nums else None
