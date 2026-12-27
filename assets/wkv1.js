// wkv1.js — nedēļas pārskats (_weekly_page.html.j2): vāka panelis atver savu stāstu.
// Datorā atvērts ir viens stāsts, un tā teksts nosaka attēlu augstumu; telefonā paneļi
// ir rindas, ko atver un aizver neatkarīgi, un galvenais stāsts paliek atvērts.
// Bez JS visi stāsti ir redzami (CSS @media (scripting: none)).
(function () {
  var book = document.querySelector('.wk-book');
  if (!book) return;
  var panels = Array.prototype.slice.call(book.querySelectorAll('.wk-panel'));
  var wide = matchMedia('(min-width: 900px)');
  var calm = matchMedia('(prefers-reduced-motion: reduce)');
  var last = 0;

  function isOpen(i) { return panels[i].getAttribute('aria-expanded') === 'true'; }
  function set(i, on) {
    panels[i].setAttribute('aria-expanded', String(on));
    panels[i].getAttribute('aria-controls').split(' ').forEach(function (id) {
      document.getElementById(id).hidden = !on;
    });
  }
  function only(k) {
    last = k;
    book.dataset.open = k;
    panels.forEach(function (_, i) { set(i, i === k); });
  }
  function fit() {
    panels[0].disabled = !wide.matches;
    if (wide.matches) only(last);
    else set(0, true);
  }

  panels.forEach(function (panel, i) {
    panel.addEventListener('click', function () {
      if (!wide.matches) {
        set(i, !isOpen(i));
        last = isOpen(i) ? i : 0;
        return;
      }
      if (isOpen(i)) return;
      if (!document.startViewTransition || calm.matches) { only(i); return; }
      panels.forEach(function (p, n) { p.style.viewTransitionName = 'wk-panel-' + n; });
      var done = function () { panels.forEach(function (p) { p.style.viewTransitionName = ''; }); };
      document.startViewTransition(function () { only(i); }).finished.then(done, done);
    });
  });
  wide.addEventListener('change', fit);
  fit();
})();
