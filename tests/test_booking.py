import os, sys, tempfile
# Run from the project folder:  python tests/test_booking.py
# Uses a temporary database and turns off email, so your real data is never touched.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["AIRLINE_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["MAIL_USERNAME"] = ""
os.environ["MAIL_PASSWORD"] = ""
import re, time, io
from datetime import date, timedelta
import app as A
A.app.config["CSRF_CHECK"] = False
from seats import ALL_SEATS, demo_taken
app=A.app; app.testing=True
fails=[]
def ok(cond,msg):
    print(('PASS ' if cond else 'FAIL ')+msg)
    if not cond: fails.append(msg)
def code_from(resp):
    m=re.search(r'(\d{6})</div>', resp.data.decode()); return m.group(1) if m else None
def no_missing(resp, where):
    miss=set(re.findall(r'\[\[([a-z0-9_]+)\]\]', resp.data.decode()))
    ok(not miss, f'no missing texts on {where} {sorted(miss)}')

def person(i, **kw):
    d={'first_name':'Aylin','last_name':'Demo','birth_date':'1999-05-01','gender':'F','nationality':'AZ',
       'passport_no':'C1234567','passport_expiry':'2030-01-01','fin':'5ABC12D','photo_ok':'1'}
    d.update(kw); return {f'p{i}_{k}':v for k,v in d.items()}

def register(c, email, name='Test User'):
    r=c.post('/register',data={'name':name,'email':email,'password':'secret1','confirm':'secret1','next':'/book/passengers'},follow_redirects=True)
    code=code_from(r); 
    r=c.post('/verify',data={'code':code}); return code, r

c=app.test_client(); c2=app.test_client()
out_day=(date.today()+timedelta(45)); ret_day=out_day+timedelta(7)
d=out_day.isoformat(); rd=ret_day.isoformat()

# languages on the home page
for lang in ['en','tr','az']:
    c.get(f'/lang/{lang}')
    r=c.get('/'); no_missing(r, 'home '+lang)
ok('Bak\\u0131' in c.get('/').data.decode() or 'Bakı' in c.get('/').data.decode(),'az city name Bakı')
cal=c.get('/api/calendar?origin=GYD&destination=IST').get_json(); ok('Yanvar' in str(cal) or 'Dekabr' in str(cal) or 'Fevral' in str(cal),'az month names')
c.get('/lang/en')

fl=c.get(f'/api/flights?origin=GYD&destination=IST&date={d}&passengers=2').get_json()
bk=c.get(f'/api/flights?origin=IST&destination=GYD&date={rd}&passengers=2').get_json()
fid=fl['flights'][0]['id']; rid=bk['flights'][1]['id']
r=c.get(f'/book/start?flight_id={fid}&date={d}&passengers=2&return_flight_id={rid}&return_date={d}')
ok('/book/baggage' not in r.headers['Location'],'return same day rejected')
r=c.get(f'/book/start?flight_id={fid}&date={d}&passengers=2&return_flight_id={fid}&return_date={rd}')
ok('/book/baggage' not in r.headers['Location'],'return on wrong route rejected')
r=c.get(f'/book/start?flight_id={fid}&date={d}&passengers=2&return_flight_id={rid}&return_date={rd}')
ok(r.headers['Location'].endswith('/book/baggage'),'round trip start')
r=c.get('/book/baggage'); no_missing(r,'baggage'); ok(b'Return ticket' in r.data,'bill has return ticket')
c.post('/book/baggage',data={'bags_23':'1'})
r=c.get('/book/passengers'); ok('/login' in r.headers['Location'],'login required')

# register with code
r=c.post('/register',data={'name':'Test User','email':'t@x.com','password':'secret1','confirm':'nope','next':'/book/passengers'})
ok(b'different' in r.data,'password mismatch caught')
r=c.post('/register',data={'name':'Test User','email':'t@x.com','password':'secret1','confirm':'secret1','next':'/book/passengers'},follow_redirects=True)
code=code_from(r); ok(code is not None,'demo code shown on screen: %s'%code); no_missing(r,'verify')
ok(b'wrong' in c.post('/verify',data={'code':'000000' if code!='000000' else '111111'}).data,'wrong code refused')
r=c.post('/verify',data={'code':code}); ok(r.headers['Location'].endswith('/book/passengers'),'verified -> back to passengers, trip kept')
ok(c.get('/book/passengers').status_code==200,'passengers page')
no_missing(c.get('/book/passengers'),'passengers')

# unverified user cannot log in directly
c3=app.test_client(); c3.post('/register',data={'name':'Nov','email':'nov@x.com','password':'secret1','confirm':'secret1'})
r=c3.post('/login',data={'email':'nov@x.com','password':'secret1'}); ok('/verify' in r.headers['Location'],'unverified login -> verify')

# identity validation
base={**person(0),**person(1,first_name='Kamal',passport_no='C7654321')}
r=c.post('/book/passengers',data={**base,'p1_photo_ok':'0'}); ok(b'passport photo' in r.data,'photo check required')
r=c.post('/book/passengers',data={**base,**person(0,fin='12')}); ok(b'FIN' in r.data,'bad FIN refused for AZ')
r=c.post('/book/passengers',data={**base,**person(0,passport_expiry=(out_day+timedelta(3)).isoformat())}); ok(b'last flight' in r.data,'passport must cover return flight')
r=c.post('/book/passengers',data={**base,**person(0,first_name='A1')}); ok(b'letters only' in r.data,'digits in name refused')
r=c.post('/book/passengers',data={**base,**person(0,first_name='Ayşə Gül')}); 
ref=r.headers['Location'].split('/')[-2] if r.status_code==302 else None
ok(ref and len(ref)==6,'booking created with unicode name '+str(ref))
r=c.get(f'/book/{ref}/seats'); ok(r.status_code==200,'seat page'); no_missing(r,'seats')
s=c.get(f'/api/booking/{ref}/seats').get_json(); ok(set(s['legs'])=={'out','ret'},'two legs')
free_out=[x for x in ALL_SEATS if x not in demo_taken(fid,d)]; free_ret=[x for x in ALL_SEATS if x not in demo_taken(rid,rd)]
for st in free_out[:2]: c.post(f'/api/booking/{ref}/seats',json={'seat':st,'leg':'out'})
ok(c.get(f'/book/{ref}/payment').headers.get('Location','').endswith('/seats'),'payment blocked until return seats chosen')
r=c.post(f'/api/booking/{ref}/seats',json={'seat':free_ret[0],'leg':'ret'}).get_json(); ok(r['ok'],'return seat held')
c.post(f'/api/booking/{ref}/seats',json={'seat':free_ret[1],'leg':'ret'})
r=c.post(f'/api/booking/{ref}/seats',json={'seat':free_ret[2],'leg':'ret'}).get_json(); ok(not r['ok'] and 'every passenger' in r['message'],'3rd return seat refused')
r=c.get(f'/book/{ref}/payment'); ok(r.status_code==200,'payment page'); no_missing(r,'payment')
from db import get_db
b=get_db().execute('select * from bookings where reference=?',(ref,)).fetchone()
total=b['total_price']; ok(total==b['fare_per_person']*2+b['return_fare']*2+35*2,'round-trip total includes bag on both flights: $%d'%total)

# payment with CVV as money
r=c.post(f'/book/{ref}/payment',data={'card_choice':'new','holder':'Aylin Demo','number':'4242 4242 4242 4242','expiry':'12/30','cvv':'100'})
ok(r.status_code==200 and b'declined' in r.data,'CVV 100 < total -> declined')
ok(not re.search(r'name="number"[^>]*value=', r.data.decode()),'card number not echoed back')
r=c.post(f'/book/{ref}/payment',data={'card_choice':'new','holder':'Aylin Demo','number':'4242','expiry':'12/30','cvv':'9999'}); ok(b'13-19' in r.data,'short card number refused')
r=c.post(f'/book/{ref}/payment',data={'card_choice':'new','holder':'Aylin Demo','number':'4242424242424242','expiry':'01/20','cvv':'9999'}); ok(b'expired' in r.data,'expired card refused')
r=c.post(f'/book/{ref}/payment',data={'card_choice':'new','holder':'Aylin Demo','number':'4242424242424242','expiry':'12/30','cvv':'9999','save_card':'1','card_label':'My Visa'})
ok('/ticket/' in r.headers.get('Location',''),'paid with CVV 9999')
card=get_db().execute('select * from cards').fetchone()
ok(card['last4']=='4242' and card['balance']==9999-total and 'number' not in card.keys(),'card saved with last4 only, balance reduced to %d'%card['balance'])
t=c.get(f'/ticket/{ref}?new=1'); no_missing(t,'ticket')
ok(t.data.decode().count('class="pass"')==4,'4 boarding passes (2 people x 2 flights)')
ok('AYŞƏ GÜL' in t.data.decode(),'unicode name upper on pass')
ok(len(get_db().execute('select * from identities').fetchall())==0,'no identity saved unless asked')

# second booking: saved card + saved identity
c.get(f'/book/start?flight_id={fid}&date={d}&passengers=1'); c.post('/book/baggage',data={})
r=c.post('/book/passengers',data={**person(0),'p0_save':'1','p0_label':'Me'}); ref2=r.headers['Location'].split('/')[-2]
ok(get_db().execute("select label from identities").fetchone()['label']=='Me','identity saved as "Me"')
ok(b'Me' in c.get(f'/book/passengers',follow_redirects=True).data,'saved identity offered on form')
c.post(f'/api/booking/{ref2}/seats',json={'seat':free_out[4],'leg':'out'})
total2=get_db().execute('select total_price from bookings where reference=?',(ref2,)).fetchone()[0]
before=get_db().execute('select balance from cards').fetchone()[0]
r=c.post(f'/book/{ref2}/payment',data={'card_choice':f"saved:{card['id']}"})
after=get_db().execute('select balance from cards').fetchone()[0]
if before>=total2: ok('/ticket/' in r.headers.get('Location','') and after==before-total2,'saved card paid and charged')
else: ok(b'declined' in r.data and after==before,'saved card declined, not charged')

# other user cannot use my card
code2,r=register(c2,'o@x.com','Other')
c2.get(f'/book/start?flight_id={fid}&date={d}&passengers=1'); c2.post('/book/baggage',data={})
ref3=c2.post('/book/passengers',data={**person(0)}).headers['Location'].split('/')[-2]
c2.post(f'/api/booking/{ref3}/seats',json={'seat':free_out[6],'leg':'out'})
r=c2.post(f'/book/{ref3}/payment',data={'card_choice':f"saved:{card['id']}"}); ok(b'found' in r.data,'cannot pay with another user card')
ok(c2.get(f"/settings/cards/{card['id']}").status_code==302,'cannot open another user card')

# settings
for lang in ['en','tr','az']:
    c.get(f'/lang/{lang}')
    for page in ['/settings/','/settings/identities/new','/settings/cards/new','/my-trips',f'/ticket/{ref}']:
        no_missing(c.get(page), f'{page} {lang}')
c.get('/lang/en')
iid=get_db().execute('select id from identities').fetchone()[0]
r=c.post(f'/settings/identities/{iid}',data={'label':'Me edited',**{k[3:]:v for k,v in person(0).items()}}); ok(r.status_code==302,'identity edited')
ok(get_db().execute('select label from identities').fetchone()[0]=='Me edited','identity label changed')
r=c.post(f'/settings/cards/{card["id"]}',data={'label':'Visa 2','holder':'A D','expiry':'11/31','cvv':'750'}); ok(get_db().execute('select balance from cards').fetchone()[0]==750,'card balance edited')
r=c.post('/settings/cards/new',data={'label':'MC','holder':'A D','number':'5555 5555 5555 4444','expiry':'10/29','cvv':'300'})
ok(get_db().execute("select brand from cards where label='MC'").fetchone()[0]=='Mastercard','new card from settings, brand detected')
c.post(f'/settings/identities/{iid}/delete'); ok(get_db().execute('select count(*) from identities').fetchone()[0]==0,'identity deleted')
c.post(f'/settings/cards/{card["id"]}/delete'); ok(get_db().execute('select count(*) from cards').fetchone()[0]==1,'card deleted')

# change password via code (settings)
r=c.post('/settings/password/send',follow_redirects=True); pcode=code_from(r); ok(pcode is not None,'password code shown')
r=c.post('/settings/password',data={'code':pcode,'password':'newpass1','confirm':'newpass1'}); ok(r.status_code==302,'password changed in settings')
c.get('/logout')
ok(b'Wrong' in c.post('/login',data={'email':'t@x.com','password':'secret1'}).data,'old password no longer works')
ok(c.post('/login',data={'email':'t@x.com','password':'newpass1'}).status_code==302,'new password works')
c.get('/logout')

# forgot password
c4=app.test_client()
r=c4.post('/forgot',data={'email':'t@x.com'},follow_redirects=True); fcode=code_from(r); ok(fcode is not None,'reset code shown')
r=c4.post('/reset/resend',follow_redirects=True); ok(b'30 seconds' in r.data,'resend too fast is blocked')
r=c4.post('/reset',data={'code':fcode,'password':'third11','confirm':'third11'}); ok('/login' in r.headers['Location'],'password reset')
ok(c4.post('/login',data={'email':'t@x.com','password':'third11'}).status_code==302,'login with reset password')
r=app.test_client().post('/forgot',data={'email':'nobody@x.com'},follow_redirects=True); ok(code_from(r) is None and b'nobody@x.com' in r.data,'unknown email: no code, same message')

# 5 wrong attempts lock the code
c5=app.test_client(); c5.post('/forgot',data={'email':'o@x.com'})
for _ in range(5): c5.post('/reset',data={'code':'999999' if True else '','password':'abcdef','confirm':'abcdef'})
r=c5.post('/reset',data={'code':'123456','password':'abcdef','confirm':'abcdef'}); ok(b'too many' in r.data or b'expired' in r.data,'code locked after 5 tries')

# expiry still works with legs
r=c2.get('/lang/az')
print('FAILS:',fails)

sys.exit(1 if fails else 0)
