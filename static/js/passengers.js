/* passengers.js - fill in a saved identity, and the (pretend) passport photo check.

   The photo NEVER leaves the browser: it is shown here and "checked" here.
   This demo always says the photo is fine. A real airline would send it to a
   photo-checking service. */

document.querySelectorAll('.passenger').forEach(box => {
  const field = name => box.querySelector(`[data-f="${name}"]`);

  // Capital letters for passport number and FIN
  box.querySelectorAll('.upper').forEach(input => input.addEventListener('input', () => {
    input.value = input.value.toUpperCase().replace(/\s/g, '');
  }));

  // FIN is required for Azerbaijani citizens
  const nationality = field('nationality');
  const finNote = box.querySelector('.fin-note');
  function updateFin() {
    const required = nationality.value === 'AZ';
    field('fin').required = required;
    finNote.textContent = required ? T.fin_required : T.fin_optional;
  }
  nationality.addEventListener('change', updateFin);
  updateFin();

  // "Use a saved identity": copy its details into this passenger's boxes
  const savedSelect = box.querySelector('[data-saved-select]');
  if (savedSelect) savedSelect.addEventListener('change', () => {
    const person = (window.SAVED_IDENTITIES || []).find(p => String(p.id) === savedSelect.value);
    if (!person) return;
    ['first_name', 'last_name', 'birth_date', 'gender', 'nationality', 'passport_no', 'passport_expiry', 'fin']
      .forEach(name => { field(name).value = person[name] || ''; pop(field(name)); });
    updateFin();
  });

  // Passport photo
  const fileInput = box.querySelector('[data-photo-input]');
  const preview = box.querySelector('[data-photo-preview]');
  const empty = box.querySelector('[data-photo-empty]');
  const checkBtn = box.querySelector('[data-photo-check]');
  const status = box.querySelector('[data-photo-status]');
  const okField = box.querySelector('[data-photo-ok]');
  const scan = box.querySelector('.scan-line');

  // Coming back to change details: the photo was already checked
  if (okField.value === '1') {
    box.classList.add('photo-ok');
    status.textContent = '✓ ' + T.photo_checked;
  }

  fileInput.addEventListener('change', () => {
    const file = fileInput.files[0];
    if (!file) return;
    if (!file.type.startsWith('image/')) { status.textContent = T.photo_not_image; return; }
    preview.src = URL.createObjectURL(file);     // a local preview only, nothing is uploaded
    preview.hidden = false;
    empty.hidden = true;
    okField.value = '0';
    box.classList.remove('photo-ok');
    status.textContent = T.photo_ready;
    checkBtn.disabled = false;
  });

  checkBtn.addEventListener('click', () => {
    checkBtn.disabled = true;
    status.textContent = T.photo_checking;
    scan.hidden = false;
    const steps = [T.photo_step_face, T.photo_step_light, T.photo_step_bg, T.photo_step_size];
    let i = 0;
    const timer = setInterval(() => {
      if (i < steps.length) { status.textContent = steps[i++]; return; }
      clearInterval(timer);
      scan.hidden = true;
      okField.value = '1';                          // always accepted in this demo
      box.classList.add('photo-ok');
      status.textContent = '✓ ' + T.photo_ok;
      checkBtn.disabled = false;
      pop(status);
    }, 550);
  });
});

// Stop the form if a photo hasn't been checked (Python checks this again)
document.getElementById('pax-form').addEventListener('submit', event => {
  const missing = [...document.querySelectorAll('[data-photo-ok]')].find(f => f.value !== '1');
  if (missing) {
    event.preventDefault();
    const box = missing.closest('.passenger');
    box.querySelector('[data-photo-status]').textContent = T.photo_needed;
    box.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
  }
});
