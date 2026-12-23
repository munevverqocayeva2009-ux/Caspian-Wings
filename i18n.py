"""i18n.py - languages. The words themselves are in translations.py.

In templates:  {{ t("search_from") }}   or with a value:  {{ t("pax_n", n=2) }}
In Python:     flash(t("login_wrong"))
"""

from flask import session

from translations import (CITIES, JS_KEYS, LEGAL, MONTHS, MONTHS_SHORT, NATIONALITIES, TEXT,
                          WEEKDAYS, WEEKDAYS_SHORT)

LANGUAGES = {"en": "English", "tr": "Türkçe", "az": "Azərbaycanca"}
DEFAULT_LANGUAGE = "en"


def current_lang():
    """The visitor's language, saved in their session (English if none)."""
    lang = session.get("lang")
    return lang if lang in LANGUAGES else DEFAULT_LANGUAGE


def t(key, **values):
    """Translate one text. Falls back to English, then to the key itself."""
    entry = TEXT.get(key)
    if entry is None:
        return f"[[{key}]]"          # easy to spot a missing text on the page
    text = entry.get(current_lang()) or entry["en"]
    return text.format(**values) if values else text


def city(code, english=""):
    """City name in the current language, e.g. GYD -> Bakı (az), Bakü (tr)."""
    return CITIES.get(code, {}).get(current_lang()) or english


def month_year(month, year):
    return f"{MONTHS[current_lang()][month - 1]} {year}"


def weekday_names():
    return WEEKDAYS_SHORT[current_lang()]


def fmt_date(day, style="medium"):
    """long: Wednesday, 13 January 2027 · medium: Wed 13 Jan 2027 · short: 13 Jan 2027"""
    lang = current_lang()
    if style == "long":
        return f"{WEEKDAYS[lang][day.weekday()]}, {day.day} {MONTHS[lang][day.month - 1]} {day.year}"
    short = f"{day.day:02d} {MONTHS_SHORT[lang][day.month - 1]} {day.year}"
    if style == "short":
        return short
    return f"{WEEKDAYS_SHORT[lang][day.weekday()]} {short}"


def nationality_name(code):
    names = NATIONALITIES.get(code, {})
    return names.get(current_lang()) or names.get("en", code)


def js_texts():
    """The texts JavaScript needs, for window.T in the browser."""
    return {key: t(key) for key in JS_KEYS}


def legal_text(page):
    """The privacy policy or terms, as (heading, text) pairs, in the current language."""
    return LEGAL[page].get(current_lang()) or LEGAL[page]["en"]
