"""Tests for v5: declined message, 10-minute hold, 50 airports, month calendar,
sign-in by email code, codes never on screen on a real server, Settings, booking email,
browser caching."""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["AIRLINE_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["MAIL_USERNAME"] = ""
os.environ["MAIL_PASSWORD"] = ""
os.environ.pop("HOLD_SECONDS", None)

import re
from datetime import date, timedelta
import app as A
import seats
from db import get_db
from seed import AIRPORTS
from seats import ALL_SEATS, demo_taken
from translations import CITIES, TEXT

app = A.app; app.testing = True; app.config["CSRF_CHECK"] = False
fails = []
def ok(cond, msg):
    print(('PASS ' if cond else 'FAIL ') + msg)
    if not cond: fails.append(msg)
def flashes(resp):
    return re.findall(r'<div class="flash">(.*?)</div>', resp.data.decode(), re.S)
def code_in(resp):
    m = re.search(r'(\d{6})</div>', resp.data.decode()); return m.group(1) if m else None

# ---------- small changes ----------
ok(seats.HOLD_SECONDS == 600, 'seat hold is 10 minutes')
ok('10' in TEXT['timer_starts_note']['en'] and '15' not in TEXT['timer_starts_note']['az'], 'timer texts say 10 minutes')
ok('insufficient' in TEXT['pay_no_money']['en'] and '{balance}' not in TEXT['pay_no_money']['en'], 'declined message hides the balance')

# ---------- 50 airports ----------
codes = [a[0] for a in AIRPORTS]
ok(len(codes) == 50 and len(set(codes)) == 50, '50 different airports')
ok(all(c in CITIES and all(CITIES[c].get(l) for l in ('en', 'tr', 'az')) for c in codes), 'every city named in EN/TR/AZ')
conn = get_db(); n = conn.execute('select count(*) from flights').fetchone()[0]; conn.close()
ok(n == 50 * 49 * 2, f'{n} flights: every pair twice a day')
c = app.test_client()
r = c.get('/api/calendar?origin=GYD&destination=LAX').get_json()
ok(len(r['months']) >= 4 and all('short' in m and 'name' in m for m in r['months']), 'calendar months have short names for the month strip')
ok(c.get('/api/flights?origin=SYD&destination=GRU&date=' + (date.today() + timedelta(40)).isoformat()).status_code == 200, 'long new route works (Sydney -> Sao Paulo)')

# ---------- register, then sign in with a code ----------
r = c.post('/register', data={'name': 'Code Tester', 'email': 'code@x.com', 'password': 'secret12', 'confirm': 'secret12'}, follow_redirects=True)
c.post('/verify', data={'code': code_in(r)})
c.get('/logout')
r = c.get('/login').data.decode()
ok('name="method" value="code"' in r and 'formnovalidate' in r, 'login page offers "Email me a sign-in code"')
r = c.post('/login', data={'email': 'code@x.com', 'method': 'code'}, follow_redirects=True)
code = code_in(r)
ok(code is not None and '/login/code' in r.request.path, 'code sent and code page shown, no password needed')
r = c.post('/login/code', data={'code': '000000' if code != '000000' else '111111'})
ok(c.get('/settings/').status_code == 302, 'wrong code does not log in')
r = c.post('/login/code', data={'code': code})
ok(r.status_code == 302 and c.get('/settings/').status_code == 200, 'right code logs in')
c.get('/logout')
r = c.post('/login', data={'email': 'nobody@x.com', 'method': 'code'}, follow_redirects=True)
ok(code_in(r) is None and any('nobody@x.com' in f for f in flashes(r)), 'unknown email: same message, but no code made')
r = c.post('/login', data={'email': 'code@x.com', 'password': 'secret12'})
ok(r.status_code == 302 and c.get('/settings/').status_code == 200, 'password login still works')
c.get('/logout')

# ---------- on a real server, codes are never shown on screen ----------
app.testing = False; app.debug = False
s = app.test_client()
r = s.post('/register', data={'name': 'Server', 'email': 'server@x.com', 'password': 'secret12', 'confirm': 'secret12'}, follow_redirects=True)
ok(code_in(r) is None and any("set up" in f for f in flashes(r)), 'no email + not debug: code not shown, "email isn\'t set up" message')
r = s.post('/login', data={'email': 'code@x.com', 'method': 'code'}, follow_redirects=True)
ok(code_in(r) is None, 'sign-in code not shown on a real server either')
app.testing = True

# ---------- Settings ----------
c.post('/login', data={'email': 'code@x.com', 'password': 'secret12'})
h = c.get('/settings/').data.decode()
for part in ('id="overview"', 'id="profile"', 'id="preferences"', 'id="security"', 'id="saved"', 'id="danger"', 'class="avatar"', 'CT'):
    ok(part in h, f'settings shows {part}')
ok('[[' not in h, 'settings: no missing texts (EN)')
for lang in ('tr', 'az'):
    c.get(f'/lang/{lang}'); ok('[[' not in c.get('/settings/').data.decode(), f'settings: no missing texts ({lang.upper()})')
c.get('/lang/en')
c.post('/settings/profile', data={'name': 'Rafiq N'})
ok('Rafiq N' in c.get('/settings/').data.decode(), 'name can be changed')
c.post('/settings/profile', data={'name': 'R'})
ok('Rafiq N' in c.get('/settings/').data.decode(), 'too-short name is refused')
c.post('/settings/preferences', data={'home_airport': 'IST', 'seat_pref': 'window', 'booking_emails': '1'})
conn = get_db(); u = conn.execute("select * from users where email='code@x.com'").fetchone(); conn.close()
ok(u['home_airport'] == 'IST' and u['seat_pref'] == 'window' and u['booking_emails'] == 1, 'preferences saved')
c.post('/settings/preferences', data={'home_airport': 'XXX', 'seat_pref': 'roof'})
conn = get_db(); u = conn.execute("select * from users where email='code@x.com'").fetchone(); conn.close()
ok(u['home_airport'] == 'GYD' and u['seat_pref'] == '' and u['booking_emails'] == 0, 'bad preference values are ignored')
c.post('/settings/preferences', data={'home_airport': 'IST', 'seat_pref': 'aisle', 'booking_emails': '1'})
ok('window.HOME_AIRPORT = "IST"' in c.get('/explore').data.decode(), 'globe starts from the home airport')
ok(u['last_login'] is not None, 'last sign-in time recorded')

# ---------- book and pay: seat preference + confirmation email ----------
sent = []
A.email_is_configured = lambda: True
A.send_email = lambda to, subject, body: sent.append((to, subject, body)) or True
d = (date.today() + timedelta(45)).isoformat()
fid = c.get(f'/api/flights?origin=IST&destination=LHR&date={d}').get_json()['flights'][0]['id']
c.get(f'/book/start?flight_id={fid}&date={d}&passengers=1')
c.post('/book/baggage', data={})
p = {'p0_first_name': 'Ali', 'p0_last_name': 'Test', 'p0_birth_date': '1990-01-01', 'p0_gender': 'M', 'p0_nationality': 'AZ',
     'p0_passport_no': 'C1234567', 'p0_passport_expiry': '2032-01-01', 'p0_fin': '5ABC12D', 'p0_photo_ok': '1'}
ref = c.post('/book/passengers', data=p).headers['Location'].split('/')[-2]
h = c.get(f'/book/{ref}/seats').data.decode()
ok('data-pref="aisle"' in h, 'seat map knows the seat preference')
seat = [x for x in ALL_SEATS if x not in demo_taken(fid, d)][0]
c.post(f'/api/booking/{ref}/seats', json={'seat': seat, 'leg': 'out'})
r = c.post(f'/book/{ref}/payment', data={'card_choice': 'new', 'holder': 'ALI TEST', 'number': '4242 4242 4242 4242', 'expiry': '12/30', 'cvv': '100'}, follow_redirects=True)
ok(any('insufficient' in f for f in flashes(r)) and not any('$100' in f for f in flashes(r)), 'declined: "insufficient funds", no balance shown')
r = c.post(f'/book/{ref}/payment', data={'card_choice': 'new', 'holder': 'ALI TEST', 'number': '4242 4242 4242 4242', 'expiry': '12/30', 'cvv': '9000'})
ok(r.status_code == 302 and '/ticket/' in r.headers['Location'], 'payment works')
ok(len(sent) == 1 and ref in sent[0][1] and f'/ticket/{ref}' in sent[0][2] and sent[0][0] == 'code@x.com', 'confirmation email with reference and pass link')
h = c.get('/settings/').data.decode()
ok(ref in h and 'class="next-trip"' in h, 'Settings shows the next trip')

# Saving the same passport / card again updates it instead of making a copy
from identities import save_identity, user_identities
from payments import save_card, user_cards
uid = u['id']
person = {'first_name': 'Ali', 'last_name': 'Test', 'birth_date': '1990-01-01', 'gender': 'M', 'nationality': 'AZ',
          'passport_no': 'P7654321', 'passport_expiry': '2032-01-01', 'fin': ''}
save_identity(uid, 'Me', person); save_identity(uid, 'Me again', person)
ok(sum(1 for i in user_identities(uid) if i['passport_no'] == 'P7654321') == 1, 'same passport saved twice = one identity')
card = {'holder': 'ALI', 'brand': 'Visa', 'last4': '1111', 'expiry': '11/31', 'balance': 300}
save_card(uid, 'Visa', card); card['balance'] = 250; save_card(uid, 'Visa', card)
same = [x for x in user_cards(uid) if x['last4'] == '1111']
ok(len(same) == 1 and same[0]['balance'] == 250, 'same card saved twice = one card, newest balance')

# ---------- browser caching ----------
h = c.get('/').data.decode()
ok(re.search(r'/static/css/style\.css\?v=\d+', h) is not None, 'static links carry a version number')
ok('max-age=604800' in c.get('/static/css/style.css').headers.get('Cache-Control', ''), 'static files cached for a week')

print()
print('ALL PASSED' if not fails else f'{len(fails)} FAILED: {fails}')
sys.exit(1 if fails else 0)
