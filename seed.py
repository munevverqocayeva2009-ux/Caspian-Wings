"""seed.py - fills the database with airports and flights.

Run it with:  python seed.py
WARNING: it deletes everything first, including users and bookings.
"""

import math
from db import get_db, init_db

# (code, city, latitude, longitude)
AIRPORTS = [
    ("GYD", "Baku", 40.47, 50.05),
    ("IST", "Istanbul", 41.28, 28.75),
    ("TBS", "Tbilisi", 41.67, 44.95),
    ("DXB", "Dubai", 25.25, 55.36),
    ("DOH", "Doha", 25.27, 51.61),
    ("LHR", "London", 51.47, -0.45),
    ("CDG", "Paris", 49.01, 2.55),
    ("FRA", "Frankfurt", 50.04, 8.56),
    ("FCO", "Rome", 41.80, 12.24),
    ("MAD", "Madrid", 40.47, -3.56),
    ("WAW", "Warsaw", 52.17, 20.97),
    ("ALA", "Almaty", 43.35, 77.04),
    ("DEL", "Delhi", 28.56, 77.10),
    ("PEK", "Beijing", 40.08, 116.58),
    ("HND", "Tokyo", 35.55, 139.78),
    ("SIN", "Singapore", 1.36, 103.99),
    ("JFK", "New York", 40.64, -73.78),
    ("SYD", "Sydney", -33.95, 151.18),
    ("AMS", "Amsterdam", 52.31, 4.76),
    ("MUC", "Munich", 48.35, 11.79),
    ("ZRH", "Zurich", 47.46, 8.55),
    ("VIE", "Vienna", 48.11, 16.57),
    ("BCN", "Barcelona", 41.30, 2.08),
    ("LIS", "Lisbon", 38.77, -9.13),
    ("ATH", "Athens", 37.94, 23.94),
    ("CPH", "Copenhagen", 55.62, 12.66),
    ("ARN", "Stockholm", 59.65, 17.92),
    ("PRG", "Prague", 50.10, 14.26),
    ("BUD", "Budapest", 47.44, 19.26),
    ("DUB", "Dublin", 53.42, -6.27),
    ("SVO", "Moscow", 55.97, 37.41),
    ("AYT", "Antalya", 36.90, 30.80),
    ("AUH", "Abu Dhabi", 24.43, 54.65),
    ("RUH", "Riyadh", 24.96, 46.70),
    ("CAI", "Cairo", 30.12, 31.41),
    ("TAS", "Tashkent", 41.26, 69.28),
    ("NQZ", "Astana", 51.02, 71.47),
    ("BOM", "Mumbai", 19.09, 72.87),
    ("BKK", "Bangkok", 13.69, 100.75),
    ("HKG", "Hong Kong", 22.31, 113.91),
    ("PVG", "Shanghai", 31.14, 121.81),
    ("ICN", "Seoul", 37.46, 126.44),
    ("KUL", "Kuala Lumpur", 2.75, 101.71),
    ("LAX", "Los Angeles", 33.94, -118.41),
    ("ORD", "Chicago", 41.98, -87.90),
    ("YYZ", "Toronto", 43.68, -79.63),
    ("MEX", "Mexico City", 19.44, -99.07),
    ("GRU", "São Paulo", -23.43, -46.47),
    ("JNB", "Johannesburg", -26.14, 28.25),
    ("NBO", "Nairobi", -1.32, 36.93),
]

DEPARTURE_TIMES = ["08:30", "19:15"]   # every route flies twice a day


def distance_km(a, b):
    """Distance between two airports over the Earth's surface (haversine formula)."""
    lat1, lng1, lat2, lng2 = map(math.radians, (a[2], a[3], b[2], b[3]))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def add_minutes(time_text, minutes):
    """'08:30' + 200 minutes -> '11:50'. Adds ' +1' if it lands the next day."""
    hours, mins = map(int, time_text.split(":"))
    total = hours * 60 + mins + minutes
    days, total = divmod(total, 24 * 60)
    result = f"{total // 60:02d}:{total % 60:02d}"
    return result + (f" +{days}" if days else "")


def seed():
    """Create empty tables, then add every airport and every flight."""
    init_db()
    conn = get_db()
    conn.executemany("INSERT INTO airports VALUES (?, ?, ?, ?)", AIRPORTS)

    number = 100
    for origin in AIRPORTS:
        for destination in AIRPORTS:
            if origin == destination:
                continue
            km = distance_km(origin, destination)
            duration = round(km / 800 * 60 + 30)     # 800 km/h, plus 30 min
            price = round(40 + km * 0.07)            # longer flight, higher price
            for depart in DEPARTURE_TIMES:
                number += 1
                conn.execute(
                    """INSERT INTO flights
                       (flight_number, origin, destination, depart_time,
                        arrive_time, duration_min, base_price)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (f"CW{number}", origin[0], destination[0], depart,
                     add_minutes(depart, duration), duration, price),
                )

    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM flights").fetchone()[0]
    conn.close()
    print(f"Database ready: {len(AIRPORTS)} airports, {count} flights")


if __name__ == "__main__":
    seed()
