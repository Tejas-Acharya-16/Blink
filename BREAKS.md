# What broke, and what still does

## Still beats it

- **The patient fraudster.** Opens a shop, sends real parcels full of junk and buys from itself for a month. 85 of 89 were marked as proven sales. The one thing it cannot avoid is that its parcels go to real doors, and those are on the officer's sheet.
- **The patient counter shop.** The same cheat without a parcel: a fake pump that rings up scam money as real card-present sales and pads a month of fake buyers around them. 1 of 97 got through this way; the other 96 were caught because the money is too much of the shop's trade, or the gateway logged the "counter" sale as online. A card-present sale with a stolen card looks the same to the gateway as an honest one, so there the pump is a real witness and the stolen card is the officer's to chase.
- **Framing an address.** Someone could send parcels to an innocent person's house from several fake shops. So a door is called a lead, never proof, and shops under "check first" cannot create one.
- **Fake police letters.** A forged letter could be used to fish for a customer's address. Gawah does not check who sent a letter. The sheet must go back through the government portal only, never as a reply to the sender.
- **Hindi letters.** 16 of the 17 missed payments were on Hindi pages.

## Broke and was fixed

1. **My own test was too easy.** The first version found every shared address, 142 of 142. I added neighbours in the same lane, hostels and worse spelling. It then missed some.
2. **A number lost its 1s.** One reader, set to Hindi and English, dropped the digit 1 from payment numbers without any warning. That is why a number alone never counts.
3. **Hindi letters stuck to numbers** and made 13 digits out of 12. Both readings are now tried, and only one that agrees with the amount and date can count.
4. **A thief in the same PIN code** could borrow a neighbour's parcel number. Found by attacking the finished version.
5. **The fix for that was unfair.** It also questioned the honest shop that really sent the parcel. A test caught it.
6. **One cheat in 240 slipped through** by borrowing from a shop that had not answered yet. The courier's pickup PIN is now compared with the shop's.
7. **Counter sales had no answer.** A petrol pump or kirana shop has no parcel, so those honest shops used to land under "one question". Now the gateway's own terminal log is the witness: a chip or tap at the shop's POS terminal shows a person was at the counter, a record the shop does not control. A "counter sale" the gateway actually logged as online is a conflict. After this, honest shops proven at once went up, not down.

After 4 to 6 the code had changed, so the old test no longer counted. The final numbers come from 300 cases it had not seen.

## Ideas dropped before this one

- A shop that questions AI buyers using its past returns: failed my own test on 1,041 real returns.
- A tool that tests AI payment agents: at least five exist.
