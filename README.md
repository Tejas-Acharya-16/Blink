# Blink: a refund gate for damage claims

A buyer says "it arrived damaged" and sends photos. Blink decides one thing: **refund now, or show a person.**
It never refuses anyone. One class of loss: refunds paid on faked damage photos. Defence only.

```mermaid
flowchart LR
  A[Buyer: two photos,<br/>box on the damage] --> B[Do the photos agree?<br/>blink.py]
  A --> C[Photo used before?<br/>gate.py]
  A --> D[AI reader: is the damage<br/>there? optional, reader.py]
  B --> P{Money rule<br/>policy.py}
  C --> P
  D -- can only hold --> P
  P -- "all clear, up to ₹500,<br/>once per customer in 30 days" --> R[Razorpay refund<br/>payments.py]
  P -- anything else --> H[Person sees both photos<br/>lined up and flipping]
  H --> R
```

**The one design choice that matters.** Photo checks can be fooled, so they never protect the money. They only decide
who is paid fast. The money rule caps the loss, and no AI answer can release a payment: it can only add a reason to hold.

## Run it
Windows: double-click `run.bat`. Reviewer key: `demo`.

Mac or Linux:

    pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:8000 and press a sample claim. The seller's view is `/review`.
Without keys it is a dry run and moves no money. For Razorpay Test Mode or the AI reader, copy `.env.example` to `.env`
and fill it in. Live Razorpay keys are refused.

## Results

### Real photos
40 pairs of real camera photos from the public Oxford affine set: 8 scenes, each with 5 second photos that get harder (angle,
zoom, light, blur, JPEG). Three boxes per pair. The limits were fixed before this test. The scenes are walls, tree bark, a boat
and buildings, not products, and **the edits were made by code, not by an AI photo editor**.

| Cases | n | Photo check agrees (can be paid fast) | Sent to a person |
| --- | --- | --- | --- |
| Honest: nothing edited | 120 | 57 | **63** (62 can't tell, 1 wrongly flagged) |
| Mark drawn separately in each photo | 120 | **0** | 120 |
| Real pixels pasted in, separately in each photo | 120 | **0** | 120 |
| Real pixels pasted into photo 1 only | 120 | **0** | 120 |

- **Counting everything sent to a person:** recall 360/360, precision 360/423.
- **Counting only "the photos disagree":** recall 162/360, precision 162/163. It mostly says "can't tell" instead of guessing.
- **Cost of a false alarm:** 63 of 120 honest cases wait for a person. None is refused. With the two easiest second photos it
  is 18 of 48, which is why the page asks the buyer to move the phone only a little.
- The three boxes in a pair share the same photos, so treat this as 40 pairs, not 120 independent tests.

### Simulated photos
Drawn marks on six pictures the limits were not tuned on, second views made by computer, with blur, shadow, uneven light,
JPEG loss and cloth that moved.

| Claims | n | Photo check agrees | Sent to a person |
| --- | --- | --- | --- |
| Honest | 216 | 208 | 8 (3 wrongly flagged, 5 can't tell) |
| Damage faked separately in each photo, or in only one | 432 | **0** | 432 |
| One marked photo reused as both | 24 | **24** | 0 |

The reused photo is the known gap. It is why the ₹500 cap and the once-per-customer rule exist.

Raw output: `dev/results.txt`. Repeat it: `pip install -r requirements-dev.txt`, then `python dev/realphotos.py`,
`python dev/stress.py --held` and `python dev/reuse_test.py`. On your own photos: `python dev/evaluate.py dataset`.

## Tests

    python -m unittest -v

16 tests: who is paid at once, paying exactly once when Razorpay is down or slow, a restart in the middle of a refund,
the reviewer key, and an AI reader that misbehaves.

## Files
| File | Job |
| --- | --- |
| `blink.py` | Lines the photos up using the surroundings, then asks what changed inside the box |
| `policy.py` | The money rule, in one function |
| `gate.py` | One claim from photos to refund |
| `payments.py` | Razorpay Test Mode and the dry run |
| `reader.py` | The optional AI reader |
| `store.py` | SQLite, history of every claim, one refund per payment |
| `app.py`, `static/` | API and the two pages |

What broke and what still breaks: [BREAKS.md](BREAKS.md).

The sample items are drawn by code (`dev/make_samples.py`). Built with Claude as coding assistant.
