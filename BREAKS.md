# What broke, and what still breaks

## Broke, then fixed
1. **The background hid the damage.** The first check compared the whole box. In simulation it passed 35 of 40 pairs where
   only one photo was faked. Now it counts only pixels that changed more than the surroundings did.
2. **The photo check was guarding the money.** One marked photo, reused as the second angle, passed every time. For a flat
   item, geometry cannot tell a second view from a copy. So the money rule became the guard, not the photo check.
3. **Blurry second photos got honest buyers flagged**: 13 of 24 in a stress test. The check now matches blur and lighting
   first, using only the surroundings.
4. **"Too different to judge" was our own bug.** Lining up the photos left black edges that leaked into the comparison.
5. **Approved but never paid.** If Razorpay was unreachable while a seller approved a claim, it was marked approved and no
   money moved. Now nothing changes until the payment has been read, and an unconfirmed refund can be retried safely.
6. **Refund meant Reject.** In the browser version, pressing Refund sent a value the code did not recognise, and it read
   anything unclear as "no". The claim was rejected. Now an unclear decision is refused with an error, and a test covers it.
7. **Phone numbers were stored readable.** They are now kept only as scrambled codes.
8. **Anyone with a payment ID could claim on it.** Real payments now need a private link that the seller sends.

## Tried, and not used
A gentler comparison passed more honest pairs, but it also let more edits through on the tuning photos. The stricter one stayed.

## Still breaks
- One marked photo reused as both angles passes the photo check: 24 of 24 in simulation.
- After every photo was re-saved like a screenshot, 2 of 360 edits got through.
- It is too cautious. 133 of 198 honest pairs of real photos were not passed at once, mostly when the second photo differed a
  lot in angle, zoom, light or sharpness. The retake and the faint guide picture are meant to help. That is not measured yet.
- The page asks for camera photos, but the server cannot prove a photo came from a camera.
- Someone with several phone numbers and emails gets several small refunds.
- Cloth that moved between the two photos: 3 of 24 honest claims wrongly flagged, 3 of 24 can't tell (simulated).
- Cluttered 3D scenes and plain surfaces: always "can't tell", so a person looks.
- It runs on one computer. Buyers can open its links only after it is hosted on a public https address.

## Not tested yet
Photos edited by an AI tool, real damaged products, Razorpay's real test mode, the AI reader with a live model, and `run.bat` on
Windows. The Hindi and Kannada text has not been checked by a native speaker. No seller has used it.
