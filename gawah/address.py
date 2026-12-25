"""Are two hand-typed addresses the same door? Used only to point the officer at a place, never to blame a shop."""
import re

WORDS = {"no": "", "number": "", "house": "h", "hno": "h", "flat": "h", "door": "h", "plot": "h", "street": "st",
         "gali": "st", "galli": "st", "lane": "st", "road": "rd", "marg": "rd", "nagar": "ngr", "colony": "cly",
         "block": "blk", "near": "nr", "opposite": "opp", "opp": "opp", "floor": "fl", "sector": "sec", "phase": "ph",
         "extension": "extn", "extn": "extn", "cross": "crs", "main": "mn", "apartment": "apt", "apartments": "apt"}


def clean(text):
    t = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", text.lower())
    t = re.sub(r"(?<=\d)(?=[a-z])|(?<=[a-z])(?=\d)", " ", re.sub(r"[^a-z0-9]+", " ", t))
    return [w for w in (WORDS.get(w, w) for w in t.split()) if w]


def _grams(words):
    s = " ".join(sorted(w for w in words if not w.isdigit()))
    return {s[i:i + 3] for i in range(len(s) - 2)} or {s}


def same_door(a, b, limit=0.5):
    """a and b are (text, pin). The PIN and the first number must agree; the words may be spelled differently."""
    if a[1] != b[1]:
        return False
    x, y = clean(a[0]), clean(b[0])
    nx, ny = [w for w in x if w.isdigit()], [w for w in y if w.isdigit()]
    if nx and ny and nx[0] != ny[0] and not (set(nx) == set(ny)):
        return False
    gx, gy = _grams(x), _grams(y)
    return len(gx & gy) / max(1, min(len(gx), len(gy))) >= limit


def group(items, limit=0.5):
    """items: list of (key, text, pin). Returns groups of keys that share a door."""
    parent = {i: i for i in range(len(items))}

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    by_pin = {}
    for i, (_, _, pin) in enumerate(items):
        by_pin.setdefault(pin, []).append(i)
    for ids in by_pin.values():
        for n, i in enumerate(ids):
            for j in ids[:n]:
                if root(i) != root(j) and same_door(items[i][1:], items[j][1:], limit):
                    parent[root(i)] = root(j)
    out = {}
    for i in range(len(items)):
        out.setdefault(root(i), []).append(items[i][0])
    return list(out.values())
