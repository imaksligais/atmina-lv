// lkv1.js — likumu saraksta filtri (izcelts no templates/likumi-index.html.j2
// inline skripta stingrās CSP dēļ). Ielādēts ar defer PĒC ms-a11y.js un msv1.js
// (abi sinhroni) — lieto window.atminaMultiSelect; defer garantē, ka DOM ir gatavs.
//
// Deleģācija (aizstāj noņemto oninput atribūtu):
//   • #law-search (input) → window.applyLawsFilters
// window.filterOptions vairs netiek definēts — meklēšanas filtrēšanu pārņem
// assets/ms-a11y.js deleģētais 'input' klausītājs.
(function() {
  // Tūkstošu atstarpe — kopīgā window.atminaFmtN (assets/sgv1.js).
  function fmtN(n) { return window.atminaFmtN ? window.atminaFmtN(n) : String(n); }
  const selectedTopics = new Set();

  // Garumzīmju locīšana — kopīgā window.atminaFold (assets/sgv1.js, defer, pirms
  // šī faila); abas puses locītas («velesanu» atrod «vēlēšanu»).
  function fold(s) { return window.atminaFold ? window.atminaFold(s) : String(s).toLowerCase(); }

  window.applyLawsFilters = function() {
    const q = fold(document.getElementById('law-search').value || '');
    const rows = document.querySelectorAll('#laws-grid > li');
    let shown = 0;
    rows.forEach(function(c) {
      const matchTopic = selectedTopics.size === 0 || selectedTopics.has(c.dataset.topic);
      const matchQ = !q || fold(c.dataset.title).indexOf(q) !== -1;
      const ok = matchTopic && matchQ;
      c.hidden = !ok;
      if (ok) shown++;
    });
    const count = document.getElementById('laws-count');
    if (count) count.textContent = 'Rāda ' + fmtN(shown) + ' no ' + fmtN(rows.length);
    const empty = document.getElementById('laws-empty');
    if (empty) empty.hidden = shown !== 0;
  };

  // Tēmu multi-select — kopīgais assets/msv1.js (ielādēts sinhroni pirms šī
  // faila); atvēršana, atlase, notīrīšana, etiķete un klikšķis-ārpusē ir tur.
  window.atminaMultiSelect({
    root: 'law-topic-select',
    selected: selectedTopics,
    allLabel: 'Visas tēmas',
    pluralLabel: 'tēmas izvēlētas',
    onChange: window.applyLawsFilters,
  });

  // Meklēšana: #law-search ievade → applyLawsFilters (aizstāj noņemto oninput).
  const lawSearch = document.getElementById('law-search');
  if (lawSearch) lawSearch.addEventListener('input', function() {
    window.applyLawsFilters();
  });
})();
