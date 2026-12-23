/* home.js - the globe page.

   1. Choose two cities (click dots on the globe, or search with the From/To buttons)
   2. A plane flies between them and leaves a trail
   3. A panel slides up with the price calendar (from Python)
   4. Click a day to see the flights, then Select to start booking
*/

const AIRPORTS = window.AIRPORTS;                       // sent by Python (app.py)
const byCode = Object.fromEntries(AIRPORTS.map(a => [a.code, a]));

// tripType: 'one' or 'round'. phase: 'out' (choosing the outbound flight) or 'ret' (the return).
const state = { from: null, to: null, passengers: 1, date: null, flying: false, panelOpen: false,
                tripType: 'one', phase: 'out', out: null };

// Cities close together get their name on a different side, so names don't overlap
const LABEL_SIDE = { CDG: 'top', FRA: 'left', DOH: 'right', DXB: 'left', TBS: 'right' };

let intro = window.INTRO;          // true while the opening page is showing

const COLORS = { from: '#5eead4', to: '#ffd23f', city: 'rgba(255,255,255,0.88)' };

// ---------------------------------------------------------------
// 1. The globe
// ---------------------------------------------------------------
const globeEl = document.getElementById('globe');
const globe = new Globe(globeEl, { animateIn: !reduceMotion })
  .globeImageUrl('/static/img/earth-night.jpg')
  .bumpImageUrl('/static/img/earth-topology.jpg')
  .backgroundColor('rgba(0,0,0,0)')          // the starry sky is the page background (style.css)
  .atmosphereColor('#5eead4')
  .atmosphereAltitude(0.2)
  .width(window.innerWidth)
  .height(window.innerHeight)

  // City names, with the dot below the name
  .labelsData(AIRPORTS)
  .labelLat('lat').labelLng('lng')
  .labelText('city')
  .labelDotOrientation(a => LABEL_SIDE[a.code] || 'bottom')
  .labelResolution(3)
  .labelAltitude(0.004)
  .onLabelClick(a => pickFromGlobe(a.code))

  // Invisible, bigger circles around each city, so they are easy to tap on a phone
  .pointsData(AIRPORTS)
  .pointLat('lat').pointLng('lng')
  .pointRadius(1.3)
  .pointAltitude(0.003)
  .pointColor(() => 'rgba(0,0,0,0)')
  .pointLabel(a => `<b>${a.city}</b> (${a.code})`)
  .onPointClick(a => pickFromGlobe(a.code))
  .onPointHover(a => { globeEl.style.cursor = a ? 'pointer' : ''; })

  // Pulsing rings on the chosen cities
  .ringLat('lat').ringLng('lng')
  .ringColor(r => t => r.code === state.from ? `rgba(94,234,212,${1 - t})` : `rgba(255,210,63,${1 - t})`)
  .ringMaxRadius(4).ringPropagationSpeed(3).ringRepeatPeriod(900)

  // The trail behind the plane
  .pathPoints('points')
  .pathPointLat(p => p[0]).pathPointLng(p => p[1]).pathPointAlt(p => p[2])
  .pathColor(() => ['#14b8a6', '#ffd23f'])
  .pathStroke(3)
  .pathTransitionDuration(0)

  // The plane itself (an HTML element that follows the route)
  .htmlLat('lat').htmlLng('lng').htmlAltitude('alt')
  .htmlTransitionDuration(0)
  .htmlElement(() => planeEl);

window.cwGlobe = globe;           // handy for testing in the browser console

// Speed: high-resolution laptop screens can have 2-3x more pixels than needed for a
// moving globe. Capping the detail at 1.5x keeps it sharp but much lighter for the graphics chip.
globe.renderer().setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));

// Speed: stop drawing while the tab is in the background
document.addEventListener('visibilitychange', () => {
  if (document.hidden) globe.pauseAnimation();
  else if (!state.panelOpen) globe.resumeAnimation();
});
// Start over Baku's region. Phones need the camera further away to see the whole globe.
const HOME_VIEW = { lat: 34, lng: 42, altitude: window.innerWidth < 700 ? 3.3 : 2.3 };
globe.pointOfView(HOME_VIEW);
globe.controls().autoRotate = !reduceMotion;
globe.controls().autoRotateSpeed = 0.35;

window.addEventListener('resize', () => { globe.width(window.innerWidth).height(window.innerHeight); if (typeof applyViewShift === 'function') applyViewShift(); });

// The plane: a small SVG drawing, rotated to point where it's flying
const planeEl = document.createElement('div');
planeEl.className = 'plane-marker';
planeEl.innerHTML = '<svg viewBox="0 0 24 24"><path fill="#ffd23f" stroke="#10131f" stroke-width="1" ' +
  'd="M21 16v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5z"/></svg>';
const planeIcon = planeEl.firstChild;

// Colour and size of each city name depend on what is chosen
function styleLabels() {
  updateVisibleNames(true);
  globe
    .labelText(a => (labelShown.has(a.code) || a.code === state.from || a.code === state.to) ? a.city : '')
    .labelColor(a => a.code === state.from ? COLORS.from : a.code === state.to ? COLORS.to : COLORS.city)
    .labelSize(a => ((a.code === state.from || a.code === state.to) ? 1.5 : 0.95) * labelScale)
    .labelDotRadius(a => ((a.code === state.from || a.code === state.to) ? 0.6 : 0.4) * labelScale)
    .pointRadius(1.3 * labelScale);
  globe.ringsData([state.from, state.to].filter(Boolean).map(code => byCode[code]));
}

// With 50 cities, names would pile on top of each other in Europe. When zoomed out we
// show the bigger airports' names first and skip any name too close to one already shown;
// zooming in reveals the rest. Every city keeps its dot, and hovering shows its name.
const BIG_FIRST = ['GYD', 'IST', 'DXB', 'LHR', 'CDG', 'JFK', 'HND', 'SIN', 'FRA', 'AMS', 'DOH', 'PEK', 'LAX', 'HKG',
  'ICN', 'BKK', 'DEL', 'SYD', 'MAD', 'FCO', 'MUC', 'ORD', 'YYZ', 'GRU', 'MEX', 'JNB', 'CAI', 'SVO', 'AUH', 'RUH',
  'BOM', 'PVG', 'KUL', 'ZRH', 'VIE', 'BCN', 'LIS', 'ATH', 'CPH', 'ARN', 'PRG', 'BUD', 'DUB', 'WAW', 'TBS', 'ALA',
  'TAS', 'NQZ', 'AYT', 'NBO'];
const byImportance = [...AIRPORTS].sort((a, b) => {
  const ia = BIG_FIRST.indexOf(a.code), ib = BIG_FIRST.indexOf(b.code);
  return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
});
let labelShown = new Set(AIRPORTS.map(a => a.code));
let zoomStep = null;
let labelScale = 1;          // names shrink on the globe as you zoom in, so on screen they stay the same size

function degreesApart(a, b) {
  const r = Math.PI / 180;
  const h = Math.sin((b.lat - a.lat) * r / 2) ** 2 +
            Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin((b.lng - a.lng) * r / 2) ** 2;
  return 2 * Math.asin(Math.sqrt(h)) / r;
}

function updateVisibleNames(force) {
  const altitude = globe.pointOfView().altitude || 2.3;
  const step = Math.round(Math.log(altitude) / Math.log(1.15));     // only redo it when the zoom really changed
  if (step === zoomStep && !force) return;
  const scale = Math.min(1.2, Math.max(0.35, Math.pow(altitude / 2.3, 0.75)));
  const scaleChanged = Math.abs(scale - labelScale) > 0.001;
  zoomStep = step;
  labelScale = scale;
  const gap = 6.9 * labelScale;                                        // degrees between two names
  const shown = [];
  for (const airport of byImportance) {
    if (shown.every(other => degreesApart(airport, other) > gap)) shown.push(airport);
  }
  const next = new Set(shown.map(a => a.code));
  const changed = next.size !== labelShown.size || [...next].some(code => !labelShown.has(code));
  labelShown = next;
  if ((changed || scaleChanged) && !force) styleLabels();
}
globe.controls().addEventListener('change', () => updateVisibleNames(false));
styleLabels();                       // first drawing of the names (needs the lists above)

// ---------------------------------------------------------------
// 2. Choosing cities
// ---------------------------------------------------------------
const fromBtn = document.getElementById('pick-from');
const toBtn = document.getElementById('pick-to');
const arrow = document.getElementById('route-arrow');
const hint = document.getElementById('hint');

// Clicking a city on the globe: first click = From, second click = To
function pickFromGlobe(code) {
  if (state.flying || intro) return;
  stopSpinning();
  if (!state.from) {
    setCity('from', code);
  } else if (!state.to) {
    if (code === state.from) clearAll();          // clicked the same city: undo
    else setCity('to', code);
  } else {
    clearAll();                                   // both chosen: start again
    setCity('from', code);
  }
}

function setCity(which, code) {
  const other = which === 'from' ? 'to' : 'from';
  if (state[other] === code) state[other] = null;  // can't fly to the same city
  state[which] = code;
  resetChoice();
  updateRouteUI();
  styleLabels();

  if (state.from && state.to) {
    flyPlane();
  } else {
    const a = byCode[code];
    globe.pointOfView({ lat: a.lat, lng: a.lng, altitude: 1.9 }, reduceMotion ? 0 : 1200);
  }
}

function clearAll() {
  state.from = state.to = null;
  resetChoice();
  globe.pathsData([]).htmlElementsData([]);
  closePanel();
  updateRouteUI();
  styleLabels();
  history.replaceState(null, '', '/explore');
}

function updateRouteUI() {
  for (const [btn, code, cls] of [[fromBtn, state.from, 'is-from'], [toBtn, state.to, 'is-to']]) {
    const label = btn.querySelector('b');
    const newText = code ? byCode[code].city : label.dataset.empty;
    if (label.textContent !== newText) { label.textContent = newText; pop(label); }
    btn.classList.toggle('is-empty', !code);
    btn.classList.toggle(cls, !!code);
  }
  arrow.classList.toggle('ready', !!(state.from && state.to));

  hint.textContent = !state.from ? T.hint_from
    : !state.to ? fmt(T.hint_to, { city: byCode[state.from].city })
    : `${byCode[state.from].city} ${state.tripType === 'round' ? '⇄' : '→'} ${byCode[state.to].city}`;
  arrow.classList.toggle('both-ways', state.tripType === 'round');
  hint.hidden = state.panelOpen || window.INTRO && intro;
}

function stopSpinning() { globe.controls().autoRotate = false; }

document.getElementById('swap').addEventListener('click', () => {
  if (state.flying || !state.from || !state.to) return;
  [state.from, state.to] = [state.to, state.from];
  resetChoice();
  updateRouteUI();
  styleLabels();
  flyPlane();
});
document.getElementById('reset').addEventListener('click', () => {
  if (state.flying) return;
  clearAll();
  globe.pointOfView(HOME_VIEW, 1000);
});

// ---------- Search box under the From / To buttons ----------
const picker = document.getElementById('picker');
const pickerInput = document.getElementById('picker-input');
const pickerList = document.getElementById('picker-list');
let pickingFor = null;

function openPicker(which) {
  if (state.flying) return;
  pickingFor = which;
  picker.hidden = false;
  pickerInput.value = '';
  pickerInput.placeholder = which === 'from' ? T.picker_from : T.picker_to;
  drawPickerList();
  pickerInput.focus();
  if (!reduceMotion) gsap.from(picker, { y: -10, opacity: 0, duration: 0.25 });
}
function closePicker() { picker.hidden = true; pickingFor = null; }

function drawPickerList() {
  const q = pickerInput.value.trim().toLowerCase();
  const matches = AIRPORTS.filter(a =>
    a.city.toLowerCase().includes(q) || a.code.toLowerCase().includes(q));
  pickerList.innerHTML = '';
  matches.forEach((a, i) => {
    const li = document.createElement('li');
    li.setAttribute('role', 'option');
    li.id = 'opt-' + a.code;
    li.dataset.code = a.code;
    li.className = i === 0 ? 'active' : '';
    li.setAttribute('aria-selected', String(i === 0));
    li.innerHTML = `<span>${a.city}</span><small>${a.code}</small>`;
    li.addEventListener('click', () => choose(a.code));
    pickerList.appendChild(li);
  });
  if (!matches.length) pickerList.innerHTML = `<li>${T.no_airport}</li>`;
  markActive(pickerList.querySelector('li[data-code]'));
}

// Arrow keys move the highlighted airport; screen readers follow it (aria-activedescendant)
function markActive(li) {
  pickerList.querySelectorAll('li').forEach(x => { x.classList.remove('active'); x.setAttribute('aria-selected', 'false'); });
  if (!li) { pickerInput.removeAttribute('aria-activedescendant'); return; }
  li.classList.add('active');
  li.setAttribute('aria-selected', 'true');
  pickerInput.setAttribute('aria-activedescendant', li.id);
  li.scrollIntoView({ block: 'nearest' });
}

function choose(code) {
  const which = pickingFor;
  closePicker();
  stopSpinning();
  setCity(which, code);
}

fromBtn.addEventListener('click', e => { e.stopPropagation(); pickingFor === 'from' ? closePicker() : openPicker('from'); });
toBtn.addEventListener('click', e => { e.stopPropagation(); pickingFor === 'to' ? closePicker() : openPicker('to'); });
pickerInput.addEventListener('input', drawPickerList);
pickerInput.addEventListener('keydown', e => {
  const items = [...pickerList.querySelectorAll('li[data-code]')];
  const current = items.findIndex(li => li.classList.contains('active'));
  if (e.key === 'Escape') { const btn = pickingFor === 'to' ? toBtn : fromBtn; closePicker(); btn.focus(); }
  if (e.key === 'ArrowDown' && items.length) { e.preventDefault(); markActive(items[Math.min(items.length - 1, current + 1)]); }
  if (e.key === 'ArrowUp' && items.length) { e.preventDefault(); markActive(items[Math.max(0, current - 1)]); }
  if (e.key === 'Enter') {
    e.preventDefault();
    if (items[current]) items[current].click();
  }
});
document.addEventListener('click', e => { if (!picker.hidden && !picker.contains(e.target)) closePicker(); });

// ---------------------------------------------------------------
// 3. The flight animation
// ---------------------------------------------------------------
// Maths: points on a sphere are 3D vectors. "Slerp" moves smoothly
// along the shortest path over the surface (a great circle), like real planes.
const RAD = Math.PI / 180;
function toVector(lat, lng) {
  return [Math.cos(lat * RAD) * Math.cos(lng * RAD), Math.cos(lat * RAD) * Math.sin(lng * RAD), Math.sin(lat * RAD)];
}
function routeFunction(a, b) {
  const v1 = toVector(a.lat, a.lng), v2 = toVector(b.lat, b.lng);
  const angle = Math.acos(Math.min(1, v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]));
  const maxAlt = 0.05 + angle * 0.13;                 // longer flights fly higher
  const at = t => {
    const s1 = Math.sin((1 - t) * angle) / Math.sin(angle), s2 = Math.sin(t * angle) / Math.sin(angle);
    const v = v1.map((x, i) => s1 * x + s2 * v2[i]);
    return [Math.asin(v[2]) / RAD, Math.atan2(v[1], v[0]) / RAD, maxAlt * Math.sin(Math.PI * t)];
  };
  return { at, angle };
}

function flyPlane() {
  const a = byCode[state.from], b = byCode[state.to];
  const route = routeFunction(a, b);
  const middle = route.at(0.5);

  state.flying = true;
  closePanel();
  stopSpinning();
  saveAddress();

  // Move the camera so both cities are visible
  const cameraAlt = Math.min(2.9, Math.max(1.3, 0.9 + route.angle * 1.4));
  globe.pointOfView({ lat: middle[0], lng: middle[1], altitude: cameraAlt }, reduceMotion ? 0 : 850);

  if (reduceMotion) {                                   // no animation: draw everything at once
    const points = Array.from({ length: 61 }, (_, i) => route.at(i / 60));
    globe.pathsData([{ points }]).htmlElementsData([]);
    state.flying = false;
    openPanel();
    return;
  }

  const plane = { lat: a.lat, lng: a.lng, alt: 0 };
  const trail = { points: [route.at(0)] };
  globe.pathsData([]).htmlElementsData([plane]);

  const duration = Math.min(4200, 1800 + route.angle * 1400);
  let start = null, lastTrailT = 0, trailChanged = false;

  function frame(now) {
    if (start === null) start = now;
    const raw = Math.min(1, (now - start) / duration);
    const t = raw < 0.5 ? 2 * raw * raw : 1 - Math.pow(-2 * raw + 2, 2) / 2;   // ease in and out

    const [lat, lng, alt] = route.at(t);
    Object.assign(plane, { lat, lng, alt });
    // Add a trail point only when the plane has moved a little (keeps the line smooth
    // but stops it growing to thousands of points, which made slow laptops stutter)
    if (t - lastTrailT > 0.004 || raw === 1) { trail.points.push([lat, lng, alt]); lastTrailT = t; trailChanged = true; }
    globe.htmlElementsData([plane]);
    // A new object makes the globe redraw the trail
    if (trailChanged) { globe.pathsData([{ points: trail.points.slice() }]); trailChanged = false; }

    // Point the plane where it's going (using screen positions)
    const ahead = route.at(Math.min(1, t + 0.01));
    const p1 = globe.getScreenCoords(lat, lng, alt), p2 = globe.getScreenCoords(ahead[0], ahead[1], ahead[2]);
    if (p1 && p2 && (p2.x !== p1.x || p2.y !== p1.y)) {
      const degrees = Math.atan2(p2.y - p1.y, p2.x - p1.x) * 180 / Math.PI + 90;  // the icon points up
      planeIcon.style.transform = `rotate(${degrees}deg) scale(${1 + alt * 1.5})`;
    }

    if (raw < 1) {
      requestAnimationFrame(frame);
    } else {
      gsap.to(planeIcon, { scale: 0, duration: 0.4, delay: 0.2, ease: 'back.in(2)',
        onComplete: () => globe.htmlElementsData([]) });
      state.flying = false;
      setTimeout(openPanel, 300);
    }
  }
  // Take off while the camera is finishing its move
  setTimeout(() => requestAnimationFrame(frame), 450);
}

// ---------------------------------------------------------------
// 4. The slide-up panel: trip type, passengers, calendar, flights
// ---------------------------------------------------------------
const panel = document.getElementById('panel');
const calendarEl = document.getElementById('calendar');
const flightsBox = document.getElementById('flights');
const flightList = document.getElementById('flight-list');
const paxOut = document.getElementById('pax');
const chosenOut = document.getElementById('chosen-out');

// GSAP takes over the CSS starting position (110% below the screen)
gsap.set(panel, { y: 0, yPercent: 110 });

// Forget the chosen day and outbound flight (when the route or trip type changes)
function resetChoice() {
  state.date = null;
  state.phase = 'out';
  state.out = null;
}

// The route currently shown in the panel: reversed while choosing the return flight
function panelRoute() {
  return state.phase === 'ret' ? [state.to, state.from] : [state.from, state.to];
}

// Keep the address bar up to date, so a refresh (or "back to flights") reopens the same view
function saveAddress() {
  const params = new URLSearchParams({ origin: state.from, destination: state.to, passengers: state.passengers });
  if (state.tripType === 'round') params.set('trip', 'round');
  if (state.date && state.phase === 'out') params.set('date', state.date);
  history.replaceState(null, '', '/explore?' + params);
}

function openPanel() {
  state.panelOpen = true;
  hint.hidden = true;
  panel.scrollTop = 0;
  gsap.to(panel, { yPercent: 0, duration: reduceMotion ? 0 : 0.8, ease: 'power4.out',
    onComplete: () => { if (state.panelOpen) globe.pauseAnimation(); } });   // globe is hidden: save power
  showPhase();
}

function closePanel() {
  if (!state.panelOpen) return;
  state.panelOpen = false;
  globe.resumeAnimation();
  gsap.to(panel, { yPercent: 110, duration: reduceMotion ? 0 : 0.5, ease: 'power3.in' });
  hint.hidden = false;
}
document.getElementById('panel-close').addEventListener('click', () => { closePanel(); updateRouteUI(); });

// Titles and calendar for the current phase (outbound or return)
function showPhase() {
  const [a, b] = panelRoute();
  const title = `${byCode[a].city} → ${byCode[b].city}`;
  document.getElementById('panel-title').textContent = state.phase === 'ret' ? `${T.return_flight}: ${title}` : title;
  document.getElementById('panel-sub').textContent = state.phase === 'ret' ? T.pick_return_day : T.pick_day;
  chosenOut.hidden = state.phase !== 'ret';
  if (state.out) {
    document.getElementById('chosen-out-text').textContent =
      `${state.from} → ${state.to} · ${state.out.dateText} · ${state.out.depart} · $${state.out.price}`;
  }
  flightsBox.hidden = true;
  calendarEl.innerHTML = `<p class="muted">${T.loading}</p>`;
  loadCalendar();
}

// One way / Round trip switch
document.querySelectorAll('[data-trip]').forEach(btn => btn.addEventListener('click', () => {
  if (state.tripType === btn.dataset.trip) return;
  state.tripType = btn.dataset.trip;
  document.querySelectorAll('[data-trip]').forEach(b => {
    b.classList.toggle('active', b === btn);
    b.setAttribute('aria-checked', String(b === btn));
  });
  const keepDate = state.phase === 'out' ? state.date : null;
  resetChoice();
  state.date = keepDate;
  updateRouteUI();
  saveAddress();
  if (state.panelOpen) showPhase();
}));

document.getElementById('change-out').addEventListener('click', () => {
  const day = state.out && state.out.date;
  resetChoice();
  state.date = day;
  showPhase();
});

// Passengers: 1 to MAX_PASSENGERS
function setPassengers(n) {
  state.passengers = Math.max(1, Math.min(window.MAX_PASSENGERS, n));
  paxOut.textContent = state.passengers;
  pop(paxOut);
  saveAddress();
  if (state.date) loadFlights(state.date, false);      // totals change
}
document.getElementById('pax-minus').addEventListener('click', () => setPassengers(state.passengers - 1));
document.getElementById('pax-plus').addEventListener('click', () => setPassengers(state.passengers + 1));

// Ask Python for the calendar, then show it one month at a time
let calMonths = [], calIndex = 0;

async function loadCalendar() {
  const [a, b] = panelRoute();
  const response = await fetch(`/api/calendar?origin=${a}&destination=${b}`);
  const data = await response.json();
  if (!response.ok) { calendarEl.innerHTML = `<p>${data.error}</p>`; return; }
  calMonths = data.months;

  // Start on the month of the chosen day (or, for the return, the outbound day)
  const target = state.date || (state.phase === 'ret' && state.out ? state.out.date : null);
  let first = 0;
  if (target) first = Math.max(0, calMonths.findIndex(m => m.days.some(d => d.date === target)));

  buildCalendarShell();
  showMonth(first, 0);

  // Opened from a link with a date (e.g. after the 10 minutes ran out)
  if (state.date) loadFlights(state.date, true);
}

// Days that can be picked (the return must be after the outbound day)
function dayIsOpen(d) {
  return !(state.phase === 'ret' && state.out && d.date <= state.out.date);
}
function cheapest(month) {
  const prices = month.days.filter(dayIsOpen).map(d => d.price);
  return prices.length ? Math.min(...prices) : null;
}

const ARROW_LEFT = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>';
const ARROW_RIGHT = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>';

function buildCalendarShell() {
  const chips = calMonths.map((m, i) => {
    const low = cheapest(m);
    return `<button type="button" class="cal-chip" data-i="${i}" ${low === null ? 'disabled' : ''}>
      <b>${m.short}</b><small>${low === null ? '—' : '$' + low}</small></button>`;
  }).join('');
  calendarEl.innerHTML = `
    <div class="cal-head">
      <button type="button" class="pill pill-round" id="cal-prev" aria-label="${T.prev_month}">${ARROW_LEFT}</button>
      <div class="cal-title" aria-live="polite"><h3 id="cal-month"></h3><small id="cal-from"></small></div>
      <button type="button" class="pill pill-round" id="cal-next" aria-label="${T.next_month}">${ARROW_RIGHT}</button>
    </div>
    <div class="cal-strip">${chips}</div>
    <div class="cal-view"><div class="month-grid" id="cal-grid"></div></div>`;

  document.getElementById('cal-prev').addEventListener('click', () => showMonth(calIndex - 1, -1));
  document.getElementById('cal-next').addEventListener('click', () => showMonth(calIndex + 1, 1));
  calendarEl.querySelectorAll('.cal-chip').forEach(chip => chip.addEventListener('click', () => {
    const i = Number(chip.dataset.i);
    if (i !== calIndex) showMonth(i, i > calIndex ? 1 : -1);
  }));

  // Swipe left / right on phones to change month
  const view = calendarEl.querySelector('.cal-view');
  let touchX = null;
  view.addEventListener('touchstart', e => { touchX = e.touches[0].clientX; }, { passive: true });
  view.addEventListener('touchend', e => {
    if (touchX === null) return;
    const dx = e.changedTouches[0].clientX - touchX;
    touchX = null;
    if (Math.abs(dx) > 50) showMonth(calIndex + (dx < 0 ? 1 : -1), dx < 0 ? 1 : -1);
  });
}

function showMonth(i, direction) {
  if (i < 0 || i >= calMonths.length) return;
  calIndex = i;
  const month = calMonths[i];
  const low = cheapest(month);
  document.getElementById('cal-month').textContent = month.name;
  document.getElementById('cal-from').textContent = low === null ? '' : fmt(T.from_price, { price: low });
  document.getElementById('cal-prev').disabled = i === 0;
  document.getElementById('cal-next').disabled = i === calMonths.length - 1;
  calendarEl.querySelectorAll('.cal-chip').forEach(c => {
    const on = Number(c.dataset.i) === i;
    c.classList.toggle('active', on);
    c.setAttribute('aria-pressed', String(on));
  });

  const grid = document.getElementById('cal-grid');
  grid.innerHTML = '';
  for (const name of window.WEEKDAYS) grid.insertAdjacentHTML('beforeend', `<div class="weekday">${name}</div>`);
  for (let b = 0; b < month.blanks; b++) grid.appendChild(document.createElement('div'));
  for (const d of month.days) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `day ${d.colour}${d.holiday ? ' holiday' : ''}${d.date === state.date ? ' selected' : ''}`;
    btn.dataset.date = d.date;
    btn.innerHTML = `<b>${d.day}</b><small>$${d.price}</small>`;
    btn.setAttribute('aria-label', `${d.date}, $${d.price}${d.holiday ? ', ' + T.holiday : ''}`);
    if (!dayIsOpen(d)) { btn.disabled = true; btn.classList.add('disabled'); }
    btn.addEventListener('click', () => loadFlights(d.date, true));
    grid.appendChild(btn);
  }
  // Always 6 rows, so the panel doesn't jump between short and long months
  const used = month.blanks + month.days.length;
  for (let k = used; k < 42; k++) grid.insertAdjacentHTML('beforeend', '<div class="pad" aria-hidden="true"></div>');

  if (!reduceMotion) {
    if (direction) gsap.fromTo(grid, { x: 36 * direction, opacity: 0 }, { x: 0, opacity: 1, duration: 0.35, ease: 'power3.out' });
    else gsap.from(grid.querySelectorAll('.day'), { opacity: 0, scale: 0.85, duration: 0.3, stagger: 0.008, ease: 'power2.out' });
  }
}

async function loadFlights(date, scroll) {
  state.date = date;
  document.querySelectorAll('.day.selected').forEach(d => d.classList.remove('selected'));
  const dayBtn = calendarEl.querySelector(`[data-date="${date}"]`);
  if (dayBtn) dayBtn.classList.add('selected');
  saveAddress();

  const [a, b] = panelRoute();
  const response = await fetch(`/api/flights?origin=${a}&destination=${b}&date=${date}&passengers=${state.passengers}`);
  const data = await response.json();
  if (!response.ok) { flightsBox.hidden = false; flightList.innerHTML = `<p>${data.error}</p>`; return; }

  document.getElementById('flights-title').textContent = fmt(T.flights_on, { date: data.date_text, colour: data.colour_name });
  flightList.innerHTML = '';
  const choosingOutbound = state.tripType === 'round' && state.phase === 'out';

  for (const f of data.flights) {
    const card = document.createElement('div');
    card.className = 'flight';
    card.innerHTML = `
      <div>
        <div class="flight-times"><span>${f.depart}</span><span class="flight-line"></span><span>${f.arrive}</span></div>
        <div class="flight-meta">${f.number} · ${a} → ${b} · ${f.duration} · ${T.direct}</div>
      </div>
      <div class="flight-price"><b>$${f.price}</b><span class="muted">${T.per_person} · $${f.total} ${T.total_word}</span></div>`;

    const button = document.createElement('a');
    button.className = 'pill pill-sun';
    if (choosingOutbound) {
      // Round trip, first flight: remember it, then choose the return
      button.href = '#';
      button.textContent = T.select_outbound + ' →';
      button.addEventListener('click', e => {
        e.preventDefault();
        state.out = { id: f.id, date, dateText: data.date_text, depart: f.depart, price: f.price };
        state.phase = 'ret';
        state.date = null;
        panel.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
        showPhase();
      });
    } else {
      const params = new URLSearchParams({ passengers: state.passengers });
      if (state.phase === 'ret') {
        params.set('flight_id', state.out.id); params.set('date', state.out.date);
        params.set('return_flight_id', f.id); params.set('return_date', date);
      } else {
        params.set('flight_id', f.id); params.set('date', date);
      }
      button.href = '/book/start?' + params;
      button.textContent = T.select + ' →';
    }
    card.appendChild(button);
    flightList.appendChild(card);
  }
  flightsBox.hidden = false;

  if (!reduceMotion) gsap.from('.flight', { y: 40, opacity: 0, duration: 0.5, stagger: 0.12, ease: 'power3.out' });
  if (scroll && window.innerWidth < 980) flightsBox.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
}

// ---------------------------------------------------------------
// 5. The opening page: the globe waits on the right. "Get started" brings it forward.
// ---------------------------------------------------------------
const routeWrap = document.querySelector('.route-wrap');

// The globe is moved inside the 3D scene (the camera's "view offset"), not with CSS,
// so it stays sharp and fully drawn on every computer.
const viewShift = { x: 0, y: 0 };
function applyViewShift() {
  const w = window.innerWidth, h = window.innerHeight, camera = globe.camera();
  if (viewShift.x || viewShift.y) camera.setViewOffset(w, h, -viewShift.x, -viewShift.y, w, h);
  else camera.clearViewOffset();
}
// Turn dragging and zooming on or off. (Switching the whole control off would also
// stop the camera from turning towards the globe.)
function setGlobeTouchable(on) {
  const c = globe.controls();
  c.enableRotate = c.enableZoom = c.enablePan = on;
}
function placeGlobeForIntro() {
  const phone = window.innerWidth < 980;        // narrow screens: text on top, globe below
  viewShift.x = phone ? 0 : window.innerWidth * 0.24;
  viewShift.y = !phone ? 0 : window.innerHeight * (window.innerWidth < 760 ? 0.44 : 0.36);
  applyViewShift();
  globe.pointOfView({ lat: 30, lng: 40, altitude: phone ? 3.2 : 2.55 });
}

function startExperience(afterwards) {
  if (!intro) { if (afterwards) afterwards(); return; }
  intro = false;
  history.pushState(null, '', '/explore');
  setGlobeTouchable(true);
  document.getElementById('explore-title').hidden = false;
  const done = () => {
    document.body.classList.remove('intro');
    const hero = document.getElementById('hero');
    if (hero) hero.remove();
    updateRouteUI();
    if (afterwards) afterwards(); else startFromHomeAirport();
  };
  if (reduceMotion) { viewShift.x = viewShift.y = 0; applyViewShift(); globe.pointOfView(HOME_VIEW); gsap.set('.intro-bg', { opacity: 0 }); done(); return; }

  const tl = gsap.timeline({ onComplete: done });
  tl.to('#hero > *', { y: -30, opacity: 0, duration: 0.5, stagger: 0.05, ease: 'power2.in' })
    .to('.intro-bg', { opacity: 0, duration: 1.1, ease: 'power2.inOut' }, 0.3)
    .add(() => document.body.classList.add('leaving-intro'), 0.3)
    .to(viewShift, { x: 0, y: 0, duration: 1.4, ease: 'power3.inOut', onUpdate: applyViewShift }, 0.3)
    .add(() => globe.pointOfView(HOME_VIEW, 1400), 0.3)
    .fromTo(routeWrap, { y: -20, opacity: 0 }, { y: 0, opacity: 1, duration: 0.7, ease: 'power3.out' }, 1.2);
}

if (intro) {
  placeGlobeForIntro();
  // globe.gl resets the camera once while it starts up, so place it again when it's ready
  globe.onGlobeReady(() => { if (intro) applyViewShift(); });
  setTimeout(() => { if (intro) applyViewShift(); }, 300);
  setGlobeTouchable(false);                    // the globe is only decoration until "Get started"
  window.addEventListener('resize', () => { if (intro) placeGlobeForIntro(); });
  document.getElementById('get-started').addEventListener('click', e => { e.preventDefault(); startExperience(); });
  // "Popular from Baku": start, then fly that route straight away
  document.querySelectorAll('.featured a').forEach(link => link.addEventListener('click', e => {
    e.preventDefault();
    const to = new URL(link.href).searchParams.get('destination');
    startExperience(() => { setCity('from', 'GYD'); setCity('to', to); });
  }));
  if (!reduceMotion) {
    gsap.from('#hero > *', { y: 40, opacity: 0, duration: 1, stagger: 0.12, ease: 'power3.out', delay: 0.15 });
    gsap.from(globeEl, { opacity: 0, duration: 1.6, ease: 'power2.out' });
  }
} else if (!reduceMotion) {
  gsap.from(routeWrap, { y: -20, opacity: 0, duration: 0.8, delay: 0.4, ease: 'power3.out' });
}
// Back button after "Get started": show the opening page again
window.addEventListener('popstate', () => { if (location.pathname === '/' && !location.search) location.reload(); });

// ---------------------------------------------------------------
// 6. Opening the page with a route in the address (e.g. "back to flights")
// ---------------------------------------------------------------
(function startFromAddress() {
  const params = new URLSearchParams(location.search);
  const from = params.get('origin'), to = params.get('destination');
  if (params.get('passengers')) {
    state.passengers = Math.max(1, Math.min(window.MAX_PASSENGERS, Number(params.get('passengers')) || 1));
    paxOut.textContent = state.passengers;
  }
  if (params.get('trip') === 'round') {
    state.tripType = 'round';
    document.querySelectorAll('[data-trip]').forEach(b => {
      b.classList.toggle('active', b.dataset.trip === 'round');
      b.setAttribute('aria-checked', String(b.dataset.trip === 'round'));
    });
  }
  if (byCode[from] && byCode[to] && from !== to) {
    state.from = from;
    state.to = to;
    updateRouteUI();
    styleLabels();
    const date = params.get('date');
    flyPlane();
    state.date = date;                 // the calendar opens this day when it loads
  } else {
    updateRouteUI();
    if (!intro) startFromHomeAirport();
  }
})();

// Logged in with a home airport (Settings): it is already chosen as "From"
function startFromHomeAirport() {
  const home = window.HOME_AIRPORT;
  if (home && byCode[home] && !state.from && !state.to) setTimeout(() => { if (!state.from) setCity('from', home); }, 700);
}
