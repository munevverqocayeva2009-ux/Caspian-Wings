# Code guide: how Caspian Wings works

Read this together with the code. Every Python function has a short comment saying what it does.

---

## 1. The big picture

| Part | Runs where | Files | Job |
|---|---|---|---|
| **Frontend** | the visitor's browser | `templates/`, `static/` | shows things, collects clicks |
| **Backend** | the server | `app.py`, `security.py`, `auth.py`, `account.py`, `pricing.py`, `seats.py`, `payments.py`, `identities.py`, `codes.py`, `mailer.py`, `i18n.py` | applies the rules |
| **Database** | a file on the server | `airline.db` (made by `db.py`, filled by `seed.py`) | remembers everything |

**Golden rule of this project:** the browser only *shows* things. Every price, seat and
login check is done again in Python, because anyone can change what runs in their own browser.

---

## 2. One booking, step by step

| Step | Address (route) | Python function | Login? |
|---|---|---|---|
| Opening page (hero + globe on the right) | `/` | `home()` | no |
| Globe, calendar, flights | `/explore` | `home()` (same page, without the opening text) | no |
| Privacy policy, Terms of use | `/privacy`, `/terms` | `privacy()`, `terms()` | no |
| For search engines | `/robots.txt`, `/sitemap.xml` | `robots()`, `sitemap()` | no |
| Calendar data | `/api/calendar` | `api_calendar()` → `pricing.build_calendar()` | no |
| Flights on a day | `/api/flights` | `api_flights()` | no |
| Remember the chosen flight(s) | `/book/start` | `book_start()` | no |
| Baggage | `/book/baggage` | `baggage()` | no |
| Register → 6-digit code | `/register` → `/verify` | `auth.register()`, `auth.verify()` | no |
| Log in with a password, or with an emailed code | `/login`, `/login/code` | `auth.login()`, `auth.login_code()` | no |
| Passenger + passport details | `/book/passengers` | `passengers()` → `create_booking()` | **yes** |
| Seat map | `/book/<ref>/seats` | `choose_seats()` | yes |
| Pick or release a seat | `/api/booking/<ref>/seats` | `api_seats()` → `seats.toggle_seat()` | yes |
| Payment | `/book/<ref>/payment` | `payment()` → `pay()` → `seats.confirm_payment()` | yes |
| Boarding passes | `/ticket/<ref>` | `ticket()` | yes |
| Time ran out | `/book/<ref>/expired` | `expired()` | yes |
| Settings: overview, profile, preferences, security, saved details, delete | `/settings/`, `/settings/profile`, `/settings/preferences`, `/settings/delete` | `account.py` | yes |
| Forgot password | `/forgot` → `/reset` | `auth.forgot()`, `auth.reset()` | no |
| Change language | `/lang/en`, `/lang/tr`, `/lang/az` | `auth.set_language()` | no |

`<ref>` is the 6-letter booking code, e.g. `K2DQ7P`.

## 3. Key ideas, in plain words

**Routes.** `@app.route("/book/baggage")` above a function means "when someone opens this
address, run this function". The function returns a page (`render_template`) or data (`jsonify`).

**Templates (Jinja).** HTML with holes. `{{ value }}` prints a value from Python,
`{% for x in list %}` repeats a piece of HTML. `base.html` is the frame every page shares;
`sheet.html` adds the step bar for booking pages.

**Two kinds of answers.**
- Pages (HTML) for normal navigation.
- JSON for the parts that update without reloading: the calendar, the flight list and the seat map.
  JavaScript asks with `fetch(...)`, Python answers with `jsonify(...)`.

**Database and SQL.** Nine tables: `airports`, `flights`, `users`, `codes`, `identities`, `cards`, `bookings`, `passengers`, `seats`.
All SQL uses `?` placeholders, e.g.
`SELECT * FROM flights WHERE origin = ? AND destination = ?`.
Python fills in the values safely, which stops **SQL injection** (typing SQL into a form).

**Flights repeat daily.** A flight row like CW117 Baku → Madrid 08:30 has no date. The date is
saved on the booking, so 4,900 rows cover every day.

**Prices (`pricing.py`).** `day_colour()` decides red / yellow / green:

| Days away | Normal day | Holiday |
|---|---|---|
| 0–7 | red | red |
| 8–15 | yellow | red |
| 16–30 | random yellow or green | red |
| 31+ | green | yellow |

The random choice uses a **fixed seed** (route + date), so it is the same for everyone and never
changes on refresh. Price = base price × 1.0 (green), 1.3 (yellow) or 1.8 (red).
The base price comes from the distance: $40 + 7 cents per km (`seed.py`).

**Login (`auth.py`).**
- Passwords are stored as **hashes** (`generate_password_hash`), never as text.
  `check_password_hash` compares a typed password with the hash.
- After login, Flask keeps `user_id` in a **session**: a signed cookie. The `SECRET_KEY` signs it,
  so users can't fake being someone else.
- `@login_required` above a route sends visitors to the login page, then back again.
- The chosen flight is kept through login (`start_session()`).
- Every booking query includes `AND user_id = ?`, so nobody can open someone else's booking.
- **Sign in with a code:** "Email me a sign-in code" sends a 6-digit code (purpose `login`) instead of
  asking for the password. A correct code logs you in and also confirms the email. For an unknown
  email the page says exactly the same, so nobody can test which emails have accounts.

**The 10-minute seat hold (`seats.py`).**
1. The first seat you pick sets `hold_until = now + 10 minutes` on the booking.
   More seats share the same time; the clock is never extended.
2. Each seat is a row in `seats` with status `held`. Other users see it as **yellow**.
3. Every time anyone loads or changes the seat map, `clear_expired()` deletes old held rows.
   There is no background timer: expired seats are cleaned up the next time someone looks.
4. `UNIQUE(flight_id, flight_date, seat)` in the database makes it impossible for two bookings
   to hold the same seat. `BEGIN IMMEDIATE` locks the database while a seat changes.
5. At payment, `confirm_payment()` checks again: still pending, time not over, one seat per passenger.
   Then `held` becomes `booked`, which shows **red** to everyone.
6. The countdown on the page is only for display. When it reaches 0, the page opens `/expired`,
   and Python releases the seats and sends the user back to the flights for that day.

**Round trips.** A booking can have a second flight (`return_flight_id`, `return_date`).
`seats.py` calls each flight a "leg": `"out"` and `"ret"`. Every passenger needs a seat on each
leg, and both legs share the same 10-minute timer. `book_start()` checks that the return goes
back the same way and is on a later day. Baggage extras are charged on both flights.

**Seat types.** `seat_features()` in `seats.py`: A and F are window seats, C and D are aisle,
B and E are middle; rows 1 and 10 have extra legroom; row 10 is the emergency exit.
The page shows this when you point at a seat, and the Highlight buttons fade the other seats.

**Email codes (`codes.py`, `mailer.py`).** A 6-digit code is made with `secrets` (a secure
random generator), stored **hashed** (like a password), valid for 10 minutes and for 5 tries,
and can be used once. You can ask for a new one after 30 seconds. `mailer.py` sends it with
Gmail (an App password from the `.env` file). It tries port 465 and, if a network blocks it, 587.
Emails have a plain-text and a branded HTML version. If Gmail isn't set up, the code is shown on
screen **only** in debug mode (`python app.py` on your own computer); on the real server that would
let anyone log in as someone else, so there it says "email isn't set up" instead.
`setup_email.py` walks you through connecting Gmail and explains any error in plain words.
New accounts are `verified = 0` until the code is typed. "Forgot password" never says whether
an email has an account, so strangers can't check who is registered.

**Passport details (`identities.py`).** Names must be letters (any alphabet, so Ayşə works),
passport numbers 6-9 letters/digits, the passport must still be valid on the **last** flight day,
and FIN (7 characters) is required for Azerbaijani citizens. The passport photo check runs
only in the browser (`passengers.js`) and always passes; the photo is never uploaded or saved.

**Cards (`payments.py`).** Demo rule: the CVV is the money on the card. If it's less than the
total, the payment is declined. Only the brand and **last 4 digits** are saved, never the full
number. Paying with a saved card uses
`UPDATE cards SET balance = balance - ? WHERE id = ? AND balance >= ?`: the check and the
change happen in one step, so the balance can't go below zero. If the seats were lost at that
moment, the money is given back. A declined card only says "insufficient funds", like a real bank:
the site never reveals how much money is on a card.

**Saved identities and cards.** Tables `identities` and `cards`, always filtered by
`user_id = ?`, so nobody can see or edit someone else's. Edit and delete are in Settings.

**Languages (`i18n.py`, `translations.py`).** Every text has a key, e.g. `t("pay_amount", total=330)`.
`translations.py` holds the English, Turkish and Azerbaijani versions. The chosen language is
kept in the session (and on the user's account). Month names, weekdays and city names are
translated too. JavaScript gets the texts it needs as `window.T`.

**Going back with the step bar.** `step_urls()` in `app.py` decides which steps (1-5) are links:
the ones you have already reached. Once a booking exists, going back to Baggage or Passengers opens
`/book/<ref>/baggage` or `/book/<ref>/passengers`, which **change that booking** (and recalculate the
total) instead of making a new one. After payment, earlier steps are locked.

**Private settings (`.env`).** The Gmail address, its App password and the secret key live in a file
called `.env`, read by `envfile.py` when the site starts. It's kept out of GitHub, so passwords are
never in the code.

**Opening page → globe.** `/` and `/explore` are the same page. On `/` the hero text is shown
and the globe is pushed to the right *inside the 3D scene* (the camera's "view offset"), so it stays
sharp. **Get started** runs one GSAP timeline: the text fades out, the offset slides back to zero,
the camera flies to Baku's region, and the From / To boxes slide in. The address changes to
`/explore` with `history.pushState`, so the Back button and shared links work.

**CSRF tokens (`security.py`).** Each visitor's session gets a long random token, and every form
has it in a hidden field (`csrf_token()`). JavaScript requests send it in a header. Before every
POST, Python compares the two. Another website can make your browser *send* a form, but it can't
*read* your token, so its forged form is refused and nothing is saved.

**Login lockout.** `users.failed_logins` counts wrong passwords. The 5th in a row sets
`locked_until` to 10 minutes from now; until then even the right password is refused. A good login
resets the counter. This stops someone trying thousands of passwords.

**Security headers.** Every response tells the browser: don't show this site inside another site's
frame (stops "clickjacking"), don't guess file types, and send less information to other sites.

**Privacy.** Settings → *Delete my account* removes the user and everything linked to them
(bookings, passengers, seats, identities, cards, codes) after asking for the password. The
Privacy policy page lists exactly what is stored and why. The site uses one strictly necessary
cookie (the login session), so no cookie banner is needed.

**SEO and sharing.** Each page has a title and description; public pages say "index", private ones
(booking, settings, login) say "noindex". `robots.txt` and `sitemap.xml` tell search engines what to
read. `og.jpg` is the picture shown when the link is shared in WhatsApp or Telegram.

**Fonts.** Playfair Display (headings) and Inter (text) are stored in `static/fonts/` instead of
loading from Google, so the site works offline and visitors' addresses aren't sent to Google.

**Downloading passes.** `html2canvas` "photographs" a boarding pass in the browser and saves it
as a PNG. Nothing is sent to the server.

**Demo seats.** Some seats look taken even on a new database. `demo_taken()` picks them with a
fixed seed per flight and date, so the plane never looks empty. They are not stored in the database.

**The globe (`static/js/home.js`).** Globe.gl draws the 3D Earth. The airports come from
Python (`window.AIRPORTS`). The plane follows a **great circle** (the shortest path on a sphere,
like real planes) using "slerp" maths, and rises higher on longer flights. The trail gets a new
point each time the plane moves a little. GSAP animates the panel, calendar, flight cards and passes.
With 50 cities, names would overlap, so `updateVisibleNames()` shows the biggest airports first and
skips names too close to one already shown; zooming in reveals the rest, and names shrink as you zoom
so they stay the same size on screen. Every city keeps its dot, and hovering a dot shows its name.

**Month-by-month calendar.** `/api/calendar` still sends all 120 days; the browser shows one month
(`showMonth()`), with arrows, a month strip showing each month's cheapest day, and swipe on phones.
The grid always has 6 rows, so the page doesn't jump between short and long months. On wide screens
the flights for the chosen day appear beside the calendar.

**Settings (`account.py`).** `trip_overview()` counts paid trips, upcoming flights, cities and money
spent, and finds the next trip. Preferences are saved on the `users` row: `home_airport` (the globe
pre-selects it as "From"), `seat_pref` (the seat map highlights window or aisle seats), and
`booking_emails` (after paying, `send_booking_email()` emails the reference and a link to the passes).
Saving the same passport or card again updates the saved one instead of making a copy.

**Speed.** The globe draws at most 1.5x the screen's pixels (`setPixelRatio`), stops drawing when
the tab is hidden or the panel covers it, and blur effects over the moving globe are kept light.
Static files are cached by browsers for a week; each link ends in `?v=<file time>`
(`add_static_version()` in `app.py`), so a changed file is fetched again straight away.

---

## 4. Questions the teacher might ask

**Why Flask and not Django?**
Flask is small: one file can be a whole website, so every line can be explained. Django adds
many features this project doesn't need.

**Why SQLite?**
It needs no server: the database is one file, and Python includes it. For a real airline with
thousands of users at once, we'd move to PostgreSQL. The SQL would stay almost the same.

**What happens if two people click the same seat at the same moment?**
Both requests go to Python. `BEGIN IMMEDIATE` makes them wait in line. The first inserts the row;
the second breaks the `UNIQUE` rule, Python catches `IntegrityError`, and that user sees
"someone else just picked that seat".

**How does a seat become free after 10 minutes if nobody runs a timer?**
Every read or change of that flight's seats first deletes held rows whose `held_until` is in the past.

**Can someone change the price in the browser?**
They can change what they see, but Python recalculates the price from the flight, date and
baggage when creating the booking. The browser never sends a price.

**How are passwords stored?**
As salted hashes made by Werkzeug. Even we can't read them.

**What would change if the payment were real?**
We'd send the user to a payment provider's page (e.g. a bank's or Stripe's). They handle the
card, and our server only receives a confirmation that the payment succeeded. We would never see
the card number at all, and the CVV would never be stored.

**What is the session and the secret key?**
The session is a cookie that remembers who is logged in and which flight they chose. It is signed
with the secret key, so it can't be edited without breaking the signature. The key comes from `.env`
(`SECRET_KEY`), or `security.py` makes a random one once and saves it in `.secret_key`.

**How can someone log in without a password?**
They ask for a 6-digit code by email. Only the owner of the inbox can read it, the code is stored
hashed, works for 10 minutes and 5 tries, and is used once. That's as safe as the "forgot password"
flow, which also trusts the email inbox.

**What is CSRF and how do you stop it?**
Cross-Site Request Forgery: a bad website secretly submits a form to *our* site using the visitor's
login cookie. Every form carries a random token from the visitor's session; a forged form doesn't
know it, so Python refuses the request. The cookie is also `SameSite=Lax` and `HttpOnly`.

**What stops someone guessing passwords?**
After 5 wrong passwords the account is locked for 10 minutes, and the error message is the same for
"no such email" and "wrong password", so attackers can't even learn which emails exist.

**Is this legal under GDPR?**
For a student project: we collect only what a booking needs, explain it on the Privacy policy page,
never store full card numbers or passport photos, and let users delete their account and data.
A real airline would also need a data-protection officer, contracts with its suppliers, and more.

**Can the calendar colour and the price ever disagree?**
No. One Python function, `day_colour()`, decides the colour, and the price is always calculated from that colour.

**What does `seed.py` do?**
It creates the tables and fills them with 50 airports and 4,900 flights, calculated from the
distance between the cities.

**What happens with `?` in SQL?**
It's a placeholder. Python passes the values separately, so text typed by a user is always
treated as data, never as SQL commands.

**How does the email code work, and why is it hashed?**
Python makes a random 6-digit number, stores only its hash, and emails the number. When the user
types it, we hash and compare, like a password. If someone stole the database, they still couldn't
read the codes. Each code lasts 10 minutes, allows 5 tries, and works once.

**Why don't you save the full card number?**
Real shops aren't allowed to store card numbers without strict security rules (PCI DSS). We keep
only the last 4 digits to show the user which card it is.

**Why is the passport photo not uploaded?**
The site is public, and passport photos are very sensitive. The check happens on the user's own
device. A real airline would send it to a secure checking service.

**How does a round trip work in the database?**
The same booking row has a second flight and date. Seats are stored per flight and date, so the
return seats are separate rows with the return flight's id.

**How do the translations work?**
Every text is looked up by a key in `translations.py`, in the language saved in the session.
Adding a language means adding one more text to each entry.

---

## 5. Honest simplifications (good to say before the teacher asks)

- Times ignore time zones: arrival is shown in the departure city's time.
- Every route has two direct flights a day; real airlines have connections.
- Payment is simulated; no money or real card is involved, and the CVV is used as the card's balance.
- The passport photo check always succeeds; FIN and passport numbers are only checked for format.
- Emails are only sent if a Gmail account is connected; otherwise codes appear on screen.
- Holidays are fixed dates, so holidays that move each year (like Ramazan and Qurban bayramı) are not included.
- Some seats are randomly "taken" so the plane looks realistic.
- Passport and FIN numbers are stored as plain text in the database (a real airline would encrypt them).
- The footer says the airline is fictional, so nobody mistakes it for a real company or types a real card.
