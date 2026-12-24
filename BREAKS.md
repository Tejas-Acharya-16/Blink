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

## Still breaks
- One marked photo reused as both angles passes the photo check: 24 of 24 in simulation.
- The page asks for camera photos, but the server cannot prove a photo came from a camera.
- Someone with several phone numbers and emails gets several small refunds.
- Anyone who knows a payment ID can claim on it. A real shop needs a private claim link per order.
- Cloth that moved between the two photos: 3 of 24 honest claims wrongly flagged, 3 of 24 can't tell.
- On real photos it is too cautious: 62 of 120 honest cases came back "can't tell", when the second
  photo differed a lot in angle, zoom, light or sharpness.
- Cluttered 3D scenes and plain surfaces: always "can't tell", so a person looks.

## Not tested yet
Photos edited by an AI tool, real damaged products, Razorpay's real Test Mode, and the AI reader with a live model.
