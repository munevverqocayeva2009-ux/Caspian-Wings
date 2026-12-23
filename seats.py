"""seats.py - the seat map and the 10-minute seat hold.

Rules:
1. Picking a seat saves it as "held" until the booking's hold time ends.
2. The 10 minutes start at the FIRST seat picked (on any flight of the booking).
   Picking more seats does not add time.
3. Expired holds are deleted every time seats are read or changed. No background job.
4. Payment checks everything again, so nobody can pay for an expired hold.
5. UNIQUE(flight_id, flight_date, seat) in the database stops double booking.

A round trip has two "legs": "out" (outbound) and "ret" (return).
Each passenger needs one seat on each leg.
"""

import os
import random
import sqlite3
import time

from db import get_db

# 10 minutes. For a demo, start the app with the HOLD_SECONDS setting, e.g. 30.
HOLD_SECONDS = int(os.environ.get("HOLD_SECONDS", 10 * 60))

ROWS = 20
LETTERS = "ABCDEF"
ALL_SEATS = [f"{row}{letter}" for row in range(1, ROWS + 1) for letter in LETTERS]

# What kind of seat is it?
WINDOW = "AF"            # next to a window
MIDDLE = "BE"
AISLE = "CD"             # next to the corridor
EXIT_ROWS = {10}         # emergency exit rows (over the wings)
LEGROOM_ROWS = {1, 10}   # more space for your legs


def seat_features(seat):
    """e.g. "10A" -> ["window", "legroom", "exit"]"""
    row, letter = int(seat[:-1]), seat[-1]
    features = ["window" if letter in WINDOW else "aisle" if letter in AISLE else "middle"]
    if row in LEGROOM_ROWS:
        features.append("legroom")
    if row in EXIT_ROWS:
        features.append("exit")
    if row <= 3:
        features.append("front")
    return features


def legs_of(booking):
    """["out"] for one-way, ["out", "ret"] for a round trip."""
    return ["out", "ret"] if booking["return_flight_id"] else ["out"]


def leg_flight(booking, leg):
    """The (flight id, date) of one leg of the booking."""
    if leg == "ret":
        return booking["return_flight_id"], booking["return_date"]
    return booking["flight_id"], booking["flight_date"]


def demo_taken(flight_id, flight_date):
    """Seats 'already sold' to imaginary passengers, so the plane isn't empty.
    Fixed seed: the same flight and date always have the same taken seats."""
    rng = random.Random(f"taken-{flight_id}-{flight_date}")
    return set(rng.sample(ALL_SEATS, k=rng.randint(20, 45)))


def clear_expired(conn, flight_id, flight_date, now):
    """Free every held seat on this flight whose time has run out."""
    conn.execute(
        """DELETE FROM seats
           WHERE flight_id = ? AND flight_date = ?
             AND status = 'held' AND held_until < ?""",
        (flight_id, flight_date, now),
    )


def hold_is_over(booking, now=None):
    """True if this booking's 10 minutes have started and run out."""
    now = now or time.time()
    return booking["hold_until"] is not None and now > booking["hold_until"]


def seconds_left(booking):
    """Whole seconds left on the hold, or None if no seat is picked yet."""
    if booking["hold_until"] is None:
        return None
    return max(0, int(booking["hold_until"] - time.time()))


def seat_map(booking, leg):
    """Status of every seat on one leg, as this booking's user sees it:
    free (green), held (yellow, someone else), taken (red), mine (blue)."""
    flight_id, flight_date = leg_flight(booking, leg)
    conn = get_db()
    clear_expired(conn, flight_id, flight_date, time.time())
    conn.commit()
    rows = conn.execute(
        "SELECT seat, status, booking_id FROM seats WHERE flight_id = ? AND flight_date = ?",
        (flight_id, flight_date),
    ).fetchall()
    conn.close()

    statuses = {seat: "free" for seat in ALL_SEATS}
    for seat in demo_taken(flight_id, flight_date):
        statuses[seat] = "taken"
    for row in rows:
        if row["booking_id"] == booking["id"]:
            statuses[row["seat"]] = "mine"
        elif row["status"] == "booked":
            statuses[row["seat"]] = "taken"
        else:
            statuses[row["seat"]] = "held"
    return statuses


def seat_sort_key(seat):
    """Sort '2A' before '10A' (by row number, then letter)."""
    return int(seat[:-1]), seat[-1]


def my_seats(booking, leg, conn=None):
    """The seats this booking holds on one leg, e.g. ["3A", "3B"]."""
    flight_id, flight_date = leg_flight(booking, leg)
    own = conn is None
    conn = conn or get_db()
    rows = conn.execute(
        "SELECT seat FROM seats WHERE booking_id = ? AND flight_id = ? AND flight_date = ?",
        (booking["id"], flight_id, flight_date),
    ).fetchall()
    if own:
        conn.close()
    return sorted((r["seat"] for r in rows), key=seat_sort_key)


def toggle_seat(booking, leg, seat):
    """Pick a free seat, or un-pick one of mine. Returns (ok, message key)."""
    if leg not in legs_of(booking) or seat not in ALL_SEATS:
        return False, "seat_missing"
    flight_id, flight_date = leg_flight(booking, leg)
    if seat in demo_taken(flight_id, flight_date):
        return False, "seat_taken"

    now = time.time()
    conn = get_db()
    try:
        # BEGIN IMMEDIATE locks the database, so two people can't change seats at once
        conn.execute("BEGIN IMMEDIATE")
        fresh = conn.execute("SELECT * FROM bookings WHERE id = ?", (booking["id"],)).fetchone()
        if fresh["status"] != "pending":
            conn.rollback()
            return False, "booking_locked"
        if hold_is_over(fresh, now):
            conn.rollback()
            return False, "time_up"

        clear_expired(conn, flight_id, flight_date, now)
        mine = my_seats(fresh, leg, conn)

        # Clicking one of my seats again releases it
        if seat in mine:
            conn.execute("DELETE FROM seats WHERE booking_id = ? AND flight_id = ? AND seat = ?",
                         (fresh["id"], flight_id, seat))
            conn.commit()
            return True, "seat_released"

        if len(mine) >= fresh["passengers"]:
            conn.rollback()
            return False, "seat_limit"

        # The clock starts with the first seat, and is never extended
        hold_until = fresh["hold_until"]
        if hold_until is None:
            hold_until = now + HOLD_SECONDS
            conn.execute("UPDATE bookings SET hold_until = ? WHERE id = ?", (hold_until, fresh["id"]))

        conn.execute(
            """INSERT INTO seats (booking_id, flight_id, flight_date, seat, status, held_until)
               VALUES (?, ?, ?, ?, 'held', ?)""",
            (fresh["id"], flight_id, flight_date, seat, hold_until),
        )
        conn.commit()
        return True, "seat_held"
    except sqlite3.IntegrityError:
        # The UNIQUE rule fired: someone else has this seat
        conn.rollback()
        return False, "seat_race"
    finally:
        conn.close()


def all_seats_chosen(booking):
    """True if every passenger has a seat on every leg."""
    return all(len(my_seats(booking, leg)) == booking["passengers"] for leg in legs_of(booking))


def expire_booking(booking_id):
    """Mark a pending booking as expired and free its seats."""
    conn = get_db()
    conn.execute("DELETE FROM seats WHERE booking_id = ? AND status = 'held'", (booking_id,))
    conn.execute("UPDATE bookings SET status = 'expired' WHERE id = ? AND status = 'pending'",
                 (booking_id,))
    conn.commit()
    conn.close()


def confirm_payment(booking, paid_with):
    """Turn held seats into booked seats. Returns (ok, message key).
    Checks again that the time hasn't run out and every passenger has a seat."""
    now = time.time()
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fresh = conn.execute("SELECT * FROM bookings WHERE id = ?", (booking["id"],)).fetchone()
        if fresh["status"] == "paid":
            conn.rollback()
            return True, "already_paid"
        if fresh["status"] != "pending" or hold_is_over(fresh, now):
            conn.rollback()
            return False, "time_up"

        seats_by_leg = {leg: my_seats(fresh, leg, conn) for leg in legs_of(fresh)}
        if any(len(s) != fresh["passengers"] for s in seats_by_leg.values()):
            conn.rollback()
            return False, "need_all_seats"

        conn.execute("UPDATE seats SET status = 'booked', held_until = NULL WHERE booking_id = ?",
                     (fresh["id"],))
        conn.execute(
            "UPDATE bookings SET status = 'paid', paid_with = ?, paid_at = datetime('now') WHERE id = ?",
            (paid_with, fresh["id"]))

        # Give the seats to the passengers, in order
        people = conn.execute("SELECT id FROM passengers WHERE booking_id = ? ORDER BY id",
                              (fresh["id"],)).fetchall()
        for i, person in enumerate(people):
            conn.execute("UPDATE passengers SET seat = ?, return_seat = ? WHERE id = ?",
                         (seats_by_leg["out"][i],
                          seats_by_leg["ret"][i] if "ret" in seats_by_leg else None,
                          person["id"]))
        conn.commit()
        return True, "paid_ok"
    finally:
        conn.close()
