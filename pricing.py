"""pricing.py - calendar colours, ticket prices and baggage prices."""

import random
from datetime import date, timedelta

CALENDAR_DAYS = 120          # how many days ahead you can book
MULTIPLIER = {"green": 1.0, "yellow": 1.3, "red": 1.8}

# Holidays as (month, day). Same every year.
HOLIDAYS = {
    (12, 31), (1, 1), (1, 2),                       # New Year
    (3, 8),                                         # Women's Day
    (3, 20), (3, 21), (3, 22), (3, 23), (3, 24),    # Novruz
    (5, 9), (5, 28), (6, 15), (6, 26),
    (11, 8), (11, 9),
}

# Paid extras, per flight: field name -> price per item.
# Their names are in i18n.py ("bag_extra_handbags", ...).
BAGGAGE = {"extra_handbags": 15, "bags_23": 35, "bags_32": 55}
INCLUDED_BAGGAGE = ["inc_handbag", "inc_cabin"]


def is_holiday(day):
    """True if this date is a holiday."""
    return (day.month, day.day) in HOLIDAYS


def day_colour(origin, destination, day, today):
    """Decide if a day is red, yellow or green for this route.

    0-7 days away: red.  8-15: yellow (red if holiday).
    16-30: random yellow or green (red if holiday).  31+: green (yellow if holiday).
    """
    days_left = (day - today).days
    holiday = is_holiday(day)

    if days_left <= 7:
        return "red"
    if days_left <= 15:
        return "red" if holiday else "yellow"
    if days_left <= 30:
        if holiday:
            return "red"
        # Random, but with a fixed seed: the same route and date
        # always give the same answer, so prices never jump on refresh
        rng = random.Random(f"{origin}-{destination}-{day}")
        return "yellow" if rng.random() < 0.5 else "green"
    return "yellow" if holiday else "green"


def day_price(base_price, colour):
    """Price for one passenger on a day of this colour."""
    return round(base_price * MULTIPLIER[colour])


def is_bookable(day, today=None):
    """True if the date is today or later, and inside the calendar."""
    today = today or date.today()
    return today <= day < today + timedelta(days=CALENDAR_DAYS)


def build_calendar(origin, destination, base_price, today=None):
    """Every bookable day, with its colour and price, grouped by month."""
    today = today or date.today()
    months = []
    for i in range(CALENDAR_DAYS):
        day = today + timedelta(days=i)
        colour = day_colour(origin, destination, day, today)

        # Start a new month when the month changes (or on the first day)
        if not months or months[-1]["month"] != day.month:
            months.append({
                "month": day.month,
                "year": day.year,                # app.py adds the translated month name
                "blanks": day.weekday(),     # empty boxes before the first day (Mon = 0)
                "days": [],
            })
        months[-1]["days"].append({
            "date": day.isoformat(),
            "day": day.day,
            "colour": colour,
            "holiday": is_holiday(day),
            "price": day_price(base_price, colour),
        })
    return months


def price_breakdown(fares, passengers, bags):
    """All the lines of the bill, and the total.

    fares = [outbound fare] or [outbound fare, return fare], for one person.
    bags = {"bags_23": 1, ...}. Baggage is paid on every flight.
    Each line is (text key, values for the text, amount); the page translates the key.
    """
    flights = len(fares)
    if flights == 1:
        lines = [("bill_ticket", {"n": passengers}, fares[0] * passengers)]
    else:
        lines = [("bill_ticket_out", {"n": passengers}, fares[0] * passengers),
                 ("bill_ticket_ret", {"n": passengers}, fares[1] * passengers)]
    for field, price in BAGGAGE.items():
        count = bags.get(field, 0)
        if count:
            lines.append(("bag_" + field, {"n": count, "flights": flights}, price * count * flights))
    total = sum(amount for _, _, amount in lines)
    return lines, total
