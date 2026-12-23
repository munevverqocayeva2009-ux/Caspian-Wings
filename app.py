"""app.py - the website's pages (routes) for searching and booking.

Order of a booking:
  /                      globe, calendar and flights (one-way or round trip)
  /book/start            remembers the chosen flight(s)
  /book/baggage          baggage (anyone)
  /book/passengers       names, passport, FIN   (login required from here on)
  /book/<ref>/seats      seat map, 10-minute hold starts
  /book/<ref>/payment    card payment (the CVV is the card's money)
  /ticket/<ref>          boarding passes (can be downloaded as pictures)

Other files: auth.py (login), account.py (settings), seats.py, pricing.py,
payments.py, identities.py, i18n.py + translations.py (languages).
"""

import os
import secrets
import string
from datetime import date, datetime, timedelta

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)

import seats
from account import bp as account_bp
from auth import bp as auth_bp, login_required
from db import get_db, schema_is_current
from i18n import (LANGUAGES, city, current_lang, fmt_date, js_texts, legal_text, month_year,
                  nationality_name, t, weekday_names)
from identities import FIELDS, check_identity, read_identity, save_identity, user_identities
from payments import (card_name, expiry_is_valid, get_card, give_money_back, read_new_card,
                      save_card, take_money, user_cards)
from pricing import BAGGAGE, INCLUDED_BAGGAGE, build_calendar, day_colour, day_price, is_bookable, price_breakdown
from seed import seed
from envfile import load_env_file
from mailer import email_is_configured, send_email
from security import setup_security
from translations import MONTHS_SHORT, NATIONALITIES

load_env_file()          # private settings (Gmail, secret key) from the .env file

app = Flask(__name__)
setup_security(app)      # secret key, CSRF tokens, security headers (security.py)

# Speed: browsers keep static files (globe, pictures, fonts) for a week instead of
# downloading them on every visit. Each link gets "?v=<time the file changed>", so after
# you edit a CSS or JS file, browsers fetch the new version straight away.
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 7 * 24 * 3600


@app.url_defaults
def add_static_version(endpoint, values):
    if endpoint == "static" and "filename" in values:
        path = os.path.join(app.static_folder, values["filename"])
        if os.path.isfile(path):
            values["v"] = int(os.path.getmtime(path))


app.register_blueprint(auth_bp)
app.register_blueprint(account_bp)

# First run, or the tables changed: create and fill the database
if not schema_is_current():
    seed()

MAX_PASSENGERS = 6


# ---------- small helpers ----------

def to_int(value, default, low, high):
    """Turn text into a whole number between low and high."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


def parse_day(text):
    """'2027-01-20' -> date, or None if it isn't a valid bookable date."""
    try:
        day = date.fromisoformat(text or "")
    except ValueError:
        return None
    return day if is_bookable(day) else None


def get_flight(flight_id):
    """One flight, with both cities' names in the current language."""
    conn = get_db()
    row = conn.execute(
        """SELECT f.*, a.city AS origin_city, b.city AS destination_city
           FROM flights f
           JOIN airports a ON a.code = f.origin
           JOIN airports b ON b.code = f.destination
           WHERE f.id = ?""",
        (flight_id,),
    ).fetchone()
    conn.close()
    if row is None:
        return None
    flight = dict(row)
    flight["origin_city"] = city(flight["origin"], flight["origin_city"])
    flight["destination_city"] = city(flight["destination"], flight["destination_city"])
    return flight


def route_base_price(origin, destination):
    """Cheapest base price on a route, or None if there is no such route."""
    conn = get_db()
    row = conn.execute(
        "SELECT MIN(base_price) FROM flights WHERE origin = ? AND destination = ?",
        (origin, destination),
    ).fetchone()
    conn.close()
    return row[0]


def new_reference():
    """A random 6-letter booking code like K7QF2M."""
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(6))


def load_my_booking(reference):
    """Find a booking by its code. Stops users from opening other people's bookings."""
    conn = get_db()
    booking = conn.execute(
        "SELECT * FROM bookings WHERE reference = ? AND user_id = ?",
        (reference, g.user["id"]),
    ).fetchone()
    conn.close()
    if booking is None:
        abort(404)
    return booking


def back_to_flights(booking):
    """The home page, opened on this booking's route and date."""
    flight = get_flight(booking["flight_id"])
    return url_for("explore_page", origin=flight["origin"], destination=flight["destination"],
                   date=booking["flight_date"], passengers=booking["passengers"])


def check_still_pending(booking):
    """If the booking is paid or its time ran out, say where to go instead."""
    if booking["status"] == "paid":
        return redirect(url_for("ticket", reference=booking["reference"]))
    if booking["status"] == "expired" or seats.hold_is_over(booking):
        seats.expire_booking(booking["id"])
        flash(t("time_up_flash"))
        return redirect(back_to_flights(booking))
    return None


def step_urls(booking=None):
    """Which steps of the 1-5 bar can be clicked: {step number: address}.
    You can jump to any step you have already reached."""
    if booking is None:                       # no booking yet: only baggage and names
        trip = session.get("trip")
        urls = {}
        if trip:
            urls[1] = url_for("baggage")
            if trip.get("reached", 1) >= 2:
                urls[2] = url_for("passengers")
        return urls
    ref = booking["reference"]
    if booking["status"] == "paid":           # paid: nothing can change any more
        return {5: url_for("ticket", reference=ref)}
    urls = {1: url_for("edit_baggage", reference=ref),
            2: url_for("edit_passengers", reference=ref),
            3: url_for("choose_seats", reference=ref)}
    if seats.all_seats_chosen(booking):
        urls[4] = url_for("payment", reference=ref)
    return urls


def pending_ref():
    """The booking already made for this trip (if any, and still pending)."""
    trip = session.get("trip")
    if not trip or not trip.get("ref") or g.user is None:
        return None
    conn = get_db()
    row = conn.execute("SELECT status FROM bookings WHERE reference = ? AND user_id = ?",
                       (trip["ref"], g.user["id"])).fetchone()
    conn.close()
    return trip["ref"] if row and row["status"] == "pending" else None


@app.context_processor
def add_helpers_to_pages():
    """Things every page can use: t(), the language list, the route in the top bar..."""
    trip = session.get("trip")
    route = None
    if trip:
        flight = get_flight(trip["flight_id"])
        if flight:
            route = (flight["origin_city"], flight["destination_city"], bool(trip.get("return_flight_id")))
    return {"t": t, "lang": current_lang(), "languages": LANGUAGES, "trip_route": route,
            "fmt_date": fmt_date, "js_texts": js_texts, "nationality_name": nationality_name,
            "legal_text": legal_text, "month_year": month_year}


# ---------- home page and its data (no login needed) ----------

def airports_for_globe():
    conn = get_db()
    airports = [dict(row) for row in conn.execute("SELECT * FROM airports")]
    conn.close()
    for airport in airports:
        airport["city"] = city(airport["code"], airport["city"])
    airports.sort(key=lambda a: a["city"])
    return airports


FEATURED = ["IST", "DXB", "LHR"]      # routes from Baku shown on the opening page


@app.route("/")
@app.route("/explore", endpoint="explore_page")
def home():
    """The globe page. "/" first shows the opening page (intro); "Get started" brings the globe forward.
    "/explore" (or any link with a route in it) skips the intro."""
    intro = request.path == "/" and not request.args
    featured = []
    for code in FEATURED:
        featured.append({"code": code, "city": city(code), "price": round(route_base_price("GYD", code))})
    return render_template("home.html", airports=airports_for_globe(), max_passengers=MAX_PASSENGERS,
                           weekdays=weekday_names(), intro=intro, featured=featured)


# ---------- legal pages and files for search engines ----------

@app.route("/privacy")
def privacy():
    return render_template("legal.html", page="privacy", contact=os.environ.get("MAIL_USERNAME", ""))


@app.route("/terms")
def terms():
    return render_template("legal.html", page="terms", contact=os.environ.get("MAIL_USERNAME", ""))


@app.route("/robots.txt")
def robots_txt():
    """Tells search engines what they may index. Private pages are excluded."""
    lines = ["User-agent: *", "Disallow: /book/", "Disallow: /api/", "Disallow: /settings/",
             "Disallow: /ticket/", "Disallow: /my-trips", "Disallow: /verify", "Disallow: /reset",
             "Allow: /", f"Sitemap: {url_for('sitemap_xml', _external=True)}"]
    return app.response_class("\n".join(lines) + "\n", mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    pages = [url_for(name, _external=True) for name in ("home", "privacy", "terms")]
    pages.append(url_for("explore_page", _external=True))
    body = "".join(f"<url><loc>{page}</loc></url>" for page in pages)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'
    return app.response_class(xml, mimetype="application/xml")


@app.route("/api/calendar")
def api_calendar():
    """Calendar colours and prices for a route, as JSON for the panel."""
    origin = request.args.get("origin", "")
    destination = request.args.get("destination", "")
    base = route_base_price(origin, destination)
    if origin == destination or base is None:
        return jsonify(error=t("no_route")), 404
    months = build_calendar(origin, destination, base)
    for month in months:
        month["name"] = month_year(month["month"], month["year"])
        month["short"] = MONTHS_SHORT[current_lang()][month["month"] - 1]
    return jsonify(months=months)


@app.route("/api/flights")
def api_flights():
    """The flights on one day, with that day's price, as JSON."""
    origin = request.args.get("origin", "")
    destination = request.args.get("destination", "")
    passengers = to_int(request.args.get("passengers"), 1, 1, MAX_PASSENGERS)
    day = parse_day(request.args.get("date"))
    if day is None:
        return jsonify(error=t("date_bad")), 400

    # Python works out the colour again, so the browser can't fake the price
    colour = day_colour(origin, destination, day, date.today())

    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM flights WHERE origin = ? AND destination = ? ORDER BY depart_time",
        (origin, destination),
    ).fetchall()
    conn.close()

    flights = []
    for row in rows:
        price = day_price(row["base_price"], colour)
        flights.append({
            "id": row["id"],
            "number": row["flight_number"],
            "depart": row["depart_time"],
            "arrive": row["arrive_time"],
            "duration": f"{row['duration_min'] // 60}h {row['duration_min'] % 60:02d}m",
            "price": price,
            "total": price * passengers,
        })
    return jsonify(colour=colour, colour_name=t("colour_" + colour), date=day.isoformat(),
                   date_text=fmt_date(day, "long"), flights=flights)


# ---------- booking steps ----------

@app.route("/book/start")
def book_start():
    """Remember the chosen flight(s), date(s) and passengers, then go to baggage."""
    flight = get_flight(request.args.get("flight_id"))
    day = parse_day(request.args.get("date"))
    passengers = to_int(request.args.get("passengers"), 1, 1, MAX_PASSENGERS)
    if flight is None or day is None:
        flash(t("choose_again"))
        return redirect(url_for("explore_page"))

    trip = {"flight_id": flight["id"], "date": day.isoformat(), "passengers": passengers,
            "bags": {field: 0 for field in BAGGAGE}, "return_flight_id": None, "return_date": None}

    # Round trip: the return must go back the same way, on a later day
    if request.args.get("return_flight_id"):
        back = get_flight(request.args.get("return_flight_id"))
        back_day = parse_day(request.args.get("return_date"))
        if (back is None or back_day is None or back_day <= day
                or back["origin"] != flight["destination"] or back["destination"] != flight["origin"]):
            flash(t("choose_again"))
            return redirect(url_for("explore_page"))
        trip["return_flight_id"] = back["id"]
        trip["return_date"] = back_day.isoformat()

    session["trip"] = trip
    return redirect(url_for("baggage"))


def current_trip():
    """The trip being booked, with its flights and prices worked out again."""
    trip = session.get("trip")
    if not trip:
        return None
    legs = [(trip["flight_id"], trip["date"])]
    if trip.get("return_flight_id"):
        legs.append((trip["return_flight_id"], trip["return_date"]))

    flights = []
    for flight_id, day_text in legs:
        flight, day = get_flight(flight_id), parse_day(day_text)
        if flight is None or day is None:
            return None
        colour = day_colour(flight["origin"], flight["destination"], day, date.today())
        flights.append({"flight": flight, "day": day, "fare": day_price(flight["base_price"], colour)})

    lines, total = price_breakdown([f["fare"] for f in flights], trip["passengers"], trip["bags"])
    return {"legs": flights, "flight": flights[0]["flight"], "day": flights[0]["day"],
            "passengers": trip["passengers"], "bags": trip["bags"], "lines": lines, "total": total}


@app.route("/book/baggage", methods=["GET", "POST"])
def baggage():
    trip = current_trip()
    if trip is None:
        return redirect(url_for("home"))
    if pending_ref():                     # booking already made: change that one
        return redirect(url_for("edit_baggage", reference=pending_ref()))

    if request.method == "POST":
        # Each extra: from 0 up to 2 per passenger
        limit = trip["passengers"] * 2
        saved = session["trip"]
        saved["bags"] = {field: to_int(request.form.get(field), 0, 0, limit) for field in BAGGAGE}
        saved["reached"] = max(saved.get("reached", 1), 2)
        session["trip"] = saved           # tell Flask the session changed
        return redirect(url_for("passengers"))

    fares_total = sum(leg["fare"] for leg in trip["legs"]) * trip["passengers"]
    return render_template("baggage.html", trip=trip, baggage=BAGGAGE, included=INCLUDED_BAGGAGE,
                           fares_total=fares_total, step=1, step_urls=step_urls())


def read_people(count, last_flight):
    """Read and check every passenger on the form. Returns (people, error message or None)."""
    people, error = [], None
    for i in range(count):
        person = read_identity(request.form, f"p{i}_")
        person["save"] = request.form.get(f"p{i}_save") == "1"
        person["label"] = request.form.get(f"p{i}_label", "")
        person["photo_ok"] = request.form.get(f"p{i}_photo_ok") == "1"
        people.append(person)
        if error:
            continue
        problem = check_identity(person, last_flight)
        if problem is None and not person["photo_ok"]:
            problem = "photo_needed"
        if problem:
            error = t("passenger_n", n=i + 1) + ": " + t(problem)
    return people, error


def save_chosen_identities(people):
    for person in people:
        if person["save"]:
            save_identity(g.user["id"], person["label"], person)


@app.route("/book/passengers", methods=["GET", "POST"])
@login_required
def passengers():
    trip = current_trip()
    if trip is None:
        return redirect(url_for("home"))
    if pending_ref():                     # booking already made: change that one
        return redirect(url_for("edit_passengers", reference=pending_ref()))

    people = [{} for _ in range(trip["passengers"])]
    if request.method == "POST":
        people, error = read_people(trip["passengers"], trip["legs"][-1]["day"])
        if error is None:
            save_chosen_identities(people)
            reference = create_booking(trip, people)
            saved = session["trip"]
            saved["ref"] = reference      # going back now changes this booking
            session["trip"] = saved
            return redirect(url_for("choose_seats", reference=reference))
        flash(error)

    return render_template("passengers.html", trip=trip, people=people,
                           saved=[dict(i) for i in user_identities(g.user["id"])],
                           nationalities=NATIONALITIES, step=2, step_urls=step_urls())


# ---------- going back to change an existing booking ----------

@app.route("/book/<reference>/baggage", methods=["GET", "POST"])
@login_required
def edit_baggage(reference):
    """Change the baggage of a booking that is waiting for payment."""
    booking = load_my_booking(reference)
    stop = check_still_pending(booking)
    if stop:
        return stop
    trip = booking_summary(booking)

    if request.method == "POST":
        limit = booking["passengers"] * 2
        bags = {field: to_int(request.form.get(field), 0, 0, limit) for field in BAGGAGE}
        lines, total = price_breakdown([leg["fare"] for leg in trip["legs"]], booking["passengers"], bags)
        conn = get_db()
        conn.execute("UPDATE bookings SET extra_handbags = ?, bags_23 = ?, bags_32 = ?, total_price = ? WHERE id = ?",
                     (bags["extra_handbags"], bags["bags_23"], bags["bags_32"], total, booking["id"]))
        conn.commit()
        conn.close()
        return redirect(url_for("edit_passengers", reference=reference))

    fares_total = sum(leg["fare"] for leg in trip["legs"]) * trip["passengers"]
    return render_template("baggage.html", trip=trip, baggage=BAGGAGE, included=INCLUDED_BAGGAGE,
                           fares_total=fares_total, step=1, step_urls=step_urls(booking))


@app.route("/book/<reference>/passengers", methods=["GET", "POST"])
@login_required
def edit_passengers(reference):
    """Change the passenger details of a booking that is waiting for payment."""
    booking = load_my_booking(reference)
    stop = check_still_pending(booking)
    if stop:
        return stop
    trip = booking_summary(booking)

    conn = get_db()
    rows = conn.execute("SELECT * FROM passengers WHERE booking_id = ? ORDER BY id", (booking["id"],)).fetchall()
    conn.close()
    people = [dict(row, photo_ok=True) for row in rows]      # photos were already checked

    if request.method == "POST":
        people, error = read_people(len(rows), trip["legs"][-1]["day"])
        if error is None:
            save_chosen_identities(people)
            conn = get_db()
            for row, person in zip(rows, people):
                conn.execute(f"UPDATE passengers SET {', '.join(f + ' = ?' for f in FIELDS)} WHERE id = ?",
                             (*[person[f] for f in FIELDS], row["id"]))
            conn.commit()
            conn.close()
            return redirect(url_for("choose_seats", reference=reference))
        flash(error)

    return render_template("passengers.html", trip=trip, people=people,
                           saved=[dict(i) for i in user_identities(g.user["id"])],
                           nationalities=NATIONALITIES, step=2, step_urls=step_urls(booking))


def create_booking(trip, people):
    """Save a pending booking and its passengers. Returns the booking code."""
    conn = get_db()
    reference = new_reference()
    while conn.execute("SELECT 1 FROM bookings WHERE reference = ?", (reference,)).fetchone():
        reference = new_reference()

    out = trip["legs"][0]
    back = trip["legs"][1] if len(trip["legs"]) == 2 else None
    cur = conn.execute(
        """INSERT INTO bookings
           (reference, user_id, flight_id, flight_date, return_flight_id, return_date,
            passengers, extra_handbags, bags_23, bags_32, fare_per_person, return_fare,
            total_price, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
        (reference, g.user["id"], out["flight"]["id"], out["day"].isoformat(),
         back["flight"]["id"] if back else None, back["day"].isoformat() if back else None,
         trip["passengers"], trip["bags"]["extra_handbags"], trip["bags"]["bags_23"],
         trip["bags"]["bags_32"], out["fare"], back["fare"] if back else None, trip["total"],
         datetime.now().isoformat(timespec="seconds")),
    )
    for person in people:
        conn.execute(
            f"INSERT INTO passengers (booking_id, {', '.join(FIELDS)}) VALUES (?, {', '.join('?' * len(FIELDS))})",
            (cur.lastrowid, *[person[f] for f in FIELDS]),
        )
    conn.commit()
    conn.close()
    return reference


def booking_summary(booking):
    """Flights and the bill, for the seat and payment pages."""
    legs = [{"flight": get_flight(booking["flight_id"]),
             "day": date.fromisoformat(booking["flight_date"]), "fare": booking["fare_per_person"]}]
    if booking["return_flight_id"]:
        legs.append({"flight": get_flight(booking["return_flight_id"]),
                     "day": date.fromisoformat(booking["return_date"]), "fare": booking["return_fare"]})
    bags = {field: booking[field] for field in BAGGAGE}
    lines, total = price_breakdown([leg["fare"] for leg in legs], booking["passengers"], bags)
    return {"legs": legs, "flight": legs[0]["flight"], "day": legs[0]["day"], "bags": bags,
            "passengers": booking["passengers"], "lines": lines, "total": total}


@app.route("/book/<reference>/seats")
@login_required
def choose_seats(reference):
    booking = load_my_booking(reference)
    stop = check_still_pending(booking)
    if stop:
        return stop
    return render_template("seats.html", booking=booking, trip=booking_summary(booking),
                           rows=seats.ROWS, letters=seats.LETTERS, exit_rows=seats.EXIT_ROWS,
                           legroom_rows=seats.LEGROOM_ROWS, legs=seats.legs_of(booking),
                           hold_minutes=seats.HOLD_SECONDS // 60, step=3, step_urls=step_urls(booking))


def seat_state(booking):
    """Everything the seat map needs for every leg, as JSON."""
    return {
        "legs": {leg: {"seats": seats.seat_map(booking, leg), "mine": seats.my_seats(booking, leg)}
                 for leg in seats.legs_of(booking)},
        "needed": booking["passengers"],
        "seconds_left": seats.seconds_left(booking),
    }


@app.route("/api/booking/<reference>/seats", methods=["GET", "POST"])
@login_required
def api_seats(reference):
    """GET: the seat maps (the page asks every few seconds).
    POST: pick or release one seat on one leg."""
    booking = load_my_booking(reference)
    if booking["status"] != "pending" or seats.hold_is_over(booking):
        return jsonify(expired=True, redirect=url_for("expired", reference=reference)), 409

    message, ok = None, True
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        ok, key = seats.toggle_seat(booking, str(data.get("leg", "out")), str(data.get("seat", "")).upper())
        message = t("msg_" + key)
        booking = load_my_booking(reference)      # hold_until may have just been set

    state = seat_state(booking)
    state.update(ok=ok, message=message)
    return jsonify(state)


@app.route("/book/<reference>/expired")
@login_required
def expired(reference):
    """The countdown reached zero: release the seats and go back to the flights."""
    booking = load_my_booking(reference)
    stop = check_still_pending(booking)
    if stop:
        return stop
    # Not over yet (the page's clock was a bit fast): go back to the seats
    return redirect(url_for("choose_seats", reference=reference))


@app.route("/book/<reference>/payment", methods=["GET", "POST"])
@login_required
def payment(reference):
    booking = load_my_booking(reference)
    stop = check_still_pending(booking)
    if stop:
        return stop
    if not seats.all_seats_chosen(booking):
        flash(t("need_all_seats_flash"))
        return redirect(url_for("choose_seats", reference=reference))

    total = booking["total_price"]
    form = {}
    if request.method == "POST":
        result = pay(booking, total)
        if result == "paid":
            session.pop("trip", None)
            send_booking_email(booking)
            return redirect(url_for("ticket", reference=reference, new=1))
        if result == "time_up":
            flash(t("time_up_flash"))
            return redirect(back_to_flights(booking))
        # Failed: show the page again, keeping what was typed (but never the card number)
        form = {k: v for k, v in request.form.items() if k not in ("number", "cvv")}
        booking = load_my_booking(reference)

    chosen = {leg: seats.my_seats(booking, leg) for leg in seats.legs_of(booking)}
    return render_template("payment.html", booking=booking, trip=booking_summary(booking),
                           chosen=chosen, cards=user_cards(g.user["id"]), form=form,
                           seconds_left=seats.seconds_left(booking), step=4, step_urls=step_urls(booking))


def send_booking_email(booking):
    """After paying: email the booking details, if Gmail is set up and the user wants it (Settings)."""
    conn = get_db()
    wants = conn.execute("SELECT booking_emails FROM users WHERE id = ?", (g.user["id"],)).fetchone()
    conn.close()
    if not wants or not wants["booking_emails"] or not email_is_configured():
        return
    flight = get_flight(booking["flight_id"])
    route = f"{flight['origin_city']} → {flight['destination_city']}"
    if booking["return_flight_id"]:
        route += f" → {flight['origin_city']}"
    body = t("mail_body_booking", name=g.user["name"], route=route, ref=booking["reference"],
             day=fmt_date(date.fromisoformat(booking["flight_date"]), "long"), total=booking["total_price"],
             link=url_for("ticket", reference=booking["reference"], _external=True))
    send_email(g.user["email"], t("mail_subject_booking", ref=booking["reference"]), body)


def pay(booking, total):
    """Try to pay with a saved card or a new one. Returns "paid", "time_up" or "failed"."""
    choice = request.form.get("card_choice", "new")

    if choice.startswith("saved:"):
        card = get_card(to_int(choice[6:], 0, 0, 10**9), g.user["id"])
        if card is None:
            flash(t("card_missing"))
            return "failed"
        if not expiry_is_valid(card["expiry"]):
            flash(t("card_expiry_bad"))
            return "failed"
        if not take_money(card["id"], total):
            flash(t("pay_no_money", balance=card["balance"], total=total))
            return "failed"
        ok, key = seats.confirm_payment(booking, card_name(card))
        if not ok:
            give_money_back(card["id"], total)      # the seats were lost: refund
            return "time_up"
        return "paid"

    card, error = read_new_card(request.form)
    if error:
        flash(t(error))
        return "failed"
    if card["balance"] < total:
        flash(t("pay_no_money", balance=card["balance"], total=total))
        return "failed"
    ok, key = seats.confirm_payment(booking, card_name(card))
    if not ok:
        return "time_up"
    if request.form.get("save_card") == "1":
        card["balance"] -= total
        save_card(g.user["id"], request.form.get("card_label", "").strip()[:40], card)
    return "paid"


@app.route("/ticket/<reference>")
@login_required
def ticket(reference):
    booking = load_my_booking(reference)
    if booking["status"] != "paid":
        return redirect(url_for("choose_seats", reference=reference))

    conn = get_db()
    people = conn.execute("SELECT * FROM passengers WHERE booking_id = ? ORDER BY id",
                          (booking["id"],)).fetchall()
    conn.close()

    # One boarding pass per passenger per flight
    passes = []
    legs = [("out", booking["flight_id"], booking["flight_date"], "seat")]
    if booking["return_flight_id"]:
        legs.append(("ret", booking["return_flight_id"], booking["return_date"], "return_seat"))
    for leg, flight_id, day_text, seat_field in legs:
        flight = get_flight(flight_id)
        # Made-up gate and boarding time (40 minutes before departure)
        gate = "ABC"[flight_id % 3] + str(flight_id % 24 + 1)
        hours, minutes = map(int, flight["depart_time"].split(":"))
        board = (hours * 60 + minutes - 40) % (24 * 60)
        for person in people:
            passes.append({"leg": leg, "flight": flight, "day": date.fromisoformat(day_text),
                           "person": person, "seat": person[seat_field], "gate": gate,
                           "boarding": f"{board // 60:02d}:{board % 60:02d}"})

    first = get_flight(booking["flight_id"])
    return render_template("ticket.html", booking=booking, passes=passes, destination=first["destination_city"],
                           is_new=request.args.get("new") == "1", step=5, step_urls=step_urls(booking))


@app.route("/my-trips")
@login_required
def my_trips():
    conn = get_db()
    rows = conn.execute(
        """SELECT b.*, f.flight_number, f.depart_time, f.origin, f.destination
           FROM bookings b JOIN flights f ON f.id = b.flight_id
           WHERE b.user_id = ? AND b.status != 'expired'
           ORDER BY b.created_at DESC""",
        (g.user["id"],),
    ).fetchall()
    conn.close()
    trips = []
    for row in rows:
        trip = dict(row)
        trip["origin_city"] = city(row["origin"])
        trip["destination_city"] = city(row["destination"])
        trip["day"] = date.fromisoformat(row["flight_date"])
        trip["return_day"] = date.fromisoformat(row["return_date"]) if row["return_date"] else None
        trip["is_expired"] = row["status"] == "pending" and seats.hold_is_over(row)
        trips.append(trip)
    return render_template("my_trips.html", trips=trips)


@app.errorhandler(404)
def not_found(error):
    return render_template("message.html", title=t("not_found_title"),
                           message=t("not_found_text")), 404


if __name__ == "__main__":
    # debug=True only on your own computer. The real server (WSGI) never uses this line.
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1")
