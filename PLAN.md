# Airline Booking Website: Project Plan

Attach this file at the start of every new chat.
Items marked (default) were chosen for us and can be changed.

## 1. Project

- University class project: build the site, deploy it, present it, explain the code.
- Deadline: around Thu 24 Dec 2026 (confirm the exact day).
- Mainly Python. AI help is allowed. The student is a beginner and must be able to explain every part.
- Payment is fake. No real cards.
- Airline name: Caspian Wings (default). Invented name and logo only.

### Still to confirm with the teacher
- [ ] Is Flask okay, or must it be Django?
- [ ] Are UML diagrams required? Which ones?
- [ ] Presentation length, language and grading criteria

## 2. Tools

| Part | Tool |
|---|---|
| Backend | Python + Flask |
| Database | SQLite, using Python's built-in `sqlite3` |
| Pages | HTML templates (Jinja) + CSS |
| Globe | JavaScript + Globe.gl |
| Animations | GSAP |
| Hosting | PythonAnywhere free plan (check current limits) |
| Backup demo | Run on own PC |

## 3. User flow

1. **Globe page:** choose From and To.
2. A panel slides up and covers everything except the From and To buttons.
3. **Passengers:** how many seats, 1 to 6 (default).
4. **Calendar:** coloured days, each with its lowest price.
5. **Flights:** departure and arrival times, and "from" price.
6. **Baggage:** what is included, plus paid extras.
7. **Login or register (required).** Nobody can pick seats or pay without an account. Browsing, calendar, flights and baggage stay open to everyone. The choices so far are kept.
8. **Passenger details:** one name per seat, fake details only. No passport numbers.
9. **Seat map:** pick one seat per passenger. The 10-minute hold starts here.
10. **Fake payment:** success or failure.
11. **Boarding pass** on screen. No real emails.

## 4. Globe page

- Large globe. Airports are small dots with names above them.
- Two buttons at the top, From and To, joined by an arrow pointing left to right.
- Button style: white pill, thick black outline, solid black shadow at bottom right. Made in CSS. Presses down when clicked.
- Clicking a button opens an airport search. The globe turns to the chosen airport.
- Clicking dots: first click fills From, second click fills To.
- After the second click, a small plane flies from From to To and leaves a trail. Then the panel slides up.
- Also: reset button, swap button, airports with no route are dimmed, large tap areas for phones.

### Airports (default)

| Code | City | Lat | Lng |
|---|---|---|---|
| GYD | Baku | 40.47 | 50.05 |
| IST | Istanbul | 41.28 | 28.75 |
| TBS | Tbilisi | 41.67 | 44.95 |
| DXB | Dubai | 25.25 | 55.36 |
| DOH | Doha | 25.27 | 51.61 |
| LHR | London | 51.47 | -0.45 |
| CDG | Paris | 49.01 | 2.55 |
| FRA | Frankfurt | 50.04 | 8.56 |
| FCO | Rome | 41.80 | 12.24 |
| MAD | Madrid | 40.47 | -3.56 |
| WAW | Warsaw | 52.17 | 20.97 |
| ALA | Almaty | 43.35 | 77.04 |
| DEL | Delhi | 28.56 | 77.10 |
| PEK | Beijing | 40.08 | 116.58 |
| HND | Tokyo | 35.55 | 139.78 |
| SIN | Singapore | 1.36 | 103.99 |
| JFK | New York | 40.64 | -73.78 |
| SYD | Sydney | -33.95 | 151.18 |

## 5. Calendar colours and prices

| Days until flight | Normal day | Holiday |
|---|---|---|
| 0-7 | Red | Red |
| 8-15 | Yellow | Red |
| 16-30 | Random: yellow or green | Red |
| 31+ | Green | Yellow |

- Red = expensive, yellow = medium, green = cheap.
- The random choice uses a fixed seed made from route + date, so it never changes on refresh:
  `random.Random(f"{origin}-{destination}-{date}").random() < 0.5` means yellow.
- Price = base price x multiplier: green 1.0, yellow 1.3, red 1.8 (default).
- One Python function returns both colour and price, so they always match.
- Calendar shows the next 120 days (default). Past days are disabled.
- Holidays (default, fixed dates only): 31 Dec, 1-2 Jan, 8 Mar, 20-24 Mar, 9 May, 28 May, 15 Jun, 26 Jun, 8-9 Nov.

## 6. Baggage (default prices, per passenger)

- Included: 1 small handbag + 1 cabin bag (8 kg)
- Extra handbag: $15
- Checked bag 23 kg: $35
- Checked bag 32 kg: $55

## 7. Seat map and 10-minute hold

- See-through plane seen from above. 20 rows, seats A-F, 120 seats (default).
- Green = available, yellow = held by someone else, red = taken, blue = my seats.
- Add a small icon or legend, so colour is not the only clue.

Rules:
1. Choosing a seat saves it as `held` with `held_until = now + 10 minutes`.
2. All seats in one booking share the same expiry time, set by the first seat. Picking more seats does not extend it.
3. Expired holds count as free every time seats are loaded. No background job.
4. The buyer sees a countdown. At zero they return to the booking screen.
5. Payment checks again in Python that the hold belongs to this booking and has not expired.
6. Removing expired holds and saving a new one happen in one database transaction. A UNIQUE rule on (flight_id, flight_date, seat) stops two people getting the same seat.
7. A failed payment keeps the seats until the original time runs out.
8. Keep the hold time in one setting, `HOLD_SECONDS = 900`. Use 30 for the demo.

## 8. Fake payment

- Login required: Python checks it on the passenger, seat, payment and boarding pass pages, not just by hiding buttons. Visitors who are not logged in go to the register/login page, then return to where they were.
- Users can only open and pay for their own bookings.
- Clear notice: "Demo payment. Do not enter a real card."
- Fake card number is pre-filled and read-only.
- Two buttons: "Pay" and "Simulate failed payment".
- Never save card details.

## 9. Database tables

- **users:** id, name, email (unique), password_hash
- **airports:** code, city, lat, lng
- **flights:** id, flight_number, origin, destination, depart_time, arrive_time, base_price. Each flight repeats daily, so the date is stored with the booking.
- **bookings:** id, reference, user_id, flight_id, flight_date, total_price, status (pending / paid / expired), created_at
- **passengers:** id, booking_id, full_name, seat, baggage choices
- **seats:** id, booking_id, flight_id, flight_date, seat, status (held / booked), held_until, UNIQUE(flight_id, flight_date, seat)

No row in `seats` means the seat is free. Add some already-booked seats as demo data.

## 10. Files

```
airline/
  app.py            routes (pages)
  db.py             database connection and setup
  pricing.py        colours and prices
  seats.py          seat hold rules
  seed.py           demo airports and flights
  requirements.txt
  templates/        HTML pages
  static/           CSS, JavaScript, images
```

## 11. Code rules

- Simple code over clever code. Short functions with clear names.
- A short comment on each function: what goes in, what it does, what comes out.
- Store only hashed passwords (Werkzeug, comes with Flask).
- Use `?` placeholders in all SQL.
- Never trust prices sent by the browser. Python recalculates them.
- Keep the secret key out of GitHub.

## 12. Stages (one chat each)

- [x] **1. Backend with plain pages:** whole flow works, with dropdowns instead of the globe
- [ ] **2. Deploy** the plain version
- [x] **3. Globe page:** dots, search, plane and trail
- [x] **4. Design and animations:** slide-up panel, seat map, boarding pass
- [x] **5. Test:** two browsers, expired hold, failed payment, phone screen
- [ ] **6. Diagrams and slides,** made from the finished site, plus a backup video

### If time runs out, cut in this order
1. Boarding pass animation
2. Swap button and dimmed airports
3. Extra baggage types

Do not cut: search, calendar colours, seat hold, fake payment, deployment.

## 13. Status (22 Dec)

Version 5 (final before deploy): 50 airports, month-by-month calendar with flights beside it,
sign in with a password or an emailed code, Gmail setup helper (`setup_email.py`), fuller Settings
(overview, profile, home airport, seat preference, booking emails, security), 10-minute seat hold,
"insufficient funds" message, faster plane start and lighter globe. Next: deploy and GitHub.

Version 4 is built and tested: luxury redesign (opening page with the globe on the right,
"Get started" into the globe, black / ivory / gold, self-hosted fonts), pre-launch audit fixes
(CSRF tokens, login lockout, security headers, delete account, Privacy policy + Terms pages,
robots.txt, sitemap, page titles and descriptions, one h1 per page, labelled fields, keyboard city
picker). Earlier: round trips, seat types, 3 languages, email codes, saved identities and cards,
CVV = card money, clickable steps. Remaining: deploy (README section 4), diagrams and slides.

## 14. First message for the next chat (old)

> Read PLAN.md. Build Stage 1 only: the full booking flow in Flask with plain pages. Test it, then give me the project as a zip with steps to run it on my computer. Keep explanations short.
