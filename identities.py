"""identities.py - passenger details (passport, FIN...) and saved identities.

Everything is fake in this demo, but the rules are like real airlines:
- names: letters only (any alphabet), 2-40 characters
- passport number: 6-9 letters or digits
- the passport must still be valid on the day of the last flight
- FIN (Azerbaijani personal ID code): 7 letters or digits, required for Azerbaijani citizens
"""

import re
from datetime import date

from db import get_db
from translations import NATIONALITIES

FIELDS = ["first_name", "last_name", "birth_date", "gender", "nationality",
          "passport_no", "passport_expiry", "fin"]
NAME_PATTERN = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$")   # letters, with spaces/'/-


def read_identity(form, prefix=""):
    """Take the identity fields out of a form. prefix is e.g. "p0_" for passenger 1."""
    data = {field: form.get(prefix + field, "").strip() for field in FIELDS}
    data["first_name"] = " ".join(data["first_name"].split())
    data["last_name"] = " ".join(data["last_name"].split())
    data["passport_no"] = data["passport_no"].replace(" ", "").upper()
    data["fin"] = data["fin"].replace(" ", "").upper()
    return data


def parse_date(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def check_identity(data, last_flight=None):
    """Returns None if everything is fine, or the key of the error text."""
    for field in ("first_name", "last_name"):
        if not (2 <= len(data[field]) <= 40 and NAME_PATTERN.match(data[field])):
            return "id_name_bad"

    born = parse_date(data["birth_date"])
    today = date.today()
    if born is None or born >= today or today.year - born.year > 120:
        return "id_birth_bad"

    if data["gender"] not in ("M", "F"):
        return "id_gender_bad"
    if data["nationality"] not in NATIONALITIES:
        return "id_nationality_bad"
    if not re.fullmatch(r"[A-Z0-9]{6,9}", data["passport_no"]):
        return "id_passport_bad"

    expires = parse_date(data["passport_expiry"])
    if expires is None or expires <= today:
        return "id_expiry_bad"
    if last_flight and expires < last_flight:
        return "id_expiry_trip"

    if data["nationality"] == "AZ" or data["fin"]:
        if not re.fullmatch(r"[A-Z0-9]{7}", data["fin"]):
            return "id_fin_bad"
    return None


def user_identities(user_id):
    conn = get_db()
    rows = conn.execute("SELECT * FROM identities WHERE user_id = ? ORDER BY label",
                        (user_id,)).fetchall()
    conn.close()
    return rows


def get_identity(identity_id, user_id):
    """One saved identity, only if it belongs to this user."""
    conn = get_db()
    row = conn.execute("SELECT * FROM identities WHERE id = ? AND user_id = ?",
                       (identity_id, user_id)).fetchone()
    conn.close()
    return row


def save_identity(user_id, label, data, identity_id=None):
    """Add a new saved identity, or change an existing one (identity_id)."""
    label = label.strip()[:40] or f"{data['first_name']} {data['last_name']}"
    # The column names come from FIELDS (fixed in this file), never from the user.
    # All values still go through ? placeholders.
    conn = get_db()
    if identity_id is None:
        # Same passport already saved (e.g. "Save these details" ticked on a second booking):
        # update that one instead of adding a copy
        same = conn.execute("SELECT id FROM identities WHERE user_id = ? AND passport_no = ?",
                            (user_id, data["passport_no"])).fetchone()
        if same is not None:
            identity_id = same["id"]
    if identity_id is None:
        conn.execute(
            f"INSERT INTO identities (user_id, label, {', '.join(FIELDS)}) VALUES (?, ?, {', '.join('?' * len(FIELDS))})",
            (user_id, label, *[data[f] for f in FIELDS]),
        )
    else:
        conn.execute(
            f"UPDATE identities SET label = ?, {', '.join(f + ' = ?' for f in FIELDS)} WHERE id = ? AND user_id = ?",
            (label, *[data[f] for f in FIELDS], identity_id, user_id),
        )
    conn.commit()
    conn.close()
