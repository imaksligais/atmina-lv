// Profili (personas.html): filtri, meklēšana, kārtošana. Rindas ir HTML failā;
// šeit tās paslēpj un pārkārto. Izvēlnes — kopīgais msv1.js.
//
//   category:  "visas" | <kategorija>
//   party:     Set<string> (tukša = visas)
//   coalition: "visas" | "coalition" | "opposition" | "other" (pēc partijas)
//   saeima15:  "visi" | "ieveleti" | "jauni" (rindai: "jauns" | "ievēlēts" | "aizstājējs" | "")
//   sort:      "pozicijas" | "aktivitate" | "pretrunas" | "alfabets"
(function () {
  "use strict";

  const $ = id => document.getElementById(id);
  const listEl = $("pnv1-list");
  if (!listEl) return;
  const rows = Array.from(listEl.children);
  const tableEl = $("pnv1-table");
  const searchEl = $("pnv1-search");
  const barEl = document.querySelector(".pnv1-bar");
  const toggleEl = $("pnv1-filters-toggle");
  const chipsEl = $("pnv1-active-chips");

  // Noklusējumi = izvēlņu pirmās vērtības veidnē («Visi profili», operators 2026-11-26).
  const DEFAULTS = { category: "visas", coalition: "visas", saeima15: "visi", sort: "pozicijas" };
  const sets = { party: new Set() };
  for (const k in DEFAULTS) sets[k] = new Set([DEFAULTS[k]]);
  const val = k => sets[k].values().next().value;

  // Garumzīmju locīšana — kopīgā window.atminaFold (sgv1.js, defer): kamēr tā nav
  // ielādēta, paliek toLowerCase() un locītais teksts netiek kešots.
  const fold = s => window.atminaFold ? window.atminaFold(s) : String(s).toLowerCase();
  function hayOf(row) {
    if (row._hay) return row._hay;
    const d = row.dataset;
    const h = fold([d.name, d.role, d.category, d.party, d.partyShort].join(" "));
    if (window.atminaFold) row._hay = h;
    return h;
  }

  // Viena vērtība pret rindu — to pašu lieto saraksts un skaitļi pie izvēlēm.
  const FITS = {
    category: (d, v) => v === "visas" || d.category === v,
    coalition: (d, v) => v === "visas" || d.coalition === v,
    // Jauns profils ir arī ievēlēts — "ieveleti" ietver visus ar atzīmi.
    saeima15: (d, v) => v === "visi" || (v === "jauni" ? d.saeima15 === "jauns" : d.saeima15 !== ""),
    party: (d, v) => d.party === v,
  };
  const AXES = Object.keys(FITS);
  const fitsAxis = (d, k) => k === "party"
    ? sets.party.size === 0 || sets.party.has(d.party)
    : FITS[k](d, val(k));

  const byName = (a, b) => a.dataset.sortName.localeCompare(b.dataset.sortName, "lv");
  const COMPARE = {
    alfabets: byName,
    pozicijas: (a, b) => b.dataset.positions - a.dataset.positions || byName(a, b),
    pretrunas: (a, b) => b.dataset.contradictions - a.dataset.contradictions || byName(a, b),
    aktivitate: (a, b) => b.dataset.lastIso.localeCompare(a.dataset.lastIso) || byName(a, b),
  };

  function render() {
    const query = fold(searchEl.value.trim());
    const found = rows.map(r => !query || hayOf(r).includes(query));
    const passes = (r, i, skip) => found[i] && AXES.every(k => k === skip || fitsAxis(r.dataset, k));

    let shown = 0;
    rows.forEach((r, i) => {
      r.hidden = !passes(r, i);
      if (!r.hidden) shown += 1;
    });
    // Pie katras izvēles: cik profilu tā dotu kopā ar pārējiem filtriem.
    for (const k of AXES) {
      const pool = rows.filter((r, i) => passes(r, i, k));
      selects[k].options.forEach(o => {
        o.dataset.n = pool.filter(r => FITS[k](r.dataset, o.dataset.value)).length;
      });
    }
    const sort = val("sort");
    if (tableEl.dataset.sort !== sort) {
      tableEl.dataset.sort = sort;
      listEl.append(...rows.slice().sort(COMPARE[sort]));
    }
    $("pnv1-count").textContent = shown + (shown % 10 === 1 && shown % 100 !== 11 ? " profils" : " profili");
    $("pnv1-empty").hidden = shown !== 0;
    document.querySelectorAll(".pnv1-related").forEach(a => { a.hidden = a.dataset.for !== val("category"); });
    renderChips();
  }

  const selects = {};
  for (const k in DEFAULTS) {
    selects[k] = window.atminaMultiSelect({ root: "pnv1-" + k + "-select", selected: sets[k], single: true, onChange: render });
  }
  selects.party = window.atminaMultiSelect({
    root: "pnv1-party-select", selected: sets.party, allLabel: "Visas partijas",
    pluralLabel: "partijas izvēlētas", maxNamed: 1, onChange: render,
  });

  // ── Aktīvie filtri: noņemami čipi (.chip--removable), redzami arī aizvērtam panelim ──
  function optionText(k) {
    const o = Array.from(selects[k].options).find(x => x.dataset.value === val(k));
    return o.textContent.trim();
  }
  function renderChips() {
    const chips = [];
    if (val("category") !== DEFAULTS.category) chips.push([optionText("category"), () => reset("category")]);
    sets.party.forEach(p => chips.push([p, () => selects.party.setSelection([...sets.party].filter(x => x !== p))]));
    if (val("coalition") !== DEFAULTS.coalition) chips.push([optionText("coalition"), () => reset("coalition")]);
    if (val("saeima15") !== DEFAULTS.saeima15) chips.push(["15. Saeima: " + optionText("saeima15").toLocaleLowerCase("lv"), () => reset("saeima15")]);
    const filters = chips.length;
    const typed = searchEl.value.trim();
    if (typed) chips.push(["„" + typed + "“", () => { searchEl.value = ""; }]);

    const n = $("pnv1-filters-n");
    n.hidden = filters === 0;
    n.textContent = filters;
    chipsEl.hidden = chips.length === 0;
    chipsEl.textContent = "";
    for (const [label, remove] of chips) {
      const chip = document.createElement("span");
      chip.className = "chip chip--removable active pnv1-chip";
      const text = document.createElement("span");
      text.textContent = label;
      const x = document.createElement("button");
      x.type = "button";
      x.className = "chip-x";
      x.textContent = "×";
      x.setAttribute("aria-label", "Noņemt filtru: " + label);
      x.addEventListener("click", () => { remove(); render(); refocus(); });
      chip.append(text, x);
      chipsEl.appendChild(chip);
    }
    if (chips.length >= 2) {
      const all = document.createElement("button");
      all.type = "button";
      all.className = "chip pnv1-clearall";
      all.textContent = "Notīrīt visus";
      all.addEventListener("click", clearAll);
      chipsEl.appendChild(all);
    }
  }
  function reset(k) { selects[k].setSelection([DEFAULTS[k]]); }
  // Nospiestā poga pazūd — fokuss pāriet uz nākamo čipu vai meklētāju.
  function refocus() { (chipsEl.querySelector(".chip-x") || searchEl).focus({ preventScroll: true }); }
  function clearAll() {
    searchEl.value = "";
    AXES.forEach(k => k === "party" ? selects.party.setSelection([]) : reset(k));
    render();
    searchEl.focus({ preventScroll: true });
  }

  searchEl.addEventListener("input", render);
  $("pnv1-reset").addEventListener("click", clearAll);
  toggleEl.addEventListener("click", () => {
    toggleEl.setAttribute("aria-expanded", String(barEl.classList.toggle("is-open")));
  });

  render();
})();
