"""How often is a payment read correctly, and does a misread number ever point at the wrong shop?"""
import json
import random
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
import make_letters as M  # noqa: E402
import world  # noqa: E402
from gawah import letters as L  # noqa: E402


def tesseract(path):
    import pytesseract
    return pytesseract.image_to_string(cv2.imread(str(path)), lang="eng", config="--psm 6")


def main(n, seed):
    orders, pins = world.load()
    gw = world.Gateway(orders, pins)
    gw.finish()
    by_amount = {}
    for p in gw.pay.values():
        by_amount.setdefault(p["amount"], []).append(p)
    pool = [p for p in gw.pay.values() if p["time"] > 1517443200]
    r = random.Random(seed)
    jobs, truth = [], []
    for i in range(n):
        level, hindi, table = i % 3, (i // 3) % 2, (i // 6) % 2
        ours = r.sample(pool, r.randint(1, 5))
        other = [dict(p, rrn=str(int(p["rrn"]) + r.randint(10**6, 10**7))) for p in r.sample(pool, r.random() < .3)]  # paid through another gateway
        pays = ours + other
        r.shuffle(pays)
        jobs.append((M.html(r, pays, f"3{r.randint(10**12, 10**13 - 1)}", hindi, table), level, r))
        truth.append(({p["rrn"] for p in ours}, level, hindi))
    d = Path("/tmp/letters")
    d.mkdir(exist_ok=True)
    for i, im in enumerate(M.draw(jobs)):
        cv2.imwrite(str(d / f"{i}.png"), im)
    out = {}
    for name, f in (("Tesseract", tesseract), ("RapidOCR", L.read_image)):
        t0, s = time.time(), {}
        for i, (want, level, hindi) in enumerate(truth):
            saved = d / f"{i}.{name}.txt"
            text = saved.read_text() if "--reuse" in sys.argv else f(d / f"{i}.png")
            saved.write_text(text)
            got = L.match(text, gw, by_amount)
            sure = {g["rrn"] for g in got if g["status"] == L.CONFIRMED}
            ask = {g["rrn"] for g in got if g["status"] == L.CONFIRM}
            raw = {g["read"] for g in got if gw.payment(g["read"])}  # what you get if you trust the number alone
            for key in ("all", ("clean", "scan", "photo")[level], "Hindi" if hindi else "English"):
                k = s.setdefault(key, dict(payments=0, confirmed=0, person=0, missed=0, wrong_confirmed=0, wrong_suggested=0, wrong_if_number_alone=0))
                k["payments"] += len(want)
                k["confirmed"] += len(sure & want)
                k["person"] += len((ask & want) - sure)
                k["missed"] += len(want - sure - ask)
                k["wrong_confirmed"] += len(sure - want)
                k["wrong_suggested"] += len(ask - want)
                k["wrong_if_number_alone"] += len(raw - want)
        out[name] = s
        print(f"\n{name}  ({(time.time()-t0)/n:.1f}s a page)")
        for k, v in s.items():
            print(f"  {k:8s} {v}")
    return out


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    res = main(n, 2026 if "--save" in sys.argv else 77)  # the saved run uses letters nobody tuned on
    if "--save" in sys.argv:
        (Path(__file__).parent / "letters_results.json").write_text(json.dumps({"letters": n, "readers": res}, indent=1))
