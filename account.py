"""account.py - the Settings page: saved identities, saved cards, password, language."""

from datetime import date, datetime

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash
from werkzeug.security import generate_password_hash

import codes
from auth import check_new_password, login_required, send_code
from db import get_db
from i18n import city, t
from identities import check_identity, get_identity, read_identity, save_identity, user_identities
from payments import expiry_is_valid, get_card, read_new_card, save_card, user_cards
from translations import NATIONALITIES

bp = Blueprint("account", __name__, url_prefix="/settings")


@bp.route("/")
@login_required
def settings():
    return render_template("settings.html", identities=user_identities(g.user["id"]),
                           cards=user_cards(g.user["id"]), overview=trip_overview(g.user["id"]),
                           airports=airport_choices(), member_since=member_since(g.user["created_at"]),
                           last_login=format_time(g.user["last_login"]))


def trip_overview(user_id):
    """Numbers for the Overview card: trips, upcoming flights, cities, money spent, next trip."""
    conn = get_db()
    rows = conn.execute(
        """SELECT b.reference, b.flight_date, b.return_date, b.total_price,
                  f.origin, f.destination, f.depart_time
           FROM bookings b JOIN flights f ON f.id = b.flight_id
           WHERE b.user_id = ? AND b.status = 'paid' ORDER BY b.flight_date""", (user_id,)).fetchall()
    conn.close()
    today = date.today().isoformat()
    upcoming = [r for r in rows if r["flight_date"] >= today]
    next_trip = None
    if upcoming:
        r = upcoming[0]
        next_trip = {"reference": r["reference"], "from": city(r["origin"]), "to": city(r["destination"]),
                     "day": date.fromisoformat(r["flight_date"]), "time": r["depart_time"],
                     "days_left": (date.fromisoformat(r["flight_date"]) - date.today()).days}
    return {"trips": len(rows), "upcoming": len(upcoming),
            "cities": len({r["destination"] for r in rows} | {r["origin"] for r in rows if r["return_date"]}),
            "spent": sum(r["total_price"] for r in rows), "next": next_trip}


def airport_choices():
    """[(code, city name in the current language)], sorted by city name."""
    conn = get_db()
    codes_list = [row["code"] for row in conn.execute("SELECT code FROM airports")]
    conn.close()
    return sorted(((code, city(code)) for code in codes_list), key=lambda pair: pair[1])


def member_since(created_at):
    """"2026-12-22T14:10:00" -> a date, for "Member since December 2026"."""
    try:
        return datetime.fromisoformat(created_at).date()
    except (TypeError, ValueError):
        return None


def format_time(timestamp):
    return datetime.fromtimestamp(timestamp) if timestamp else None


@bp.route("/profile", methods=["POST"])
@login_required
def update_profile():
    name = request.form.get("name", "").strip()
    if len(name) < 2 or len(name) > 60:
        flash(t("reg_name_bad"))
    else:
        conn = get_db()
        conn.execute("UPDATE users SET name = ? WHERE id = ?", (name, g.user["id"]))
        conn.commit()
        conn.close()
        flash(t("saved_ok"))
    return redirect(url_for("account.settings") + "#profile")


@bp.route("/preferences", methods=["POST"])
@login_required
def update_preferences():
    home = request.form.get("home_airport", "GYD")
    seat_pref = request.form.get("seat_pref", "")
    if home not in dict(airport_choices()):
        home = "GYD"
    if seat_pref not in ("", "window", "aisle"):
        seat_pref = ""
    emails = 1 if request.form.get("booking_emails") == "1" else 0
    conn = get_db()
    conn.execute("UPDATE users SET home_airport = ?, seat_pref = ?, booking_emails = ? WHERE id = ?",
                 (home, seat_pref, emails, g.user["id"]))
    conn.commit()
    conn.close()
    flash(t("saved_ok"))
    return redirect(url_for("account.settings") + "#preferences")


# ---------- saved identities ----------

@bp.route("/identities/new", methods=["GET", "POST"])
@login_required
def new_identity():
    return identity_form(None)


@bp.route("/identities/<int:identity_id>", methods=["GET", "POST"])
@login_required
def edit_identity(identity_id):
    if get_identity(identity_id, g.user["id"]) is None:
        return redirect(url_for("account.settings"))
    return identity_form(identity_id)


def identity_form(identity_id):
    """Add (identity_id None) or change a saved identity."""
    existing = get_identity(identity_id, g.user["id"]) if identity_id else None
    data = dict(existing) if existing else {}
    if request.method == "POST":
        data = read_identity(request.form)
        data["label"] = request.form.get("label", "")
        error = check_identity(data)
        if error is None:
            save_identity(g.user["id"], data["label"], data, identity_id)
            flash(t("saved_ok"))
            return redirect(url_for("account.settings") + "#identities")
        flash(t(error))
    return render_template("identity_edit.html", data=data, identity_id=identity_id,
                           nationalities_list=NATIONALITIES)


@bp.route("/identities/<int:identity_id>/delete", methods=["POST"])
@login_required
def delete_identity(identity_id):
    conn = get_db()
    conn.execute("DELETE FROM identities WHERE id = ? AND user_id = ?", (identity_id, g.user["id"]))
    conn.commit()
    conn.close()
    flash(t("deleted_ok"))
    return redirect(url_for("account.settings") + "#identities")


# ---------- saved cards ----------

@bp.route("/cards/new", methods=["GET", "POST"])
@login_required
def new_card():
    if request.method == "POST":
        card, error = read_new_card(request.form)
        if error is None:
            save_card(g.user["id"], request.form.get("label", "").strip()[:40], card)
            flash(t("saved_ok"))
            return redirect(url_for("account.settings") + "#cards")
        flash(t(error))
    return render_template("card_edit.html", card=None)


@bp.route("/cards/<int:card_id>", methods=["GET", "POST"])
@login_required
def edit_card(card_id):
    """Change a card's name, holder, expiry or balance. The number can't change
    (we only kept the last 4 digits), so to use another card, add a new one."""
    card = get_card(card_id, g.user["id"])
    if card is None:
        return redirect(url_for("account.settings"))
    if request.method == "POST":
        holder = request.form.get("holder", "").strip()
        expiry = request.form.get("expiry", "").strip().replace(" ", "")
        balance = request.form.get("cvv", "").strip()
        label = request.form.get("label", "").strip()[:40] or card["label"]
        if len(holder) < 2:
            flash(t("card_holder_bad"))
        elif not expiry_is_valid(expiry):
            flash(t("card_expiry_bad"))
        elif not (balance.isdigit() and 3 <= len(balance) <= 4):
            flash(t("card_cvv_bad"))
        else:
            conn = get_db()
            conn.execute(
                "UPDATE cards SET label = ?, holder = ?, expiry = ?, balance = ? WHERE id = ? AND user_id = ?",
                (label, holder, expiry, int(balance), card_id, g.user["id"]))
            conn.commit()
            conn.close()
            flash(t("saved_ok"))
            return redirect(url_for("account.settings") + "#cards")
    return render_template("card_edit.html", card=card)


@bp.route("/cards/<int:card_id>/delete", methods=["POST"])
@login_required
def delete_card(card_id):
    conn = get_db()
    conn.execute("DELETE FROM cards WHERE id = ? AND user_id = ?", (card_id, g.user["id"]))
    conn.commit()
    conn.close()
    flash(t("deleted_ok"))
    return redirect(url_for("account.settings") + "#cards")


# ---------- delete my account (right to erasure) ----------

@bp.route("/delete", methods=["POST"])
@login_required
def delete_account():
    """Delete the user and everything they saved: bookings, passengers, seats, identities, cards."""
    conn = get_db()
    user = conn.execute("SELECT password_hash FROM users WHERE id = ?", (g.user["id"],)).fetchone()
    if not check_password_hash(user["password_hash"], request.form.get("password", "")):
        conn.close()
        flash(t("login_wrong_pw"))
        return redirect(url_for("account.settings") + "#danger")
    uid = g.user["id"]
    bookings = "SELECT id FROM bookings WHERE user_id = ?"
    conn.execute(f"DELETE FROM seats WHERE booking_id IN ({bookings})", (uid,))
    conn.execute(f"DELETE FROM passengers WHERE booking_id IN ({bookings})", (uid,))
    conn.execute("DELETE FROM bookings WHERE user_id = ?", (uid,))
    conn.execute("DELETE FROM identities WHERE user_id = ?", (uid,))
    conn.execute("DELETE FROM cards WHERE user_id = ?", (uid,))
    conn.execute("DELETE FROM codes WHERE email = ?", (g.user["email"],))
    conn.execute("DELETE FROM users WHERE id = ?", (uid,))
    conn.commit()
    conn.close()
    lang = session.get("lang")
    session.clear()
    session["lang"] = lang
    flash(t("account_deleted"))
    return redirect(url_for("home"))


# ---------- change password with an email code ----------

@bp.route("/password/send", methods=["POST"])
@login_required
def password_send():
    send_code(g.user["email"], "reset")
    return redirect(url_for("account.password"))


@bp.route("/password", methods=["GET", "POST"])
@login_required
def password():
    if request.method == "POST":
        new = request.form.get("password", "")
        error = check_new_password(new, request.form.get("confirm", ""))
        if error is None:
            result = codes.check_code(g.user["email"], "reset", request.form.get("code", ""))
            if result == "ok":
                conn = get_db()
                conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                             (generate_password_hash(new), g.user["id"]))
                conn.commit()
                conn.close()
                flash(t("pw_changed"))
                return redirect(url_for("account.settings"))
            error = "code_" + result
        flash(t(error))
    return render_template("code.html", mode="change", email=g.user["email"])
