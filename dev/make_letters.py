"""Draws sample police letters in English and Hindi, then spoils them like a scan or a phone photo.
The station and officers are invented and every page says SAMPLE."""
import base64
import io
import random
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

FONTS = Path("/tmp/fnt")
CSS = """body{margin:0;width:1000px;background:#fff;font:20px/1.55 'Liberation Serif','FreeSerif',serif;color:#111}
.p{padding:60px 70px 40px}h1{font-size:25px;text-align:center;margin:0}h2{font-size:18px;font-weight:400;text-align:center;margin:2px 0 26px}
table{border-collapse:collapse;width:100%;margin:16px 0}td,th{border:1px solid #222;padding:7px 9px;text-align:left;font-weight:400}th{font-weight:700}
.r{display:flex;justify-content:space-between}.s{margin-top:46px;text-align:right}.foot{margin-top:26px;border-top:1px solid #888;font:15px sans-serif;text-align:center;color:#444}
.st{position:absolute;right:230px;width:150px;height:150px;border:4px double #3b3f9e;border-radius:50%;color:#3b3f9e;font:700 15px/1.3 sans-serif;display:flex;align-items:center;justify-content:center;text-align:center;opacity:.62;transform:rotate(-14deg)}"""


def money(r, a):
    return r.choice([f"Rs. {a:,}/-", f"₹{a:,}", f"Rs {a:,}.00", f"Rs. {a}/-"])


def rrn(r, n):
    return n if r.random() < .75 else f"{n[:4]} {n[4:8]} {n[8:]}"


def html(r, pays, ack, hindi, table):
    d = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime(r.choice(["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"]))
    today = d(max(p["time"] for p in pays) + 2 * 86400)
    acc = str(r.randint(10**11, 10**12 - 1))  # another 12-digit number, there to confuse the reader
    mob = f"9{r.randint(10**8, 10**9-1)}"
    if hindi:
        head = "<h1>साइबर पुलिस थाना, रामपुर कलां (नमूना)</h1><h2>नोटिस, धारा 94 / 106 BNSS</h2>"
        intro = f"<p>सेवा में, नोडल अधिकारी, भुगतान गेटवे।</p><p>शिकायत संख्या {ack} के अनुसार पीड़ित के साथ ऑनलाइन ठगी हुई है। पीड़ित का खाता संख्या {acc} है। जांच में नीचे दिए गए भुगतान आपके गेटवे से होकर गए हैं।</p>"
        th = "<tr><th>क्र.</th><th>यूटीआर / आरआरएन</th><th>राशि</th><th>दिनांक</th></tr>"
        prose = lambda p: f"दिनांक {d(p['time'])} को यूटीआर {rrn(r, p['rrn'])} से {money(r, p['amount'])} का भुगतान हुआ।"
        end = "<p>कृपया केवल विवादित राशि को रोकें और ऑर्डर, डिलीवरी तथा प्राप्तकर्ता का विवरण 7 दिन में भेजें।</p>"
        sign = f"जांच अधिकारी<br>उप निरीक्षक ए. कुमार<br>मो. {mob}"
        stamp = "साइबर थाना<br>नमूना"
    else:
        head = "<h1>CYBER POLICE STATION, RAMPUR KALAN (SAMPLE)</h1><h2>Notice under Section 94 / 106 BNSS</h2>"
        intro = f"<p>To, The Nodal Officer, Payment Gateway.</p><p>As per complaint no. {ack} the victim was cheated online. The victim's account number is {acc}. During the enquiry the following payments were found to have passed through your gateway.</p>"
        th = "<tr><th>S.No</th><th>UTR / RRN</th><th>Amount</th><th>Date</th></tr>"
        prose = lambda p: f"On {d(p['time'])} an amount of {money(r, p['amount'])} was paid vide UTR {rrn(r, p['rrn'])}."
        end = "<p>Kindly put only the disputed amount on hold and send the order, delivery and recipient details within 7 days.</p>"
        sign = f"Investigating Officer<br>SI A. Kumar<br>Mob. {mob}"
        stamp = "CYBER P.S.<br>SAMPLE"
    body = f"<table>{th}{''.join(f'<tr><td>{i+1}</td><td>{rrn(r, p['rrn'])}</td><td>{money(r, p['amount'])}</td><td>{d(p['time'])}</td></tr>' for i, p in enumerate(pays))}</table>" if table \
        else "".join(f"<p>{prose(p)}</p>" for p in pays)
    return f"<meta charset=utf-8><style>{CSS}</style><div class=p>{head}<div class=r><span>Ref: CPS/{r.randint(100,999)}/2018</span><span>{today}</span></div>{intro}{body}{end}<div class=st>{stamp}</div><div class=s>{sign}</div><div class=foot>SAMPLE made for testing. Not a real notice.</div></div>"


def spoil(img, level, r):
    """0 clean PDF, 1 office scan, 2 phone photo of a fax."""
    if level == 0:
        return img
    n = np.random.default_rng(r.getrandbits(32))
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), r.uniform(-1.2, 1.2) * level, 1)
    img = cv2.warpAffine(img, m, (w, h), borderValue=(235, 235, 235))
    k = {1: .72, 2: .55}[level]
    img = cv2.resize(cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), (w, h), interpolation=cv2.INTER_LINEAR)
    if level == 2:
        q = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        z = q + n.uniform(-22, 22, (4, 2)).astype("f")
        img = cv2.warpPerspective(img, cv2.getPerspectiveTransform(q, z), (w, h), borderValue=(200, 200, 200))
        shade = np.linspace(r.uniform(.6, .85), 1, w)[None, :, None]
        img = (img * shade).astype("uint8")
        img = cv2.GaussianBlur(img, (0, 0), .9)
        for _ in range(3):
            y = r.randrange(h)
            img[y:y + 1] = 160
    img = np.clip(img + n.normal(0, 7 * level, img.shape), 0, 255).astype("uint8")
    return cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70 - 20 * level])[1], 1)


def draw(jobs):
    """jobs: list of (html, level, random). Returns images."""
    from playwright.sync_api import sync_playwright
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1000, "height": 900}, device_scale_factor=1.5)
        for h, level, r in jobs:
            pg.set_content(h)
            raw = pg.screenshot(full_page=True)
            out.append(spoil(cv2.imdecode(np.frombuffer(raw, "u1"), 1), level, r))
        b.close()
    return out
