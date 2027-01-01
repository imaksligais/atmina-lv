#!/usr/bin/env python
"""Validē UZBŪVĒTO `output/atmina/` koku: vai katra atsauce izšķiras pret failu.

Kāpēc šis eksistē (2026-08-01 audits). `scripts/check.sh` uzrenderēja vietni un
pēc tam **neizlasīja no tās nevienu baitu**; `scripts/deploy.sh` vienīgais
priekšnosacījums bija „vai mape eksistē". Tāpēc neviens solis nekad nepārbaudīja,
vai lapas atsaucas uz failiem, kas tiešām aiziet līdzi. Tā kā `deploy.sh
--no-delete` ir standarta režīms, viss sabojātais, kas nonāk serverī, tur paliek.

Auditā šī pārbaude pirmajā palaidienā atrada, ka divi publicēti pārskati (2026-05-19,
2026-05-22) atsaucas uz hero attēlu un `og:image`, kuru nav — t.i. katrs to ierakstu
share X vai Facebook dod tukšu kartīti — un ka veselas 34 `likumi` lapas nav
`sitemap.xml`. Neviens no tiem nav eksotisks; tos vienkārši nebija kam pamanīt.

Ko pārbauda:
  1. katrs `src=` / `href=` visos HTML — vai mērķa fails eksistē kokā;
  2. `og:image` / `twitter:image` — tie ir absolūti `https://atmina.lv/...` URL,
     tāpēc tos kartē atpakaļ uz koku (tieši šeit atklājās brief attēlu robi);
  3. `sitemap.xml` `<loc>` kopa pret emitēto `.html` kopu — abos virzienos
     (noindex lapas nedrīkst būt sitemapā un netiek no tā prasītas);
  4. Python `None` HTML tekstā (NULL lauks bez `{% if %}` šablonā, 2026-09-28);
  5. kailie iekšējie ID `blog/*.html` lasītājam redzamajā tekstā («claim #14391»,
     «piezīme #260», «(#18092)», «spriedze #108», «confirmed=0») — saites `<a>…</a>` un HTML
     komentāri ir atļauti. Bloķē (`BARE_ID_IS_FAILURE`).

Ārējie URL (cita host), `mailto:`, `tel:`, `data:`, tīri fragmenti (`#x`) tiek
izlaisti — CSP allowlist tos sedz atsevišķi, un tos šis rīks pārbaudīt nevar.

Zināmie, apzināti pieņemtie izņēmumi dzīvo `scripts/output_check_allowlist.txt`
(viens paterns rindā, `#` komentāri). Tas ir apzināti tievs — ja saraksts sāk augt,
tas ir signāls, ka kaut kas ražo robus, nevis ka vajag garāku allowlist.

Saucēji tiek drukāti VIENMĒR (2026-08-09). Līdz tam tie stāvēja aiz `--verbose`,
un abi izsaucēji (`check.sh`, `deploy.sh`) to nepadeva astoņas dienas, tāpēc
vienīgais skaitlis zaļajā rindā bija allowlist izmērs — t.i. tas, ko rīks
IGNORĒJA, nevis tas, ko izlasīja. Saucējam jābūt koda, ne konfigurācijas
faktam: karogs, kas jāatceras padot, agrāk vai vēlāk netiek padots, un neviens
tests par to nekrīt. `--verbose` paliek pieņemts no-op (tāpat kā `deploy.sh`
pieņem `--no-delete`), lai vecās komandrindas nesalūztu.

Lietošana:
    .venv/Scripts/python.exe scripts/check_output.py
Izejas kods: 0 = tīrs, 1 = atrasti robi.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import re
import sqlite3
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

ROOT = REPO / "output" / "atmina"
DB_PATH = REPO / "data" / "atmina.db"
CONTENT_DIR = REPO / "content"  # analīžu avots content/analizes/<slug>.md (audits A1)
ALLOWLIST = REPO / "scripts" / "output_check_allowlist.txt"
BASE_URL = "https://atmina.lv"

# src=/href= ar dubultpēdiņām — renderis tās lieto konsekventi.
_REF_RE = re.compile(r"""\b(?:src|href)\s*=\s*"([^"]*)\"""", re.IGNORECASE)
_META_RE = re.compile(
    r"""<meta[^>]*\b(?:property|name)\s*=\s*"(og:image|twitter:image)"[^>]*"""
    r"""\bcontent\s*=\s*"([^"]*)\"""",
    re.IGNORECASE,
)
_LOC_RE = re.compile(r"<loc>([^<]*)</loc>")
_NOINDEX_RE = re.compile(
    r"""<meta[^>]*\bname\s*=\s*"robots"[^>]*\bcontent\s*=\s*"[^"]*noindex""", re.IGNORECASE
)

SKIP_SCHEMES = ("mailto:", "tel:", "data:", "javascript:", "blob:")


def load_allowlist() -> list[str]:
    if not ALLOWLIST.exists():
        return []
    out = []
    for raw in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def resolve(ref: str, page: Path) -> Path | None:
    """URL/ceļš → fails kokā, vai None, ja to nav jēgas pārbaudīt."""
    ref = ref.strip()
    if not ref or ref.startswith("#") or ref.lower().startswith(SKIP_SCHEMES):
        return None

    if ref.startswith("//"):
        return None  # protokola-relatīvs = ārējs
    if ref.startswith(("http://", "https://")):
        parsed = urlparse(ref)
        if f"{parsed.scheme}://{parsed.netloc}" != BASE_URL:
            return None  # cits hosts — ārpus šī rīka tvēruma
        path = parsed.path
        base = ROOT
    else:
        path = urlparse(ref).path
        base = ROOT if path.startswith("/") else page.parent

    if not path:
        return None
    path = unquote(path).lstrip("/") if base is ROOT else unquote(path)
    target = (base / path).resolve()
    # Katalogs (piem. "/" vai "politiki/") → index.html
    if target.is_dir() or path.endswith("/") or not path:
        target = target / "index.html"
    return target


def _suppressed(allow: list[str], hits: dict[str, int] | None, *texts: str) -> bool:
    """Vai kāds allowlist paterns apklusina šo robu — un KURŠ.

    `hits` ir uzskaite, kas ļauj pēc palaidiena pateikt, cik katrs paterns
    apslāpēja. Bez tās dzīvs paterns un mirlis ieraksts izskatās vienādi:
    2026-08-09 mērījumā divi no četriem paterniem sen neapklusināja neko, jo
    cēlonis bija novērsts un ierakstu neviens neizravēja.
    """
    for pat in allow:
        if any(pat in t for t in texts):
            if hits is not None:
                hits[pat] = hits.get(pat, 0) + 1
            return True
    return False


def check_refs(allow: list[str], hits: dict[str, int] | None = None) -> list[str]:
    problems: list[str] = []
    pages = sorted(ROOT.rglob("*.html"))
    n_refs = 0
    for page in pages:
        try:
            html = page.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        found: list[tuple[str, str]] = [("ref", m.group(1)) for m in _REF_RE.finditer(html)]
        found += [(m.group(1), m.group(2)) for m in _META_RE.finditer(html)]
        for kind, ref in found:
            target = resolve(ref, page)
            if target is None:
                continue
            n_refs += 1
            if target.exists():
                continue
            rel = page.relative_to(ROOT).as_posix()
            if _suppressed(allow, hits, ref, rel):
                continue
            problems.append(f"{rel}: {kind} -> {ref}")
    print(f"    pārbaudītas {len(pages)} lapas, {n_refs} iekšējās atsauces")
    # Saucējs 0 nav tīrs rezultāts — tas ir salauzti vārti (CLAUDE.md).
    if not pages:
        problems.append("uzbūvētajā kokā nav nevienas HTML lapas — nav ko pārbaudīt")
    return problems


# Python `None`, kas iesprucis HTML caur `{{ x }}` ar NULL vērtību (2026-09-28:
# 99× `None · procesā` 32 likumprojektu lapās, `party-tag">None`, SV-AJ krāsa
# `solid None` / `--party-color: None;`, `data-party="None"`). Pārlūks to klusi
# parāda kā tekstu vai nederīgu CSS — neviens cits vārts to neredz.
_NONE_LEAK_RE = re.compile(r'>None<|None ·|: None;|solid None|="None"')


def check_none_leaks(allow: list[str], hits: dict[str, int] | None = None) -> list[str]:
    problems: list[str] = []
    pages = sorted(ROOT.rglob("*.html"))
    n_leaks = 0
    for page in pages:
        try:
            html = page.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        found = _NONE_LEAK_RE.findall(html)
        if not found:
            continue
        rel = page.relative_to(ROOT).as_posix()
        if _suppressed(allow, hits, rel):
            continue
        n_leaks += len(found)
        problems.append(f"{rel}: {len(found)}× Python None HTML tekstā ({found[0]!r})")
    print(f"    None noplūdes: pārbaudītas {len(pages)} lapas, atrastas {n_leaks}")
    if not pages:
        problems.append("uzbūvētajā kokā nav nevienas HTML lapas — nav ko pārbaudīt")
    return problems


# Kailie iekšējie ID publicētos pārskatos (2026-10-14): «claim #14391 dzēsts kā
# #11253 dublikāts», «piezīme #260», «(#18092)», «confirmed=0» nonāca lasītāja
# tekstā. ID saitē (`<a href="/pretrunas/25.html">`) vai `<!-- -->` ir OK.
# True kopš 2026-10-14 (visi 7 pārskati laboti); False = tikai brīdinājums.
# Bloķē arī deploy.sh preflight.
BARE_ID_IS_FAILURE = True
_BARE_ID_STRIP_RE = re.compile(
    r"<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>|<a\b[^>]*>.*?</a>",
    re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(r"<[^>]+>")  # atribūti (style="color:#333333") nav teksts
_BARE_ID_RE = re.compile(
    r"(?:claims?|piezīm\w*|pretrun\w*|spried\w*)\s*#\d+"
    r"|(?<![&\w])#\d{4,}\b"  # ne `&#1234;` entītija
    r"|confirmed\s*=",
    re.IGNORECASE,
)


def check_bare_ids(allow: list[str], hits: dict[str, int] | None = None) -> list[str]:
    """Atgriež atradumus `blog/*.html` redzamajā tekstā; saucējs drukāts vienmēr."""
    pages = sorted((ROOT / "blog").glob("*.html"))
    findings: list[str] = []
    for page in pages:
        html = page.read_text(encoding="utf-8", errors="ignore")
        text = _TAG_RE.sub(" ", _BARE_ID_STRIP_RE.sub(" ", html))
        rel = page.relative_to(ROOT).as_posix()
        for m in _BARE_ID_RE.finditer(text):
            if _suppressed(allow, hits, rel):
                break
            snippet = " ".join(text[max(0, m.start() - 40): m.end() + 30].split())
            findings.append(f"{rel}: iekšējais ID tekstā {m.group(0)!r} — «{snippet}»")
    n_files = len({f.split(":", 1)[0] for f in findings})
    print(f"    kailie ID: pārbaudītas {len(pages)} blog lapas, "
          f"{len(findings)} atradumi {n_files} lapās")
    return findings


def check_sitemap(allow: list[str], hits: dict[str, int] | None = None) -> list[str]:
    sitemap = ROOT / "sitemap.xml"
    if not sitemap.exists():
        return ["sitemap.xml neeksistē"]
    locs = set()
    for m in _LOC_RE.finditer(sitemap.read_text(encoding="utf-8")):
        path = urlparse(m.group(1)).path.lstrip("/")
        locs.add(path or "index.html")
    emitted = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html")}
    # 404.html nav indeksējama; OG/preview palīglapas arī ne.
    emitted -= {"404.html"}
    # noindex lapas (atsauktas pretrunas labojuma lapa, 2026-09-30) ir kokā,
    # lai saites uz tām izšķirtos, bet sitemapā tām NAV jābūt — abos virzienos.
    noindex = {
        rel for rel in emitted
        if _NOINDEX_RE.search((ROOT / rel).read_text(encoding="utf-8", errors="ignore"))
    }
    emitted -= noindex

    problems = []
    for loc in sorted(locs & noindex):
        problems.append(f"sitemap.xml: noindex lapa sitemapā -> {loc}")
    for loc in sorted(locs - emitted - noindex):
        if _suppressed(allow, hits, loc):
            continue
        problems.append(f"sitemap.xml: <loc> uz neesošu lapu -> {loc}")
    for page in sorted(emitted - locs):
        if _suppressed(allow, hits, page):
            continue
        problems.append(f"sitemap.xml: emitēta lapa nav sitemap -> {page}")
    print(f"    sitemap {len(locs)} <loc>, kokā {len(emitted)} indeksējamas lapas"
          f" (+{len(noindex)} noindex)")
    return problems


def check_publish_gate(allow: list[str], hits: dict[str, int] | None = None) -> list[str]:
    """Publish-gate (T15): pārskatu lapas `blog/` UN analīžu lapas `analizes/`.

    Abas daļas izvērtē VIENMĒR, neatkarīgi: pārskatu daļas agrīnā atgriešanās
    (nav blog/) nedrīkst klusi izlaist analīzes.
    """
    return _check_brief_gate(allow, hits) + _check_analysis_gate(allow, hits)


def _check_analysis_gate(allow: list[str], hits: dict[str, int] | None = None) -> list[str]:
    """«Atradumi» (2026-10-19): katrai `analizes/<slug>.html` vajag
    `publish_approvals` rindu `analizes/<slug>` (`scripts/approve_publish.py`).

    Viens vārts — tikai atļauja: analīzei nav `context_notes` rindas un
    `brief_images` attēla, tātad nav ko pārbaudīt attēla zarā. Atļauja attiecas
    uz saturu (audits A1, 2026-11-03): `content/analizes/<slug>.md` hešam
    jāsakrīt ar apstiprināšanas brīdī ierakstīto.
    """
    adir = ROOT / "analizes"
    pages = (sorted(p for p in adir.glob("*.html") if p.name != "index.html")
             if adir.exists() else [])
    if not pages:
        print("    publish-gate: 0 analīžu lapas (analizes/ nav vai tukša) — nav ko pārbaudīt")
        return []
    if not DB_PATH.exists():
        return [f"publish-gate: DB {DB_PATH} neeksistē — nevar pārbaudīt = nevar deployēt"]
    try:
        from src.briefs import publish_content_hash

        db = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        # `content_sha256` kolonnas trūkums (nemigrēta DB) = OperationalError
        # šeit — vārti krīt, nevis iziet (audits A1).
        approvals = dict(db.execute(
            "SELECT subject_key, content_sha256 FROM publish_approvals"))
        current = {
            f"analizes/{p.stem}": publish_content_hash(
                db, f"analizes/{p.stem}", content_dir=CONTENT_DIR)
            for p in pages if f"analizes/{p.stem}" in approvals
        }
        db.close()
    except sqlite3.Error as e:
        return [f"publish-gate: DB kļūda ({e}) — nevar pārbaudīt = nevar deployēt"]

    problems: list[str] = []
    n_ok = 0
    n_no_approval = 0
    n_changed = 0
    n_no_hash = 0
    for page in pages:
        key = f"analizes/{page.stem}"
        rel = f"{key}.html"
        if key not in approvals:
            n_no_approval += 1
            p = (f"publish-gate: {rel} — nav publicēšanas apstiprinājuma"
                 f" (publish_approvals '{key}'); pēc korektūras:"
                 f" .venv/Scripts/python.exe scripts/approve_publish.py {key}")
        else:
            p = _content_hash_problem(rel, key, approvals[key], current.get(key))
            if p is None:
                n_ok += 1
                continue
            if approvals[key] is None:
                n_no_hash += 1
            else:
                n_changed += 1
        if _suppressed(allow, hits, p, rel):
            continue
        problems.append(p)
    print(f"    publish-gate: {len(pages)} analīžu lapas, {n_ok} apstiprinātas, "
          f"{n_no_approval} bez publicēšanas apstiprinājuma, "
          f"{n_changed} saturs mainījies, {n_no_hash} bez satura heša, "
          f"{len(problems)} bloķētas")
    return problems


def _content_hash_problem(rel: str, key: str, stored: str | None,
                          current: str | None) -> str | None:
    """Problēmas teksts, ja apstiprinājums neattiecas uz pašreizējo saturu
    (audits A1, 2026-11-03); None = saturs nav mainījies.

    NULL hešs bloķē tāpat kā mainīts saturs: apstiprinājums bez heša
    (pirms A1 vai ierakstīts ar roku) nepierāda, KURU saturu operators redzēja.
    """
    reapprove = (f" (publish_approvals '{key}'); pēc korektūras:"
                 f" .venv/Scripts/python.exe scripts/approve_publish.py {key}")
    if stored is None:
        return f"publish-gate: {rel} — apstiprinājumam nav satura heša{reapprove}"
    from src.briefs import approval_change

    if changed := approval_change(stored, current):
        missing = ", avots vairs nav atrodams" if current is None else ""
        return (f"publish-gate: {rel} — {changed} mainījies pēc apstiprināšanas"
                f"{missing}{reapprove}")
    return None


def _check_brief_gate(allow: list[str], hits: dict[str, int] | None = None) -> list[str]:
    """Publish-gate (T15, 2026-08-09): neviens deploy nedrīkst aiznest uz
    hostingu blog/<datums>.html, kuras briefs DB nav izgājis publicēšanas
    vārtus. Līdz 2026-10-26 check.sh renderēja melnrakstus kokā (render
    vingrināšana), un additīvais deploy tos tad publicēja uz mūžu — 2026-08-09
    08-09 pārskats tā nonāca live ar NVO lapas deploy, pirms vārtiem. Kopš
    2026-10-26 render pārskatu bez `publish_approvals` rindas kokā neliek
    (`src.briefs.is_brief_published`); šie vārti paliek otrā aizsardzība.

    v1 patiesības avots (heiristika, 2026-08-09): briefam jābūt
    `brief_images.approved=1` rindai — attēla apstiprinājums bija vienīgais
    mašīnlasāmais vārts, kas toreiz eksistēja. Tas noķer 2026-08-09 incidentu,
    bet ne blakusklasi: melnraksts, kuram attēls JAU ir apstiprināts, bet
    korektūra un operatora atļauja vēl nav, to izietu.

    v2 (2026-08-18, T15 atlikums): papildus prasa EKSPLICĪTU atļauju —
    `publish_approvals` rindu ar lapas slugu (`scripts/approve_publish.py`).
    Abi vārti ir UN, nevis VAI: attēls paliek atsevišķa prasība, jo tas ir par
    citu faktu (hero eksistē) nekā atļauja (šis teksts drīkst iet ārā).

    Sasaiste ar lapu iet caur SLUGU, ne datumu vien — dienas un nedēļas
    pārskatam var būt viens subjekta datums (`brief_publish_key`).

    v3 (2026-11-03, audits A1): atļauja attiecas uz SATURU. Ja pārskata
    `context_notes.content` pēc apstiprināšanas mainīts (vai rindai nav heša),
    lapa ir bloķēta, līdz operators to apstiprina vēlreiz.
    """
    blog_dir = ROOT / "blog"
    if not blog_dir.exists():
        print("    publish-gate: blog/ nav kokā — 0 lapu, nav ko pārbaudīt")
        return []
    pages = sorted(blog_dir.glob("*.html"))
    if not pages:
        return ["publish-gate: blog/ direktorija tukša — nav ko pārbaudīt"]

    if not DB_PATH.exists():
        return [f"publish-gate: DB {DB_PATH} neeksistē — nevar pārbaudīt = nevar deployēt"]
    try:
        from src.briefs import brief_publish_key, brief_subject_date, publish_approval_hash

        db = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        briefs: dict[str, int] = {}  # lapas slugs -> note_id (jaunākā rinda)
        for r in db.execute(
            "SELECT id, topic, content, created_at, note_type FROM context_notes"
            " WHERE note_type IN ('daily_brief','weekly_brief')"
            " ORDER BY created_at DESC"
        ):
            d = brief_subject_date(r["topic"], r["content"], r["created_at"])
            if not d:
                continue
            key = brief_publish_key(r["note_type"], d)
            if key not in briefs:
                briefs[key] = r["id"]  # DESC kārtojumā pirmā rinda ir jaunākā
        approved = {
            r["note_id"]
            for r in db.execute("SELECT note_id FROM brief_images WHERE approved = 1")
        }
        # Trūkstoša tabula = vārti, kas nevar krist. Nemēģinām to uzskatīt par
        # „nav apstiprinājumu": vecs DB ir jāmigrē (init_db / backfill), nevis
        # klusi jāpalaiž garām.
        # `content_sha256` trūkums (nemigrēta DB) = OperationalError → krīt.
        approvals = {
            r["subject_key"]: r["content_sha256"]
            for r in db.execute("SELECT subject_key, content_sha256 FROM publish_approvals")
        }
        # Heši tikai lapām, kurām ir apstiprinājums un DB pārskats (audits A1).
        current = {
            k: publish_approval_hash(db, k, content_dir=CONTENT_DIR)
            for k in (p.name[: -len(".html")] for p in pages)
            if k in approvals and k in briefs
        }
        db.close()
    except sqlite3.Error as e:
        return [f"publish-gate: DB kļūda ({e}) — nevar pārbaudīt = nevar deployēt"]

    problems: list[str] = []
    n_pages = 0          # saucējs = TIKAI pārskata lapas, ne viss blog/*.html
    n_ok = 0
    n_no_approval = 0
    n_no_image = 0
    n_image_unchecked = 0
    n_changed = 0
    n_no_hash = 0
    for page in pages:
        m = re.match(r"^(?:nedela-)?(\d{4}-\d{2}-\d{2})\.html$", page.name)
        if not m:
            continue  # blog.html indekss u.c. — nav brief lapa
        n_pages += 1
        key = page.name[: -len(".html")]
        date = m.group(1)
        rel = f"blog/{page.name}"
        note_id = briefs.get(key)

        # Abus vārtus IZVĒRTĒ neatkarīgi, blokē pēc prioritātes (2026-08-24).
        # Līdz tam šis bija `elif` ķēde: ja attēla vārti nostrādāja pirmie,
        # lapa nekad nesasniedza apstiprinājuma zaru un `n_no_approval` palika
        # 0 — 2026-08-23 palaidiens izdrukāja „0 bez publicēšanas
        # apstiprinājuma", kaut `publish_approvals` rindas nebija vispār.
        # Bloķēšana bija pareiza, ziņojums ne, un tieši šos skaitļus lasa
        # nākamā sesija (CLAUDE.md § Working Conventions — saucējs, kas nevar
        # nokrist). Apstiprinājuma vārti ir izvērtējami VIENMĒR (atslēga ir
        # lapas slugs, ne note_id); attēla vārti orfānam nav izvērtējami, un
        # tas ir „nepārbaudīts", nevis „izturēja".
        missing_approval = key not in approvals
        hash_problem = None
        if missing_approval:
            n_no_approval += 1
        elif note_id is not None:
            # Satura vārti ir izvērtējami tikai tad, ja ir gan apstiprinājums,
            # gan pārskats; skaita neatkarīgi no attēla vārtiem (2026-08-24).
            hash_problem = _content_hash_problem(rel, key, approvals[key], current.get(key))
            if hash_problem and approvals[key] is None:
                n_no_hash += 1
            elif hash_problem:
                n_changed += 1
        if note_id is None:
            n_image_unchecked += 1
        elif note_id not in approved:
            n_no_image += 1

        if note_id is None:
            p = f"publish-gate: {rel} — orfāns (DB nav brief ar subjekta datumu {date})"
        elif note_id not in approved:
            p = f"publish-gate: {rel} — brief #{note_id} bez approved=1 attēla"
        elif missing_approval:
            p = (f"publish-gate: {rel} — nav publicēšanas apstiprinājuma"
                 f" (publish_approvals '{key}'); pēc korektūras:"
                 f" .venv/Scripts/python.exe scripts/approve_publish.py {key}")
        elif hash_problem:
            p = hash_problem
        else:
            n_ok += 1
            continue
        if _suppressed(allow, hits, p, rel):
            continue
        problems.append(p)
    print(f"    publish-gate: {n_pages} pārskata lapas (no {len(pages)} blog/*.html), "
          f"{n_ok} apstiprinātas, "
          f"{n_no_approval} bez publicēšanas apstiprinājuma, "
          f"{n_no_image} bez approved=1 attēla, "
          f"{n_image_unchecked} attēla vārti nepārbaudīti (orfāni), "
          f"{n_changed} saturs mainījies, {n_no_hash} bez satura heša, "
          f"{len(problems)} bloķētas")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verbose", action="store_true",
                    help="pieņemts no-op — saucēji tiek drukāti vienmēr")
    ap.add_argument("--refs-only", action="store_true", help="izlaist sitemap pārbaudi")
    ap.add_argument("--publish-gate", action="store_true",
                    help="pievienot publish-gate pārbaudi (T15) pārējiem čekiem")
    ap.add_argument("--publish-gate-only", action="store_true",
                    help="palaist TIKAI publish-gate (deploy.sh preflight)")
    args = ap.parse_args()

    if not ROOT.exists():
        print(f"check_output: {ROOT} neeksistē — vispirms uzrenderē vietni", file=sys.stderr)
        return 1

    allow = load_allowlist()
    hits: dict[str, int] = {}
    gate_accounting_error = None

    if args.publish_gate_only:
        problems = check_publish_gate(allow, hits)
    else:
        problems = check_refs(allow, hits)
        problems += check_none_leaks(allow, hits)
        bare_ids = check_bare_ids(allow, hits)
        if BARE_ID_IS_FAILURE:
            problems += bare_ids
        elif bare_ids:
            print(f"check_output: BRĪDINĀJUMS — {len(bare_ids)} kailie iekšējie ID"
                  " blog lapās (izejas kodu nemaina, BARE_ID_IS_FAILURE=False)")
            for f in bare_ids:
                print(f"  {f}")
        if not args.refs_only:
            problems += check_sitemap(allow, hits)
        if args.publish_gate:
            problems += check_publish_gate(allow, hits)
        else:
            # Allowlist ir kopīgs abiem režīmiem; publish-gate šeit palaiž TIKAI
            # trāpījumu uzskaitei, citādi tā paterni katrā skrējienā izskatītos
            # miruši (2026-11-22: deploy plain režīms rādīja 2 «bez trāpījuma»,
            # kas publish-gate režīmā trāpa). Problēmas neskaita, izvadi slāpē.
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    check_publish_gate(allow, hits)
            except Exception as e:  # uzskaite nedrīkst gāzt robu pārbaudi
                gate_accounting_error = f"{type(e).__name__}: {e}"

    if problems:
        print(f"check_output: {len(problems)} robi uzbūvētajā kokā", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        if allow:
            print(
                f"\n(allowlist: {len(allow)} paterni no "
                f"{ALLOWLIST.relative_to(REPO).as_posix()})",
                file=sys.stderr,
            )
        return 1

    unused = [p for p in allow if not hits.get(p)]
    line = (f"check_output: tīrs — {len(allow)} allowlist paterni, "
            f"apslāpēti {sum(hits.values())} robi")
    # --publish-gate-only (deploy otrais izsaukums) robu paternus neredz vispār;
    # mirušos paternus nosauc deploy pirmais (plain) izsaukums.
    if gate_accounting_error:
        line += f"; mirušo paternu uzskaite nepilna (publish-gate: {gate_accounting_error})"
    elif unused and not args.publish_gate_only:
        line += f"; BEZ TRĀPĪJUMA: {', '.join(unused)}"
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
