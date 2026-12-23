"""auth.py - register (with a 6-digit email code), log in, forgot password, log out."""

import re
import sqlite3
import time
from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

from flask import (Blueprint, current_app, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import codes
from db import get_db
from i18n import LANGUAGES, current_lang, t
from mailer import email_is_configured, send_email

bp = Blueprint("auth", __name__)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_FAILED_LOGINS = 5          # after 5 wrong passwords...
LOCK_MINUTES = 10              # ...logging in is blocked for 10 minutes


def login_required(view):
    """Put @login_required above a page to make it members-only.
    Visitors who aren't logged in are sent to the login page, then back here."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash(t("login_needed"))
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@bp.before_app_request
def load_user():
    """Before every page: find out who is logged in (or None)."""
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        conn = get_db()
        g.user = conn.execute("SELECT id, name, email, language, home_airport, seat_pref, booking_emails, last_login, created_at "
                              "FROM users WHERE id = ?",
                              (user_id,)).fetchone()
        conn.close()


def start_session(user):
    """Log the user in. A fresh session stops session-fixation attacks,
    but the flight they were booking and their language are kept."""
    trip = session.get("trip")
    session.clear()
    session["user_id"] = user["id"]
    conn = get_db()
    conn.execute("UPDATE users SET last_login = ? WHERE id = ?", (time.time(), user["id"]))
    conn.commit()
    conn.close()
    session["lang"] = user["language"] if user["language"] in LANGUAGES else "en"
    if trip:
        session["trip"] = trip


def safe_next(target):
    """Only allow going back to a page on our own site (stops open redirects)."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("home")


def send_code(email, purpose):
    """Make a 6-digit code and email it. If email isn't set up, show it on screen."""
    code = codes.new_code(email, purpose)
    if code is None:
        flash(t("code_wait"))
        return
    subject = t("mail_subject_" + purpose)
    body = t("mail_body", code=code, minutes=codes.CODE_MINUTES)
    if send_email(email, subject, body):
        flash(t("code_sent", email=email))
    elif not email_is_configured() and (current_app.debug or current_app.testing):
        # Only while you run the site on your own computer (python app.py) and Gmail
        # isn't set up yet: show the code. On the real server (no debug mode) a code is
        # NEVER shown on screen - that would let anyone log in as someone else.
        print(f"[local] code for {email}: {code}")
        flash(t("code_demo", code=code))
    elif not email_is_configured():
        flash(t("email_not_set_up"))
    else:
        flash(t("code_send_failed"))


def find_user(email):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return user


def check_new_password(password, confirm):
    """Returns the error key, or None if the password is fine."""
    if len(password) < 6:
        return "pw_short"
    if password != confirm:
        return "pw_mismatch"
    return None


# ---------- register + verify ----------

@bp.route("/register", methods=["GET", "POST"])
def register():
    next_page = request.values.get("next", "")
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        error = None
        if len(name) < 2:
            error = "reg_name_bad"
        elif not EMAIL_PATTERN.match(email):
            error = "reg_email_bad"
        else:
            error = check_new_password(password, request.form.get("confirm", ""))

        existing = find_user(email) if error is None else None
        if existing is not None and existing["verified"]:
            error = "reg_email_taken"

        if error is None:
            conn = get_db()
            if existing is None:
                conn.execute(
                    "INSERT INTO users (name, email, password_hash, language, created_at) VALUES (?, ?, ?, ?, ?)",
                    (name, email, generate_password_hash(password), current_lang(),
                     datetime.now().isoformat(timespec="seconds")))
            else:
                # Registered before but never typed the code: update and try again
                conn.execute("UPDATE users SET name = ?, password_hash = ? WHERE id = ?",
                             (name, generate_password_hash(password), existing["id"]))
            conn.commit()
            conn.close()
            session["verify_email"] = email
            session["verify_next"] = safe_next(next_page)
            send_code(email, "verify")
            return redirect(url_for("auth.verify"))
        flash(t(error))

    return render_template("auth.html", mode="register", next=next_page)


@bp.route("/verify", methods=["GET", "POST"])
def verify():
    """Type the 6-digit code from the email to finish registering."""
    email = session.get("verify_email")
    if not email:
        return redirect(url_for("auth.register"))

    if request.method == "POST":
        result = codes.check_code(email, "verify", request.form.get("code", ""))
        if result == "ok":
            conn = get_db()
            conn.execute("UPDATE users SET verified = 1 WHERE email = ?", (email,))
            conn.commit()
            conn.close()
            user = find_user(email)
            next_page = session.get("verify_next") or url_for("home")
            start_session(user)
            flash(t("welcome_new", name=user["name"]))
            return redirect(next_page)
        flash(t("code_" + result))

    return render_template("code.html", mode="verify", email=email)


@bp.route("/verify/resend", methods=["POST"])
def resend_code():
    email = session.get("verify_email")
    if email:
        send_code(email, "verify")
    return redirect(url_for("auth.verify"))


# ---------- log in / out ----------

@bp.route("/login", methods=["GET", "POST"])
def login():
    next_page = request.values.get("next", "")
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = find_user(email)

        # "Email me a code instead": no password needed
        if request.form.get("method") == "code":
            if not EMAIL_PATTERN.match(email):
                flash(t("reg_email_bad"))
                return render_template("auth.html", mode="login", next=next_page)
            session["login_email"] = email
            session["login_next"] = safe_next(next_page)
            if user is not None:
                send_code(email, "login")
            else:
                # Same message as for a real account, so nobody can test which emails exist
                flash(t("code_sent", email=email))
            return redirect(url_for("auth.login_code"))

        # Too many wrong passwords recently: wait before trying again (stops password guessing)
        if user is not None and user["locked_until"] and time.time() < user["locked_until"]:
            flash(t("login_locked", minutes=LOCK_MINUTES))
        # Same message for wrong email and wrong password, so attackers learn nothing
        elif user is None or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            if user is not None:
                record_failed_login(user)
            flash(t("login_wrong"))
        elif not user["verified"]:
            session["verify_email"] = email
            session["verify_next"] = safe_next(next_page)
            flash(t("login_unverified"))
            send_code(email, "verify")
            return redirect(url_for("auth.verify"))
        else:
            conn = get_db()
            conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?", (user["id"],))
            conn.commit()
            conn.close()
            start_session(user)
            flash(t("welcome_back", name=user["name"]))
            return redirect(safe_next(next_page))

    return render_template("auth.html", mode="login", next=next_page)


@bp.route("/login/code", methods=["GET", "POST"])
def login_code():
    """Log in with the 6-digit code from the email (instead of the password)."""
    email = session.get("login_email")
    if not email:
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        result = codes.check_code(email, "login", request.form.get("code", ""))
        user = find_user(email) if result == "ok" else None
        if user is not None:
            # The code proves they own this email, so it also confirms the account
            conn = get_db()
            conn.execute("UPDATE users SET verified = 1, failed_logins = 0, locked_until = NULL WHERE id = ?",
                         (user["id"],))
            conn.commit()
            conn.close()
            next_page = session.get("login_next") or url_for("home")
            start_session(user)
            flash(t("welcome_back", name=user["name"]))
            return redirect(next_page)
        flash(t("code_" + (result if result != "ok" else "wrong")))

    return render_template("code.html", mode="login", email=email)


@bp.route("/login/code/resend", methods=["POST"])
def resend_login_code():
    email = session.get("login_email")
    if email and find_user(email) is not None:
        send_code(email, "login")
    elif email:
        flash(t("code_sent", email=email))
    return redirect(url_for("auth.login_code"))


def record_failed_login(user):
    """Count a wrong password. The 5th in a row locks the account for 10 minutes."""
    failed = user["failed_logins"] + 1
    locked = time.time() + LOCK_MINUTES * 60 if failed >= MAX_FAILED_LOGINS else None
    conn = get_db()
    conn.execute("UPDATE users SET failed_logins = ?, locked_until = ? WHERE id = ?",
                 (0 if locked else failed, locked, user["id"]))
    conn.commit()
    conn.close()


@bp.route("/logout")
def logout():
    lang = current_lang()
    session.clear()
    session["lang"] = lang
    flash(t("logged_out"))
    return redirect(url_for("home"))


# ---------- forgot password ----------

@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = find_user(email)
        session["reset_email"] = email
        if user is not None:
            send_code(email, "reset")
        else:
            # Don't tell strangers which emails have accounts
            flash(t("code_sent", email=email))
        return redirect(url_for("auth.reset"))
    return render_template("forgot.html")


@bp.route("/reset", methods=["GET", "POST"])
def reset():
    """Type the code from the email and a new password."""
    email = session.get("reset_email")
    if not email:
        return redirect(url_for("auth.forgot"))

    if request.method == "POST":
        password = request.form.get("password", "")
        error = check_new_password(password, request.form.get("confirm", ""))
        if error is None:
            result = codes.check_code(email, "reset", request.form.get("code", ""))
            if result == "ok":
                conn = get_db()
                conn.execute("UPDATE users SET password_hash = ?, verified = 1, failed_logins = 0, locked_until = NULL WHERE email = ?",
                             (generate_password_hash(password), email))
                conn.commit()
                conn.close()
                session.pop("reset_email", None)
                flash(t("pw_changed_login"))
                return redirect(url_for("auth.login"))
            error = "code_" + result
        flash(t(error))

    return render_template("code.html", mode="reset", email=email)


@bp.route("/reset/resend", methods=["POST"])
def resend_reset():
    email = session.get("reset_email")
    if email and find_user(email):
        send_code(email, "reset")
    elif email:
        flash(t("code_sent", email=email))
    return redirect(url_for("auth.reset"))


# ---------- language ----------

@bp.route("/lang/<code>")
def set_language(code):
    """Switch language, then go back to the same page."""
    if code in LANGUAGES:
        session["lang"] = code
        if g.user is not None:
            conn = get_db()
            conn.execute("UPDATE users SET language = ? WHERE id = ?", (code, g.user["id"]))
            conn.commit()
            conn.close()
    back = urlparse(request.referrer or "")
    target = back.path + (f"?{back.query}" if back.query else "")
    # Pages that only accept form posts are safe to reload as normal pages
    return redirect(safe_next(target) if back.netloc == request.host else url_for("home"))
