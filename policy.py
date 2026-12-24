"""The money rule. Every check can be fooled, so checks only decide who is paid FAST.
The limit and the once-per-customer rule cap what a cheat can take.
Nothing is ever refused automatically, and no AI answer can release money."""


def decide(*, payment_refundable, customer_known, same_picture, seen_before, two_view,
           amount_paise, had_auto_refund, limit_paise, reader_holds=()):
    """Returns the reasons to send a claim to a person. Empty list = refund now."""
    why = []
    if not payment_refundable:
        why.append("payment is not captured or already refunded")
    if not customer_known:
        why.append("the payment has no phone or email, so repeat claims cannot be counted")
    if same_picture:
        why.append("the second photo is the first one again")
    if seen_before:
        why.append("a photo was used in an earlier claim")
    if two_view == "INCONSISTENT":
        why.append("the two photos disagree about the damage")
    if two_view == "CANT_TELL":
        why.append("the photos could not be compared")
    if amount_paise > limit_paise:
        why.append("amount is above the auto-refund limit")
    if had_auto_refund:
        why.append("this customer already had an automatic refund in the last 30 days")
    return why + list(reader_holds)  # the AI reader can only ADD reasons to hold
