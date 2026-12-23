"""payments.py - the fake card rules.

Demo rule: the card's "CVV" is the amount of money on the card.
If the CVV is at least the total price, the payment works.
Only the last 4 digits of a card are ever saved.
"""

import re
from datetime import date

from db import get_db


def card_brand(number):
    """Guess the card type from its first digits, like real shops do."""
    if number.startswith("4"):
        return "Visa"
    if number[:2] in ("34", "37"):
        return "Amex"
    if number[:1] in ("2", "5"):
        return "Mastercard"
    return "Card"


def expiry_is_valid(expiry):
    """"MM/YY" that is not in the past."""
    match = re.fullmatch(r"(\d{2})\s*/\s*(\d{2})", expiry.strip())
    if not match:
        return False
    month, year = int(match.group(1)), 2000 + int(match.group(2))
    if not 1 <= month <= 12:
        return False
    today = date.today()
    return (year, month) >= (today.year, today.month)


def read_new_card(form):
    """Check a typed card. Returns (card, error key). card has no full number."""
    holder = form.get("holder", "").strip()
    number = re.sub(r"\D", "", form.get("number", ""))     # keep digits only
    expiry = form.get("expiry", "").strip().replace(" ", "")
    cvv = form.get("cvv", "").strip()

    if len(holder) < 2:
        return None, "card_holder_bad"
    if not 13 <= len(number) <= 19:
        return None, "card_number_bad"
    if not expiry_is_valid(expiry):
        return None, "card_expiry_bad"
    if not re.fullmatch(r"\d{3,4}", cvv):
        return None, "card_cvv_bad"

    return {
        "holder": holder,
        "brand": card_brand(number),
        "last4": number[-4:],
        "expiry": expiry,
        "balance": int(cvv),              # the demo rule
    }, None


def card_name(card):
    """e.g. "Visa •••• 4242" """
    return f"{card['brand']} •••• {card['last4']}"


def user_cards(user_id):
    conn = get_db()
    cards = conn.execute("SELECT * FROM cards WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    conn.close()
    return cards


def get_card(card_id, user_id):
    """One saved card, only if it belongs to this user."""
    conn = get_db()
    card = conn.execute("SELECT * FROM cards WHERE id = ? AND user_id = ?",
                        (card_id, user_id)).fetchone()
    conn.close()
    return card


def save_card(user_id, label, card):
    conn = get_db()
    # The same card (last 4 digits + expiry) saved again: update it instead of adding a copy
    same = conn.execute("SELECT id FROM cards WHERE user_id = ? AND last4 = ? AND expiry = ?",
                        (user_id, card["last4"], card["expiry"])).fetchone()
    if same is not None:
        conn.execute("UPDATE cards SET label = ?, holder = ?, brand = ?, balance = ? WHERE id = ?",
                     (label or card_name(card), card["holder"], card["brand"], card["balance"], same["id"]))
    else:
        conn.execute(
            "INSERT INTO cards (user_id, label, holder, brand, last4, expiry, balance) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, label or card_name(card), card["holder"], card["brand"], card["last4"],
             card["expiry"], card["balance"]),
        )
    conn.commit()
    conn.close()


def take_money(card_id, amount):
    """Take money from a saved card, only if there is enough. Returns True if it worked.
    The WHERE makes the check and the change happen in one step."""
    conn = get_db()
    cur = conn.execute("UPDATE cards SET balance = balance - ? WHERE id = ? AND balance >= ?",
                       (amount, card_id, amount))
    conn.commit()
    conn.close()
    return cur.rowcount == 1


def give_money_back(card_id, amount):
    conn = get_db()
    conn.execute("UPDATE cards SET balance = balance + ? WHERE id = ?", (amount, card_id))
    conn.commit()
    conn.close()
