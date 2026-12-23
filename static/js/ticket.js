/* ticket.js - barcodes, the "printing" animation, and downloading passes as pictures */

// A fake barcode: each letter of the code becomes a few bars of different widths
document.querySelectorAll('.barcode').forEach(box => {
  const code = box.dataset.code;
  for (let i = 0; i < code.length; i++) {
    const n = code.charCodeAt(i);
    [n % 4 + 1, (n >> 2) % 3 + 1, (n >> 4) % 4 + 1].forEach((w, j) => {
      const bar = document.createElement('i');
      bar.style.width = w + 'px';
      bar.style.marginRight = (j === 2 ? 3 : 1) + 'px';
      box.appendChild(bar);
    });
  }
});

// Right after paying, the passes slide out of the "printer" one by one
const passes = document.getElementById('passes');
if (window.gsap && !reduceMotion && passes.dataset.animate === '1') {
  gsap.from('.pass-wrap', { yPercent: -110, duration: 1.4, ease: 'steps(14)', stagger: 0.5, delay: 0.6 });
  gsap.from('.pass-seat', { scale: 0, duration: 0.5, ease: 'back.out(3)', stagger: 0.5, delay: 2.1 });
  gsap.from('.ticket-head h1', { scale: 0.7, opacity: 0, duration: 0.6, ease: 'back.out(2)', delay: 0.2 });
}

// Download: html2canvas "photographs" the pass, then we save it as a PNG file
async function downloadPass(pass) {
  const canvas = await html2canvas(pass, { scale: 2, backgroundColor: '#fff8ec', logging: false });
  const link = document.createElement('a');
  link.download = pass.dataset.file + '.png';
  link.href = canvas.toDataURL('image/png');
  link.click();
}

document.querySelectorAll('.download-one').forEach(btn => btn.addEventListener('click', async () => {
  btn.disabled = true;
  await downloadPass(btn.closest('.pass-wrap').querySelector('.pass'));
  btn.disabled = false;
}));

document.getElementById('download-all').addEventListener('click', async event => {
  event.target.disabled = true;
  for (const pass of document.querySelectorAll('.pass')) {
    await downloadPass(pass);
    await new Promise(r => setTimeout(r, 400));     // browsers block many downloads at once
  }
  event.target.disabled = false;
});
