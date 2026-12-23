"""codes.py - 6-digit codes for "verify your email" and "reset your password".

A code is valid for 10 minutes and can be tried 5 times.
Like passwords, codes are stored hashed.
"""

import secrets
import time

from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db

CODE_MINUTES = 10
MAX_ATTEMPTS = 5
RESEND_SECONDS = 30


def new_code(email, purpose):
    """Make a new random 6-digit code, save it (hashed) and return it.
    Returns None if a code was sent less than 30 seconds ago."""
    now = time.time()
    conn = get_db()
    last = conn.execute("SELECT sent_at FROM codes WHERE email = ? AND purpose = ?",
                        (email, purpose)).fetchone()
    if last and now - last["sent_at"] < RESEND_SECONDS:
        conn.close()
        return None
    code = f"{secrets.randbelow(1_000_000):06d}"        # 000000 - 999999
    conn.execute("DELETE FROM codes WHERE email = ? AND purpose = ?", (email, purpose))
    conn.execute(
        "INSERT INTO codes (email, purpose, code_hash, expires_at, sent_at) VALUES (?, ?, ?, ?, ?)",
        (email, purpose, generate_password_hash(code), now + CODE_MINUTES * 60, now),
    )
    conn.commit()
    conn.close()
    return code


def check_code(email, purpose, typed):
    """Returns "ok", "wrong", "expired" or "missing". A correct code can only be used once."""
    conn = get_db()
    row = conn.execute("SELECT * FROM codes WHERE email = ? AND purpose = ?",
                       (email, purpose)).fetchone()
    result = "missing"
    if row is not None:
        if time.time() > row["expires_at"] or row["attempts"] >= MAX_ATTEMPTS:
            result = "expired"
        elif check_password_hash(row["code_hash"], typed.strip()):
            result = "ok"
            conn.execute("DELETE FROM codes WHERE id = ?", (row["id"],))
        else:
            result = "wrong"
            conn.execute("UPDATE codes SET attempts = attempts + 1 WHERE id = ?", (row["id"],))
    conn.commit()
    conn.close()
    return result
