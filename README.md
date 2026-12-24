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
**Simulated**: drawn marks on six pictures the limits were not tuned on, second views made by computer, with blur, shadow,
uneven light, JPEG loss and cloth that moved. Not yet run on real claim photos.

| Claims | n | Paid fast | Sent to a person |
| --- | --- | --- | --- |
| Honest | 216 | 208 | **8** (3 wrongly flagged, 5 can't tell) |
| Damage faked separately in each photo, or in only one | 432 | **0** | 432 |
| One marked photo reused as both | 24 | **24** | 0 |

- Leaving out the reused photo: precision 432/440, recall 432/432. Counting it: recall 432/456.
- **Cost of a false alarm:** 8 of 216 honest buyers wait for a person. None is refused.
- The reused photo is the known gap, which is why the ₹500 cap and the once-per-customer rule exist.

Raw output: `dev/results.txt`. Repeat it: `pip install -r requirements-dev.txt`, then `python dev/stress.py --held` and
`python dev/reuse_test.py`. On your own photos: `python dev/evaluate.py dataset`.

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
