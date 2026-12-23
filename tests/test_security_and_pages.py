"""Tests for the v4 changes: CSRF protection, login lockout, account deletion,
legal + SEO pages, opening page vs. /explore, security headers, translations."""
import os, sys, tempfile
# Run from the project folder:  python tests/test_security_and_pages.py
# Uses a temporary database and turns off email, so your real data is never touched.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["AIRLINE_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["MAIL_USERNAME"] = ""
os.environ["MAIL_PASSWORD"] = ""
import re, time
from datetime import date, timedelta
import app as A
from db import get_db
from translations import TEXT, LEGAL

app = A.app; app.testing = True
fails = []
def ok(cond, msg):
    print(('PASS ' if cond else 'FAIL ') + msg)
    if not cond: fails.append(msg)

def token(client, path='/login'):
    html = client.get(path).data.decode()
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ''

# ---------- CSRF ----------
c = app.test_client()
r = c.post('/login', data={'email': 'x@x.com', 'password': 'nope'})
ok(r.status_code == 302 and r.headers['Location'].endswith('/login'), 'form without CSRF token is refused (sent back to the same page)')
flashes = re.findall(r'<div class="flash">(.*?)</div>', c.get('/login').data.decode())
ok(any('expired' in f for f in flashes) and not any('wrong' in f.lower() for f in flashes),
   'refused form shows the friendly "expired" message, and the login was not tried')
t = token(c)
ok(len(t) >= 32, 'forms carry a CSRF token')
r = c.post('/login', data={'email': 'x@x.com', 'password': 'nope', 'csrf_token': 'forged'})
ok(r.status_code == 302, 'form with a wrong CSRF token is refused')
c.get('/login')     # read (and clear) that message
r = c.post('/api/booking/XXXXXX/seats', json={'seat': '1A', 'leg': 'out'})
ok(r.status_code == 400, 'JavaScript request without token gets error 400')
r = c.post('/login', data={'email': 'x@x.com', 'password': 'nope', 'csrf_token': t})
ok(r.status_code == 200 and 'expired' not in r.data.decode(), 'form with the right CSRF token is accepted')
other = app.test_client(); token(other)
r = other.post('/login', data={'email': 'x@x.com', 'password': 'nope', 'csrf_token': t})
ok(r.status_code == 302 and 'expired' in other.get('/login').data.decode(), "one visitor's token doesn't work for another visitor")

# ---------- register + verify (email not set up -> code shown on screen) ----------
c = app.test_client(); t = token(c, '/register')
r = c.post('/register', data={'name': 'Lock Tester', 'email': 'lock@x.com', 'password': 'secret12',
                              'confirm': 'secret12', 'csrf_token': t}, follow_redirects=True)
html = r.data.decode()
ok("set up on this computer" in html, 'code shown on screen only because email is not set up')
code = re.search(r'(\d{6})', html[html.index("set up on this computer"):]).group(1)
r = c.post('/verify', data={'code': code, 'csrf_token': t})
ok(r.status_code == 302, 'account verified with the code')
c.get('/logout')

# ---------- login lockout ----------
c = app.test_client(); t = token(c)
for i in range(5):
    r = c.post('/login', data={'email': 'lock@x.com', 'password': 'wrong-pw', 'csrf_token': t}, follow_redirects=True)
row = get_db().execute('select failed_logins, locked_until from users where email=?', ('lock@x.com',)).fetchone()
ok(row['locked_until'] and row['locked_until'] > time.time() + 500, 'five wrong passwords lock the account for ~10 minutes')
r = c.post('/login', data={'email': 'lock@x.com', 'password': 'secret12', 'csrf_token': t}, follow_redirects=True)
ok('Too many' in r.data.decode() or 'locked' in r.data.decode().lower(), 'even the right password is refused while locked')
ok(c.get('/settings/').status_code == 302, 'not logged in while locked')
conn = get_db(); conn.execute('update users set locked_until=? where email=?', (time.time() - 1, 'lock@x.com')); conn.commit(); conn.close()
r = c.post('/login', data={'email': 'lock@x.com', 'password': 'secret12', 'csrf_token': t})
ok(r.status_code == 302 and c.get('/settings/').status_code == 200, 'login works again after the lock ends')
row = get_db().execute('select failed_logins from users where email=?', ('lock@x.com',)).fetchone()
ok(row['failed_logins'] == 0, 'failed-login counter reset after a good login')

# ---------- delete account ----------
uid = get_db().execute('select id from users where email=?', ('lock@x.com',)).fetchone()['id']
d = (date.today() + timedelta(40)).isoformat()
fid = c.get(f'/api/flights?origin=GYD&destination=IST&date={d}').get_json()['flights'][0]['id']
c.get(f'/book/start?flight_id={fid}&date={d}&passengers=1')
t = token(c, '/book/baggage')
c.post('/book/baggage', data={'csrf_token': t})
p = {'p0_first_name': 'Ali', 'p0_last_name': 'Test', 'p0_birth_date': '1990-01-01', 'p0_gender': 'M',
     'p0_nationality': 'AZ', 'p0_passport_no': 'C1234567', 'p0_passport_expiry': '2032-01-01',
     'p0_fin': '5ABC12D', 'p0_photo_ok': '1', 'csrf_token': t}
r = c.post('/book/passengers', data=p)
ok('/seats' in r.headers.get('Location', ''), 'booking created for the delete test')
nb = get_db().execute('select count(*) from bookings where user_id=?', (uid,)).fetchone()[0]
t = token(c, '/settings/')
r = c.post('/settings/delete', data={'password': 'wrong', 'csrf_token': t}, follow_redirects=True)
ok(get_db().execute('select count(*) from users where id=?', (uid,)).fetchone()[0] == 1, 'wrong password does not delete the account')
r = c.post('/settings/delete', data={'password': 'secret12', 'csrf_token': t}, follow_redirects=True)
db = get_db()
left = sum(db.execute(f'select count(*) from {tb} where user_id=?', (uid,)).fetchone()[0]
           for tb in ('bookings', 'identities', 'cards'))
ok(nb >= 1 and left == 0 and db.execute('select count(*) from users where id=?', (uid,)).fetchone()[0] == 0,
   'deleting the account removes the user, bookings, identities and cards')
ok(c.get('/settings/').status_code == 302, 'logged out after deleting the account')

# ---------- pages, SEO, headers ----------
c = app.test_client()
r = c.get('/'); h = r.data.decode()
ok(r.status_code == 200 and 'id="hero"' in h and 'window.INTRO = true' in h.replace('  ', ' '), 'opening page shows the hero')
ok(h.count('<h1') == 2 and 'id="explore-title" hidden' in h, 'opening page: one visible h1 (explore title hidden)')
ok('name="description"' in h and 'rel="canonical"' in h and 'og:title' in h, 'opening page has description, canonical and Open Graph tags')
ok('index, follow' in h, 'opening page can be indexed')
r = c.get('/explore'); h = r.data.decode()
ok(r.status_code == 200 and 'id="hero"' not in h, '/explore goes straight to the globe')
ok(c.get('/?origin=GYD&destination=IST').data.decode().find('id="hero"') == -1, 'links with a route skip the opening page')
for path in ('/privacy', '/terms'):
    r = c.get(path); ok(r.status_code == 200 and '<h1' in r.data.decode(), f'{path} page works')
r = c.get('/robots.txt').data.decode()
ok('Disallow: /book/' in r and 'Sitemap:' in r, 'robots.txt blocks private pages and points to the sitemap')
r = c.get('/sitemap.xml').data.decode()
ok('<urlset' in r and '/privacy' in r and '/book' not in r, 'sitemap lists public pages only')
h = c.get('/login').data.decode()
ok('noindex' in h, 'login page is not indexed')
r = c.get('/')
for k in ('X-Content-Type-Options', 'X-Frame-Options', 'Referrer-Policy', 'Permissions-Policy'):
    ok(k in r.headers, f'security header {k}')
ok('fonts.googleapis' not in c.get('/').data.decode(), 'no Google Fonts request (fonts are self-hosted)')
ok(c.get('/static/fonts/inter-latin-400-normal.woff2').status_code == 200, 'self-hosted font file is served')

# ---------- translations ----------
missing = [k for k, v in TEXT.items() if len(v) != 3 or not all(v)]
ok(not missing, f'every text has EN/TR/AZ ({len(TEXT)} texts)')
for code in ('tr', 'az'):
    c = app.test_client(); c.get(f'/lang/{code}')
    for path in ('/', '/explore', '/privacy', '/terms', '/login', '/register'):
        h = c.get(path).data.decode()
        ok('[[' not in h, f'{code.upper()} {path}: no missing translations')
ok(all(len(LEGAL[p]) == 3 for p in LEGAL), 'privacy + terms written in all three languages')

print()
print('ALL PASSED' if not fails else f'{len(fails)} FAILED: {fails}')

sys.exit(1 if fails else 0)
