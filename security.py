"""security.py - protections every page gets.

1. Secret key: signs the login cookie. Read from SECRET_KEY (.env), or created once
   and saved in the file .secret_key (never uploaded to GitHub).
2. CSRF tokens: every form and every JavaScript request must send a secret token
   from the user's own session, so another website can't submit forms as them.
3. Security headers: stop other sites framing our pages (clickjacking), stop
   browsers guessing file types, and limit what is sent to other sites.
"""

import os
import secrets

from flask import abort, flash, redirect, request, session

KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".secret_key")


def load_secret_key():
    """SECRET_KEY from the settings, or a random one saved in .secret_key."""
    key = os.environ.get("SECRET_KEY", "").strip()
    if key and not key.startswith("change-this"):
        return key
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, encoding="utf-8") as file:
            return file.read().strip()
    key = secrets.token_hex(32)
    with open(KEY_FILE, "w", encoding="utf-8") as file:
        file.write(key)
    return key


def csrf_token():
    """This visitor's CSRF token (made once per session). Used in every form."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf():
    """Before every POST: the token sent must match the one in the session.
    If it doesn't, nothing is saved. A normal form gets a friendly message and the
    same page again (with a fresh token); a JavaScript request gets an error 400."""
    if request.method != "POST":
        return None
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf", "")
    if expected and secrets.compare_digest(sent, expected):
        return None
    if request.is_json or "X-CSRF-Token" in request.headers:
        abort(400)
    from i18n import t          # imported here to keep this file independent
    flash(t("form_expired"))
    return redirect(request.full_path if request.query_string else request.path)


def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    return response


def setup_security(app):
    app.config["SECRET_KEY"] = load_secret_key()
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    # On the real (HTTPS) server set SECURE_COOKIES=1, so the cookie is never sent over plain http
    app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SECURE_COOKIES") == "1"
    app.config.setdefault("CSRF_CHECK", True)

    @app.before_request
    def _csrf():
        if app.config["CSRF_CHECK"]:
            return check_csrf()
        return None

    app.after_request(add_security_headers)
    app.jinja_env.globals["csrf_token"] = csrf_token
