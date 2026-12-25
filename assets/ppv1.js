// Politiķa profila lapa (politiki/<slug>.html) — cilņu pārslēgšana (pele,
// pieskāriens, klaviatūra), URL hash deep-link, pozīciju tēmu filtrs un VAD
// gada-cilņu pārslēgšana.
// Pārcelts no inline <script> uz ārēju failu (stingrs CSP: script-src bez
// 'unsafe-inline', 2026-07-23).
//
// Adreses forma: politiki/<slug>.html?tema=<URL-kodēta tēma>#pozicijas —
// hash nes cilni, ?tema= pozīciju tēmas filtru (2026-09-05). Abus validē
// pret lapā esošo (cilņu JSON bloks, #topic-filter pogas); nezināma vērtība
// → noklusētā cilne / "Visas tēmas".

(function () {
  "use strict";

  // Pieejamo cilņu kopa — nolasīta no #profile-tabs JSON bloka (saglabā
  // tab_set secību), ļauj validēt URL hash pret esošajām cilnēm.
  var tabsEl = document.getElementById("profile-tabs");
  var validTabs = new Set();
  if (tabsEl) {
    try {
      var arr = JSON.parse(tabsEl.textContent);
      if (Array.isArray(arr)) {
        arr.forEach(function (t) { validTabs.add(t); });
      }
    } catch (e) { /* tukšs / bojāts bloks → nav validu cilņu */ }
  }

  var statsBar = document.querySelector(".pp-tabs");

  // Cilņu pogas dokumenta secībā — bultu navigācijas kārtība.
  function tabButtons() {
    if (!statsBar) return [];
    return Array.prototype.slice.call(statsBar.querySelectorAll("[data-tab]"));
  }

  // Ieritina cilni JOSLĀ, mainot TIKAI joslas horizontālo scrollLeft.
  // Apzināti nav `scrollIntoView` — tas ritina arī tuvāko vertikālo
  // konteineru, un mobilajā hash-ielādē lapa pielēktu (T3, 2026-09-05).
  function scrollTabIntoView(btn) {
    if (!statsBar || !btn || typeof btn.getBoundingClientRect !== "function") return;
    var bar = statsBar.getBoundingClientRect();
    var box = btn.getBoundingClientRect();
    // 40 px = izbalējošā mala (CSS pp-tabs-edges, 2rem): aktīvā cilne nestāv zem tās.
    if (box.left < bar.left + 40) statsBar.scrollLeft += box.left - bar.left - 40;
    else if (box.right > bar.right - 40) statsBar.scrollLeft += box.right - bar.right + 40;
  }

  // Pēc lietotāja pārslēgšanas (klikšķis/taustiņš, NE hash-ielāde): ja
  // cilnes saturs sākas virs redzamās daļas, ritina lapu tā, lai panelis
  // sākas tieši zem joslas. Telefonā josla ir sticky — tā nekad nav virs
  // skatloga, tāpēc salīdzina paneļa augšu ar joslas apakšu; desktopā josla
  // nav sticky, tad mērķis ir joslas augša zem .nav. Bez scrollIntoView —
  // tas sticky elementu neritina uz tā dabisko vietu (2026-10-07).
  function revealActivePanel(tab) {
    if (!statsBar || typeof statsBar.getBoundingClientRect !== "function") return;
    var panel = document.getElementById("tab-" + tab);
    var bar = statsBar.getBoundingClientRect();
    var nav = document.querySelector(".nav");
    var navBottom = 0;
    if (nav) {
      var pos = window.getComputedStyle(nav).position;
      if (pos === "sticky" || pos === "fixed") navBottom = Math.max(0, nav.getBoundingClientRect().bottom);
    }
    var barStyle = window.getComputedStyle(statsBar);
    var delta = 0;
    if (barStyle.position === "sticky" && panel) {
      // Mērķis = joslas pielipšanas vieta (CSS top) + tās augstums, NE
      // pašreizējais bar.bottom: pēc pārslēgšanas uz īsāku paneli josla var
      // būt uz brīdi pabīdīta augšup pie sekcijas apakšas.
      var stuckBottom = (parseFloat(barStyle.top) || 0) + bar.height;
      var gap = panel.getBoundingClientRect().top - stuckBottom;
      if (gap < 0) delta = gap;
    } else if (bar.top < navBottom) {
      delta = bar.top - navBottom;
    }
    if (delta >= 0) return;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollBy({ top: delta, behavior: reduce ? "instant" : "smooth" });
  }

  // Pārslēdz redzamo cilni un sinhronizē stat-bar pogu stāvokli. ``btn`` ir
  // attiecīgā cilnes poga (vai null, ja izsaukts bez konteksta).
  function showProfileTab(tab, btn) {
    document.querySelectorAll(".profile-tab").forEach(function (t) { t.style.display = "none"; });
    document.querySelectorAll(".pp-tabs .pp-tab").forEach(function (b) {
      b.classList.remove("active");
      b.setAttribute("aria-selected", "false");
      // Roving tabindex: tabulācijas secībā paliek tikai aktīvā cilne.
      // Bez ``btn`` (izsaukums bez pogas konteksta) tabindex NEaiztiekam —
      // citādi joslā nepaliktu neviena cilne tabulācijas secībā.
      if (btn) b.setAttribute("tabindex", "-1");
    });
    var el = document.getElementById("tab-" + tab);
    if (el) el.style.display = "";
    if (btn) {
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      btn.setAttribute("tabindex", "0");
      scrollTabIntoView(btn);
    }
    // Sinhronizē URL hash bez page reload — ļauj kopēt deep-link uz cilni.
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, "", "#" + tab);
    }
  }

  // Deleģēts klikšķis uz cilņu joslas [data-tab] pogām (aizvieto katras
  // pogas onclick="showProfileTab(...)").
  if (statsBar) {
    statsBar.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-tab]");
      if (!btn || !statsBar.contains(btn)) return;
      showProfileTab(btn.dataset.tab, btn);
      revealActivePanel(btn.dataset.tab);
    });

    // Klaviatūra (WAI-ARIA tabs, automatic activation): bultas pa kreisi/
    // pa labi ar apliekšanos, Home/End uz pirmo/pēdējo. `ms-a11y.js`
    // apkalpo listbox/opcijas, NE role="tab" — tāpēc šis kods ir šeit,
    // uz tā paša showProfileTab ceļa, nevis atsevišķs handleris.
    statsBar.addEventListener("keydown", function (e) {
      var btns = tabButtons();
      var cur = btns.indexOf(document.activeElement);
      if (cur < 0 || btns.length === 0) return;
      var next;
      if (e.key === "ArrowRight") next = (cur + 1) % btns.length;
      else if (e.key === "ArrowLeft") next = (cur - 1 + btns.length) % btns.length;
      else if (e.key === "Home") next = 0;
      else if (e.key === "End") next = btns.length - 1;
      else return;
      e.preventDefault();
      showProfileTab(btns[next].dataset.tab, btns[next]);
      // preventScroll → fokuss nepārvieto lapu; joslu ieritina
      // scrollTabIntoView (tikai horizontāli).
      try { btns[next].focus({ preventScroll: true }); } catch (err) { btns[next].focus(); }
      scrollTabIntoView(btns[next]);
      revealActivePanel(btns[next].dataset.tab);
    });
  }

  // Deleģēts klikšķis uz [data-tab-link] enkuriem (Pārskata tēmu čipi,
  // skaitļu joslas flīzes, laika līnijas «Skatīt balsojumus» / «Skatīt visu»):
  // atrod atbilstošo cilnes pogu un pārslēdz uz to (bez noklusētās enkura
  // navigācijas). Ja paneļa sākums ir virs redzamās daļas, ieritina līdz tam.
  document.addEventListener("click", function (e) {
    var link = e.target.closest("[data-tab-link]");
    if (!link) return;
    e.preventDefault();
    var tab = link.dataset.tabLink;
    var tabBtn = document.querySelector('.pp-tabs [data-tab="' + tab + '"]');
    showProfileTab(tab, tabBtn);
    revealActivePanel(tab);
    // Pārskata tēmu čips nes arī data-topic → papildus cilnei uzliek
    // Pozīciju tēmas filtru un ieraksta to adresē (?tema=). Enkurs bez
    // data-topic (pārējie tab-link) filtru neaiztiek.
    if (link.dataset.topic) setTopic(link.dataset.topic, true);
  });

  // Page-load URL hash atbalsts — ja hash mērķē uz redzamu cilni,
  // aktivizē to override'ojot default. Hash uz neredzamu cilni → silent
  // fallback uz default (default cilnes button jau aktīvs HTML pusē).
  var hash = (window.location.hash || "").replace(/^#/, "");
  if (hash && validTabs.has(hash)) {
    var hashBtn = document.querySelector('.pp-tabs [data-tab="' + hash + '"]');
    if (hashBtn) showProfileTab(hash, hashBtn);
  } else if (/^(saites-\d+|kur-celi-krustojas)$/.test(hash) && validTabs.has("saites")) {
    openSaitesTarget(hash);
  }

  // Dziļā saite uz cilvēka rindu (saites.html vai Pārskats → #saites-<pid>) vai
  // sadaļu «Kur ceļi krustojas» (vietas lapa): atver Saites cilni, izvērš rindu
  // un visu, kas to sakļauj, un ritina līdz tai. Nezināms pid → tikai cilne.
  function openSaitesTarget(target) {
    var saitesBtn = document.querySelector('.pp-tabs [data-tab="saites"]');
    if (!saitesBtn) return;
    showProfileTab("saites", saitesBtn);
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, "", "#" + target);
    }
    var row = document.getElementById(target);
    for (var el = row; el; el = el.parentElement) {
      if (el.tagName === "DETAILS") el.open = true;
    }
    // Pārlūka paša fragmenta ritināšana notiek, kamēr cilne vēl paslēpta,
    // tāpēc ritina pēc ielādes; atstarpi zem sticky joslām nosaka CSS
    // scroll-margin (bez scrollIntoView — sk. scrollTabIntoView).
    var scrollToRow = function () {
      if (!row) return;
      // Klikšķis no Pārskata paslēpa paneli ar fokusu — tas pāriet uz atvērto rindu.
      var summary = row.querySelector(":scope > summary");
      if (summary) summary.focus({ preventScroll: true });
      var margin = parseFloat(window.getComputedStyle(row).scrollMarginTop) || 0;
      window.scrollTo(0, row.getBoundingClientRect().top + window.scrollY - margin);
    };
    if (document.readyState === "complete") window.requestAnimationFrame(scrollToRow);
    else window.addEventListener("load", function () { window.requestAnimationFrame(scrollToRow); });
  }

  document.addEventListener("click", function (e) {
    var link = e.target.closest('a[href^="#saites-"]');
    if (!link) return;
    e.preventDefault();
    openSaitesTarget(link.getAttribute("href").slice(1));
  });

  // Pozīciju tabulas tēmu filtrs.
  var topicFilter = document.getElementById("topic-filter");
  var claimRows = document.querySelectorAll("#claims-table tbody tr");
  var activeTopic = "all";

  function applyClaimFilters() {
    claimRows.forEach(function (row) {
      var matchTopic = activeTopic === "all" || row.dataset.topic === activeTopic;
      row.style.display = matchTopic ? "" : "none";
    });
  }

  // Atrod tēmas pogu pēc PRECĪZAS data-filter vērtības, pārstaigājot
  // pogu sarakstu. Apzināti nav querySelector ar interpolētu vērtību —
  // URL vai čipa tēma tā nekad nenonāk CSS selektorā.
  function topicButton(topic) {
    if (!topicFilter) return null;
    var btns = topicFilter.querySelectorAll(".filter-btn");
    for (var i = 0; i < btns.length; i++) {
      if (btns[i].dataset.filter === topic) return btns[i];
    }
    return null;
  }

  // Sinhronizē ?tema= ar aktīvo filtru: saglabā pārējos URL parametrus
  // un hash, "Visas tēmas" (all) parametru noņem. Tā pati replaceState
  // pieeja kā cilnēm — bez maršrutētāja.
  function syncTopicParam(topic) {
    if (!window.history || !window.history.replaceState) return;
    try {
      var url = new URL(window.location.href);
      if (topic && topic !== "all") url.searchParams.set("tema", topic);
      else url.searchParams.delete("tema");
      window.history.replaceState(null, "", url.href);
    } catch (e) { /* URL/replaceState nav pieejams → adrese paliek, filtrs strādā */ }
  }

  // Uzliek tēmas filtru un sinhronizē pogu stāvokli. Nezināma tēma →
  // "Visas tēmas" (kluss fallback). ``syncUrl`` false pie lapas ielādes,
  // kur adrese jau ir lasītāja dotā.
  // Sakļautās (retās) tēmu pogas — «Vēl N tēmas» tās atklāj; deep-link
  // uz sakļautu tēmu tās atklāj pats, lai aktīvā poga nav neredzama.
  function revealTopicButtons() {
    if (!topicFilter) return;
    topicFilter.querySelectorAll(".topic-filter-more").forEach(function (b) { b.hidden = false; });
    var toggle = topicFilter.querySelector("[data-topic-more-toggle]");
    if (toggle) { toggle.hidden = true; toggle.setAttribute("aria-expanded", "true"); }
  }

  function setTopic(topic, syncUrl) {
    var btn = topicButton(topic);
    if (!btn) {
      topic = "all";
      btn = topicButton("all");
    }
    if (btn && btn.hidden) revealTopicButtons();
    if (topicFilter) {
      topicFilter.querySelectorAll(".filter-btn").forEach(function (b) {
        b.classList.remove("active");
        b.setAttribute("aria-pressed", "false");
      });
      if (btn) {
        btn.classList.add("active");
        btn.setAttribute("aria-pressed", "true");
      }
    }
    activeTopic = topic;
    applyClaimFilters();
    if (syncUrl) syncTopicParam(topic);
  }

  if (topicFilter) {
    topicFilter.addEventListener("click", function (e) {
      if (e.target.closest("[data-topic-more-toggle]")) { revealTopicButtons(); return; }
      var fb = e.target.closest(".filter-btn");
      if (!fb || !topicFilter.contains(fb)) return;
      setTopic(fb.dataset.filter, true);
    });
  }

  // Page-load ?tema= atbalsts — tēmu validē pret profilā esošajām filtra
  // pogām (nezināma → "Visas tēmas"). Adresi šeit NEpārrakstām; nākamā
  // filtra maiņa to sakārto.
  if (topicFilter && window.URLSearchParams) {
    try {
      var temaParam = new URLSearchParams(window.location.search).get("tema");
      if (temaParam) setTopic(temaParam, false);
    } catch (e) { /* bojāts query → filtrs paliek "Visas tēmas" */ }
  }

  // Laika līnijas tipa filtrs (Visu / Pozīcijas / Uzstāšanās / …): rāda tikai
  // izvēlētā data-type rindas (līdz 50 katram tipam; templote tās ielādē
  // slēptas ar data-extra). Pogas rodas tikai no sarakstā esošajiem tipiem.
  var tlFilter = document.querySelector(".pp-tl-filter");
  if (tlFilter) {
    tlFilter.addEventListener("click", function (e) {
      var fb = e.target.closest("[data-tl-filter]");
      if (!fb || !tlFilter.contains(fb)) return;
      var type = fb.dataset.tlFilter;
      tlFilter.querySelectorAll("[data-tl-filter]").forEach(function (b) {
        var on = b === fb;
        b.classList.toggle("active", on);
        b.setAttribute("aria-pressed", on ? "true" : "false");
      });
      document.querySelectorAll("#pp-timeline .pp-tl-item").forEach(function (row) {
        // «Visu» = kopējie jaunākie (bez data-extra); tips = visas tā rindas.
        row.hidden = type === "all" ? row.hasAttribute("data-extra") : row.dataset.type !== type;
      });
    });
  }

  // VAD gada-cilņu pārslēgšana (Deklarācijas cilne, _vad_panel.html.j2):
  // deleģēts klikšķis uz [data-decl-id] pogām (aizvieto agrāko inline
  // showVadYear). VAD panelis parādās tikai profila lapā.
  document.addEventListener("click", function (e) {
    var yearBtn = e.target.closest(".vad-year-tab[data-decl-id]");
    if (!yearBtn) return;
    var declId = yearBtn.dataset.declId;
    document.querySelectorAll(".vad-decl").forEach(function (d) { d.style.display = "none"; });
    document.querySelectorAll(".vad-year-tab").forEach(function (t) { t.classList.remove("active"); });
    var panel = document.getElementById("vad-decl-" + declId);
    if (panel) panel.style.display = "";
    yearBtn.classList.add("active");
  });
})();
