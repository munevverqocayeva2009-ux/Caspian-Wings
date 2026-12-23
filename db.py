"""db.py - opening the database and creating the tables."""

import os
import sqlite3

# The database file sits next to this file, whatever folder you run from
# The tests set AIRLINE_DB to a temporary file, so they never touch your real data
DATABASE = os.environ.get("AIRLINE_DB") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "airline.db")

# Raise this number whenever the tables change. app.py rebuilds an old database.
SCHEMA_VERSION = 4


def get_db():
    """Open the database. Rows can be read by name, like row["city"]."""
    conn = sqlite3.connect(DATABASE, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def schema_is_current():
    """True if the database file exists and has the newest tables."""
    if not os.path.exists(DATABASE):
        return False
    conn = get_db()
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    conn.close()
    return version == SCHEMA_VERSION


def init_db():
    """Delete all tables and create empty new ones. WARNING: deletes all data."""
    conn = get_db()
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.executescript("""
        DROP TABLE IF EXISTS seats;
        DROP TABLE IF EXISTS passengers;
        DROP TABLE IF EXISTS bookings;
        DROP TABLE IF EXISTS cards;
        DROP TABLE IF EXISTS identities;
        DROP TABLE IF EXISTS codes;
        DROP TABLE IF EXISTS users;
        DROP TABLE IF EXISTS flights;
        DROP TABLE IF EXISTS airports;

        CREATE TABLE airports (
            code TEXT PRIMARY KEY,          -- e.g. GYD
            city TEXT NOT NULL,             -- English name (translations are in i18n.py)
            lat  REAL NOT NULL,             -- position on the globe
            lng  REAL NOT NULL
        );

        -- Each flight repeats every day, so the date is stored on the booking
        CREATE TABLE flights (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            flight_number TEXT NOT NULL,
            origin        TEXT NOT NULL REFERENCES airports(code),
            destination   TEXT NOT NULL REFERENCES airports(code),
            depart_time   TEXT NOT NULL,     -- "08:30"
            arrive_time   TEXT NOT NULL,     -- "11:14" or "02:10 +1"
            duration_min  INTEGER NOT NULL,
            base_price    REAL NOT NULL      -- price on a cheap (green) day
        );

        CREATE TABLE users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            email         TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,     -- never the real password
            verified      INTEGER NOT NULL DEFAULT 0,   -- 1 after the 6-digit email code
            language      TEXT NOT NULL DEFAULT 'en',
            failed_logins INTEGER NOT NULL DEFAULT 0,   -- wrong passwords in a row
            locked_until  REAL,                         -- login blocked until this time
            home_airport  TEXT NOT NULL DEFAULT 'GYD',  -- Settings: where the globe starts
            seat_pref     TEXT NOT NULL DEFAULT '',     -- Settings: '', 'window' or 'aisle'
            booking_emails INTEGER NOT NULL DEFAULT 1,  -- Settings: email a confirmation after paying
            last_login    REAL,                         -- shown in Settings -> Security
            created_at    TEXT NOT NULL
        );

        -- 6-digit codes sent by email (verify account, reset password)
        CREATE TABLE codes (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            email      TEXT NOT NULL,
            purpose    TEXT NOT NULL,        -- verify / reset
            code_hash  TEXT NOT NULL,        -- hashed, like passwords
            expires_at REAL NOT NULL,
            attempts   INTEGER NOT NULL DEFAULT 0,
            sent_at    REAL NOT NULL
        );

        -- Saved travellers ("Me", "Mum"...), reusable on the passenger form
        CREATE TABLE identities (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER NOT NULL REFERENCES users(id),
            label           TEXT NOT NULL,
            first_name      TEXT NOT NULL,
            last_name       TEXT NOT NULL,
            birth_date      TEXT NOT NULL,
            gender          TEXT NOT NULL,
            nationality     TEXT NOT NULL,
            passport_no     TEXT NOT NULL,
            passport_expiry TEXT NOT NULL,
            fin             TEXT NOT NULL DEFAULT ''
        );

        -- Saved (fake) cards. Only the last 4 digits are kept, never the full number.
        -- The "CVV" typed by the user is the card's balance in this demo.
        CREATE TABLE cards (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            label   TEXT NOT NULL,
            holder  TEXT NOT NULL,
            brand   TEXT NOT NULL,
            last4   TEXT NOT NULL,
            expiry  TEXT NOT NULL,           -- "MM/YY"
            balance INTEGER NOT NULL
        );

        CREATE TABLE bookings (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            reference        TEXT NOT NULL UNIQUE,   -- e.g. K7QF2M
            user_id          INTEGER NOT NULL REFERENCES users(id),
            flight_id        INTEGER NOT NULL REFERENCES flights(id),
            flight_date      TEXT NOT NULL,          -- "2027-01-20"
            return_flight_id INTEGER REFERENCES flights(id),   -- empty for one-way
            return_date      TEXT,
            passengers       INTEGER NOT NULL,
            extra_handbags   INTEGER NOT NULL DEFAULT 0,
            bags_23          INTEGER NOT NULL DEFAULT 0,
            bags_32          INTEGER NOT NULL DEFAULT 0,
            fare_per_person  INTEGER NOT NULL,
            return_fare      INTEGER,
            total_price      INTEGER NOT NULL,
            status           TEXT NOT NULL,          -- pending / paid / expired
            hold_until       REAL,                   -- when the 10 minutes end
            paid_with        TEXT,                   -- e.g. "Visa •••• 4242"
            created_at       TEXT NOT NULL,
            paid_at          TEXT
        );

        CREATE TABLE passengers (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id      INTEGER NOT NULL REFERENCES bookings(id),
            first_name      TEXT NOT NULL,
            last_name       TEXT NOT NULL,
            birth_date      TEXT NOT NULL,
            gender          TEXT NOT NULL,
            nationality     TEXT NOT NULL,
            passport_no     TEXT NOT NULL,
            passport_expiry TEXT NOT NULL,
            fin             TEXT NOT NULL DEFAULT '',
            seat            TEXT,                   -- outbound seat, after payment
            return_seat     TEXT                    -- return seat, after payment
        );

        -- No row here means the seat is free.
        -- UNIQUE stops two bookings from getting the same seat.
        CREATE TABLE seats (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id  INTEGER NOT NULL REFERENCES bookings(id),
            flight_id   INTEGER NOT NULL REFERENCES flights(id),
            flight_date TEXT NOT NULL,
            seat        TEXT NOT NULL,              -- e.g. "12A"
            status      TEXT NOT NULL,              -- held / booked
            held_until  REAL,                       -- only for held seats
            UNIQUE (flight_id, flight_date, seat)
        );
    """)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.commit()
    conn.close()
