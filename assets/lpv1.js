// lpv1.js — likumprojektu saraksta filtri (likumprojekti.html), rindas pa mēnešiem.
// Meklēšana bez garumzīmēm — tas pats fold kā bmv1.js::foldText. Teksts
// normalizēts vienreiz ielādē, ievadē — tikai vaicājums.
(function () {
  var PAGE = 20;  // tik rindu mēnesī uzreiz; pārējās aiz «Rādīt vēl»
  // Tūkstošu atstarpe — kopīgā window.atminaFmtN (assets/sgv1.js). Tas ir defer,
  // šis fails nav, tāpēc meklē izsaukuma brīdī.
  function fmtN(n) { return window.atminaFmtN ? window.atminaFmtN(n) : String(n); }
  function fold(s) {
    return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }
  function all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  var search = document.getElementById('bill-search');
  var count = document.getElementById('bills-count');
  var empty = document.getElementById('bills-empty-state');
  var clear = document.getElementById('bills-clear');
  var groups = all('.lpv1-group');
  var bucket = '';
  var wasActive = false;

  // Grupa atlasa pēc stāvokļa (data-state): arī jauno numuru, ja kvadrāts ir vecajam
  // (105/Lp15 «Nav turpināts»). Kvadrāts pats ir n-tā rinda savā grupā: abi kārtoti vienādi (render_bills_index).
  var squares = {};
  groups.forEach(function (g) { squares[g.dataset.bucket] = all('.lkv1-sq', g); });
  var squareTotal = 0, used = {};
  var months = all('.lpv1-month').map(function (el) {
    var more = document.createElement('button');
    more.type = 'button';
    more.className = 'lpv1-link lpv1-more';
    el.appendChild(more);
    var month = { el: el, more: more, full: false, open: el.open, n: el.querySelector('.lpv1-month-n') };
    month.rows = all('li', el).map(function (li) {
      var b = li.dataset.bucket, square = null;
      if (b && squares[b]) {
        used[b] = used[b] || 0;
        square = squares[b][used[b]++];
        squareTotal++;
      }
      return { el: li, d: li.dataset, hay: fold(li.dataset.search), square: square };
    });
    more.addEventListener('click', function () {
      month.full = true;
      apply();
      month.rows[PAGE].el.querySelector('a').focus();
    });
    return month;
  });
  var total = months.reduce(function (sum, m) { return sum + m.rows.length; }, 0);

  var filters = [
    { key: 'topic', root: 'bill-topic-select', allLabel: 'Visas tēmas', pluralLabel: 'tēmas izvēlētas' },
    { key: 'committee', root: 'bill-committee-select', allLabel: 'Visas komisijas', pluralLabel: 'komisijas izvēlētas' },
    { key: 'status', root: 'bill-status-select', allLabel: 'Visi statusi', pluralLabel: 'statusi izvēlēti' },
    { key: 'billType', root: 'bill-type-select', allLabel: 'Visi veidi', pluralLabel: 'veidi izvēlēti' },
    { key: 'law', root: 'bill-law-select', allLabel: 'Biežāk grozītie likumi', pluralLabel: 'likumi izvēlēti' },
  ];
  filters.forEach(function (f) {
    f.selected = new Set();
    var names = {};
    all('#' + f.root + ' .multi-select-option').forEach(function (o) {
      names[o.dataset.value] = o.textContent.trim();
    });
    f.api = window.atminaMultiSelect({ root: f.root, selected: f.selected, allLabel: f.allLabel,
      pluralLabel: f.pluralLabel, display: function (v) { return names[v]; }, onChange: apply });
  });

  // Lapu būvē reizi dienā vai retāk: termiņu, kas pa šo laiku pagājis, paslēpj.
  // «Vēl var ierosināt izmaiņas» ir tās pašas rindas, sakārtotas pēc termiņa: tās pārceļ grupās
  // pa dienām un, izslēdzot, atliek savos mēnešos. Termiņus pārrēķina arī ieslēdzot (atvērta cilne).
  var grid = document.getElementById('bills-grid');
  var openBtn = document.getElementById('bills-open');
  var openNote = document.getElementById('bills-open-note');
  var openOnly = false;
  var days = [];
  function readDue() {
    var now = new Date().toLocaleString('sv-SE', { timeZone: 'Europe/Riga' });  // «2027-01-04 14:02:11»
    function past(due) { return due < now.slice(0, due.length); }
    all('.lpv1-due').forEach(function (el) { el.hidden = past(el.dataset.due); });
    if (!openBtn) return;
    var open = [];
    months.forEach(function (m) {
      m.rows.forEach(function (r) {
        r.open = !!r.d.due && !past(r.d.due);
        if (r.open) open.push(r);
      });
    });
    open.sort(function (a, b) { return a.d.due < b.d.due ? -1 : a.d.due > b.d.due ? 1 : 0; });
    days = [];
    open.forEach(function (r) {
      var day = r.d.due.slice(0, 10), last = days[days.length - 1];
      if (!last || last.day !== day) {
        var el = document.createElement('details');
        el.className = 'lpv1-month';
        el.open = true;
        el.innerHTML = '<summary><h2></h2> <span class="lpv1-month-n"></span></summary><ul class="lkv1-list"></ul>';
        el.querySelector('h2').textContent = 'Līdz ' + r.d.until;
        days.push(last = { day: day, el: el, n: el.querySelector('.lpv1-month-n'), rows: [] });
      }
      last.rows.push(r);
    });
    var one = open.length % 10 === 1 && open.length % 100 !== 11;
    document.getElementById('bills-open-text').textContent = fmtN(open.length) + (one ? ' likumprojekts' : ' likumprojekti');
    if (open.length) document.getElementById('bills-open-next').textContent = open[0].d.day;
    openBtn.hidden = !open.length;
  }
  readDue();
  if (openBtn) openBtn.addEventListener('click', function () {
    if (!openOnly) readDue();
    setOpen(!openOnly && days.length > 0);
    apply();
  });
  function setOpen(on) {
    if (!openBtn || on === openOnly) return;
    openOnly = on;
    (on ? days : months).forEach(function (g) {
      var ul = g.el.querySelector('ul');
      g.rows.forEach(function (r) { ul.appendChild(r.el); });
      if (on) grid.appendChild(g.el);
    });
    if (!on) days.forEach(function (g) { g.el.remove(); });
    grid.classList.toggle('is-open-only', on);
    openBtn.setAttribute('aria-pressed', String(on));
    openBtn.querySelector('.lpv1-open-do').textContent = on ? 'Rādīt visus' : 'Rādīt';
    openNote.hidden = !on;
  }

  function apply() {
    var q = fold(search.value).trim();
    var active = !!(q || bucket || openOnly || filters.some(function (f) { return f.selected.size; }));
    var shown = 0, lit = 0;
    months.forEach(function (m) {
      var hits = 0;
      m.rows.forEach(function (r) {
        var ok = (!openOnly || r.open) && (!bucket || r.d.state === bucket) &&
          filters.every(function (f) { return !f.selected.size || f.selected.has(r.d[f.key]); }) &&
          (!q || r.hay.indexOf(q) !== -1);
        if (ok) hits++;
        r.el.hidden = !ok || (!active && !m.full && hits > PAGE);
        if (r.square) {
          r.square.classList.toggle('is-out', !ok);
          if (ok) lit++;
        }
      });
      shown += hits;
      m.n.textContent = fmtN(hits);
      m.el.hidden = !hits || openOnly;
      m.more.hidden = active || m.full || hits <= PAGE;
      m.more.textContent = 'Rādīt vēl ' + fmtN(hits - PAGE);
      // Filtra laikā atver visus mēnešus ar atradumiem; pēc tam — kā bija.
      if (active && !wasActive) m.open = m.el.open;
      if (active) m.el.open = true;
      else if (wasActive) m.el.open = m.open;
    });
    wasActive = active;
    if (openOnly) days.forEach(function (g) {
      var hits = g.rows.filter(function (r) { return !r.el.hidden; }).length;
      g.n.textContent = fmtN(hits);
      g.el.hidden = !hits;
    });
    count.textContent = 'Sarakstā ' + fmtN(shown) + ' no ' + fmtN(total) + ' ' + count.dataset.docs + '.' +
      (squareTotal ? ' Kvadrātos ' + fmtN(lit) + ' no ' + fmtN(squareTotal) + ' ' + count.dataset.squares + '.' : '');
    empty.hidden = shown !== 0;
    clear.hidden = !active;
  }

  // Viena grupa; otrs klikšķis izvēli noņem.
  function setBucket(value) {
    bucket = value;
    groups.forEach(function (g) { g.setAttribute('aria-pressed', String(g.dataset.bucket === value)); });
  }
  groups.forEach(function (g) {
    g.addEventListener('click', function () {
      setBucket(g.dataset.bucket === bucket ? '' : g.dataset.bucket);
      apply();
    });
  });
  search.addEventListener('input', apply);
  clear.addEventListener('click', function () {
    search.value = '';
    setBucket('');
    setOpen(false);
    filters.forEach(function (f) { if (f.api) f.api.setSelection([]); });
    apply();
    search.focus();
  });
  apply();
})();
