import os, sys, tempfile
# Run from the project folder:  python tests/test_steps.py
# Uses a temporary database and turns off email, so your real data is never touched.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["AIRLINE_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["MAIL_USERNAME"] = ""
os.environ["MAIL_PASSWORD"] = ""
import re
from datetime import date, timedelta
import app as A
A.app.config["CSRF_CHECK"] = False
A.app.testing = True
from seats import ALL_SEATS, demo_taken
from db import get_db
c=A.app.test_client(); fails=[]
def ok(cond,msg):
    print(('PASS ' if cond else 'FAIL ')+msg)
    if not cond: fails.append(msg)
r=c.post('/register',data={'name':'Step Tester','email':'s@x.com','password':'secret1','confirm':'secret1'},follow_redirects=True)
ok("set up on this computer" in r.data.decode() and 'Demo' not in r.data.decode(),'no "demo" wording in code message')
code=re.search(r'(\d{6})</div>',r.data.decode()).group(1); c.post('/verify',data={'code':code})
d=(date.today()+timedelta(50)).isoformat()
fid=c.get(f'/api/flights?origin=GYD&destination=DXB&date={d}').get_json()['flights'][0]['id']
c.get(f'/book/start?flight_id={fid}&date={d}&passengers=1')
r=c.get('/book/baggage').data.decode(); ok('href="/book/passengers"' not in r,'step 2 not clickable before reaching it')
c.post('/book/baggage',data={'bags_23':'1'})
r=c.get('/book/passengers').data.decode(); ok('href="/book/baggage"' in r,'step 1 clickable from step 2')
r=c.get('/book/baggage').data.decode(); ok('href="/book/passengers"' in r,'step 2 clickable from step 1 after reaching it')
ok('Demo' not in r and 'demo' not in r.lower().replace('demo-','') ,'no demo notices on baggage')
p={'p0_first_name':'Ali','p0_last_name':'Demo','p0_birth_date':'1990-01-01','p0_gender':'M','p0_nationality':'AZ','p0_passport_no':'C1234567','p0_passport_expiry':'2032-01-01','p0_fin':'5ABC12D','p0_photo_ok':'1'}
ref=c.post('/book/passengers',data=p).headers['Location'].split('/')[-2]
n_before=get_db().execute('select count(*) from bookings').fetchone()[0]
r=c.get('/book/passengers'); ok(r.headers['Location'].endswith(f'/book/{ref}/passengers'),'going back to passengers edits the same booking')
r=c.get('/book/baggage'); ok(r.headers['Location'].endswith(f'/book/{ref}/baggage'),'going back to baggage edits the same booking')
r=c.get(f'/book/{ref}/seats').data.decode()
ok(f'href="/book/{ref}/baggage"' in r and f'href="/book/{ref}/passengers"' in r,'seats page: steps 1,2 clickable')
steps=r[r.index('class="steps"'):r.index('</ol>')]; ok(f'/book/{ref}/payment' not in steps,'payment step not clickable before seats chosen')
s=[x for x in ALL_SEATS if x not in demo_taken(fid,d)][0]
c.post(f'/api/booking/{ref}/seats',json={'seat':s,'leg':'out'})
r=c.get(f'/book/{ref}/baggage').data.decode(); ok(f'href="/book/{ref}/payment"' in r and f'href="/book/{ref}/seats"' in r,'from baggage you can jump forward to seats and payment')
old=get_db().execute('select total_price from bookings where reference=?',(ref,)).fetchone()[0]
c.post(f'/book/{ref}/baggage',data={'bags_23':'0','bags_32':'2'})
new=get_db().execute('select total_price from bookings where reference=?',(ref,)).fetchone()[0]
ok(new==old-35+110,'editing baggage updates the total (%d -> %d)'%(old,new))
r=c.get(f'/book/{ref}/passengers').data.decode(); ok('value="Ali"' in r and 'value="1" data-photo-ok' in r,'edit passengers shows saved details, photo already checked')
r=c.post(f'/book/{ref}/passengers',data={**p,'p0_first_name':'Vali'}); ok(r.headers['Location'].endswith('/seats'),'passenger edited')
ok(get_db().execute('select first_name from passengers').fetchone()[0]=='Vali','name changed in database')
ok(get_db().execute('select count(*) from bookings').fetchone()[0]==n_before,'no duplicate booking created')
ok(c.get(f'/book/{ref}/seats').get_data(as_text=True).count('seat free')>0 and get_db().execute('select count(*) from seats').fetchone()[0]==1,'seat kept after editing')
r=c.get(f'/book/{ref}/payment').data.decode(); ok('Contacting your bank' in r and 'pretend' not in r,'bank text updated')
c.post(f'/book/{ref}/payment',data={'card_choice':'new','holder':'Ali V','number':'4242424242424242','expiry':'12/30','cvv':'9999'})
r=c.get(f'/ticket/{ref}').data.decode(); ok(f'/book/{ref}/baggage' not in r,'after payment earlier steps are locked')
ok(c.get(f'/book/{ref}/baggage').headers['Location'].startswith(f'/ticket/{ref}'),'paid booking cannot be edited')
c.get('/lang/az'); r=c.get(f'/book/{ref}/baggage',follow_redirects=True).data.decode(); ok('[[' not in r,'no missing texts (az)')
print('FAILS',fails)

sys.exit(1 if fails else 0)
