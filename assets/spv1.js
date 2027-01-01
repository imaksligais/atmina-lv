// spv1.js — spriedzes.html: partiju tabulas šūna un trīs izvēlnes filtrē vienu
// sarakstu pa mēnešiem; izvēli glabā adrese (?type=, ?party=, ?person=, ?cell=).
(() => {
  const $ = id => document.getElementById(id);
  const months = [...document.querySelectorAll('.lpv1-month')].map(el => ({
    el, open: el.open, n: el.querySelector('.lpv1-month-n'),
    days: [...el.querySelectorAll('.spv-day')].map(day => ({ el: day, rows: [...day.querySelectorAll('.spv-row')] })),
  }));
  const cells = [...document.querySelectorAll('.spv-matrix button')];
  const total = document.querySelectorAll('.spv-row').length;
  const fmt = window.atminaFmtN;
  const picked = { type: new Set(), party: new Set(), person: new Set() };
  let cell = null, filtered = false;

  const has = (set, ...values) => !set.size || values.some(v => set.has(v));
  // Partija un persona atbilst runātājam VAI otrai pusei (2026-10-18).
  const match = d => has(picked.type, d.type) && has(picked.party, d.sourceParty, d.targetParty)
    && has(picked.person, d.sourcePerson, d.targetPerson) && (!cell || d.cell === cell.dataset.cell);

  function apply() {
    const active = !!(cell || picked.type.size || picked.party.size || picked.person.size);
    // Filtrs atver mēnešus ar atrasto; bez filtra atgriežas lasītāja atvērtie.
    if (active && !filtered) months.forEach(m => { m.open = m.el.open; });
    let shown = 0;
    months.forEach(m => {
      let inMonth = 0;
      m.days.forEach(day => {
        let inDay = 0;
        day.rows.forEach(row => { const ok = match(row.dataset); row.hidden = !ok; inDay += ok; });
        day.el.hidden = !inDay;
        inMonth += inDay;
      });
      m.el.hidden = !inMonth;
      m.n.textContent = fmt(inMonth);
      if (active) m.el.open = inMonth > 0;
      else if (filtered) m.el.open = m.open;
      shown += inMonth;
    });
    filtered = active;
    cells.forEach(b => b.setAttribute('aria-pressed', b === cell));
    $('spv-cell').hidden = !cell;
    $('spv-cell').textContent = cell ? cell.dataset.cell.replace('>', ' → ') : '';
    $('spv-clear').hidden = !active;
    $('tensions-empty').hidden = shown > 0;
    $('tensions-count').textContent = active ? `${fmt(shown)} no ${fmt(total)}`
      : `${fmt(total)} ${window.atminaLvPlural(total, 'ieraksts', 'ieraksti')}`;
  }

  function change() {
    apply();
    const params = new URLSearchParams();
    for (const [key, set] of Object.entries(picked)) if (set.size) params.set(key, [...set].join(','));
    if (cell) params.set('cell', cell.dataset.cell);
    history.replaceState(null, '', location.pathname + (params.size ? '?' + params : '') + location.hash);
  }

  // Trigerī rāda opcijas etiķeti («Nostāju konflikts»), ne DB vērtību.
  const typeLabel = v => document.querySelector(`#type-select [data-value="${CSS.escape(v)}"]`).textContent.trim();
  const menus = {
    type: atminaMultiSelect({ root: 'type-select', selected: picked.type, display: typeLabel,
      allLabel: 'Visi veidi', pluralLabel: 'veidi izvēlēti', onChange: change }),
    party: atminaMultiSelect({ root: 'party-select', selected: picked.party,
      allLabel: 'Visas partijas', pluralLabel: 'partijas izvēlētas', onChange: change }),
    person: atminaMultiSelect({ root: 'person-select', selected: picked.person,
      allLabel: 'Visas personas', pluralLabel: 'personas izvēlētas', onChange: change }),
  };
  // Notīra arī meklēto tekstu izvēlnēs, citādi pārējās vērtības paliek paslēptas.
  function clearMenus() {
    Object.values(menus).forEach(m => m.setSelection([]));
    document.querySelectorAll('#spv-filters .multi-select-search').forEach(input => {
      input.value = '';
      input.dispatchEvent(new Event('input', { bubbles: true }));
    });
  }

  // Šūnas skaitlis ir visi tās ieraksti, tāpēc klikšķis notīra izvēlnes: saraksts sakrīt ar skaitli.
  cells.forEach(b => b.addEventListener('click', () => {
    cell = cell === b ? null : b;
    if (cell) clearMenus();
    change();
    if (!cell) return;
    $('spv-clear').focus({ preventScroll: true });  // tālāk ar Tab iet pa atrasto sarakstu
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    $('spv-filters').scrollIntoView({ block: 'start', behavior: calm ? 'auto' : 'smooth' });
  }));
  $('spv-clear').addEventListener('click', () => {
    cell = null;
    clearMenus();
    change();
    $('type-trigger').focus();
  });

  // No adreses ņem tikai to, kas lapā ir: veca vai nepareiza vērtība nedod tukšu sarakstu.
  const params = new URLSearchParams(location.search);
  for (const [key, menu] of Object.entries(menus)) {
    const wanted = new Set((params.get(key) || '').split(',').map(v => v.trim()));
    menu.setSelection([...menu.options].map(o => o.dataset.value).filter(v => wanted.has(v)));
  }
  cell = cells.find(b => b.dataset.cell === params.get('cell')) || null;
  apply();
})();
