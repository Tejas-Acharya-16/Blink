# Blink

**For small online sellers: which "it arrived damaged" claims to refund at once, and which a person should see.**

![Two claims as Blink sees them: one refunded at once, one sent to a person](docs/first-screen.jpg)

The buyer takes two photos and marks the damage. Blink lines the photos up using the area around the mark. Real damage stays
the same. Damage faked separately in each photo changes.

**The rule: Blink never refuses a buyer, and no AI answer can release money.** Photo checks can be fooled, so they only decide
who is paid fast. The loss is capped by one short file, [`policy.py`](policy.py): automatic refunds stop at ₹500, once per
customer in 30 days. Everything else waits for a person.

Razorpay AI Buildathon, Track 02 (AI Risk Manager). Defence only. One class of loss: refunds paid on faked damage photos.

## Try it
- **Windows:** double-click `run.bat`. **Mac or Linux:** `pip install -r requirements.txt`, then `python app.py`.
- Open http://127.0.0.1:8000 and press **Take the 90-second tour**. It presses the real buttons, including an attack that
  fools the photo check and a moment when Razorpay is down.
- No keys are needed. Without them it is a dry run and no money moves. A recorded run is in [`static/demo.mp4`](static/demo.mp4).
- Razorpay test mode and the AI reader: copy `.env.example` to `.env` and fill it in. Live Razorpay keys are refused.

## How it works
```mermaid
flowchart LR
  subgraph looks["Looks at the photos (can be fooled)"]
    B["Do the two photos agree?<br/>blink.py"]
    C["Photo used before?<br/>gate.py"]
    D["Optional AI reader:<br/>is the damage there?<br/>reader.py"]
  end
  A["Buyer: two photos,<br/>box on the damage"] --> looks
  looks -- "can only add a reason to wait" --> P{"Money rule<br/>plain code, no AI<br/>policy.py"}
  P -- all clear --> R["Razorpay refund<br/>payments.py"]
  P -- anything else --> H["A person approves<br/>or rejects"]
  H -- approves --> R
  looks -- "cannot compare: retake, twice at most" --> A
```
The server (`app.py`) and the public demo run the same Python files. In the demo they run inside the visitor's browser, so no
photo is uploaded.

## Results
Measured on real camera photos from two public research sets, with the limits fixed first. **The edits were made by code, not by
an AI photo editor, and the scenes are walls, buildings and a magazine, not products.**

| Test | Edited photos that got past the check | Honest pairs passed at once |
| --- | --- | --- |
| 40 pairs, the second photo gets harder each time | **0 of 360** | 57 of 120 |
| The same photos, all re-saved like a screenshot | **2 of 360** | 56 of 120 |
| 14 pairs taken far apart (skylines, a tower, a magazine edge-on) | **0 of 234** | 8 of 78 |
| One marked photo, tilted and sent as both (simulated) | **24 of 24** | |

- **Precision and recall**, counting every claim that is not passed at once, on the first and third rows together: recall
  594/594, precision 594/727. Counting only "the photos disagree": recall 195/594, precision 195/200. It says "can't tell" far
  more often than it accuses.
- **Cost of a false alarm:** 133 of 198 honest pairs were not passed at once. In the app that buyer is asked to retake photo 2,
  twice at most, and then a person looks. Nobody is refused. How much the retake helps has not been measured.
- **The last row is the known gap.** For a flat item, geometry cannot tell a second view from a tilted copy. The ₹500 limit and
  the once-per-customer rule exist because of it.
- Several boxes share each photo pair, so read this as 54 pairs, not 594 separate tests.

Raw output: [`dev/results.txt`](dev/results.txt). Repeat it: `pip install -r requirements-dev.txt`, then
`python dev/realphotos.py`, `python dev/realphotos.py --resave`, `python dev/realphotos.py homogr`, `python dev/reuse_test.py`.

## Why now
On FraudBench, a public benchmark of AI-faked refund photos, vision chatbots caught about 23% of faked damage on average and
people about 58% ([paper, v2](https://arxiv.org/html/2605.08820v2), read 24 Dec 2026). Not measured by us.

## What else is out there
Read on 24 Dec 2026. Prices are from each product's own page.

| | Price | How it checks | Accuracy it publishes |
| --- | --- | --- | --- |
| [Verilo](https://verilo.app/) | $29 a month for 50 checks | Guided live capture | None on the page |
| [pruvana](https://pruvana.com/) | Free for 25 claims, $49 a month for 500 | Live photo and six checks | None on the page |
| [ClaimCam](https://claimcam.link/) | Free for 5 claims, $19 a month for 50 | Live photo and an AI check | None on the page |
| [HumanMeter](https://humanmeter.app/claims/) | $49 a month for 100 photos | Looks for AI traces in a photo | Own test: 10 of 10 fakes caught, 2 of 10 after a screenshot |
| **Blink** | Proposed: free for 25 claims, then ₹299 a month | Do two photos agree, plus a money rule in code | The table above, including what fails |

Where they are ahead: finished products, shop integrations, live capture. Where Blink differs: it does not look for AI traces, it
shows the seller the evidence instead of a score, it caps the loss when the check fails, and it refunds through Razorpay.
Comparing two views to expose an edit is known research, not our invention.

## Who pays, and the next three steps
The seller pays. The price is a proposal and no seller has been asked yet. The photo check runs on an ordinary computer with no
fee per claim.

1. **Three sellers, two weeks, Blink only suggests.** Proves the false-alarm rate on real claims.
2. **Ten sellers with the ₹500 automatic refund on.** Proves time saved against money lost.
3. **A button beside Refund in the Razorpay dashboard.** Proves whether sellers use it without being asked.

## What it keeps
Photos stay on the shop's own computer. Phone numbers and emails are stored only as scrambled codes, enough to spot a repeat
claim. If the AI reader is switched on, each claim's photos and message are also sent to that AI service.

## Tests
`python -m unittest -v`: 22 tests. Who is paid at once, retakes, paying exactly once when Razorpay is down or slow, a restart in the
middle of a refund, private claim links, and an AI reader that misbehaves.

## Files
| File | Job |
| --- | --- |
| `blink.py` | Lines the photos up, then asks what changed inside the box |
| `policy.py` | The money rule, in one function |
| `gate.py` | One claim from photos to refund |
| `payments.py` | Razorpay test mode and the dry run |
| `reader.py` | The optional AI reader |
| `store.py` | SQLite: history of every claim, one refund per payment |
| `api.py`, `app.py` | Every request, and the small server around it |
| `static/` | The pages. `worker.js` runs the same Python in the browser for the public demo |

What broke and what still breaks: [BREAKS.md](BREAKS.md). The sample items are drawn by code (`dev/make_samples.py`). The typeface
is Archivo (SIL Open Font License). Built with Claude as coding assistant.
