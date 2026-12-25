// blv1.js — balsojumu lapas inicializācija (izcelts no templates/balsojumi.html.j2
// inline skripta stingrās CSP dēļ). Ielādēts SINHRONI (bez defer) uzreiz PĒC
// assets/bmv1.js, tāpēc window.balsojumiArchiveRender / window.balsojumiVoteDate
// jau eksistē, kad šis IIFE izpildās (identiska izpildes secība kā agrāk).
//
// Matricas cilne izņemta 2026-10-16 — lapā ir tikai saraksts, bez cilņu joslas.
// window.filterOptions vairs netiek definēts — meklēšanas filtrēšanu pārņem
// assets/ms-a11y.js deleģētais 'input' klausītājs.
(function() {
  // Likumprojekti 2026-10-16 pārcēlās uz savu lapu; vecā cilnes saite ved turp.
  if (new URLSearchParams(location.search).get('tab') === 'bills') {
    location.replace('likumprojekti.html');
    return;
  }
  // Matrica 2026-10-16 izņemta; vecā `?tab=matrix` saite atver sarakstu.
  // Noņem TIKAI `tab` — citi filtri un #vote- enkurs paliek.
  (function dropMatrixTabParam() {
    var p = new URLSearchParams(location.search);
    if (p.get('tab') !== 'matrix' || !window.history || !history.replaceState) return;
    p.delete('tab');
    var qs = p.toString();
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
  })();

  // Tūkstošu atstarpe kā galvenē («7 956») — kopīgā window.atminaFmtN
  // (assets/sgv1.js). Tas ir defer, šis fails nav, tāpēc meklē izsaukuma brīdī.
  function fmtN(n) { return window.atminaFmtN ? window.atminaFmtN(n) : String(n); }

  // VOTE_TOTAL nāk no #votes-archive data-vote-total atribūta (agrāk Jinja-iegults).
  var archiveEl = document.getElementById('votes-archive');
  var VOTE_TOTAL = archiveEl ? parseInt(archiveEl.getAttribute('data-vote-total'), 10) || 0 : 0;

  // ══════════════════════════════════════
  // Vote list filters
  // ══════════════════════════════════════
  var selectedTopics = new Set();
  var selectedDeputies = new Set();
  var selectedSessions = new Set();
  var selectedMonths = new Set();
  var splitOnly = false;
  var splitFactions = new Set();   // tikai kopā ar splitOnly
  var differs = false;             // tikai ar vienu izvēlētu deputātu
  var voteSearchQuery = '';

  // ── Saraksts ───────────────────────────────────────────────────────
  // Zīmē tikai assets/bmv1.js::balsojumiArchiveRender. Bez filtra ielādē recent
  // šķembu (~1 gads); «Vecākas sēdes» aiz tās un jebkurš filtrs ielādē pilno
  // arhīvu, tāpēc meklē visā vēsturē.
  var ARCHIVE = {
    recentSrc: 'data/balsojumi-matrica-recent.json',
    fullSrc: 'data/balsojumi-matrica.json',
    shown: 0,
    needFull: false,  // sticky: once we escalate to the full archive, stay there
  };

  function elById(id) { return document.getElementById(id); }

  function currentFilters() {
    return {
      topics: Array.from(selectedTopics),
      deputies: Array.from(selectedDeputies),
      sessions: Array.from(selectedSessions),
      months: Array.from(selectedMonths),
      splitOnly: splitOnly,
      factions: Array.from(splitFactions),
      differs: differs && selectedDeputies.size === 1,
      q: voteSearchQuery,
    };
  }

  function hasActiveFilter() {
    return !!(selectedTopics.size || selectedDeputies.size || selectedSessions.size ||
              selectedMonths.size || splitOnly || voteSearchQuery);
  }

  // Paaudzes skaitītājs: ja lietotājs maina filtrus, kamēr iepriekšējais
  // renders vēl ielādē JSON, vecā atbilde tiek izmesta — citādi abas
  // pievienotu kartītes. (Datu pazemināšanu pret novēlotu recent atbildi sargā
  // bmv1.js::loadInto, ne šis skaitītājs.)
  var renderGen = 0;

  // opts (tikai #vote- dziļās saites mašīnai):
  //   hashDriven — šo reset renderu izraisīja hash apstrāde; tā paaudze kļūst
  //                par voteHash.gen PIRMS ielādes (ar jau ielādētiem datiem callback
  //                izpildās sinhroni šī izsaukuma iekšienē).
  //   wantFull   — pārraksta «filtrs → pilnais arhīvs»: recent dienas filtrs ir
  //                pilnīgs, jo shards griezts pa veselām dienām.
  function renderArchive(reset, opts) {
    if (!window.balsojumiArchiveRender) return;
    opts = opts || {};
    if (reset) renderGen++;
    elById('votes-archive-more').disabled = true;   // otrs klikšķis ielādes laikā dublētu sēdes
    var gen = renderGen;
    if (reset && opts.hashDriven) voteHash.gen = gen;
    var info = elById('votes-archive-info');
    var cardsDiv = elById('votes-archive-cards');
    var moreBtn = elById('votes-archive-more');
    var deputyDiv = elById('votes-deputy');
    var hasFilter = hasActiveFilter();
    if (reset) {
      ARCHIVE.shown = 0;
      seatPopClose();   // kartītes (un aktīvais kvadrātiņš) tūlīt pazudīs
      cardsDiv.innerHTML = '';
      deputyDiv.innerHTML = '';
      info.textContent = 'Ielādē balsojumus…';
      moreBtn.style.display = 'none';
      // A fresh filtered query always resolves against the full archive; a
      // cleared filter reverts to the recent shard until escalation.
      ARCHIVE.needFull = !!hasFilter;
      if (typeof opts.wantFull === 'boolean') ARCHIVE.needFull = opts.wantFull;
    }
    // Pēc reset needFull jau ietver filtru (vai mašīnas pārrakstījumu), tāpēc
    // lapošana (reset=false) to manto — arī dziļās saites automātiskā lapa.
    var wantFull = ARCHIVE.needFull;
    window.balsojumiArchiveRender(
      ARCHIVE.recentSrc, ARCHIVE.fullSrc, currentFilters(),
      { offset: ARCHIVE.shown, wantFull: wantFull },
      function(res) {
        if (gen !== renderGen) return;
        moreBtn.disabled = false;
        elById('votes-order').hidden = !res.sectioned;
        if (reset) deputyDiv.innerHTML = res.deputy;
        cardsDiv.insertAdjacentHTML('beforeend', res.html);
        cardsDiv.classList.toggle('has-my', selectedDeputies.size === 1);
        ARCHIVE.shown = res.shown;
        // Unfiltered recent shard exhausted but more history exists in the full
        // archive → keep the more-button live and flip needFull so the NEXT
        // click re-renders from the full archive. Newest-first ordering makes
        // the recent shard a prefix of full, so ARCHIVE.shown stays valid.
        var moreInArchive = !hasFilter && !ARCHIVE.needFull &&
          res.shown >= res.units && res.total < VOTE_TOTAL;
        if (res.total === 0) info.textContent = 'Nav balsojumu, kas atbilst izvēlētajiem filtriem.';
        else if (hasFilter) info.textContent = 'Atbilst ' + fmtN(res.total) + ' no ' + fmtN(VOTE_TOTAL) + ' balsojumiem.';
        else info.textContent = '';
        if (moreInArchive) ARCHIVE.needFull = true;
        moreBtn.textContent = res.sectioned ? 'Vecākas sēdes' : 'Rādīt vairāk';
        moreBtn.style.display = (res.shown < res.units || moreInArchive) ? '' : 'none';
        suggestDeputies();
        voteHashStep(reset, gen);
        if (reset && res.sectioned && !location.hash && WIDE.matches) openFirstRow();
      },
      function(msg) {
        if (gen !== renderGen) return;
        moreBtn.disabled = false;
        info.textContent = 'Nevar ielādēt balsojumus (' + msg + '). Pārlādē lapu.';
      }
    );
  }

  // ── Rindu un sēžu atvēršana ───────────────────────────────────────
  // Saturu uzbūvē tikai pirmajā atvēršanā. `toggle` neburbuļo (capture) un nāk
  // ar nokavēšanos, tāpēc dziļā saite fill() sauc arī tieši.
  var WIDE = window.matchMedia('(min-width: 900px)');

  function fill(d) {
    if (d.dataset.filled) return;
    var html = '';
    if (d.classList.contains('bv-row'))
      html = window.balsojumiDetail(d.dataset.vid, d.dataset.rest ? d.dataset.rest.split(',') : [], currentFilters());
    else if (d.classList.contains('bv-sitting')) html = window.balsojumiSitting(d.dataset.date, currentFilters());
    else if (d.classList.contains('vote-tracked')) html = window.balsojumiTrackedHtml(d.dataset.vid);
    if (!html) return;
    d.dataset.filled = '1';
    var box = document.createElement('div');
    box.className = 'bv-body';
    box.innerHTML = html;
    d.appendChild(box);
  }
  document.addEventListener('toggle', function(e) {
    var d = e.target;
    if (d && d.open && d.closest && d.closest('#votes-archive-cards')) fill(d);
  }, true);
  function openRow(d) {
    fill(d);
    d.open = true;
  }
  // Datorā pirmais jautājums ir atvērts — tur ir vieta puslokam blakus sarakstam.
  function openFirstRow() {
    var first = document.querySelector('#votes-archive-cards .bv-sec > .bv-row');
    if (first) openRow(first);
  }

  // ── #vote-N dziļā saite ───────────────────────────────────────────
  //   idle      — gaida pirmo renderu ar hash;
  //   resolving — mērķis nav pirmajā renderā; balsojumiVoteDate meklē sēdi, un
  //               sēdes filtrs parāda to visu uzreiz (sēdi nelapo);
  //   done      — atrasts, nav atrasts, kļūda vai atcelts (lietotāja filtrs).
  // Ja mērķis ir jau pirmajā renderā, filtri netiek mainīti.
  var voteHash = {
    state: (location.hash && location.hash.indexOf('#vote-') === 0) ? 'idle' : 'done',
    gen: 0,
  };

  function voteHashStep(reset, gen) {
    if (!reset) return;
    if (voteHash.state === 'idle') {
      if (!runVoteHashScroll()) resolveVoteHash(gen);
    } else if (voteHash.state === 'resolving' && gen === voteHash.gen) {
      runVoteHashScroll();
      voteHash.state = 'done';
    }
  }

  function resolveVoteHash(gen) {
    // Stāvokli uzliek PIRMS izsaukuma — callback var būt sinhrons.
    voteHash.state = 'resolving';
    var vid = parseInt(location.hash.slice('#vote-'.length), 10);
    var info = elById('votes-archive-info');
    function stale() { return voteHash.state !== 'resolving' || gen !== renderGen; }
    window.balsojumiVoteDate(vid, function(dateStr) {
      if (stale()) return;
      if (!dateStr) {
        voteHash.state = 'done';
        info.textContent = 'Balsojums nav atrasts arhīvā.';
        return;
      }
      selectSessionDay(dateStr);
      // Pilnais arhīvs vajadzīgs tikai, ja datums bija tikai tajā — tad
      // balsojumiVoteDate to jau ielādēja; recent sēde ir pilnīga.
      applyFilters({ hashDriven: true, wantFull: false });
    }, function(msg) {
      if (stale()) return;
      voteHash.state = 'done';
      info.textContent = 'Nevar ielādēt balsojumus (' + msg + '). Pārlādē lapu.';
    });
  }

  elById('votes-archive-more').addEventListener('click', function() {
    renderArchive(false);
  });

  // Atslēgvārdu meklēšana balsojumos (motīvs + kopsavilkums + dok. nr.) —
  // debounce, lai nefiltrētu uz katru taustiņu; jebkurš vaicājums eskalē uz
  // pilno arhīvu (hasFilter ceļš), tāpēc meklē VISĀ vēsturē, ne tikai gadā.
  var voteSearch = elById('vote-search');
  if (voteSearch) {
    var _searchTimer = null;
    voteSearch.addEventListener('input', function() {
      clearTimeout(_searchTimer);
      _searchTimer = setTimeout(function() {
        var q = voteSearch.value.trim();
        if (q === voteSearchQuery) return;
        voteSearchQuery = q;
        userApplyFilters();
      }, 250);
    });
  }

  // Meklētājā bieži raksta deputāta vārdu, bet meklē motīvos un kopsavilkumos:
  // ja vārds sakrīt ar deputātu, piedāvā viņa balsojumus.
  function suggestDeputies() {
    var box = elById('votes-suggest');
    var names = window.balsojumiFindDeputies(voteSearchQuery);
    box.replaceChildren();
    box.hidden = !names.length;
    names.forEach(function(name) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'chip';
      b.dataset.deputy = name;
      b.textContent = 'Kā balsoja ' + name;
      box.appendChild(b);
    });
  }
  elById('votes-suggest').addEventListener('click', function(e) {
    var b = e.target.closest('[data-deputy]');
    if (!b) return;
    voteSearchQuery = '';
    voteSearch.value = '';
    deputyApi.setSelection([b.dataset.deputy]);
    userApplyFilters();
  });
  elById('votes-deputy').addEventListener('click', function(e) {
    if (!e.target.closest('.bv-differs')) return;
    differs = !differs;
    userApplyFilters();
    var again = document.querySelector('.bv-differs');   // poga ir uzzīmēta no jauna
    if (again) again.focus();
  });

  function applyFilters(opts) {
    writeFiltersToUrl();
    renderArchive(true, opts);
  }

  // Lietotāja filtru maiņa (vadīklas, meklēšana, pogas, ķēdes saite) atceļ
  // nepabeigtu #vote- apstrādi — tā vairs nepārslēdz filtrus atpakaļ. Pati
  // applyFilters to nedara: to lieto arī dziļās saites mašīna.
  function userApplyFilters() {
    voteHash.state = 'done';
    // Vecs #vote- enkurs pēc pārlādes pārrakstītu lietotāja filtrus.
    if (location.hash.indexOf('#vote-') === 0 && window.history && history.replaceState)
      history.replaceState(null, '', location.pathname + location.search);
    applyFilters();
  }
  // Saite uz citu balsojumu tajā pašā lapā (arī «Atpakaļ»).
  window.addEventListener('hashchange', function() {
    if (location.hash.indexOf('#vote-') !== 0) return;
    voteHash.state = 'idle';
    voteHashStep(true, renderGen);
  });

  // Etiķetē rāda opcijas tekstu, ne data-value (sēdēm/mēnešiem tie atšķiras).
  function optionLabels(selectId) {
    var map = {};
    var sel = document.getElementById(selectId);
    if (sel) sel.querySelectorAll('.multi-select-option').forEach(function(opt) {
      var textSpan = opt.querySelector('span:not(.checkbox)');
      map[opt.dataset.value] = textSpan ? textSpan.textContent.trim() : opt.dataset.value;
    });
    return function(v) { return map[v] || v; };
  }

  // Rokturi (setSelection/updateLabel) vajag ārējiem izsaucējiem — mēneša
  // sašaurināšanai, ķēdes saitei, #vote- dienas atlasei — lai izvēli
  // mainītu PROGRAMMATISKI un DOM paliktu sinhrons.
  function voteSelect(root, selected, allLabel, pluralLabel, onChange) {
    return atminaMultiSelect({ root: root, selected: selected, allLabel: allLabel,
      pluralLabel: pluralLabel, display: optionLabels(root), onChange: onChange || userApplyFilters });
  }

  var topicApi = voteSelect('topic-select', selectedTopics, 'Visas tēmas', 'tēmas izvēlētas');
  var deputyApi = voteSelect('deputy-select', selectedDeputies, 'Izvēlies deputātu', 'deputāti izvēlēti',
    function() {
      if (selectedDeputies.size !== 1) differs = false;
      userApplyFilters();
    });
  var sessionApi = voteSelect('session-select', selectedSessions, 'Visas sēdes', 'sēdes izvēlētas');
  var monthApi = voteSelect('month-select', selectedMonths, 'Visi mēneši', 'mēneši izvēlēti',
    function() {
      // Pirms pārfiltrēšanas: izmet sēdes ārpus tvēruma un pārzīmē sarakstu.
      dropSessionsOutsideMonths();
      applySessionOptionVisibility();
      userApplyFilters();
    });

  // ── Divsoļu sesiju filtrs (mēnesis → sēde) ────────────────────────
  // ~340 sēžu datumi vienā nolaižamajā sarakstā bija lietojamības defekts.
  // Mēneša izvēle sašaurina sēžu sarakstu; mēnesis filtrē balsojumus arī pats
  // par sevi, ja neviena konkrēta sēde nav izvēlēta.
  function applySessionOptionVisibility() {
    var sel = document.getElementById('session-select');
    if (!sel) return;
    var search = sel.querySelector('.multi-select-search');
    // Tā pati locīšana kā ms-a11y.js meklēšanā (window.atminaFold, sgv1.js).
    var fold = function(s) { return window.atminaFold ? window.atminaFold(s) : String(s).toLowerCase(); };
    var q = fold((search && search.value) || '');
    sel.querySelectorAll('.multi-select-option').forEach(function(opt) {
      var inMonth = !selectedMonths.size || selectedMonths.has(opt.dataset.month);
      var inText = !q || fold(opt.textContent).indexOf(q) !== -1;
      opt.style.display = (inMonth && inText) ? '' : 'none';
    });
  }

  // Mēneša maiņa var izmest jau izvēlētu sēdi ārpus tvēruma. Tādu izvēli
  // NOŅEMAM, nevis atstājam neredzamu — citādi saraksts būtu tukšs, un iemesls
  // paliktu paslēpts aiz aizvērta nolaižamā saraksta.
  function dropSessionsOutsideMonths() {
    if (!selectedMonths.size || !selectedSessions.size) return false;
    var kept = [];
    var dropped = false;
    selectedSessions.forEach(function(d) {
      if (selectedMonths.has(String(d).substring(0, 7))) kept.push(d);
      else dropped = true;
    });
    if (dropped) sessionApi.setSelection(kept);
    return dropped;
  }

  // Meklēšana sēžu sarakstā: ms-a11y.js deleģētais 'input' klausītājs ir
  // reģistrēts PIRMS šī (bmv1/ms-a11y ielādēti agrāk), tāpēc te redzam jau
  // nofiltrēto stāvokli un uzliekam virsū mēneša tvērumu.
  document.addEventListener('input', function(e) {
    if (!e.target.closest) return;
    if (e.target.closest('#session-select')) applySessionOptionVisibility();
    if (e.target.closest('#deputy-select')) hideEmptyDeputyGroups();
  });

  // Frakciju grupu virsraksti nav .multi-select-option, tāpēc meklēšanas
  // filtrs tos neaiztiek — bez šī paliktu virsraksti bez neviena vārda zem tiem.
  function hideEmptyDeputyGroups() {
    document.querySelectorAll('#deputy-select .multi-select-group').forEach(function(g) {
      var any = false;
      var n = g.nextElementSibling;
      while (n && !n.classList.contains('multi-select-group')) {
        if (n.classList.contains('multi-select-option') && n.style.display !== 'none') { any = true; break; }
        n = n.nextElementSibling;
      }
      g.style.display = any ? '' : 'none';
    });
  }

  // ── «Frakcija dalījās» ────────────────────────────────────────────
  // Vismaz vienā frakcijā ar 3+ nodotām balsīm vairākums < 80 % (bmv1.js::factionIsSplit,
  // tā pati definīcija, kas rindas «dalījās …»). Ieslēgts filtrs parāda frakciju
  // čipus; izvēlētās sašaurina.
  var splitToggle = elById('vote-split-toggle');
  var splitBox = elById('votes-split-factions');
  function syncSplit() {
    splitToggle.setAttribute('aria-pressed', splitOnly ? 'true' : 'false');
    splitBox.hidden = !splitOnly;
    splitBox.querySelectorAll('[data-faction]').forEach(function(b) {
      b.setAttribute('aria-pressed', splitFactions.has(b.dataset.faction) ? 'true' : 'false');
    });
  }
  function setSplit(on) {
    splitOnly = on;
    if (!on) splitFactions.clear();
    syncSplit();
  }
  splitToggle.addEventListener('click', function() {
    setSplit(!splitOnly);
    userApplyFilters();
  });
  splitBox.addEventListener('click', function(e) {
    var b = e.target.closest('[data-faction]');
    if (!b) return;
    if (!splitFactions.delete(b.dataset.faction)) splitFactions.add(b.dataset.faction);
    syncSplit();
    userApplyFilters();
  });

  // ── T14 ķēdes saite ───────────────────────────────────────────────
  // Rindas «Visi šī dokumenta balsojumi» meklē pēc dokumenta numura.
  // VISUS pārējos filtrus notīra: saite sola visu ķēdi, tāpēc palicis mēneša
  // vai deputāta filtrs padarītu solījumu nepatiesu.
  function clearAllVoteFilters() {
    topicApi.setSelection([]);
    deputyApi.setSelection([]);
    sessionApi.setSelection([]);
    if (monthApi) monthApi.setSelection([]);
    differs = false;
    setSplit(false);
    applySessionOptionVisibility();
  }

  elById('votes-archive-cards').addEventListener('click', function(e) {
    var link = e.target.closest && e.target.closest('.vote-chain-link');
    if (!link) return;
    e.preventDefault();
    var docNr = link.dataset.docNr || '';
    clearAllVoteFilters();
    voteSearchQuery = docNr;
    if (voteSearch) voteSearch.value = docNr;
    userApplyFilters();
    var archive = elById('votes-archive');
    if (archive) archive.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  // ── Saraksta kārtošana ────────────────────────────────────────────
  // Pogas un rindu kārtas atslēgas (data-o-name/-faction/-ballot) uzbūvē
  // bmv1.js::balsojumiTrackedHtml kopā ar tabulu. Te tikai pārliek <tbody>
  // rindas; pogas paliek tās pašas, tāpēc fokuss paliek uz nospiestās.
  var SORT_KEY = { name: 'oName', faction: 'oFaction', ballot: 'oBallot' };
  elById('votes-archive-cards').addEventListener('click', function(e) {
    var btn = e.target.closest && e.target.closest('.vote-sort-btn');
    if (!btn) return;
    var box = btn.closest('.vote-tracked');
    var tbody = box && box.querySelector('tbody');
    var key = SORT_KEY[btn.dataset.sort];
    if (!tbody || !key) return;
    var rows = Array.prototype.slice.call(tbody.rows);
    rows.sort(function(a, b) { return Number(a.dataset[key]) - Number(b.dataset[key]); });
    rows.forEach(function(r) { tbody.appendChild(r); });
    box.querySelectorAll('.vote-sort-btn').forEach(function(b) {
      b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
    });
  });

  // ── Kvadrātiņš → deputāts (viens kopīgs lodziņš #seat-pop) ────────
  // Plāns 2026-10-16 § Task 2b (Astra #4). Stāvoklis: aktīvais kvadrātiņš +
  // veids. Pele (hover ierīcē UN pointerType 'mouse') atver, uzbraucot;
  // klikšķis ar peli → profils. Pieskāriens/pildspalva atver lodziņu ar saiti
  // «Profils →» un NEnavigē. popover="auto": Esc un pieskāriens citur aizver
  // pārlūks pats; `toggle` notīra stāvokli. Bez {source} atbalsta lodziņš
  // atveras ekrāna vidū — apzināti bez JS pozicionēšanas.
  var seatPop = document.getElementById('seat-pop');
  var popState = { seat: null, mode: null, timer: null };
  var lastPointer = '';
  var canHover = window.matchMedia ? window.matchMedia('(hover: hover) and (pointer: fine)') : null;
  var SEAT_SEL = '.vote-seat[data-p]';

  function clearPopTimer() {
    if (popState.timer) { clearTimeout(popState.timer); popState.timer = null; }
  }
  function resetPopState() {
    clearPopTimer();
    if (popState.seat) popState.seat.classList.remove('is-seat-active');
    popState.seat = null;
    popState.mode = null;
  }
  function seatPopClose() {
    if (seatPop && seatPop.matches && seatPop.matches(':popover-open')) seatPop.hidePopover();
    resetPopState();
  }
  function seatInfo(seat) {
    var row = seat.closest('.bv-row');
    if (!row || !window.balsojumiSeatInfo) return null;
    var vid = row.dataset.vid;
    var info = window.balsojumiSeatInfo(vid, seat.dataset.p);
    if (info) info.vid = vid;
    return info;
  }
  function fillPop(info, pid) {
    var name = document.createElement('p');
    name.className = 'seat-pop-name';
    name.textContent = info.name;
    var meta = document.createElement('p');
    meta.className = 'seat-pop-meta';
    meta.textContent = info.faction + ' · ' + info.ballot;
    seatPop.replaceChildren(name, meta);
    if (info.profileUrl) {
      var a = document.createElement('a');
      a.className = 'seat-pop-link';
      a.href = info.profileUrl;
      a.textContent = 'Profils →';
      seatPop.appendChild(a);
    }
    seatPop.dataset.vid = info.vid;
    seatPop.dataset.pid = pid;
  }
  function openSeat(seat, mode) {
    clearPopTimer();
    var open = seatPop.matches(':popover-open');
    if (open && popState.seat === seat) { popState.mode = mode; return; }
    var info = seatInfo(seat);
    if (!info) return;
    // Atvērtam lodziņam atkārtots showPopover enkuru NEpārceļ — vispirms aizver.
    if (open) seatPop.hidePopover();
    resetPopState();
    fillPop(info, seat.dataset.p);
    try { seatPop.showPopover({ source: seat }); } catch (err) { seatPop.showPopover(); }
    popState.seat = seat;
    popState.mode = mode;
    seat.classList.add('is-seat-active');
  }
  function scheduleClose() {
    if (popState.mode !== 'hover') return;
    clearPopTimer();
    popState.timer = setTimeout(seatPopClose, 200);
  }

  if (seatPop && seatPop.showPopover) {
    var cards = elById('votes-archive-cards');
    cards.addEventListener('pointerdown', function(e) { lastPointer = e.pointerType || ''; });
    cards.addEventListener('pointerover', function(e) {
      var seat = e.target.closest && e.target.closest(SEAT_SEL);
      if (!seat || e.pointerType !== 'mouse' || !canHover || !canHover.matches) return;
      openSeat(seat, 'hover');
    });
    cards.addEventListener('pointerout', function(e) {
      if (e.pointerType !== 'mouse') return;
      var seat = e.target.closest && e.target.closest(SEAT_SEL);
      if (seat && seat === popState.seat) scheduleClose();
    });
    cards.addEventListener('click', function(e) {
      var seat = e.target.closest && e.target.closest(SEAT_SEL);
      if (!seat) return;
      var pointer = e.pointerType || lastPointer;
      if (pointer === 'mouse') {
        var info = seatInfo(seat);
        if (info && info.profileUrl) { location.href = info.profileUrl; return; }
      }
      openSeat(seat, 'tap');
    });
    // Kursors uz paša lodziņa (lai var noklikšķināt saiti) aizvēršanu atceļ.
    seatPop.addEventListener('pointerover', clearPopTimer);
    seatPop.addEventListener('pointerout', function(e) {
      if (e.pointerType === 'mouse' && !seatPop.contains(e.relatedTarget)) scheduleClose();
    });
    seatPop.addEventListener('toggle', function(e) {
      if (e.newState === 'closed' && !seatPop.matches(':popover-open')) resetPopState();
    });
  }

  // Vienas sēdes dienas atlase (mēnesis + sēde), visus citus filtrus notīrot.
  // Lieto #vote- dziļās saites mašīna; applyFilters sauc izsaucējs.
  function selectSessionDay(dateStr) {
    clearAllVoteFilters();
    voteSearchQuery = '';
    if (voteSearch) voteSearch.value = '';
    if (monthApi) monthApi.setSelection([String(dateStr).substring(0, 7)]);
    sessionApi.setSelection([dateStr]);
    applySessionOptionVisibility();
  }

  // Atver un iezīmē #vote-N rindu, ja tā ir lapā; true = atrasta (stāvoklis →
  // done). Balsojums var būt arī cita jautājuma balsojuma iekšienē (data-rest)
  // vai aizvērtajā «Sēdes gaita» sadaļā.
  function runVoteHashScroll() {
    if (voteHash.state === 'done') return false;
    var id = location.hash.slice(1);
    var target = document.getElementById(id);
    if (!target) {
      var vid = id.slice('vote-'.length);
      var parent = Array.prototype.find.call(document.querySelectorAll('#votes-archive-cards .bv-row[data-rest]'), function(r) {
        return r.dataset.rest.split(',').indexOf(vid) >= 0;
      });
      if (parent) {
        openRow(parent);
        target = document.getElementById(id);
      }
    }
    if (!target) return false;
    voteHash.state = 'done';
    for (var up = target.parentElement; up; up = up.parentElement) {   // «Sēdes gaita», «Pārējie balsojumi»
      if (up.tagName === 'DETAILS') up.open = true;
    }
    openRow(target);
    target.classList.add('is-target');
    setTimeout(function() { target.scrollIntoView({ behavior: 'smooth', block: 'start' }); }, 100);
    return true;
  }

  // ── Filtri URL adresē ─────────────────────────────────────────────
  // Lai atrasto var nosūtīt: ?q=…&tema=…&deputats=…&menesis=…&sede=…&dalitie=1&frakcija=…&citadi=1
  // (vairākas vērtības = atkārtots parametrs). replaceState, ne pushState —
  // katrs meklēšanas taustiņš nedrīkst kļūt par soli «Atpakaļ» vēsturē.
  // Citi parametri un #vote- enkurs paliek neskarti.
  var URL_SELECTS = [
    ['tema', topicApi, selectedTopics],
    ['deputats', deputyApi, selectedDeputies],
    ['menesis', monthApi, selectedMonths],
    ['sede', sessionApi, selectedSessions],
  ];

  function writeFiltersToUrl() {
    if (!window.history || !history.replaceState) return;
    var p = new URLSearchParams(location.search);
    p.delete('q');
    ['dalitie', 'frakcija', 'citadi'].forEach(function(k) { p.delete(k); });
    URL_SELECTS.forEach(function(row) {
      p.delete(row[0]);
      row[2].forEach(function(v) { p.append(row[0], v); });
    });
    if (voteSearchQuery) p.set('q', voteSearchQuery);
    if (splitOnly) p.set('dalitie', '1');
    splitFactions.forEach(function(f) { p.append('frakcija', f); });
    if (differs) p.set('citadi', '1');
    var qs = p.toString();
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
  }

  // Lasa TIKAI vērtības, kas ir opciju sarakstā: veca saite vai pārdēvēta
  // tēma paliek noklusējumā, nevis rāda «0 balsojumu» bez redzama iemesla.
  function readFiltersFromUrl() {
    var p = new URLSearchParams(location.search);
    URL_SELECTS.forEach(function(row) {
      if (!row[1]) return;
      var known = {};
      // data-alias: sēdes otrais datums, ja tā turpinājās pāri pusnaktij.
      row[1].options.forEach(function(o) {
        known[o.dataset.value] = o.dataset.value;
        if (o.dataset.alias) known[o.dataset.alias] = o.dataset.value;
      });
      row[1].setSelection(p.getAll(row[0]).map(function(v) { return known[v]; }).filter(Boolean));
    });
    dropSessionsOutsideMonths();
    applySessionOptionVisibility();
    voteSearchQuery = (p.get('q') || '').trim();
    if (voteSearch) voteSearch.value = voteSearchQuery;
    setSplit(p.get('dalitie') === '1');
    if (splitOnly) p.getAll('frakcija').forEach(function(f) {
      if (splitBox.querySelector('[data-faction="' + CSS.escape(f) + '"]')) splitFactions.add(f);
    });
    syncSplit();
    differs = p.get('citadi') === '1' && selectedDeputies.size === 1;
  }

  // Single rendering path — populate the archive shell immediately. bmv1.js is
  // loaded synchronously above, so window.balsojumiArchiveRender exists here.
  // Filtri no adreses tiek uzlikti PIRMS tā, tāpēc ielāde renderē vienreiz.
  readFiltersFromUrl();
  renderArchive(true);
})();
