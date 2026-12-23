/* common.js - small helpers used on every page */

const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const T = window.T || {};

// Fill {name} placeholders in a translated text: fmt(T.hint_to, { city: 'Baku' })
function fmt(text, values) {
  return String(text || '').replace(/\{(\w+)\}/g, (m, key) => (key in values ? values[key] : m));
}

// The CSRF token (see security.py) that every POST request must send
function csrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.content : '';
}

// The home panel starts just below the top bar, whatever its height
function measureTopbar() {
  const bar = document.getElementById('topbar');
  if (bar) document.documentElement.style.setProperty('--topbar-h', (bar.offsetHeight + 8) + 'px');
}
measureTopbar();
window.addEventListener('resize', measureTopbar);

// Little "bounce" when a value changes
function pop(el) {
  if (!reduceMotion && window.gsap && el) gsap.fromTo(el, { scale: 1.25 }, { scale: 1, duration: 0.35, ease: 'back.out(3)' });
}

document.addEventListener('DOMContentLoaded', () => {
  // "Are you sure?" before deleting
  document.querySelectorAll('form[data-confirm]').forEach(form => {
    form.addEventListener('submit', e => { if (!confirm(form.dataset.confirm)) e.preventDefault(); });
  });

  // 6 boxes for the email code: type, jump to the next box, paste all 6 at once
  document.querySelectorAll('[data-code-boxes]').forEach(group => {
    const boxes = [...group.querySelectorAll('input:not([type=hidden])')];
    const hidden = group.querySelector('input[type=hidden]');
    const update = () => { hidden.value = boxes.map(b => b.value).join(''); };
    boxes.forEach((box, i) => {
      box.addEventListener('input', () => {
        box.value = box.value.replace(/\D/g, '').slice(-1);
        if (box.value && boxes[i + 1]) boxes[i + 1].focus();
        update();
      });
      box.addEventListener('keydown', e => {
        if (e.key === 'Backspace' && !box.value && boxes[i - 1]) boxes[i - 1].focus();
      });
      box.addEventListener('paste', e => {
        const digits = (e.clipboardData.getData('text') || '').replace(/\D/g, '').slice(0, 6);
        if (!digits) return;
        e.preventDefault();
        boxes.forEach((b, j) => { b.value = digits[j] || ''; });
        boxes[Math.min(digits.length, 5)].focus();
        update();
      });
    });
    boxes[0].focus();
  });

  if (reduceMotion || !window.gsap) return;
  // Booking pages: the sheet slides up, then the cards rise in one by one
  const sheet = document.getElementById('sheet');
  if (sheet) {
    gsap.from(sheet, { yPercent: 40, opacity: 0, duration: 0.7, ease: 'power4.out' });
    if (document.querySelector('.steps li')) gsap.from('.steps li', { y: -12, opacity: 0, duration: 0.4, stagger: 0.06, delay: 0.2 });
    if (document.querySelector('.reveal, .summary')) gsap.from('.reveal, .summary', { y: 40, opacity: 0, duration: 0.6, stagger: 0.12, delay: 0.25, ease: 'power3.out' });
  }
  if (!document.querySelector('.flash')) return;
  gsap.from('.flash', { y: 30, opacity: 0, duration: 0.5, ease: 'back.out(2)' });
  // A message with a 6-digit code stays until you leave the page, so you can copy it
  if ([...document.querySelectorAll('.flash')].some(f => /\b\d{6}\b/.test(f.textContent))) return;
  // Messages fade away after a while (longer ones stay longer)
  gsap.to('.flash', { opacity: 0, y: 20, delay: 9, duration: 0.5, onComplete: () => {
    document.querySelectorAll('.flashes').forEach(f => f.remove());
  }});
});

// Countdown for the 10-minute seat hold. Sends the user back when it reaches 0.
function startCountdown(secondsLeft, expiredUrl, onTick) {
  const box = document.getElementById('timer');
  const text = document.getElementById('timer-text');
  let endsAt = Date.now() + secondsLeft * 1000;
  let timerId = null;

  function draw() {
    const left = Math.max(0, Math.round((endsAt - Date.now()) / 1000));
    text.textContent = Math.floor(left / 60) + ':' + String(left % 60).padStart(2, '0');
    box.classList.add('running');
    box.classList.toggle('urgent', left <= 60);
    if (onTick) onTick(left);
    if (left <= 0) {
      clearInterval(timerId);
      window.location.href = expiredUrl;
    }
  }
  draw();
  timerId = setInterval(draw, 250);

  // The server's number is the truth: call this to correct the clock
  return { sync(seconds) { endsAt = Date.now() + seconds * 1000; } };
}

// Settings: the side menu underlines the section you are looking at
const settingsNav = document.querySelector('.settings-nav');
if (settingsNav && 'IntersectionObserver' in window) {
  const links = [...settingsNav.querySelectorAll('a')];
  const seen = new Map();
  const observer = new IntersectionObserver(entries => {
    entries.forEach(e => seen.set(e.target.id, e.isIntersecting ? e.intersectionRatio : 0));
    let best = null, bestRatio = 0;
    seen.forEach((ratio, id) => { if (ratio > bestRatio) { best = id; bestRatio = ratio; } });
    if (best) links.forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + best));
  }, { threshold: [0.25, 0.5, 0.75], rootMargin: '-90px 0px -35% 0px' });
  links.forEach(a => { const target = document.querySelector(a.getAttribute('href')); if (target) observer.observe(target); });
}
