/* payment.js - shows the card as you type, switches between saved and new card,
   and shows a short "processing" screen. Python decides if the payment works. */

const form = document.getElementById('pay-form');
const newCard = document.getElementById('new-card');
const choices = form.querySelectorAll('input[name="card_choice"][type="radio"]');
const view = {
  brand: document.getElementById('cc-brand'), number: document.getElementById('cc-number'),
  holder: document.getElementById('cc-holder'), expiry: document.getElementById('cc-expiry'),
  card: document.getElementById('cc-visual'),
};
const input = {
  holder: document.getElementById('cc-holder-in'), number: document.getElementById('cc-number-in'),
  expiry: document.getElementById('cc-expiry-in'), cvv: document.getElementById('cc-cvv-in'),
};

function brandOf(digits) {
  if (digits.startsWith('4')) return 'Visa';
  if (/^3[47]/.test(digits)) return 'Amex';
  if (/^[25]/.test(digits)) return 'Mastercard';
  return 'Caspian Pay';
}

function showTyped() {
  const digits = input.number.value.replace(/\D/g, '');
  const shown = (digits + '•'.repeat(Math.max(0, 16 - digits.length))).replace(/(.{4})/g, '$1 ').trim();
  view.number.textContent = shown;
  view.brand.textContent = brandOf(digits);
  view.holder.textContent = (input.holder.value || T.card_holder || '').toUpperCase();
  view.expiry.textContent = input.expiry.value || 'MM/YY';
}

function showSaved(radio) {
  view.number.textContent = '•••• •••• •••• ' + radio.dataset.last4;
  view.brand.textContent = radio.dataset.brand;
  view.holder.textContent = radio.dataset.holder.toUpperCase();
  view.expiry.textContent = radio.dataset.expiry;
}

function onChoice() {
  const chosen = form.querySelector('input[name="card_choice"]:checked');
  const isNew = !chosen || chosen.value === 'new';
  newCard.hidden = !isNew;
  if (isNew) showTyped(); else showSaved(chosen);
  if (!reduceMotion) gsap.fromTo(view.card, { rotateY: -12 }, { rotateY: 0, duration: 0.5, ease: 'back.out(2)' });
}
choices.forEach(r => r.addEventListener('change', onChoice));

// Format while typing: "4242424242424242" -> "4242 4242 4242 4242", "1234" -> "12/34"
input.number.addEventListener('input', () => {
  const digits = input.number.value.replace(/\D/g, '').slice(0, 19);
  input.number.value = digits.replace(/(.{4})/g, '$1 ').trim();
  showTyped();
});
input.expiry.addEventListener('input', () => {
  let v = input.expiry.value.replace(/\D/g, '').slice(0, 4);
  if (v.length > 2) v = v.slice(0, 2) + '/' + v.slice(2);
  input.expiry.value = v;
  showTyped();
});
input.cvv.addEventListener('input', () => { input.cvv.value = input.cvv.value.replace(/\D/g, '').slice(0, 4); });
input.holder.addEventListener('input', showTyped);
onChoice();

// A short "processing" screen before sending the form, like a real payment
form.addEventListener('submit', event => {
  if (form.dataset.sent) return;
  event.preventDefault();
  document.getElementById('processing').hidden = false;
  if (!reduceMotion) gsap.from('.processing-card', { scale: 0.8, opacity: 0, duration: 0.4, ease: 'back.out(2)' });
  form.dataset.sent = '1';
  setTimeout(() => form.submit(), 1400);
});
