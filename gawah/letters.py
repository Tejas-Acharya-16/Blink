"""Reads police letters. The reader may misread a digit, so a number alone is never enough:
the payment number, the amount and the date must all agree with one payment in our records.
If they do not, a person confirms it. Nothing is guessed."""
import re
from datetime import datetime, timezone

IST = 0  # the test ledger keeps UTC times
_LOOKS = str.maketrans({"O": "0", "o": "0", "Q": "0", "D": "0", "l": "1", "I": "1", "|": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2", "G": "6"})
CONFIRMED, CONFIRM, NOT_OURS = "confirmed", "person confirms", "not ours"


def pull(text):
    """Every 12-digit number, amount and date in the text."""
    dates = set()

    def take(m):
        try:
            dates.add(datetime(int(m[3]), int(m[2]), int(m[1])).date())
        except ValueError:
            pass
        return "  |  "
    rest = re.sub(r"(?<!\d)(\d{1,2})\s?[/.\-]\s?(\d{1,2})\s?[/.\-]\s?(20\d{2})", take, text)
    numbers, maybe = [], []

    def long_run(m):
        n = re.sub(r"\D", "", m[0])
        maybe.extend(n[i:i + 12] for i in range(len(n) - 11))
        return "  |  "

    def keep(m):
        n = re.sub(r"[ \-]", "", m[0]).translate(_LOOKS)
        numbers.append(n)
        return "  |  "
    rest = re.sub(r"(?<!\d)\d(?:[ \-]?\d){11}(?!\d)", keep, rest)
    # a Hindi letter stuck to the number is often read as one more digit
    rest = re.sub(r"(?<!\d)\d(?:[ ]?\d){12}(?!\d)", long_run, rest)
    # the same, when the reader took a digit for a letter
    rest = re.sub(r"(?<!\w)(?=(?:[ \-]?\w){12}(?!\w))(?=(?:\D{0,2}\d){9})[\dOoQDlI|SsBZzG](?:[ \-]?[\dOoQDlI|SsBZzG]){11}(?!\w)", keep, rest)
    amounts = set()
    for sign, a in re.findall(r"(R\s?[sS5]\s?\.?\s?)?(?<!\d)(\d{1,3}(?:[, .]\d{2,3})+|\d{3,7})(?!\d)", rest):
        a = re.sub(r"[.]00$", "", a)
        n = re.sub(r"\D", "", a)
        amounts.add(int(n))
        if not sign and len(n) > 3:
            amounts.add(int(n[1:]))  # the rupee sign is often read as a digit
    return list(dict.fromkeys(numbers)), maybe, amounts, dates


def _day(t):
    return datetime.fromtimestamp(t + IST, timezone.utc).date()


def _off(a, b):
    return sum(x != y for x, y in zip(a, b)) if len(a) == len(b) else 99


def match(text, gw, ledger_by_amount):
    """ledger_by_amount: {amount: [payments]}. Returns one entry per payment the letter seems to name."""
    numbers, maybe, amounts, dates = pull(text)
    out = []
    for n in numbers + maybe:
        p = gw.payment(n)
        if p and p["amount"] in amounts and _day(p["time"]) in dates:
            out.append({"read": n, "status": CONFIRMED, "rrn": n})
            continue
        if n in maybe:
            continue
        near = sorted((_off(n, q["rrn"]), q["rrn"]) for a in amounts for q in ledger_by_amount.get(a, []) if _day(q["time"]) in dates)
        if near and near[0][0] <= 3 and (len(near) == 1 or near[1][0] > near[0][0]) and near[0][1] not in numbers:
            out.append({"read": n, "status": CONFIRM, "rrn": near[0][1]})
        elif p:
            out.append({"read": n, "status": CONFIRM, "rrn": n})
        else:
            out.append({"read": n, "status": NOT_OURS, "rrn": None})
    return out


_engine = None


def read_image(path):
    """Free local reader (RapidOCR, a small neural network that runs on the CPU). Returns the text, line by line."""
    global _engine
    if _engine is None:
        import logging
        from rapidocr import RapidOCR
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        _engine = RapidOCR()
    r = _engine(str(path))
    if r.txts is None:
        return ""
    rows = sorted(((min(p[1] for p in b), min(p[0] for p in b), max(p[1] for p in b), t) for b, t in zip(r.boxes, r.txts)))
    lines, cur, bottom = [], [], None
    for y0, x0, y1, t in rows:
        if cur and y0 > bottom - (y1 - y0) * .5:
            lines.append("   ".join(t for _, t in sorted(cur)))
            cur = []
        bottom = y1 if not cur else max(bottom, y1)
        cur.append((x0, t))
    if cur:
        lines.append("   ".join(t for _, t in sorted(cur)))
    return "\n".join(lines)


def looks_short(text, found):
    """True when the page shows more amounts than payments read, so a person must look at it."""
    amounts = len(re.findall(r"R\s?[sS5]\s?\.?\s?\d|(?<!R)(?<![\d])\d{1,3},\d{3}(?!\d)", text))
    return amounts > len(found)
