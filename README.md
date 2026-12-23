# Caspian Wings: airline booking website

*Live demo:* https://mehemmed.pythonanywhere.com

Demo mode: email is not set up, so verification codes are shown on screen. Do not enter real personal data.

A class project built with **Python (Flask)** and **SQLite**.
You choose two cities on a 3D globe, a plane flies between them, then you pick a day
(one way or round trip), baggage, passenger and passport details, seats, and pay with a fake card.

**Features:** 3D globe · price calendar · one way / round trip · baggage · accounts with a
6-digit email code · forgot / change password · passport details with a (pretend) photo check ·
saved identities and saved cards · seat map with window / aisle / legroom / exit rows ·
10-minute seat hold · card payment where the CVV is the money on the card ·
boarding passes you can download as pictures · English, Turkish and Azerbaijani ·
50 major airports · month-by-month price calendar · sign in with a password or a code by email ·
Settings with trip overview, home airport, seat preference and booking emails.

**Design:** an elegant opening page ("The Art of Effortless Travel") with the globe on the right.
**Get started** brings the globe forward and the booking begins. Black, ivory and gold, Playfair Display
and Inter fonts (stored inside the project), glass top bar.

**Safety:** every form has a hidden CSRF token · 5 wrong passwords lock an account for 10 minutes ·
security headers · you can delete your account (and all its data) in Settings · Privacy policy and
Terms of use pages · only the last 4 digits of a card are stored · passport photos never leave the browser.

---

## 1. Run it on your computer (Windows)

1. Unzip the file. You get a folder called **airline**. Put it somewhere safe, e.g. **Documents**.
2. In VS Code: **File → Open Folder** → choose that folder.
3. **Terminal → New Terminal**, then type these one at a time:

```
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

4. Open **http://127.0.0.1:5000** in Chrome or Edge.

The database (`airline.db`) is created automatically the first time.
If you had the older version, the database is rebuilt automatically (old test accounts are deleted).
To stop the server: click the terminal and press **Ctrl + C**.

**Next time** you only need:

```
venv\Scripts\activate
python app.py
```

Mac: use `python3` instead of `py`, and `source venv/bin/activate`.

---

## 2. Useful commands

| What | Command |
|---|---|
| Start the site | `python app.py` |
| Delete all data and start fresh | `python seed.py` (also deletes users and bookings!) |
| Demo: seat hold of 30 seconds instead of 10 minutes | `$env:HOLD_SECONDS=30; python app.py` |
| Connect Gmail (section 2b) | `python setup_email.py` |
| Test that Gmail sending works | `python test_email.py youremail@gmail.com` |
| Run all automated tests (about 200 checks, uses a temporary database) | `python tests/run_all.py` |

The `$env:` setting lasts until you close that terminal.

---

## 2b. Gmail: sending the 6-digit codes by email

Easiest way, with the server stopped:

```
python setup_email.py
```

It explains each step, asks for the Gmail address and the App password (typed hidden),
checks them with Gmail, sends you a test email, and saves them in `.env`. Then start the site again.

What you need first:
1. A Gmail account for the project (not your personal one).
2. **2-Step Verification** turned on: https://myaccount.google.com/security
3. An **App password** (16 letters): https://myaccount.google.com/apppasswords. Your normal
   Gmail password does **not** work; this is the most common reason emails fail.

If it still fails, the script says why. Other common reasons: the `.env` file was not copied to this
computer (it's never in the zip), or the network blocks email (try a phone hotspot).
Check any time with `python test_email.py youremail@gmail.com`.

Without Gmail, codes appear on screen **only** while you run the site on your own computer
(`python app.py`). On the real server they are never shown, so email must be set up there.
Never upload `.env` to GitHub; it's in `.gitignore`.

---

## 3. Demo script for the presentation (about 4 minutes)

1. **Opening page:** show the headline and the globe turning on the right. Click **Get started**:
   the text fades, the globe moves to the centre, the From / To boxes appear.
   (Clicking "Istanbul" under *Popular from Baku* jumps straight into that route.)
2. **Language:** switch EN / TR / AZ in the top bar. City names change too (Bakı, Bakü).
3. **Globe:** tap Baku, then London. The plane flies and leaves a trail. Show the search and swap buttons.
4. **Calendar:** one month at a time: use the arrows, or the month strip (each month shows its
   cheapest price). Choose **Round trip**. Explain red / yellow / green. Pick an outbound flight,
   then a return day (earlier days are greyed out). Flights appear beside the calendar.
5. **Baggage:** add a checked bag; it's charged on both flights.
6. **Register:** show the 6-digit code step. (Later, show **Email me a sign-in code** on the login
   page: you can log in without a password.) Then the passenger form: passport, FIN,
   "Check photo", and "Save these details as Me".
7. **Seats:** switch between the Outbound and Return tabs. Hover a seat (window / aisle / legroom),
   use the Highlight buttons. Open the same flight in an Incognito window with a second account:
   your seat turns **yellow** there within 4 seconds.
8. **Steps bar:** click any finished step (e.g. go back to Baggage, add a bag, jump forward to Payment).
9. **Payment:** first type CVV **100** → "Card declined: insufficient funds". Then CVV **5000**,
   tick "Save this card" → paid. (With Gmail set up, a confirmation email arrives.)
10. **Boarding passes:** they "print" out. Click **Download photo**.
11. **Settings (person icon):** the overview (trips, next trip), change your name, set a **home airport**
    (the globe then starts there) and a **seat preference** (those seats light up on the seat map), sign-in
    options, saved identity and card. Point out **Delete my account** (privacy law: people can erase their data).
12. **Footer:** open the **Privacy policy** (what is stored and why).
13. **Timer (optional):** start with `HOLD_SECONDS=30`, pick a seat, wait, and you're sent back to the flights.

Open the site a few minutes before presenting. If the internet fails, run it on your own laptop
(`python app.py`): the globe and animations are stored inside the project, so they work offline.

---

## 4. Put it online (PythonAnywhere, free plan)

Free plans and button names can change, so check PythonAnywhere's help pages if something looks different.

1. Create a free **Beginner** account at pythonanywhere.com.
2. On your PC, zip the `airline` folder **without** `venv`, `airline.db` and `.env` (right-click → Send to → Compressed folder), so you get `airline.zip`. On PythonAnywhere's **Files** tab, upload it.
3. **Consoles** tab → **Bash**, then:
   ```
   unzip airline.zip
   cd airline
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   python seed.py
   ```
4. **Web** tab → **Add a new web app** → **Manual configuration** → pick the newest Python version offered.
5. On the Web tab, set:
   - **Source code:** `/home/YOURNAME/airline`
   - **Virtualenv:** `/home/YOURNAME/airline/venv`
   - **Static files:** URL `/static/` → directory `/home/YOURNAME/airline/static`
6. Click the **WSGI configuration file** link, delete everything in it, and paste:
   ```python
   import os, sys
   path = "/home/YOURNAME/airline"
   if path not in sys.path:
       sys.path.insert(0, path)
   from app import app as application
   ```
7. Upload your `.env` file into `/home/YOURNAME/airline` (Files tab), so the online site can send emails too.
   In `.env`, also set `SECRET_KEY=` to a long random text and add the two lines
   `SECURE_COOKIES=1` (the login cookie only travels over https) and `FLASK_DEBUG=0`.
8. Click **Reload**. Your site is at `https://YOURNAME.pythonanywhere.com`.

PythonAnywhere's free plan limits which websites a site can connect to. Sending email through Gmail
has been allowed on free accounts, but check their help pages; if it doesn't work, the codes
simply appear on screen instead.

Replace YOURNAME with your PythonAnywhere username everywhere.

---

## 5. Files

```
app.py           opening page, search and booking pages (routes), privacy/terms, robots.txt, sitemap.xml
security.py      secret key, CSRF tokens on every form, security headers
auth.py          register + email code, log in/out, forgot password, language switch
account.py       Settings page: saved identities, saved cards, change password, delete account
db.py            database connection and the tables
seed.py          airports and flights (demo data)
pricing.py       calendar colours, ticket prices, baggage prices
seats.py         seat map, seat types, the 10-minute hold, round-trip legs
payments.py      fake card rules (CVV = money), saved cards
identities.py    passenger/passport/FIN rules, saved identities
codes.py         6-digit codes (made, hashed, checked)
mailer.py        sends emails through Gmail
envfile.py       reads private settings from the .env file
setup_email.py   connects your Gmail step by step and saves it in .env
test_email.py    checks that Gmail sending works
tests/           automated tests: booking flow, editing steps, security and pages (run_all.py runs them all)
.env.example     template for your .env file (Gmail + secret key)
i18n.py          language helpers: t(), dates, city names
translations.py  every text in English, Turkish and Azerbaijani (also the privacy policy and terms)
templates/    HTML pages
static/css/      design (style.css) and the self-hosted fonts (fonts.css)
static/fonts/    Playfair Display and Inter font files + their licences
static/js/       globe, seat map, passenger form, payment, boarding pass, shared helpers
static/vendor/   Globe.gl (3D globe), GSAP (animations), html2canvas (pass pictures)
static/img/      Earth and night-sky pictures, og.jpg (the preview when the link is shared)
```

See **CODE_GUIDE.md** for a plain-language explanation of the code and likely teacher questions.

Credits: Globe.gl and three-globe by Vasco Asturiano (MIT licence, includes the Earth and
night-sky images), GSAP by GreenSock (free standard licence), html2canvas by Niklas von Hertzen
(MIT licence), Playfair Display and Inter fonts (SIL Open Font Licence, files in static/fonts).
Design ideas checked against the open-source UI/UX Pro Max guidelines (MIT licence).
