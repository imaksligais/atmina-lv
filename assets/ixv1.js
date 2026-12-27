// ixv1.js — sākumlapas (index) klienta puses skripti:
//   1) vēlēšanu atskaite pēc lasītāja vietējā datuma,
//   2) hero sekcijas karuselis (kartītes + punkti).

// --- 1. Vēlēšanu atskaite pēc lasītāja vietējā datuma ---
// Serveris ieraksta dienu skaitu renderēšanas brīdī, bet lapa var palikt
// nemainīta vairākas dienas (deploy nav ik dienu), tāpēc skaitlis novecotu.
// Datumu lasām kā vietējo pusnakti (new Date(y, m-1, d)), NE new Date('Y-M-D'),
// kas ir UTC pusnakts un laika joslās uz rietumiem no UTC nobīdītu dienu.
// Math.round izlīdzina vasaras laika maiņas stundu. Vēlēšanu nosaukums nāk no
// data-* atribūtiem šablonā (templates/index.html.j2).
(function() {
  var el = document.querySelector('.hero-election[data-election]');
  if (!el) return;
  var parts = (el.getAttribute('data-election') || '').split('-');
  if (parts.length !== 3) return;
  var election = new Date(+parts[0], +parts[1] - 1, +parts[2]);
  var now = new Date();
  var today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  var d = Math.round((election - today) / 86400000);
  if (isNaN(d)) return;
  var days = el.querySelector('.hero-election-days');
  var label = el.querySelector('.hero-election-label');
  if (!days || !label) return;
  if (d < 0) {
    el.hidden = true;
  } else if (d === 0) {
    el.hidden = false;
    days.textContent = 'Šodien';
    label.textContent = '— ' + el.getAttribute('data-election-today');
  } else {
    el.hidden = false;
    days.textContent = String(d);
    label.textContent = ((d % 10 === 1 && d % 100 !== 11) ? 'diena' : 'dienas') +
      ' ' + el.getAttribute('data-election-to');
  }
})();

// --- 2. Hero karuselis: TIKAI manuāla navigācija ---
// T1 (2026-09-05): kartīte tagad nes pilnu analīzes kopsavilkumu un kontekstu,
// tāpēc automātiska pārslēgšanās atņemtu lasītājam tekstu pusteikumā. Auto-
// advance (`setInterval`) ir apzināti noņemts; līdz ar to atkrita arī `paused`
// (peles pauze) un `reduce` (prefers-reduced-motion vārti) — bez kustības
// tiem nav ko apturēt. Punkti ir <button>, tātad tastatūra strādā bez papildu
// koda. Vienai kartītei šablons punktus nerenderē, un šis zars atgriežas uzreiz.
(function() {
  var feature = document.getElementById('heroFeature');
  if (!feature) return;
  var cards = feature.querySelectorAll('.hero-feature-card');
  var dots = feature.querySelectorAll('.hero-feature-dot');
  if (cards.length <= 1) return;

  var i = 0;
  function show(n) {
    cards[i].classList.remove('is-active');
    if (dots[i]) dots[i].classList.remove('is-active');
    i = (n + cards.length) % cards.length;
    cards[i].classList.add('is-active');
    if (dots[i]) dots[i].classList.add('is-active');
  }
  dots.forEach(function(dot, n) {
    dot.addEventListener('click', function(e) {
      e.preventDefault(); e.stopPropagation();
      show(n);
    });
  });
})();
