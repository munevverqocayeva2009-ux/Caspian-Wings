/* seats.js - the seat map. Python decides everything; this file only
   shows the result and sends clicks to the server.
   Round trips have two maps ("out" and "ret"); the tabs switch between them. */

const cabin = document.getElementById('cabin');
const seatButtons = {};
cabin.querySelectorAll('.seat').forEach(btn => { seatButtons[btn.dataset.seat] = btn; });

const message = document.getElementById('seat-msg');
const mySeatsText = document.getElementById('my-seats');
const payLink = document.getElementById('to-payment');
const timerNote = document.getElementById('timer-note');
const infoName = document.getElementById('seat-info-name');
const infoText = document.getElementById('seat-info-text');

const SYMBOL = { free: null, mine: '✓', held: '…', taken: '✕' };
const STATUS_TEXT = { free: T.seat_free, mine: T.seat_mine, held: T.seat_held, taken: T.seat_taken };

let state = null;              // the last answer from Python
let leg = window.SEATS.legs[0];
let countdown = null;
let busy = false;

// What kind of seat? (same rules as seats.py)
function features(seat) {
  const row = parseInt(seat, 10), letter = seat.slice(-1);
  const list = ['AF'.includes(letter) ? T.feat_window : 'CD'.includes(letter) ? T.feat_aisle : T.feat_middle];
  if (window.SEATS.legroomRows.includes(row)) list.push(T.feat_legroom);
  if (window.SEATS.exitRows.includes(row)) list.push(T.feat_exit);
  if (row <= 3) list.push(T.feat_front);
  return list;
}

function showInfo(seat) {
  const status = state ? state.legs[leg].seats[seat] : 'free';
  infoName.textContent = fmt(T.seat_n, { seat });
  infoText.textContent = features(seat).join(' · ') + ' — ' + STATUS_TEXT[status];
}

// Draw the current leg's map from Python's answer
function render() {
  const data = state.legs[leg];
  for (const [seat, status] of Object.entries(data.seats)) {
    const btn = seatButtons[seat];
    if (!btn.classList.contains(status)) {
      btn.classList.remove('free', 'mine', 'held', 'taken');
      btn.classList.add(status);
      btn.textContent = SYMBOL[status] || seat.slice(-1);
    }
    btn.setAttribute('aria-label', `${fmt(T.seat_n, { seat })}: ${features(seat).join(', ')}, ${STATUS_TEXT[status]}`);
  }
  mySeatsText.textContent = data.mine.length ? data.mine.join(', ') : T.none_yet;

  // Each tab shows how many seats are picked on that flight
  let ready = true;
  for (const [name, legData] of Object.entries(state.legs)) {
    const counter = document.querySelector(`[data-leg-count="${name}"]`);
    if (counter) {
      counter.textContent = `${legData.mine.length}/${state.needed}`;
      counter.classList.toggle('complete', legData.mine.length === state.needed);
    }
    if (legData.mine.length !== state.needed) ready = false;
  }
  payLink.classList.toggle('disabled', !ready);
  payLink.setAttribute('aria-disabled', String(!ready));

  if (state.seconds_left !== null) {
    if (!countdown) {
      countdown = startCountdown(state.seconds_left, window.SEATS.expired);
      timerNote.textContent = T.timer_running;
    } else {
      countdown.sync(state.seconds_left);
    }
  }
}

async function call(options) {
  const response = await fetch(window.SEATS.api, options);
  const data = await response.json();
  if (data.expired) { window.location.href = data.redirect; return null; }
  return data;
}

// Click a seat: ask the server to hold it (or release it)
cabin.addEventListener('click', async event => {
  const btn = event.target.closest('.seat');
  if (!btn || busy) return;
  showInfo(btn.dataset.seat);
  if (btn.classList.contains('taken') || btn.classList.contains('held')) {
    message.textContent = btn.classList.contains('held') ? T.msg_held_other : T.msg_taken_other;
    return;
  }
  busy = true;
  const data = await call({
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken() },
    body: JSON.stringify({ seat: btn.dataset.seat, leg }),
  });
  busy = false;
  if (!data) return;
  state = data;
  render();
  message.textContent = data.message || '';
  pop(btn);

  // Round trip: when this flight is done, jump to the other one
  const other = window.SEATS.legs.find(l => l !== leg);
  if (data.ok && other && state.legs[leg].mine.length === state.needed
      && state.legs[other].mine.length < state.needed) {
    setTimeout(() => switchLeg(other), 700);
  }
});

// Hovering or focusing a seat shows what kind of seat it is
cabin.addEventListener('mouseover', e => { const b = e.target.closest('.seat'); if (b) showInfo(b.dataset.seat); });
cabin.addEventListener('focusin', e => { const b = e.target.closest('.seat'); if (b) showInfo(b.dataset.seat); });

// "Highlight" chips: fade every seat that isn't window / aisle / ...
document.querySelectorAll('[data-highlight]').forEach(chip => chip.addEventListener('click', () => {
  const on = cabin.dataset.hl !== chip.dataset.highlight;
  cabin.dataset.hl = on ? chip.dataset.highlight : '';
  document.querySelectorAll('[data-highlight]').forEach(c => c.classList.toggle('active', on && c === chip));
}));

// Tabs for round trips
function switchLeg(name) {
  leg = name;
  document.querySelectorAll('.leg-tab').forEach(tab => {
    const active = tab.dataset.leg === name;
    tab.classList.toggle('active', active);
    tab.setAttribute('aria-selected', String(active));
  });
  message.textContent = '';
  if (state) render();
  if (!reduceMotion) gsap.fromTo('.plane', { x: name === 'ret' ? 60 : -60, opacity: 0.3 }, { x: 0, opacity: 1, duration: 0.5, ease: 'power3.out' });
}
document.querySelectorAll('.leg-tab').forEach(tab => tab.addEventListener('click', () => switchLeg(tab.dataset.leg)));

// Ask again every 4 seconds, so other people's seats change colour live
async function refresh() {
  if (busy) return;
  const data = await call({});
  if (data) { state = data; render(); }
}
refresh();
setInterval(refresh, 4000);

// Seats fly in row by row
if (window.gsap && !reduceMotion) {
  gsap.from('.plane', { y: 120, opacity: 0, duration: 0.9, ease: 'power3.out' });
  gsap.from('.seat-row', { opacity: 0, y: 14, duration: 0.35, stagger: 0.03, delay: 0.4 });
}

// Seat preference from Settings (window or aisle): highlight those seats straight away
if (cabin.dataset.pref) {
  const chip = document.querySelector(`[data-highlight="is-${cabin.dataset.pref}"]`);
  if (chip) chip.click();
}
