# Gawah

**Every frozen shop is a witness.** Track 02, AI Risk Manager.

When scam money is spent at a shop, police follow it and the shop's payment is put on hold. One case in Faridabad froze [more than 36,000 accounts](https://the420.in/faridabad-cyber-scam-upi-fraud-accounts-frozen-home-ministry/). Today each shop writes its own letter to prove it is innocent, and one officer gets all of them.

But an honest shop that sold to the scammer knows something the officer wants: **where the goods went.** The payment gateway can see all of its shops in the case at once. Gawah turns their records into one sheet for the officer.

```mermaid
flowchart LR
  A[Police letters<br/>English, Hindi, scans] -->|AI reads| B{Number, amount and date<br/>all match one payment?}
  B -->|no| P[A person confirms]
  B -->|yes| C[Order, courier and<br/>shop records]
  C --> D{Plain rules,<br/>whole case at once}
  D --> W[Witness<br/>sale proven]
  D --> S[Stop the parcel<br/>goods not sent yet]
  D --> Q[One question<br/>something missing]
  D --> X[Check first<br/>records contradict]
  W & S & Q --> L[Doors that 3+ shops<br/>sent goods to]
  L & W & S & Q & X --> O[One sheet<br/>the officer decides]
```

## Run it

Windows: double-click `run.bat`. Mac or Linux: `pip install -r requirements.txt && python app.py`, then open http://127.0.0.1:8000

Press **Read the letters**, **Sort the case**, then **Try to fool it**.

## Results

300 test cases, 11,274 shops, 863 of them dishonest. The cases sit on top of 100,000 real online orders, so order times, amounts, late parcels, cancellations and tiny new shops are real. The scams and the dishonest shops are made up.

| Who counts as proven? | Dishonest shops marked proven | Honest shops proven at once | Honest shops under "check first" |
| --- | --- | --- | --- |
| Any shop with a bill | 751 of 863 (87.0%) | 100% | 0 |
| Each shop sends its own pack, nobody asks the courier | 554 of 863 (64.2%) | 57.8% | 0 |
| Gawah, one shop at a time | 116 of 863 (13.4%) | 56.3% | 18 of 10,411 |
| **Gawah, whole case** | **86 of 863 (10.0%)** | **53.3%** | **18 of 10,411 (0.2%)** |

- **Almost all of what gets through is the patient kind:** 85 of 89 fake shops that send real parcels, and 1 of 97 fake counter shops, both after a month of padded buyers — against 0 of the other 677 dishonest shops across five kinds.
- **Counter sales (petrol pumps, kirana, restaurants):** a shop with no parcel is settled by the gateway's own card-present terminal log, not by a courier. This is why honest shops proven at once went *up* after it was added, not down.
- **The cost:** fewer honest shops are proven at once. Another 19% had not sent the goods yet, and 28% get one question.
- **Doors:** it found 306 of 311 addresses that three or more shops had sent goods to. Exact text matching found 27. 19 of 325 leads were wrong, for example a hostel.
- **Reading:** 262 of 285 payments on 90 sample letters were read and confirmed, 6 went to a person, 17 were missed (16 on Hindi letters), and none was matched to the wrong payment.
- **For the officer:** about 12 rows to look at in a case, in place of 38 letters. The size of a case is my assumption, not a finding.

Reproduce: `dev/evaluate.py 150 --final`, `dev/evaluate_letters.py 90 --save`, `dev/sensitivity.py`. Every earlier test run, including the ones that made me change the code, is in `dev/earlier_tests.txt`.

## Where the AI is, and where it is not

A letter is turned into numbers by up to two readers. A small neural reader (RapidOCR) runs on your own computer. If you set an API key, Claude reads the same text too and proposes the payments it sees, which helps most on Hindi pages (put `ANTHROPIC_API_KEY=sk-ant-...` in a file named `.env` next to `app.py`, then run as normal; check it with `python dev/check_ai.py`; with no key Gawah uses RapidOCR alone). Both readers are untrusted on purpose: a number counts only when its amount and date agree with one real payment, so neither can confirm a payment on its own, and Claude never sees the ledger. Everything after reading is plain rules, because an officer must be able to ask "why?" and get a record as the answer. The whole case downloads as that record (`/download/sheet`): every shop, its verdict, and each line traced to a gateway, courier or shop record. Gawah never lifts a hold.

The results above were measured with RapidOCR and the rules only. The Claude reader is new; it can raise recall but, by the rule above, can never lower precision.

## What it touches at Razorpay

`gawah/razorpay.py` finds the payments a letter names, using the bank reference number that Razorpay returns with UPI payments (`acquirer_data.rrn`). It is read-only and refuses live keys. It is tested against a stand-in server, not yet against a real test account. The courier records in the demo are sample data.

Why it fits the rules: the Home Ministry's [2026 procedure](https://cdnbbsr.s3waas.gov.in/s3ec03936824c0191953647ec609b4f49b/uploads/2026/06/2026061955.pdf) already asks for order, delivery and recipient details when goods were delivered (9.2d), asks for undelivered orders to be cancelled (9.2a), and gives the officer 15 days per grievance (10.1).

## What it cannot do

Read [BREAKS.md](BREAKS.md). In short: a patient fraudster gets through, a fake counter shop that runs real card-present sales can still slip, a shared address is a lead and not proof, and no police officer or shop owner has used it yet.

## Credits

Orders: [Olist Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0. Amounts are shown at 1 real = ₹15. `data/case.json` is derived from it and carries the same licence. Reader: RapidOCR, Apache 2.0. Typeface: Anek by Ek Type, OFL. Built with Claude (Anthropic): most of the code was written with AI help.
