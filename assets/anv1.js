/*
 * Analīžu lapas skripts (analizes.html).
 * Source: assets/anv1.js → copied to output/atmina/assets/anv1.js.
 *
 * - Cilņu pārslēgšana ar deleģētu klikšķi uz [data-anal-tab] un tastatūru
 *   (assets/tabs-v1.js, ielādēts pirms šī faila).
 * - Dziļsaites #daily / #atradumi / #sintezes / #tematic / #trends. Izvēlētā
 *   cilne paliek adresē, lai «Atpakaļ» no raksta atgriež tajā pašā cilnē.
 *   Nezināms hash vai cilne, kuras lapā nav, atstāj esošo.
 * - Bez JavaScript redzami visi paneļi pēc kārtas (style.css `.js .anal-panel`).
 */
(function () {
  "use strict";

  var tabs = window.atminaTabs({
    bar: document.querySelector('.pagehead-tabs'),
    tab: '[data-anal-tab]',
    activate: pick,
  });
  if (!tabs) return;

  function show(btn) {
    [].forEach.call(document.querySelectorAll('.anal-panel'), function (p) {
      p.classList.toggle('is-active', p.id === btn.getAttribute('aria-controls'));
    });
    tabs.select(btn);
  }

  function pick(btn) {
    show(btn);
    history.replaceState(history.state, '', '#' + btn.getAttribute('data-anal-tab'));
  }

  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-anal-tab]');
    if (btn) pick(btn);
  });

  function openFromHash() {
    var btn = tabs.tabs().find(function (b) {
      return '#' + b.getAttribute('data-anal-tab') === location.hash;
    });
    if (btn) show(btn);
  }
  openFromHash();
  window.addEventListener('hashchange', openFromHash);
})();
