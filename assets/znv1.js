// Ziņu plūsma (zinas.html). HTML ir tikai jaunākā porcija; visa plūsma ir
// data/zinas.json (src/render/news.py::_compact_news). To ielādē, kad lasītājs
// pieskaras filtriem, spiež «Rādīt vairāk» vai atnāk ar ?persona=.
(function() {
  // Rindas lauki — secība kā _compact_news.
  const R_TITLE = 0, R_URL = 1, R_SOURCE = 2, R_DATE = 3, R_PERSONS = 4, R_TOPICS = 5;
  const P_NAME = 0, P_SLUG = 1, P_PARTY = 2, P_COMMENTATOR = 3;
  const MAX_PERSONS = 5;

  const list = document.getElementById('news-list');
  const count = document.getElementById('news-count');
  const empty = document.getElementById('news-empty');
  const more = document.getElementById('news-more');
  const total = Number(list.dataset.total);
  const pageSize = Number(list.dataset.page);

  const selectedSources = new Set();
  const selectedTopics = new Set();
  const selectedPersons = new Set();
  const selectedParties = new Set();
  const hasFilter = () => !!(selectedSources.size || selectedTopics.size ||
                             selectedPersons.size || selectedParties.size);

  let data = null;
  let loading = null;
  let matches = null;                    // atlasītās rindas; null = nefiltrēta plūsma
  let shown = list.children.length;
  let gen = 0;                           // novēlota atbilde pēc filtra maiņas neko nezīmē
  let retry = null;                      // ko atkārtot pēc neizdevušās ielādes

  function load() {
    if (!loading) {
      loading = fetch(list.dataset.src)
        .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(d => { data = d; });
      loading.catch(() => { loading = null; });
    }
    return loading;
  }

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
                    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  // Marķējums = kartīte veidnē zinas.html.j2 (tests/test_zinas_feed.py).
  function cardHtml(r) {
    const url = esc(r[R_URL]);
    const persons = r[R_PERSONS].map(i => data.persons[i]);
    let tags = persons.slice(0, MAX_PERSONS).map(p =>
      '<a href="politiki/' + esc(p[P_SLUG]) + '.html" class="party-tag' +
      (p[P_COMMENTATOR] ? ' is-commentator" title="Komentētājs">' : '">') + esc(p[P_NAME]) + '</a>').join('');
    if (persons.length > MAX_PERSONS) {
      tags += '<span class="party-tag news-note">+' + (persons.length - MAX_PERSONS) + ' vēl</span>';
    }
    if (persons.some(p => p[P_COMMENTATOR])) tags += '<span class="party-tag news-note">Komentētājs</span>';
    const topics = r[R_TOPICS].map(i => '<span class="topic-tag">' + esc(data.topics[i]) + '</span>').join('');
    return '<article class="news-card"><div class="news-main">' +
      '<a href="' + url + '" target="_blank" rel="noopener" class="news-title">' + esc(r[R_TITLE]) +
      '<span class="ext-arrow" aria-hidden="true">↗</span></a>' +
      '<div class="news-meta"><span class="news-date">' + esc(window.atminaLvDate(r[R_DATE])) + '</span>' +
      '<span class="news-sep" aria-hidden="true">·</span>' +
      '<a href="' + url + '" target="_blank" rel="noopener" class="news-source-link" title="Atvērt avotā">' +
      esc(data.sources[r[R_SOURCE]]) + ' ↗</a></div></div>' +
      (tags ? '<div class="news-persons">' + tags + '</div>' : '') +
      (topics ? '<div class="news-topics">' + topics + '</div>' : '') + '</article>';
  }

  function filterRows() {
    // Izvēlētās vērtības → indeksi vienreiz, ne katrai rindai.
    const pick = (names, selected) => new Set(names.flatMap((n, i) => (selected.has(n) ? [i] : [])));
    const sources = pick(data.sources, selectedSources);
    const topics = pick(data.topics, selectedTopics);
    const persons = pick(data.persons.map(p => p[P_NAME]), selectedPersons);
    const parties = pick(data.persons.map(p => (p[P_COMMENTATOR] ? '' : p[P_PARTY])), selectedParties);
    return data.rows.filter(r =>
      (!selectedSources.size || sources.has(r[R_SOURCE])) &&
      (!selectedTopics.size || r[R_TOPICS].some(i => topics.has(i))) &&
      (!selectedPersons.size || r[R_PERSONS].some(i => persons.has(i))) &&
      (!selectedParties.size || r[R_PERSONS].some(i => parties.has(i))));
  }

  // «no 1 atrastās publikācijas», «no 340 atrastajām publikācijām».
  function updateCount() {
    const found = matches ? matches.length : 0;
    window.atminaShowCount('news-count', 'news-empty', shown, found || total,
      !found ? 'publikācijām'
        : window.atminaLvPlural(found, 'atrastās publikācijas', 'atrastajām publikācijām'));
    more.textContent = 'Rādīt vairāk';
    more.hidden = shown >= (matches ? found : total);
  }

  function draw(reset) {
    const rows = matches || data.rows;
    if (reset) { list.textContent = ''; shown = 0; }
    const next = rows.slice(shown, shown + pageSize);
    list.insertAdjacentHTML('beforeend', next.map(cardHtml).join(''));
    shown += next.length;
    list.hidden = false;
    updateCount();
  }

  function withData(done) {
    const mine = ++gen;
    retry = null;
    if (data) { done(); return; }
    count.textContent = 'Ielādē publikācijas…';
    empty.hidden = true;
    more.hidden = true;
    load().then(() => { if (mine === gen) done(); }, () => {
      if (mine !== gen) return;
      count.textContent = 'Nevar ielādēt publikācijas.';
      more.textContent = 'Mēģināt vēlreiz';
      more.hidden = false;
      retry = () => withData(done);
    });
  }

  function applyFilters() {
    // Kamēr dati nav klāt, nefiltrētas kartītes zem filtra būtu nepatiesas.
    if (!data) list.hidden = hasFilter();
    if (!data && !hasFilter()) { gen++; retry = null; matches = null; updateCount(); return; }
    withData(() => { matches = hasFilter() ? filterRows() : null; draw(true); });
  }

  function showMore() {
    if (retry) { retry(); return; }
    withData(() => {
      const from = shown;
      draw(false);
      // Poga pēdējā porcijā pazūd; fokuss pāriet uz pirmo jauno rakstu.
      if (more.hidden && list.children[from]) {
        list.children[from].querySelector('a').focus({ preventScroll: true });
      }
    });
  }

  const select = (root, selected, allLabel, pluralLabel) =>
    atminaMultiSelect({ root, selected, allLabel, pluralLabel, onChange: applyFilters });
  select('source-select', selectedSources, 'Visi avoti', 'avoti izvēlēti');
  select('topic-select', selectedTopics, 'Visas tēmas', 'tēmas izvēlētas');
  const personApi = select('mentioned-person-select', selectedPersons, 'Visas personas', 'personas izvēlētas');
  select('mentioned-party-select', selectedParties, 'Visas partijas', 'partijas izvēlētas');

  // Dati sāk lādēties, kad lasītājs atver izvēlni, tāpēc izvēle strādā uzreiz.
  document.querySelector('.news-filters').addEventListener('click', () => { load().catch(() => {}); }, { once: true, capture: true });
  more.addEventListener('click', showMore);

  const preselect = new URLSearchParams(location.search).get('persona');
  if (preselect) {
    personApi.setSelection([preselect]);
    applyFilters();
  } else {
    updateCount();
  }
})();
