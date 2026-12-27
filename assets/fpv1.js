// fpv1.js — «Atraduma» lapa rindās (src/render/finding_page.py). Rindas ir
// <details> un strādā bez skripta; bez tā laika līnijā redzami visi notikumi.
// Saiti uz sadaļu atver chrome-v1.js.
(function () {
  // «Atvērt visu» atver arī «Sīkāk un avoti», lai nosaukums ir patiess.
  var toggle = document.querySelector('.fp-toggle');
  var parts = [].slice.call(document.querySelectorAll('.fp-facts details'));
  function allOpen() { return parts.every(function (d) { return d.open; }); }
  function label() { toggle.textContent = allOpen() ? 'Aizvērt visu' : 'Atvērt visu'; }
  if (toggle && parts.length) {
    toggle.hidden = false;
    label();
    toggle.addEventListener('click', function () {
      var open = !allOpen();
      parts.forEach(function (d) { d.open = open; });
      label();
    });
    parts.forEach(function (d) { d.addEventListener('toggle', label); });
  }

  // Laika līnija: sākumā tikai galvenie notikumi. until-found: pārlūka
  // meklēšana (Ctrl+F) atrod arī paslēptos, un tad parādās visi.
  var more = document.querySelector('.fp-more');
  if (!more) return;
  var rest = [].slice.call(document.querySelectorAll('.fp-tl .post-timeline > li:not(.tl-key)'));
  function showAll() {
    rest.forEach(function (li) { li.removeAttribute('hidden'); });
    more.hidden = true;
  }
  rest.forEach(function (li) {
    li.setAttribute('hidden', 'until-found');
    li.addEventListener('beforematch', showAll);
  });
  more.hidden = false;
  more.addEventListener('click', function () {
    showAll();
    var link = rest[0].querySelector('a');
    if (link) link.focus({ preventScroll: true });
  });
  window.addEventListener('beforeprint', showAll);
})();
