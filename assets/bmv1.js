/*
 * Balsojumu saraksta renderētājs (balsojumi.html). Source: assets/bmv1.js →
 * copied to output/atmina/assets/bmv1.js.
 *
 * Fetches the compact vote JSON (src/render/votes_matrix.py::_build_matrix_compact:
 * data/balsojumi-matrica-recent.json — ~1-year shard — and, lazily,
 * data/balsojumi-matrica.json — the full archive) and renders the list.
 *
 * Saraksta vienība ir JAUTĀJUMS (dokuments vienā sēdē), ne balsojums: 17.12.2026.
 * sēdē bija 113 balsojumi par 40 jautājumiem. Rindu pārstāv lēmuma balsojums
 * (votes_matrix.py::vote_kind), pārējie ir zem tā. Rindas saturu un vecākas
 * sēdes uzbūvē tikai atverot:
 *   window.balsojumiArchiveRender — saraksts + filtri;
 *   window.balsojumiDetail        — atvērtas rindas saturs (pusloks, frakcijas);
 *   window.balsojumiSitting       — atvērtas sēdes saturs;
 *   window.balsojumiVoteDate      — #vote-N → sēdes diena;
 *   window.balsojumiTrackedHtml   — «Kā balsoja katrs deputāts» tabula;
 *   window.balsojumiSeatInfo      — vid, pid → deputāts aiz sēdvietas;
 *   window.balsojumiFindDeputies  — meklētāja vārds → deputāti.
 * Page init lives in assets/blv1.js. JSON failu vārdos «matrica» paliek kešam.
 *
 * Vote-string encoding (matches meta.encoding field):
 *   P = Par, N = Pret, A = Atturas, X = Nebalsoja, '.' = nav individuālā ieraksta.
 */
(function () {
  "use strict";

  var DATA = null; // parsed JSON (recent shard by default; full archive once loaded)
  var RECENT_SRC = null; // recent-shard URL (default payload)
  var FULL_SRC = null; // full-archive URL, fetched lazily (any filter, "Rādīt vairāk" past the shard, deep link)
  var fullLoaded = false;

  var VOTE_LABEL = { P: "Par", N: "Pret", A: "Atturas", X: "Nebalsoja", ".": "Nav ieraksta" };

  // ── Shared data loader ───────────────────────────────────────────
  // Fetch+parse a JSON shard into DATA. markFull flags the full archive so
  // ensureData() knows the superset is present. cb(DATA) on success; errcb(msg)
  // on failure (the caller decides how to surface it).
  function loadInto(src, markFull, cb, errcb) {
    fetch(src, { credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (json) {
        if (!json || !json.votes || !json.politicians) {
          throw new Error("JSON struktūra nederīga");
        }
        // Novēlota recent atbilde (piem. sākuma ielāde, kamēr lietotāja filtrs
        // jau ielādēja pilno arhīvu) NEDRĪKST pazemināt DATA: citādi
        // fullLoaded=true paliktu pie saīsinātajiem datiem, un vecas dienas
        // filtrs dotu 0. Izsaucējs saņem esošo pilno DATA.
        if (!markFull && fullLoaded) {
          cb(DATA);
          return;
        }
        DATA = json;
        _nameToPid = null; // cits shards — vārdu karte jāpārbūvē
        _vidToIdx = null; // … un vid → indekss (indeksi starp šķembām nesakrīt)
        if (markFull) fullLoaded = true;
        cb(DATA);
      })
      .catch(function (err) {
        (errcb || function () {})(
          err && err.message ? err.message : "nezināma kļūda",
        );
      });
  }

  // Unified data ensure for the vote list.
  //   wantFull=false → recent shard is enough (unfiltered default view, a
  //                    deep-link day inside the shard).
  //   wantFull=true  → must have the full archive (any filter that spans all
  //                    history, a deep-link day older than the shard).
  // Idempotent: returns the already-loaded DATA when it satisfies the request.
  function ensureData(wantFull, cb, errcb) {
    if (DATA && (!wantFull || fullLoaded)) {
      cb(DATA);
      return;
    }
    var src = wantFull ? FULL_SRC || RECENT_SRC : RECENT_SRC || FULL_SRC;
    loadInto(src, !!wantFull, cb, errcb);
  }

  // ── Helpers ──────────────────────────────────────────────────────
  // saeima_votes.result vārdnīca NAV binārā: avots lieto arī «Nod. kom.»,
  // «Likums», «Paziņojums», un tukšs lauks nozīmē, ka iznākums nav nosaukts.
  // Zaļš tikai Pieņemts, sarkans tikai Noraidīts, pārējais neitrāls
  // (tests/test_balsojumi_readability.py::test_unknown_result_never_renders_a_red_badge).
  function resultClass(r) {
    if (r === "Pieņemts") return "is-pass";
    if (r === "Noraidīts") return "is-fail";
    return "is-other";
  }
  var RESULT_LABEL = {
    Likums: "Pieņemts likums",
    "Nod. kom.": "Nodots komisijām",
    "": "Iznākums nav norādīts",
  };
  function resultLabel(r) {
    return RESULT_LABEL[r || ""] || r;
  }
  // Latviešu skaitļa saskaņojums: 1, 21, 31 … → vienskaitlis; 11 un pārējie →
  // daudzskaitlis. Bez šī "41 balsojumi" un "1 pieņemti" iet publiskā virsmā.
  function lvPlural(n, one, many) {
    return n % 10 === 1 && n % 100 !== 11 ? one : many;
  }
  // Balsojuma sadalījuma grupa deputātiem bez frakcijas (NULL/''). Tā pati
  // etiķete kā src/render/votes_matrix.py::NO_FACTION_LABEL — to sargā
  // tests/test_votes_no_faction_bucket.py.
  var NO_FACTION = "ārpusfrakciju";
  // Frakcija balsoja nevienoti: vairākuma daļa < 80% pie vismaz 3 nodotām (par,
  // pret, atturas) balsīm. «Nebalsoja» neskaita: 81:0:0 balsojumā neviens nedalījās
  // (agrāk tā zīmēja 1 209 no 3 035 šādiem balsojumiem). Nodotām
  // balsīm. VIENA definīcija — rindas «dalījās …», frakciju tabula un filtrs
  // «Frakcija dalījās» to visi sauc, tāpēc tie nevar izšķirties.
  // Ārpusfrakciju deputāti nav grupa, kas varētu "sašķelties" — nekad dalīts.
  function factionIsSplit(fb) {
    if (fb.f === NO_FACTION) return false;
    var par = fb.p || 0,
      pret = fb.n || 0,
      att = fb.a || 0;
    var total = par + pret + att;
    if (total < 3) return false;
    var best = Math.max(par, pret, att);
    return best / total < 0.8;
  }
  function splitFactions(v) {
    return (v.f || []).filter(factionIsSplit).map(function (fb) {
      return fb.f;
    });
  }
  // Lasījuma stadija no motīva. Avota formulējumi: "2.lasījums" (biežākais),
  // "otrajam/trešajam lasījumam" (priekšlikumu balsojumi), "nodošana komisijām".
  // Atgriež TIKAI to, kas motīvā tiešām stāv — nekas netiek uzminēts.
  function readingStage(motif) {
    var m = motif || "";
    var num = m.match(/(\d)\.\s*lasījum/i);
    if (num) return num[1] + ". lasījums";
    if (/otrajam\s+lasījum/i.test(m)) return "2. lasījumam";
    if (/trešajam\s+lasījum/i.test(m)) return "3. lasījumam";
    if (/nodošana\s+komisij/i.test(m)) return "nodošana komisijām";
    return "";
  }
  function escHtml(s) {
    if (s == null) return "";
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }
  function escAttr(s) {
    if (s == null) return "";
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/"/g, "&quot;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }
  // Redzamais datums DD.MM.YYYY — kopīgais window.atminaLvDate (assets/sgv1.js).
  // Šis fails ir sinhrons, sgv1 — `defer`; lvDate tiek saukts tikai datu
  // ielādes atzvanos (pēc fetch), kad sgv1 jau ir izpildīts. Aizsargs atstāj
  // tekstu kā ir, ja tā tomēr vēl nav.
  function lvDate(s) {
    return window.atminaLvDate ? window.atminaLvDate(s) : (s == null ? "" : String(s));
  }

  // ══════════════════════════════════════════════════════════════════
  // Saraksts no kompaktā JSON — VIENĪGAIS renderēšanas ceļš (SSR kartīšu nav
  // kopš 2026-07-17). Plāns: docs/superpowers/plans/archive/2026-06-03-balsojumi-archive-filter.md
  // ══════════════════════════════════════════════════════════════════

  var _nameToPid = null; // lazy {politician name → pid} for the deputy filter
  function nameToPid() {
    if (_nameToPid) return _nameToPid;
    _nameToPid = {};
    if (DATA && DATA.politicians) {
      Object.keys(DATA.politicians).forEach(function (pid) {
        var p = DATA.politicians[pid];
        if (p && p.n) _nameToPid[p.n] = pid;
      });
    }
    return _nameToPid;
  }

  // Filter the full vote set by active list selections → vote indices
  // newest-first. filters =
  //   {topics:[], deputies:[], sessions:[], months:[], q:"", splitOnly:false,
  //    factions:[], differs:false}.
  // q = free-text keyword search over motif + summary + document_nr; every
  // whitespace-separated term must match (AND), case- and diacritic-insensitive
  // ("izglitiba" finds "Izglītības").
  // months = ["YYYY-MM"] — first level of the two-step session filter; applies
  // on its own, and ANDs with `sessions` when both are set.
  // splitOnly = keep only votes where some faction voted non-uniformly
  // (factionIsSplit); `factions` narrows that to the named factions.
  // differs = the single selected deputy voted against their faction's majority.
  // sessions/months match the sitting day (`sd`) or the calendar day.
  function sittingOf(v) {
    return v.sd || v.d || "";
  }
  // Vai deputāts balsoja citādi nekā PĀRĒJO savas frakcijas deputātu vairākums.
  // Tas pats noteikums, kas profila «Balso kopā ar savu frakciju»
  // (src/render/_common/enrich.py::faction_alignment_data): tikai nodotās balsis,
  // «par» pret «ne-par», vismaz 3 citi, neizšķirts neskaitās. null = nav ko salīdzināt.
  var MIN_OTHERS = 3;
  function againstFaction(pid, i) {
    var p = DATA.politicians[pid];
    var ch = p.v.charAt(i);
    if (ch !== "P" && ch !== "N" && ch !== "A") return null;
    var f = factionAt(p, i);
    if (f === NO_FACTION) return null;
    var fb = (DATA.votes[i].f || []).filter(function (x) { return x.f === f; })[0];
    if (!fb) return null;
    var yes = (fb.p || 0) - (ch === "P" ? 1 : 0);
    var not = (fb.n || 0) + (fb.a || 0) - (ch === "P" ? 0 : 1);
    if (yes + not < MIN_OTHERS || yes === not) return null;
    return (ch === "P") !== (yes > not);
  }

  function foldText(s) {
    return String(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }

  function archiveFilterIndices(filters) {
    var votes = DATA.votes;
    var topics = filters.topics || [];
    var sessions = filters.sessions || [];
    var months = filters.months || [];
    var splitOnly = !!filters.splitOnly;
    var deputies = filters.deputies || [];
    var terms = foldText(filters.q || "")
      .split(/\s+/)
      .filter(Boolean);
    var n2p = nameToPid();
    var depPids = deputies
      .map(function (nm) {
        return n2p[nm];
      })
      .filter(Boolean);
    var onlyFactions = filters.factions || [];
    var differs = !!filters.differs && depPids.length === 1;
    var inDays = function (list, v, len) {
      return list.indexOf(sittingOf(v).substring(0, len)) >= 0 || list.indexOf((v.d || "").substring(0, len)) >= 0;
    };
    var out = [];
    for (var i = 0; i < votes.length; i++) {
      var v = votes[i];
      if (topics.length && topics.indexOf(v.tp) < 0) continue;
      if (months.length && !inDays(months, v, 7)) continue;
      if (sessions.length && !inDays(sessions, v, 10)) continue;
      if (splitOnly) {
        var split = splitFactions(v);
        if (!split.length) continue;
        if (onlyFactions.length && !split.some(function (f) { return onlyFactions.indexOf(f) >= 0; })) continue;
      }
      if (differs && againstFaction(depPids[0], i) !== true) continue;
      if (terms.length) {
        // Folded once per vote and cached on it — search runs on every keystroke.
        var hay = v._hay || (v._hay = foldText(v.m + " " + (v.s || "") + " " + (v.doc_nr || "")));
        var allHit = true;
        for (var t = 0; t < terms.length; t++) {
          // Dokumenta numurs jāsakrīt pilnībā: «5/lp15» nav «115/lp15».
          var found = /^\d+\/l?[mp]\d+$/.test(terms[t])
            ? new RegExp("(^|\\D)" + terms[t] + "(?!\\d)").test(hay)
            : hay.indexOf(terms[t]) >= 0;
          if (!found) {
            allHit = false;
            break;
          }
        }
        if (!allHit) continue;
      }
      if (depPids.length) {
        var hit = false;
        for (var d = 0; d < depPids.length; d++) {
          var pol = DATA.politicians[depPids[d]];
          if (pol && pol.v.charAt(i) !== ".") {
            hit = true;
            break;
          }
        }
        if (!hit) continue;
      }
      out.push(i);
    }
    // Compact vote index is chronological ASC; reverse for newest-first display.
    out.sort(function (a, b) {
      return b - a;
    });
    return out;
  }

  // Deputāta frakcija PIE balsojuma i (T6 corollary): `fr` = [[startIdx,
  // "FRAKCIJA"], …] indeksēts kā `v` (votes_matrix.py). Bez `fr` (vecs JSON)
  // vai pirms pirmā ieraksta — `p.f` (jaunākā frakcija).
  function factionAt(p, i) {
    var fr = p.fr;
    if (!fr || !fr.length) return p.f;
    var f = p.f;
    for (var k = 0; k < fr.length && fr[k][0] <= i; k++) f = fr[k][1];
    return f;
  }

  // Profila saite tikai tiem, kam profils ir (`pp`), citādi vārds kā teksts.
  function nameHtml(slug, name, pp) {
    if (!pp) return escHtml(name);
    return '<a href="politiki/' + escAttr(slug) + '.html">' + escHtml(name) + "</a>";
  }

  // Frakcijas etiķete lasītājam: grupas atslēga «ārpusfrakciju» viena pati nav
  // teikums, tāpēc rāda «ārpus frakcijām». Atslēga (kārtošana, grupas) nemainās.
  function factionLabel(f) {
    return f === NO_FACTION ? "ārpus frakcijām" : f;
  }

  // Kārtošana latviski (Ā pie A, ne aiz Z). Tie paši komparatori zālei,
  // frakciju joslām un saraksta pogām «Pēc vārda / frakcijas / balss».
  var _coll = window.Intl && Intl.Collator ? new Intl.Collator("lv") : null;
  function cmpText(a, b) {
    a = a || "";
    b = b || "";
    return _coll ? _coll.compare(a, b) : a < b ? -1 : a > b ? 1 : 0;
  }
  function byName(a, b) {
    return cmpText(a.name, b.name);
  }
  // Frakcija pie balsojuma, ārpusfrakciju pēdējie; tad vārds.
  function byFaction(a, b) {
    var na = a.faction === NO_FACTION,
      nb = b.faction === NO_FACTION;
    if (na !== nb) return na ? 1 : -1;
    return cmpText(a.faction, b.faction) || byName(a, b);
  }
  var BALLOT_ORDER = { P: 0, N: 1, A: 2, X: 3 };
  function byBallot(a, b) {
    return BALLOT_ORDER[a.ch] - BALLOT_ORDER[b.ch] || byName(a, b);
  }

  // vid → indekss PAŠREIZĒJĀ DATA (atiestata loadInto pie šķembas maiņas).
  var _vidToIdx = null;
  function voteIndex(vid) {
    if (!DATA) return -1;
    if (!_vidToIdx) {
      _vidToIdx = {};
      for (var k = 0; k < DATA.votes.length; k++) _vidToIdx[DATA.votes[k].vid] = k;
    }
    var i = _vidToIdx[vid];
    return i === undefined ? -1 : i;
  }

  // Tracked-politician rows for a vote: scan politicians for a cast vote at i.
  function trackedForVote(i) {
    var rows = [];
    var pols = DATA.politicians;
    for (var pid in pols) {
      if (!Object.prototype.hasOwnProperty.call(pols, pid)) continue;
      var p = pols[pid];
      var ch = p.v.charAt(i);
      if (ch && ch !== ".")
        rows.push({ pid: pid, name: p.n, faction: factionAt(p, i), ch: ch, slug: p.s, pp: p.pp });
    }
    rows.sort(byName);
    return rows;
  }

  var BALLOT_CLASS = { P: "vc-p", N: "vc-n", A: "vc-a", X: "vc-x" };
  // Viena deputāta balss. `.` = Saeimas datos ieraksta nav — tas NAV «nepiedalījās».
  function ballotHtml(ch) {
    if (!ch || ch === ".") return '<span class="bv-ballot is-none">nav ieraksta</span>';
    return '<span class="bv-ballot ' + (BALLOT_CLASS[ch] || "vc-x") + '">' + escHtml(VOTE_LABEL[ch] || ch) + "</span>";
  }

  // Izsekoto politiķu tabula vienam balsojumam (vid → indekss PAŠREIZĒJĀ
  // DATA) ar kārtošanas pogām. Rindas nāk vārdu secībā; katra nes savu vietu
  // trijos kārtojumos (data-o-*), tāpēc blv1.js tikai pārliek <tbody> rindas —
  // pogas netiek pārrakstītas, fokuss paliek uz nospiestās.
  function trackedTableHtml(vid) {
    var i = voteIndex(Number(vid));
    if (i < 0) return "";
    var rows = trackedForVote(i);
    var rank = function (cmp) {
      var r = {};
      rows
        .slice()
        .sort(cmp)
        .forEach(function (t, k) {
          r[t.pid] = k;
        });
      return r;
    };
    var rf = rank(byFaction),
      rb = rank(byBallot);
    var h = [
      '<div class="vote-sort" role="group" aria-label="Kārtot sarakstu">' +
        '<span class="vote-sort-label" aria-hidden="true">Kārtot:</span>' +
        '<button type="button" class="chip vote-sort-btn" data-sort="name" aria-pressed="true">Pēc vārda</button>' +
        '<button type="button" class="chip vote-sort-btn" data-sort="faction" aria-pressed="false">Pēc frakcijas</button>' +
        '<button type="button" class="chip vote-sort-btn" data-sort="ballot" aria-pressed="false">Pēc balss</button>' +
        "</div>",
      '<table class="bv-who"><tbody>',
    ];
    rows.forEach(function (t, k) {
      h.push(
        '<tr data-o-name="' + k + '" data-o-faction="' + rf[t.pid] + '" data-o-ballot="' + rb[t.pid] + '"><td>' +
          nameHtml(t.slug, t.name, t.pp) + "</td><td>" + escHtml(factionLabel(t.faction)) + "</td><td>" +
          ballotHtml(t.ch) + "</td></tr>",
      );
    });
    h.push("</tbody></table>");
    return h.join("");
  }
  window.balsojumiTrackedHtml = trackedTableHtml;

  // Deputāts aiz zāles/frakcijas kvadrātiņa (blv1.js lodziņš). Atslēga ir vid,
  // ne indekss: recent→full ielāde nomaina DATA un nobīda indeksus.
  window.balsojumiSeatInfo = function (vid, pid) {
    var i = voteIndex(Number(vid));
    var p = DATA && DATA.politicians[pid];
    if (i < 0 || !p) return null;
    var ch = p.v.charAt(i);
    if (!ch || ch === ".") return null;
    return {
      name: p.n,
      faction: factionLabel(factionAt(p, i)),
      ballot: VOTE_LABEL[ch] || ch,
      profileUrl: p.pp ? "politiki/" + p.s + ".html" : null,
    };
  };

  // ── Jautājums = viens dokuments vienā sēdē ───────────────────────
  // Pārstāvis pēc lomas (`k`, votes_matrix.py::vote_kind): lēmums → nodošana
  // komisijām → priekšlikums → procedūra; vienādas lomas balsojumiem pēdējais,
  // priekšlikumiem tas, kur balsis dalījās visvairāk.
  var KIND_RANK = { "": 0, r: 1, a: 2, p: 3 };
  function kindOf(v) {
    return v.k || "";
  }
  // Cik balsu bija mazākajā pusē. Vienprātīgs balsojums = 0.
  function contest(v) {
    return Math.min(v.tot[0] || 0, (v.tot[1] || 0) + (v.tot[2] || 0));
  }
  function isBill(v) {
    return /\/Lp\d/.test(v.doc_nr || v.bnr || "");
  }
  // Likums ir pieņemts galīgajā lasījumā: avota «Likums» vai «Pieņemts»
  // 3. lasījumā. Steidzamiem likumprojektiem un starptautiskiem līgumiem galīgais
  // ir 2. lasījums; prezidenta atdotajiem — otrreizējā caurlūkošana.
  var TREATY = /^Par .*(?:vienošan|līgum|konvencij|protokol|reglament|statūt|memorand)/i;
  function isLaw(v) {
    if (kindOf(v) || !isBill(v)) return false;
    if (v.r === "Likums") return true;
    var m = v.m || "";
    if (v.r !== "Pieņemts") return false;
    if (/3\.\s*lasījum|otrreizēj\S* caurlūkošan/i.test(m)) return true;
    return /2\.\s*lasījum/i.test(m) && (/steidzam/i.test(m) || TREATY.test(m));
  }
  var SECTIONS = [
    ["law", "Pieņemti likumi"],
    ["no", "Noraidīti"],
    ["on", "Virzās tālāk"],
    ["dec", "Lēmumi"],
    ["am", "Priekšlikumi"],
    ["other", "Cits iznākums"],
    ["proc", "Sēdes gaita"],
  ];
  function sectionOf(v) {
    var k = kindOf(v);
    if (k === "p") return "proc";
    if (k === "a") return "am";
    if (v.r === "Noraidīts") return "no";
    if (!v.r) return "other";
    if (isLaw(v)) return "law";
    return k === "r" || isBill(v) || v.r === "Nod. kom." ? "on" : "dec";
  }

  // Indeksi (jaunākie pirmie) → [{date, n, groups:[{rep, rest:[…]}]}].
  function sittingsOf(idx) {
    var out = [];
    var cur = null;
    idx.forEach(function (i) {
      var v = DATA.votes[i];
      var date = sittingOf(v);
      if (!cur || cur.date !== date) {
        cur = { date: date, n: 0, groups: [], byKey: {} };
        out.push(cur);
      }
      cur.n++;
      var key = v.doc_nr || v.bnr || "#" + v.vid;
      var g = cur.byKey[key];
      if (!g) {
        g = cur.byKey[key] = { all: [] };
        cur.groups.push(g);
      }
      g.all.push(i);
    });
    out.forEach(function (st) {
      st.groups.forEach(function (g) {
        var rep = g.all[0];
        g.all.forEach(function (i) {
          var a = DATA.votes[i],
            b = DATA.votes[rep];
          var d = KIND_RANK[kindOf(a)] - KIND_RANK[kindOf(b)];
          if (d < 0 || (d === 0 && kindOf(a) === "a" && contest(a) > contest(b))) rep = i;
        });
        g.rep = rep;
        g.rest = g.all.filter(function (i) { return i !== rep; }).reverse();
      });
    });
    return out;
  }

  // ── Teksti ───────────────────────────────────────────────────────
  // Likuma nosaukums no motīva: bez numura, lasījuma un kārtības ruļļa piebildes.
  function lawName(motif) {
    var m = String(motif || "").replace(/\s+/g, " ").trim();
    var tail = m.match(/^(?:Par |\d+\. )(?:priekšlikum|likumprojekta atzīšanu)[^“”"]*?\.\s+(?=[A-ZĀČĒĢĪĶĻŅŠŪŽ“"])(.*)$/);
    if (tail) m = tail[1];
    return m
      .replace(/\s*\((?:reģ\. Nr\. )?\d+\/(?:Lp|Lm|P)\d+\)/g, "")
      .replace(/\s*\(Saeimas kārtības ruļļa 39\.\s?p\. kārtībā\)/i, "")
      .replace(/,\s*\d\.\s*lasījums/i, "")
      .replace(/,\s*steidzams/i, "")
      .replace(/,\s*nodošana komisijām/i, "")
      .trim();
  }
  function amendmentLabel(motif) {
    var n = (motif || "").match(/priekšlikumu?\s+Nr\.?\s*([\d.]*\d)|^\s*(\d+)\.\s*priekšlikum/i);
    return n ? "Priekšlikums Nr. " + (n[1] || n[2]) : "Priekšlikums";
  }
  function procedureLabel(motif) {
    var m = String(motif || "").replace(/\s+/g, " ").trim();
    var head = m.match(/^(Par .*?[^\d\s]{3,}|Par .*?\d)\.\s+[A-ZĀČĒĢĪĶĻŅŠŪŽ“"]/);
    return head ? head[1] : lawName(m);
  }
  function headline(v) {
    if (v.h && v.s) return v.s.slice(0, v.h).replace(/\.$/, "").replace(/(\d) %/g, "$1\u00a0%");
    var k = kindOf(v);
    return k === "a" ? amendmentLabel(v.m) : k === "p" ? procedureLabel(v.m) : lawName(v.m);
  }

  // Datums sēdes virsrakstam. Gadu raksta tikai tad, ja tas nav jaunākās sēdes gads.
  var MONTHS = ["janvāris", "februāris", "marts", "aprīlis", "maijs", "jūnijs", "jūlijs",
    "augusts", "septembris", "oktobris", "novembris", "decembris"];
  var DAYS = ["Svētdiena", "Pirmdiena", "Otrdiena", "Trešdiena", "Ceturtdiena", "Piektdiena", "Sestdiena"];
  function longDate(s) {
    var p = String(s).split("-");
    if (p.length !== 3) return lvDate(s);
    var day = DAYS[new Date(Date.UTC(+p[0], +p[1] - 1, +p[2])).getUTCDay()];
    var newest = DATA.votes.length ? sittingOf(DATA.votes[DATA.votes.length - 1]).slice(0, 4) : p[0];
    var tail = +p[2] + ". " + MONTHS[+p[1] - 1];
    return p[0] === newest ? day + ", " + tail : p[0] + ". gada " + tail;
  }

  // ── Rinda ────────────────────────────────────────────────────────
  function totals(v) {
    var x = 0;
    (v.f || []).forEach(function (fb) { x += fb.x || 0; });
    var t = { P: v.tot[0] || 0, N: v.tot[1] || 0, A: v.tot[2] || 0, X: x };
    t.none = Math.max(0, SEATS - t.P - t.N - t.A - t.X);
    return t;
  }
  function numCell(cls, n, word) {
    return (
      '<span class="bv-num ' + cls + (n ? "" : " is-zero") + '"><b>' + n + "</b><span> " + word + "</span></span>"
    );
  }
  function barHtml(t) {
    var part = function (cls, n) {
      return n ? '<i class="' + cls + '" style="inline-size:' + n + '%"></i>' : "";
    };
    return (
      '<span class="bv-bar" aria-hidden="true">' +
      part("vs-p", t.P) + part("vs-n", t.N) + part("vs-a", t.A) + part("vs-x", t.X) +
      "</span>"
    );
  }
  function selectedHtml(i, pids) {
    return (
      '<span class="bv-chosen">' +
      pids.map(function (pid) {
        var p = DATA.politicians[pid];
        return "<span>" + escHtml(p.n) + " " + ballotHtml(p.v.charAt(i)) + "</span>";
      }).join("") +
      "</span>"
    );
  }

  // Viena balsojuma rinda. opts: outcome — nosaukt iznākumu (kur sadaļas
  // virsraksts to nepasaka); rest — pārējie šī jautājuma balsojumi; child —
  // rinda citas rindas iekšienē (likuma nosaukums jau ir virs tās).
  function rowHtml(i, pids, opts) {
    var v = DATA.votes[i];
    var k = kindOf(v);
    var t = totals(v);
    var rest = opts.rest || [];
    var title = headline(v);
    var meta = [];
    var add = function (text, cls) {
      if (text) meta.push("<span" + (cls ? ' class="' + cls + '"' : "") + ">" + escHtml(text) + "</span>");
    };
    if (opts.outcome) add(resultLabel(v.r), "bv-result " + resultClass(v.r));
    if (k === "a" && title !== amendmentLabel(v.m)) add(amendmentLabel(v.m));
    if (!opts.child) {
      var name = lawName(v.m);
      if (name && name !== title && !/^Par priekšlikum/i.test(name)) add(name, "bv-law");
      add(v.doc_nr || v.bnr || "", "bv-doc");
    }
    if (k === "" || k === "r") {
      add(k === "r" ? (v.r === "Nod. kom." && opts.outcome ? "" : "nodošana komisijām") : readingStage(v.m));
      if (/steidzam/i.test(v.m || "")) add("steidzams");
    }
    var split = splitFactions(v);
    if (split.length) add("dalījās " + split.join(", "), "bv-split");
    if (rest.length) add("vēl " + rest.length + " " + lvPlural(rest.length, "balsojums", "balsojumi"), "bv-more");

    var one = pids.length === 1 ? pids[0] : null;
    var my = "";
    if (one) {
      my = '<span class="bv-my">' + ballotHtml(DATA.politicians[one].v.charAt(i)) +
        (againstFaction(one, i) === true ? "<small>citādi nekā pārējie frakcijā</small>" : "") + "</span>";
    }
    return (
      '<details class="bv-row' + (opts.child ? " is-child" : "") + '" id="vote-' + v.vid + '" data-vid="' + v.vid +
      '" data-result="' + escAttr(v.r) + '"' +
      (rest.length
        ? ' data-rest="' + rest.map(function (r) { return DATA.votes[r].vid; }).join(",") + '"'
        : "") +
      "><summary>" + my +
      '<span class="bv-text"><span class="bv-title">' + escHtml(title) + "</span>" +
      (meta.length ? '<span class="bv-meta">' + meta.join(" ") + "</span>" : "") +
      (pids.length > 1 ? selectedHtml(i, pids) : "") +
      "</span>" + barHtml(t) +
      '<span class="bv-nums">' + numCell("vc-p", t.P, "par") + " " + numCell("vc-n", t.N, "pret") + " " +
      numCell("vc-a", t.A, "atturas") + "</span></summary></details>"
    );
  }

  // ── Atvērta rinda ────────────────────────────────────────────────
  // Sēdvietu pusloks: tās pašas vietas kā src/render/saeima.py::_arc_positions
  // (100 vietas, 6 rindas), lai balsojums un Saeimas lapa rāda vienu zāli.
  var SEATS = 100;
  var _arc = null;
  function arcPositions() {
    if (_arc) return _arc;
    var rows = 6, inner = 0.36, radii = [], sum = 0, raw = [], counts = [], left = SEATS;
    for (var r = 0; r < rows; r++) {
      radii.push(inner + ((1 - inner) * r) / (rows - 1));
      sum += radii[r];
    }
    radii.forEach(function (x, k) {
      raw[k] = (SEATS * x) / sum;
      counts[k] = Math.floor(raw[k]);
      left -= counts[k];
    });
    radii
      .map(function (_, k) { return k; })
      .sort(function (a, b) { return raw[b] - counts[b] - (raw[a] - counts[a]); })
      .slice(0, left)
      .forEach(function (k) { counts[k]++; });
    var seats = [];
    radii.forEach(function (x, k) {
      for (var j = 0; j < counts[k]; j++) {
        var th = Math.PI * (1 - j / (counts[k] - 1));
        seats.push({ th: th, row: k, x: x * Math.cos(th), y: x * Math.sin(th) });
      }
    });
    seats.sort(function (a, b) { return Math.abs(b.th - a.th) > 1e-9 ? b.th - a.th : a.row - b.row; });
    return (_arc = seats);
  }

  // Frakcijas no kreisās: kas balsoja «par», tad dalītie un vietas bez ieraksta,
  // tad «pret» — kā dienas pārskata puslokā (src/render/daily_brief.py::_seats_svg).
  function hemicycleHtml(v, t, rowsByFaction) {
    // Balsis, ko frakciju rindas nenes (ja tādas būtu), paliek zālē bez frakcijas.
    var lost = { f: "", p: t.P, n: t.N, a: t.A };
    (v.f || []).forEach(function (fb) {
      ["p", "n", "a"].forEach(function (c) { lost[c] -= fb[c] || 0; });
    });
    var fbs = (v.f || []).concat(lost.p > 0 || lost.n > 0 || lost.a > 0 ? [lost] : []);
    var blocks = fbs.map(function (fb) {
      var p = fb.p || 0, n = fb.n || 0, size = p + n + (fb.a || 0) + (fb.x || 0);
      return { f: fb.f, fb: fb, size: size, side: p > n ? 0 : n > p ? 2 : 1 };
    });
    blocks.sort(function (a, b) {
      return a.side - b.side || (a.side === 2 ? a.size - b.size : b.size - a.size) || cmpText(a.f, b.f);
    });
    var seats = [];
    var empty = function () {
      for (var k = 0; k < t.none; k++) seats.push(["vs-e", null]);
    };
    var placed = false;
    blocks.forEach(function (b) {
      if (b.side === 2 && !placed) { empty(); placed = true; }
      var by = { P: [], N: [], A: [], X: [] };
      (rowsByFaction[b.f] || []).forEach(function (r) { if (by[r.ch]) by[r.ch].push(r.pid); });
      [["vs-p", "p", "P"], ["vs-a", "a", "A"], ["vs-x", "x", "X"], ["vs-n", "n", "N"]].forEach(function (run) {
        for (var k = 0; k < (b.fb[run[1]] || 0); k++) seats.push([run[0], by[run[2]][k] || null]);
      });
    });
    if (!placed) empty();
    var pos = arcPositions();
    var label = "Par " + t.P + ", pret " + t.N + ", atturas " + t.A + ", nebalsoja " + t.X + ", bez ieraksta " + t.none;
    return (
      '<div class="bv-hemi"><div class="bv-seats" role="img" aria-label="' + label + '">' +
      seats.slice(0, SEATS).map(function (s, k) {
        return (
          '<i class="vote-seat ' + s[0] + '" style="--x:' + pos[k].x.toFixed(3) + ";--y:" + pos[k].y.toFixed(3) + '"' +
          (s[1] ? ' data-p="' + escAttr(s[1]) + '"' : "") + "></i>"
        );
      }).join("") +
      '</div><p class="bv-hemi-n" aria-hidden="true"><b>' + t.P + "</b>par</p></div>"
    );
  }

  // Frakciju tabula: koalīcija | opozīcija | ārpus frakcijām. Koalīcija =
  // valdība BALSOJUMA brīdī (DATA.coalitions[v.co]), ne šodienas statuss.
  // v.co == null (pirms pirmā zināmā perioda) → viena grupa «Frakcijas».
  function factionTableHtml(v, t) {
    var fbs = v.f || [];
    if (!fbs.length) return "";
    var cols = [["p", "Par", t.P, "vc-p"], ["n", "Pret", t.N, "vc-n"], ["a", "Atturas", t.A, "vc-a"], ["x", "Nebalsoja", t.X, "vc-x"]]
      .filter(function (c) { return c[2]; });
    var coalition = v.co != null && DATA.coalitions ? DATA.coalitions[v.co] : null;
    var groups = [["Koalīcija", []], ["Opozīcija", []], ["Ārpus frakcijām", []]];
    fbs.forEach(function (fb) {
      groups[fb.f === NO_FACTION ? 2 : !coalition || coalition.indexOf(fb.f) >= 0 ? 0 : 1][1].push(fb);
    });
    if (!coalition) groups[0][0] = "Frakcijas";
    var cells = function (get) {
      return cols.map(function (c) {
        var n = get(c);
        return n ? '<td class="' + c[3] + '">' + n + "</td>" : '<td class="is-zero">–</td>';
      }).join("");
    };
    return (
      '<div class="bv-scroll"><table class="bv-factions"><thead><tr><td></td>' +
      cols.map(function (c) { return '<th scope="col">' + c[1] + "</th>"; }).join("") + "</tr></thead>" +
      groups.filter(function (g) { return g[1].length; }).map(function (g) {
        return (
          '<tbody><tr class="bv-fgroup"><th scope="rowgroup" colspan="' + (cols.length + 1) + '">' + g[0] + "</th></tr>" +
          g[1].map(function (fb) {
            return (
              '<tr data-faction="' + escAttr(fb.f) + '"><th scope="row">' +
              escHtml(fb.f === NO_FACTION ? "Deputāti" : fb.f) +
              (factionIsSplit(fb) ? ' <span class="vote-faction-split">dalījās</span>' : "") +
              "</th>" + cells(function (c) { return fb[c[0]] || 0; }) + "</tr>"
            );
          }).join("") + "</tbody>"
        );
      }).join("") +
      '<tfoot><tr><th scope="row">Kopā</th>' + cells(function (c) { return c[2]; }) + "</tr></tfoot></table></div>"
    );
  }

  function linksHtml(v) {
    var links = [];
    if (v.bsl)
      links.push('<a href="likumprojekti/' + escAttr(v.bsl) + '.html">Likumprojekts ' + escHtml(v.bnr || "") + "</a>");
    // T14: viens likumprojekts = balsojumu ĶĒDE vairākās sēdēs (blv1.js klausās
    // `.vote-chain-link`).
    if (v.doc_nr)
      links.push('<a href="#" class="vote-chain-link" data-doc-nr="' + escAttr(v.doc_nr) + '">Visi šī dokumenta balsojumi</a>');
    if (v.url)
      links.push('<a href="' + escAttr(v.url) + '" target="_blank" rel="noopener">Balsojuma tabula &#8599;</a>');
    if (v.doc_url)
      links.push('<a href="' + escAttr(v.doc_url) + '" target="_blank" rel="noopener">titania.saeima.lv &#8599;</a>');
    return links.length ? '<nav class="vote-links" aria-label="Saites">' + links.join("") + "</nav>" : "";
  }

  // Atvērtās rindas saturs. vid, ne indekss: recent→full ielāde nobīda indeksus.
  window.balsojumiDetail = function (vid, restVids, filters) {
    var i = voteIndex(Number(vid));
    if (i < 0) return "";
    var v = DATA.votes[i];
    var k = kindOf(v);
    var t = totals(v);
    var tracked = trackedForVote(i);
    var rowsByFaction = {};
    tracked.forEach(function (r) { (rowsByFaction[r.faction] = rowsByFaction[r.faction] || []).push(r); });
    var h = [];
    var text = v.s ? (v.h ? v.s.slice(v.h).trim() : v.s) : "";
    if (text) text = '<p class="vote-summary">' + escHtml(text) + "</p>";
    // Vecie priekšlikumu un procedūras balsojumi manto likumprojekta kopsavilkumu
    // (operatora konvencija 2026-08-17/18). Lasītājam to nosaucam.
    if (v.s && !v.h && (k === "a" || k === "p") && v.doc_nr)
      text += '<p class="vote-summary-caveat">Šis teksts apraksta visu dokumentu, ne tikai šo balsojumu.</p>';
    h.push(
      '<div class="bv-vote">' + hemicycleHtml(v, t, rowsByFaction) + '<div class="bv-side">' + text + factionTableHtml(v, t),
    );
    if (t.A)
      h.push('<p class="bv-note">Atturēšanās nav neitrāla: lēmumam vajag klātesošo balsu vairākumu, tāpēc «atturas» to aptur tāpat kā «pret».</p>');
    if (t.none)
      h.push('<p class="bv-note">Bez ieraksta: ' + t.none + ". Saeimas datos šo vietu balss nav, bet tas nepierāda, ka deputāts sēdē nebija.</p>");
    h.push("</div></div>");
    if (tracked.length)
      h.push(
        '<details class="vote-tracked" data-vid="' + v.vid + '"><summary class="vote-who">Kā balsoja katrs deputāts <span class="vote-who-n">' +
          tracked.length + "</span></summary></details>",
      );
    var rest = (restVids || []).map(function (r) { return voteIndex(Number(r)); }).filter(function (r) { return r >= 0; });
    if (rest.length) {
      var pids = pidsFor(filters);
      h.push(
        '<details class="bv-rest"><summary class="vote-who">Pārējie balsojumi šajā sēdē <span class="vote-who-n">' + rest.length + "</span></summary>" +
          rest.map(function (r) { return rowHtml(r, pids, { outcome: true, child: true }); }).join("") + "</details>",
      );
    }
    h.push(
      '<div class="bv-foot">' + linksHtml(v) + '<p class="bv-official">' + escHtml(v.m) +
        ' <time datetime="' + escAttr(v.d) + '">' + escHtml(lvDate(v.d)) + (v.t ? ", " + escHtml(v.t.slice(0, 5)) : "") +
        "</time></p></div>",
    );
    return h.join("");
  };

  // ── Sēde ─────────────────────────────────────────────────────────
  function countsText(st) {
    var q = st.groups.length;
    return q + " " + lvPlural(q, "jautājums", "jautājumi") + ", " + st.n + " " + lvPlural(st.n, "balsojums", "balsojumi");
  }
  function columnHead() {
    return '<span class="bv-cols" aria-hidden="true"><span>Par</span><span>Pret</span><span>Atturas</span></span>';
  }
  // Pilnas sēdes deputāta skatam: jautājuma sadaļu un pārstāvi nosaka VISI tā
  // balsojumi, ne tikai tie, kuros deputātam ir ieraksts — citādi pieņemts likums
  // nonāktu pie «Virzās tālāk». `n` paliek deputāta balsojumu skaits.
  function fullSittings(filters) {
    var idx = archiveFilterIndices(filters);
    if (!(filters.deputies || []).length) return sittingsOf(idx);
    var mine = {};
    idx.forEach(function (i) { mine[i] = true; });
    return sittingsOf(archiveFilterIndices(Object.assign({}, filters, { deputies: [] }))).filter(function (st) {
      st.groups = st.groups.filter(function (g) { return g.all.some(function (i) { return mine[i]; }); });
      st.n = 0;
      st.groups.forEach(function (g) { g.all.forEach(function (i) { if (mine[i]) st.n++; }); });
      return st.n;
    });
  }
  // Sadaļas pēc iznākuma; katrā vispirms tie, kur balsis dalījās visvairāk
  // (`contest`) — skaitlis, ne mūsu viedoklis par svarīgumu.
  function sittingBody(st, pids) {
    return SECTIONS.map(function (sec) {
      var groups = st.groups.filter(function (g) { return sectionOf(DATA.votes[g.rep]) === sec[0]; });
      if (!groups.length) return "";
      groups.sort(function (a, b) { return contest(DATA.votes[b.rep]) - contest(DATA.votes[a.rep]) || a.rep - b.rep; });
      var rows = groups.map(function (g) {
        return rowHtml(g.rep, pids, {
          rest: g.rest,
          outcome: sec[0] === "am" || sec[0] === "other" || sec[0] === "proc",
        });
      }).join("");
      var n = '<span class="bv-sec-n">' + groups.length + "</span>";
      if (sec[0] === "proc")
        return '<details class="bv-sec is-proc"><summary><h3>' + sec[1] + "</h3>" + n + "</summary>" + rows + "</details>";
      return '<section class="bv-sec" data-sec="' + sec[0] + '"><div class="bv-sec-head"><h3>' + sec[1] + "</h3>" + n + columnHead() + "</div>" + rows + "</section>";
    }).join("");
  }
  function lawCount(st) {
    return st.groups.filter(function (g) { return isLaw(DATA.votes[g.rep]); }).length;
  }
  function sittingHtml(st, pids, open) {
    var laws = lawCount(st);
    var head =
      '<h2 class="bv-date">' + escHtml(longDate(st.date)) + '</h2><span class="bv-counts">' +
      (laws && !open ? '<span class="bv-laws">' + laws + " " + lvPlural(laws, "likums", "likumi") + "</span> " : "") +
      "<span>" + countsText(st) + "</span></span>";
    if (open)
      return '<section class="bv-sitting" data-date="' + escAttr(st.date) + '"><header class="bv-sitting-head">' + head + "</header>" +
        sittingBody(st, pids) + "</section>";
    return '<details class="bv-sitting is-closed" data-date="' + escAttr(st.date) + '"><summary class="bv-sitting-head">' + head + "</summary></details>";
  }
  window.balsojumiSitting = function (date, filters) {
    var f = Object.assign({}, filters, { sessions: [date] });
    var st = fullSittings(f).filter(function (s) { return s.date === date; })[0];
    return st ? sittingBody(st, pidsFor(filters)) : "";
  };

  // ── Deputāts ─────────────────────────────────────────────────────
  function pidsFor(filters) {
    var n2p = nameToPid();
    return ((filters && filters.deputies) || []).map(function (nm) { return n2p[nm]; }).filter(Boolean);
  }
  window.balsojumiFindDeputies = function (q) {
    var terms = foldText(q || "").split(/\s+/).filter(Boolean);
    if (!DATA || !terms.length || terms.join("").length < 3) return [];
    return Object.keys(DATA.politicians)
      .map(function (pid) { return DATA.politicians[pid].n; })
      .filter(function (name) {
        var words = foldText(name).split(/[\s-]+/);
        return terms.every(function (t) { return words.some(function (w) { return w.indexOf(t) === 0; }); });
      })
      .sort(cmpText)
      .slice(0, 4);
  };
  // Kopsavilkums par vienu deputātu filtra tvērumā (bez «citādi» sašaurinājuma).
  function deputyHtml(pid, idx, differs) {
    var p = DATA.politicians[pid];
    var c = { P: 0, N: 0, A: 0, X: 0 };
    var against = 0;
    idx.forEach(function (i) {
      c[p.v.charAt(i)]++;
      if (againstFaction(pid, i) === true) against++;
    });
    var stat = function (cls, n, word) {
      return '<span class="bv-stat ' + cls + '"><b>' + fmtN(n) + "</b> " + word + "</span>";
    };
    return (
      '<section class="bv-deputy"><h2>' + escHtml(p.n) + " <span>" + escHtml(factionLabel(p.f)) + "</span></h2>" +
      '<div class="bv-stats">' + stat("vc-p", c.P, "par") + stat("vc-n", c.N, "pret") + stat("vc-a", c.A, "atturas") +
      stat("vc-x", c.X, "nebalsoja") + "</div>" +
      '<div class="bv-deputy-foot">' +
      (against
        ? '<button type="button" class="chip bv-differs" aria-pressed="' + (differs ? "true" : "false") +
          '">Citādi nekā pārējie frakcijā <span class="chip-n">' + fmtN(against) + "</span></button>"
        : "") +
      (p.pp ? '<a href="politiki/' + escAttr(p.s) + '.html">Deputāta profils</a>' : "") + "</div></section>"
    );
  }
  function fmtN(n) {
    return window.atminaFmtN ? window.atminaFmtN(n) : String(n);
  }

  // Balsojuma sēdes datums dziļajai saitei `balsojumi.html#vote-N`: saraksts,
  // kuram mērķis nav pirmajā renderā, ar to uzliek dienas filtru. Meklē
  // ielādētajā DATA; ja nav un pilnais arhīvs vēl nav ielādēts — ielādē to un
  // meklē vēlreiz. cb(null) TIKAI pēc veiksmīgas pilnā arhīva pārbaudes;
  // ielādes kļūda → errcb(msg) (tā nav «nav atrasts»).
  // Sauc pēc balsojumiArchiveRender, kas uzstāda RECENT_SRC/FULL_SRC.
  window.balsojumiVoteDate = function (vid, cb, errcb) {
    function find() {
      var votes = DATA.votes;
      for (var i = votes.length - 1; i >= 0; i--) {
        if (votes[i].vid === vid) return sittingOf(votes[i]) || null;
      }
      return null;
    }
    ensureData(
      false,
      function () {
        var d = find();
        if (d || fullLoaded) {
          cb(d);
          return;
        }
        ensureData(
          true,
          function () {
            cb(find());
          },
          errcb,
        );
      },
      errcb,
    );
  };

  // Saraksts. cb({html, total, units, shown, sectioned, deputy}) · errcb(msg)
  //   total     — balsojumu skaits filtrā; units — lapojamās vienības.
  //   sectioned — pilnas sēdes (nav satura filtra): vienība = sēde, pirmā atvērta
  //               ar sadaļām pēc iznākuma, vecākās ir aizvērtas rindas. Ja
  //               izvēlētas konkrētas sēdes, atvērtas visas.
  //   citādi    — vienība = jautājums, jaunākie pirmie, ar sēdes datumu virs tiem.
  // opts.wantFull (default TRUE) picks the shard: false → recent shard only.
  // Newest-first ordering makes the recent shard a prefix of the full one, so
  // offsets stay valid when the caller escalates from recent → full.
  window.balsojumiArchiveRender = function (recentSrc, fullSrc, filters, opts, cb, errcb) {
    RECENT_SRC = RECENT_SRC || recentSrc;
    FULL_SRC = FULL_SRC || fullSrc || recentSrc;
    filters = filters || {};
    var offset = (opts && opts.offset) || 0;
    var wantFull = !opts || opts.wantFull !== false;
    ensureData(
      wantFull,
      function () {
        var idx = archiveFilterIndices(filters);
        var pids = pidsFor(filters);
        var sectioned = !filters.q && !(filters.topics || []).length && !filters.splitOnly && !filters.differs;
        var sittings = sectioned ? fullSittings(filters) : sittingsOf(idx);
        var html = [];
        var units, shown;
        if (sectioned) {
          var pick = (filters.sessions || []).length > 0;
          units = sittings.length;
          shown = Math.min(units, offset + ((opts && opts.sittings) || 12));
          for (var s = offset; s < shown; s++) html.push(sittingHtml(sittings[s], pids, pick || s === 0));
        } else {
          var flat = [];
          sittings.forEach(function (st) {
            st.groups.forEach(function (g, k) { flat.push({ st: st, g: g, first: k === 0 }); });
          });
          units = flat.length;
          shown = Math.min(units, offset + ((opts && opts.limit) || 60));
          flat.slice(offset, shown).forEach(function (u) {
            if (u.first)
              html.push(
                '<header class="bv-sitting-head is-result" data-date="' + escAttr(u.st.date) + '"><h2 class="bv-date">' +
                  escHtml(longDate(u.st.date)) + '</h2><span class="bv-counts">' + countsText(u.st) + "</span></header>",
              );
            html.push(rowHtml(u.g.rep, pids, { rest: u.g.rest, outcome: true }));
          });
        }
        var deputy = "";
        if (pids.length === 1 && !offset)
          deputy = deputyHtml(
            pids[0],
            filters.differs ? archiveFilterIndices(Object.assign({}, filters, { differs: false })) : idx,
            filters.differs,
          );
        cb({ html: html.join(""), total: idx.length, units: units, shown: shown, sectioned: sectioned, deputy: deputy });
      },
      errcb || function () {},
    );
  };
})();
