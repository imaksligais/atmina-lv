"""Profile tab builders for the per-politician page ("Pārskats" + "Saites").

Phase 5.6 of docs/plans/archive/2026-09-05-strukturas-tirisanas-plans.md — a pure
move of the two tab-builder clusters out of ``src.render.politicians``
(former L55-57, L215-401 and L462-583). No behaviour change;
``src.render.politicians`` re-imports every name below, so the historical
paths ``from src.render.politicians import _build_parskats_data`` /
``_fetch_saites_for_profile`` / ``PARSKATS_*`` keep resolving
(tests/test_render_politicians_parskats.py, tests/test_render_saites.py).

Both builders are consumed only by ``_fetch_politician_detail``. Imports
flow from ``src.render._common`` (leaf) and ``src.db`` only — never a peer
page module, so the partial-init contract in ``src/render/__init__.py``
holds.
"""

from __future__ import annotations

import math
import re
import sqlite3
from datetime import date, timedelta
from typing import Any, Optional

from src.db import now_lv_dt
from src.render._common import (
    ASSETS_DIR,
    FALLBACK_COLOR,
    TENSION_LINK_CLASS,
    _lv_number,
    _lv_plural,
    _slugify,
    faction_alignment_data,
    party_color_map,
    vote_alignment_data,
)
from src.render._common.text import word_truncate
# Klātbūtnes reģistrācija nav balsojums (Data Contract 4b); noteikums dzīvo
# src/scope.py. Vārds paliek arī šeit vēsturiskajiem importiem (testi).
from src.scope import NOT_ATTENDANCE_SQL


# Pārskats cilnes signāla blokus regulējošās konstantes — spec
# docs/superpowers/specs/2026-05-14-profila-parskats-design.md § 5.2.
# Empīriski kalibrētas pret 2026-05-14 DB: pretrunu mediāns confirmed=1 ir
# 0.55 (12/17 ≥ 0.5); tēmu count ≥ 3 / 180d aptver 40% profilus (69 / 174).
PARSKATS_CONTRADICTION_SALIENCE_MIN = 0.5
PARSKATS_TOPIC_COUNT_MIN = 3
PARSKATS_TOPIC_WINDOW_DAYS = 180


# ── Pārskats helpers ────────────────────────────────────────────────


def _format_relative_time_lv(date_str: str, today: date) -> str:
    """Convert ``YYYY-MM-DD`` (or longer ISO string) to a Latvian relative
    time phrase: ``šodien``, ``vakar``, ``pirms N dienām``, ``pirms N
    nedēļām``, ``pirms mēneša``, ``pirms N mēnešiem``, ``pirms gada``,
    ``pirms N gadiem``.

    Returns empty string for unparseable input. Used for Pārskats Bloks A
    timestamp display.
    """
    s = (date_str or "")[:10]
    if not s or len(s) != 10:
        return ""
    try:
        d = date.fromisoformat(s)
    except ValueError:
        return ""
    days = (today - d).days
    if days < 0:
        return ""
    if days == 0:
        return "šodien"
    if days == 1:
        return "vakar"
    if days < 7:
        return f"pirms {days} dienām"
    if days < 30:
        weeks = days // 7
        if weeks == 1:
            return "pirms nedēļas"
        return f"pirms {weeks} nedēļām"
    if days < 365:
        months = days // 30
        if months == 1:
            return "pirms mēneša"
        return f"pirms {months} mēnešiem"
    years = days // 365
    if years == 1:
        return "pirms gada"
    return f"pirms {years} gadiem"


def _latest_activity_block(
    db: sqlite3.Connection,
    pid: int,
    positions: list[dict[str, Any]],
    today: date,
) -> Optional[dict[str, Any]]:
    """Compose Bloks A — pēdējā aktivitāte (jaunākā pozīcija vai sēdes diena).

    Picks whichever is newer between latest position (`positions[0]`,
    already sorted DESC by stated_at) and the most recent Saeima vote.
    Returns ``None`` if politician has no claims and no votes.

    Balsojuma gadījumā bloks ir SĒDES DIENA ar nodoto balsojumu skaitu, ne
    viena balsojuma motīvs (T14 — procedurāls balsojums izskatās pēc nostājas;
    2026-10-08). Tie paši predikāti kā Laika līnijas «Saeimas sēde» rindai:
    klātbūtnes reģistrācija nav balsojums.
    """
    pos_date = ""
    latest_pos = positions[0] if positions else None
    if latest_pos:
        pos_date = (latest_pos.get("stated_at") or "")[:10]

    vote_row = db.execute(f"""
        SELECT sv.vote_date, COUNT(*) AS n
        FROM saeima_individual_votes siv
        JOIN saeima_votes sv ON siv.vote_id = sv.id
        WHERE siv.politician_id = ? AND {NOT_ATTENDANCE_SQL}
          AND sv.vote_date IS NOT NULL
        GROUP BY sv.vote_date
        ORDER BY sv.vote_date DESC
        LIMIT 1
    """, (pid,)).fetchone()
    vote_date = ""
    if vote_row:
        vote_date = (vote_row["vote_date"] or "")[:10]

    if pos_date and (not vote_date or pos_date >= vote_date):
        return {
            "type": "position",
            "date": pos_date,
            "relative": _format_relative_time_lv(pos_date, today),
            "topic": latest_pos.get("topic") or "",
            "content": word_truncate(latest_pos.get("stance") or "", 200),
            "source_url": latest_pos.get("source_url") or "",
        }
    if vote_date:
        n = vote_row["n"]
        return {
            "type": "vote",
            "date": vote_date,
            "relative": _format_relative_time_lv(vote_date, today),
            "n": n,
            "meta": f"{n} {_lv_plural(n, 'balsojums', 'balsojumi')}",
        }
    return None


def _top_contradiction_block(
    contradictions: list[dict[str, Any]],
) -> Optional[dict[str, Any]]:
    """Compose Bloks B — ievērojamākā pretruna.

    Filters to ``confirmed=1`` rows with ``salience >= 0.5`` and picks
    the one with highest salience (ties broken by detected_at DESC).
    Returns ``None`` if no qualifying row exists.
    """
    qualifying = [
        c for c in contradictions
        if c.get("confirmed") == 1
        and c.get("salience") is not None
        and c["salience"] >= PARSKATS_CONTRADICTION_SALIENCE_MIN
    ]
    if not qualifying:
        return None
    qualifying.sort(
        key=lambda c: (c["salience"], c.get("detected_at") or ""),
        reverse=True,
    )
    top = qualifying[0]
    return {
        "id": top["id"],
        "topic": top.get("topic") or "",
        "headline": top.get("headline") or "",
        "summary": word_truncate(top.get("summary") or "", 240),
        "severity": top.get("severity") or "",
        "salience": top["salience"],
        "delta_days": top.get("delta_days"),
    }


def _dominant_topics_block(
    positions: list[dict[str, Any]],
    today: date,
) -> list[dict[str, Any]]:
    """Compose Bloks C — top 3 dominējošās tēmas pēdējos 180 dienās.

    Pure Python — operates on the already-fetched ``positions`` list (no
    extra DB roundtrip). Returns ``[]`` if no topic clears the count
    threshold.
    """
    cutoff = (today - timedelta(days=PARSKATS_TOPIC_WINDOW_DAYS)).isoformat()
    counts: dict[str, int] = {}
    for p in positions:
        s = (p.get("stated_at") or "")[:10]
        if not s or s < cutoff:
            continue
        topic = (p.get("topic") or "").strip()
        if not topic:
            continue
        counts[topic] = counts.get(topic, 0) + 1
    top = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return [
        {"topic": t, "count": n}
        for t, n in top
        if n >= PARSKATS_TOPIC_COUNT_MIN
    ][:3]


def _build_parskats_data(
    db: sqlite3.Connection,
    pid: int,
    positions: list[dict[str, Any]],
    contradictions: list[dict[str, Any]],
    today: Optional[date] = None,
    faction_alignment: dict[int, dict[str, int]] | None = None,
) -> dict[str, Any]:
    """Compose Pārskats cilne signal-block payload.

    Returns dict with optional keys ``latest_activity`` / ``top_contradiction``
    / ``dominant_topics`` / ``faction_alignment``. A key is omitted (not set to None/[]) when the
    corresponding block is below threshold, so the template renders
    ``{% if parskats_data.latest_activity %}`` conditionally without
    further null checks.

    Spec: ``docs/superpowers/specs/2026-05-14-profila-parskats-design.md``
    § 3. ``today`` parameter is injectable for tests so threshold
    boundary cases are deterministic.

    ``faction_alignment`` is the shared ``faction_alignment_data(db)`` map
    («Balso kopā ar savu frakciju») — pass it when calling in a loop
    (render_politicians computes it once); omitted, it is computed on the
    spot, the same contract as ``_vote_alignment_for``'s ``align``.
    """
    today = today or now_lv_dt().date()
    result: dict[str, Any] = {}

    activity = _latest_activity_block(db, pid, positions, today)
    if activity is not None:
        result["latest_activity"] = activity

    contradiction = _top_contradiction_block(contradictions)
    if contradiction is not None:
        result["top_contradiction"] = contradiction

    topics = _dominant_topics_block(positions, today)
    if topics:
        result["dominant_topics"] = topics

    if faction_alignment is None:
        faction_alignment = faction_alignment_data(db)
    fa = faction_alignment.get(pid)
    if fa is not None:
        # Teksts sagatavots šeit (kā ``latest_activity.meta``): «7 258», ne «7258».
        result["faction_alignment"] = {
            **fa,
            "body": f"{_lv_number(fa['agree'])} no {_lv_number(fa['total'])} "
                    f"balsojumiem {fa['convocation']}. Saeimā",
        }

    return result


# ── Saites cilnes palīgi ────────────────────────────────────────────


# Kopīgo balsojumu minimums sakritības sarakstam (profils un Saites tīkls).
# Ar 10 (vote_alignment_data noklusējums) «visretāk» galā nonāca nejauši pāri:
# ceturtdaļai pāru ir ≤18 kopīgu balsojumu (prod 2026-11-22).
VOTE_ALIGN_MIN_SHARED = 100


def _vote_pairs_for(align: dict[str, Any], pid: int) -> dict[int, tuple[int, int]]:
    """pid → (sakritīgi, kopīgi) ar katru, ar ko ir ≥ ``VOTE_ALIGN_MIN_SHARED``
    kopīgu balsojumu (tikai nodotās balsis; filtrs — ``vote_alignment_data``)."""
    return {
        (hi if lo == pid else lo): (agree, total)
        for (lo, hi), (agree, total) in align["pairs"].items()
        if pid in (lo, hi) and total >= VOTE_ALIGN_MIN_SHARED
    }


def _vote_alignment_for(
    db: sqlite3.Connection,
    pid: int,
    top_n: int = 3,
    align: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Top/bottom-N most/least aligned co-deputies by Saeima vote agreement.

    Restricted to pairs sharing >= ``VOTE_ALIGN_MIN_SHARED`` cast votes
    (filters seat-warmers and short overlaps). Returns ``(top, bottom)`` lists of dicts with
    name/slug/party/agree_pct. Empty lists when the pid has no
    qualifying co-voters.

    ``align`` is the shared ``vote_alignment_data(db)`` bundle — pass it
    when calling in a loop (render_politicians computes it once; the old
    per-pid SQL self-join here cost ~60s across 195 profiles). Omitted,
    it is computed on the spot, which keeps single-profile callers and
    tests working unchanged.

    Tikai nodotās balsis (Par/Pret/Atturas) abās savienojuma pusēs —
    klātbūtnes/reģistrācijas stāvokļi (Reģistrējies/Nebalsoja/Nereģistrējies)
    izslēgti, lai metrika mēra balsojumu sakritību, ne klātbūtni; filtrs
    dzīvo ``vote_alignment_data`` (sk. rankings.py::_vote_alignment_outliers,
    2026-06-08).
    """
    if align is None:
        align = vote_alignment_data(db)
    meta = align["meta"]
    # Partneru pid augošā secībā — tas pats tie-break, ko deva vecā SQL
    # GROUP BY secība: Python sort ir stabils, tāpēc vienādi agree_pct
    # paliek pid kārtībā un top/bottom-3 nesajaucas pēc refaktora.
    partners = sorted((o, a, t) for o, (a, t) in _vote_pairs_for(align, pid).items())
    items = []
    for other, agree, total in partners:
        p = meta.get(other)
        if p is None or p["relationship_type"] == "inactive":
            continue
        items.append({
            "pid": other,
            "name": p["name"],
            "slug": _slugify(p["name"]),
            "party": p["party"],
            "agree_pct": round(agree * 100 / total),
            "agree": agree,
            "total": total,
        })
    if not items:
        return [], []
    items.sort(key=lambda x: x["agree_pct"], reverse=True)
    top = items[:top_n]
    bottom = list(reversed(items[-top_n:])) if len(items) > top_n else []
    return top, bottom


# Balsojumu sakritības ass sākas ar 30 %: zem tā nav neviena pāra ar ≥ 100
# kopīgiem balsojumiem (prod 2026-12-24: 12 762 pāri, 31–100 %).
ALIGN_AXIS_MIN = 30
ALIGN_AXIS_TICKS = (40, 60, 80, 100)


def _axis_x(pct: float) -> float:
    return round(max(0.0, (pct - ALIGN_AXIS_MIN) / (100 - ALIGN_AXIS_MIN) * 100), 1)


def _stack_dots(people: list[dict[str, Any]]) -> None:
    """Ieliek ``y`` (px 44 px augstā rindā): punkti, kas citādi pārklātos, stāv
    viens virs otra. ``x`` ir % no ≈ 570 px. Ja brīvas vietas nav, ņem to, kur
    līdz tuvākajam punktam ir vistālāk; cik deputātu ir kopā, pasaka skaitlis."""
    placed: list[tuple[float, int]] = []
    for d in people:
        x = d["x"] * 5.7

        def room(y: int, x: float = x) -> float:
            return min(((x - px) ** 2 + (y - py) ** 2 for px, py in placed), default=99.0)
        levels = (22, 14, 30, 6, 38)
        d["y"] = next((y for y in levels if room(y) >= 60),
                      None) or max((*levels, 18, 26, 10, 34), key=room)
        placed.append((x, d["y"]))


def _vote_parties(
    votes: dict[int, tuple[int, int]],
    meta: dict[int, dict[str, Any]],
    colors: dict[str, str],
    shorts: dict[str, str],
    fulls: dict[str, str],
) -> list[dict[str, Any]]:
    """Balsojumu sakritība pa partijām: rinda = partija, punkts = deputāts.

    Partija ir pašreizējā (``tracked_politicians.party``), ne frakcija
    balsojuma brīdī — to pasaka paskaidrojums lapā. Kārtība: augstākais
    vidējais pirmais. Neaktīvos izlaiž — viņiem nav profila lapas.
    """
    groups: dict[str, list[dict[str, Any]]] = {}
    for other, (agree, total) in votes.items():
        m = meta.get(other)
        if m is None or m["relationship_type"] == "inactive":
            continue
        party = m["party"] or ""  # NULL = nezinām; «Bezpartejisks» = apstiprināts
        # floor, kā frakcijas sakritība Pārskatā: 3 341 no 3 349 nav «100 %».
        pct = agree * 100 // total
        groups.setdefault(party, []).append({
            "name": m["name"], "slug": _slugify(m["name"]),
            "pct": pct, "x": _axis_x(agree * 100 / total), "agree": agree, "total": total,
        })
    rows = []
    for party, people in groups.items():
        people.sort(key=lambda d: (-d["pct"], d["name"]))
        _stack_dots(people)
        rows.append({
            "name": fulls.get(party, party) or "Partija nav norādīta", "short": shorts.get(party, ""),
            "color": colors.get(party, FALLBACK_COLOR),
            "avg": int(sum(d["agree"] * 100 / d["total"] for d in people) / len(people)),
            "people": people,
        })
    rows.sort(key=lambda r: (-r["avg"], r["name"]))
    return rows


# Izteikumu veidu secība rindā; zīmes forma + krāsa — CSS `.pp-say-*`.
_SAY_ORDER = ("uzbrukums", "spriedze", "konflikts", "atbalsts")
_SAY_PLURAL = {
    "uzbrukums": ("uzbrukums", "uzbrukumi"),
    "spriedze": ("spriedze", "spriedzes"),
    "konflikts": ("nostāju konflikts", "nostāju konflikti"),
    "atbalsts": ("atbalsta izteikums", "atbalsta izteikumi"),
}
_SAY_LABEL = {
    "uzbrukums": "Uzbrukums", "spriedze": "Spriedze",
    "konflikts": "Nostāju konflikts", "atbalsts": "Atbalsts",
}
# Cik cilvēku rinda redzama uzreiz; pārējie aiz «Vēl N».
SAITES_VISIBLE = 12


def _say_summary(kinds: list[str]) -> str:
    """["uzbrukums", "uzbrukums"] → «2 uzbrukumi» (ekrānlasītājam)."""
    parts = []
    for k in _SAY_ORDER:
        n = kinds.count(k)
        if n:
            one, many = _SAY_PLURAL[k]
            parts.append(f"{n} {_lv_plural(n, one, many)}")
    return ", ".join(parts) or "nav atsevišķa ieraksta"


def _short_person(name: str, rel: str | None = None) -> str:
    """Uzvārds; organizācijai viss nosaukums («Valsts kontrole», ne «kontrole»)."""
    return name if rel == "organization" or not name else name.split()[-1]


def _lead_by(t: dict[str, Any]) -> str:
    """Runātāja vārds, ko likt pirms izteikuma, kas stāv zem abu vai otra vārda:
    citādi teiktais izskatās pēc cita cilvēka vārdiem. Tukšs, ja teikums pats
    nosauc darītāju pirms pirmā komata («Ekonomikas ministrs Valainis iebilst…»).
    Otra vārds skaitās tikai nominatīvā, tāpēc nelokāmos (Stepaņenko) neņem."""
    speaker = (t.get("source_name") or "").split()
    other = [w for w in (t.get("target_name") or "").split() if w[-1] in "sšae"]
    opening = re.findall(r"[\w-]+", re.split(r"[,;:—]", t.get("description") or "")[0])
    if {*speaker, *other} & set(opening):
        return ""
    return _short_person(t.get("source_name") or "", t.get("source_rel"))


def _fetch_saites_for_profile(
    db: sqlite3.Connection,
    pid: int,
    tensions: list[dict[str, Any]],
    commentary_about: list[dict[str, Any]],
    align: dict[str, Any] | None = None,
    has_votes: bool = False,
    crossings: list[Any] | None = None,
) -> dict[str, Any]:
    """Saites cilne: viena rinda uz CILVĒKU, ne uz ierakstu (2026-12-24).

    ``people`` — katrs, ar kuru ir savstarpēji izteikumi: ``mine`` (šis profils
    saka par otru) un ``theirs`` (otrs saka) ir veidu saraksti, pa vienai zīmei
    uz ierakstu; ``entries`` — visi ieraksti ar avotiem. Kārtība: jaunākais
    izteikums pirmais, ne skaits (2026-10-18 spec, 8. lēmums: bez rangiem).
    Rindas ``id`` = ``saites-<pid>`` ir tas pats mērķis, uz ko ved saites.html.
    Tam pašam pārim blakus stāv fakti: balsojumu sakritība un kopīgās vietas.

    ``has_votes``: vārti ir balsojumu esamība, ne profile_kind — deputāts ar
    lomu «… parlamentārais sekretārs» ir ``minister`` (2026-10-07).
    """
    votes: dict[int, tuple[int, int]] = {}
    meta: dict[int, dict[str, Any]] = {}
    if has_votes:
        align = align or vote_alignment_data(db)
        meta = align["meta"]
        votes = _vote_pairs_for(align, pid)

    # «Kur ceļi krustojas» (Saites v2, 2. posms): vietas no build_places —
    # (Place, savs Member, [(otrs Member, teksts)]).
    crossing_rows: list[dict[str, Any]] = []
    shared_by_other: dict[int, list[dict[str, str]]] = {}
    for place, me, together in crossings or []:
        if not together:
            continue
        crossing_rows.append({
            "slug": place.slug, "name": place.name, "kind": place.kind,
            "role": me.role, "when": me.when,
            "others": [o.name for o, _ in together[:3]],
            "others_more": max(0, len(together) - 3),
        })
        for o, _ in together:
            shared_by_other.setdefault(o.pid, []).append({"slug": place.slug, "name": place.name})

    colors = party_color_map(db)
    # Profilā partija var stāvēt arī kā saīsinājums (MMN, JKP).
    names = db.execute("SELECT name, short_name FROM parties").fetchall() \
        if _table_exists(db, "parties") else []
    shorts = {k: r[1] for r in names if r[1] for k in (r[0], r[1])}
    fulls = {r[1]: r[0] for r in names if r[1]}

    by_other: dict[int, dict[str, Any]] = {}
    for t in tensions:  # jaunākais pirmais
        mine = t.get("source_pid") == pid
        side = "target" if mine else "source"
        other = t.get(f"{side}_pid")
        if other is None or other == pid:
            continue
        name = t.get(f"{side}_name") or ""
        party = t.get(f"{side}_party") or ""
        kind = TENSION_LINK_CLASS.get((t.get("tension_type") or "").lower(), "spriedze")
        p = by_other.setdefault(other, {
            "pid": other, "name": name, "slug": _slugify(name),
            "surname": _short_person(name, t.get(f"{side}_rel")),
            "party": party, "party_short": shorts.get(party, party),
            "party_color": colors.get(party, FALLBACK_COLOR),
            "has_photo": (ASSETS_DIR / "photos" / f"{_slugify(name)}.jpg").exists(),
            "last": t.get("day") or t.get("created_at") or "",
            "mine": [], "theirs": [], "entries": [],
            "places": shared_by_other.get(other, []),
            "votes": None,
        })
        # Nostāju konflikts apraksta ABU teikto — zīme abās pusēs (Astra, 2026-12-24).
        both = kind == "konflikts"
        if mine or both:
            p["mine"].append(kind)
        if not mine or both:
            p["theirs"].append(kind)
        p["entries"].append({
            "mine": mine, "both": both, "kind": kind, "label": _SAY_LABEL[kind],
            "day": t.get("day") or t.get("created_at") or "",
            "topic": t.get("topic"), "description": t.get("description") or "",
            "source_url": t.get("source_url"),
            "target_url": t.get("target_url") if t.get("target_url") != t.get("source_url") else None,
            "lead_by": _lead_by(t),
        })
    people = list(by_other.values())
    for p in people:
        for key in ("mine", "theirs"):
            p[key].sort(key=_SAY_ORDER.index)
            p[f"{key}_text"] = _say_summary(p[key])
        if p["pid"] in votes:
            agree, total = votes[p["pid"]]
            p["votes"] = {"pct": agree * 100 // total, "agree": agree, "total": total}
        p["lead_by"] = p["entries"][0]["lead_by"]

    return {
        "people": people,
        "visible": SAITES_VISIBLE,
        "said": sum(len(p["mine"]) for p in people),
        "heard": sum(len(p["theirs"]) for p in people),
        "kinds": [
            {"key": k, "label": _SAY_LABEL[k]} for k in _SAY_ORDER
            if any(k in p["mine"] or k in p["theirs"] for p in people)
        ],
        "commentary_about": commentary_about,
        "vote_parties": _vote_parties(votes, meta, colors, shorts, fulls),
        "axis": [{"value": v, "x": _axis_x(v)} for v in ALIGN_AXIS_TICKS],
        "crossings": crossing_rows,
    }


# ── Profila galvene: skaitļu josla + mēnešu aktivitātes grafiks ─────
# Plāns docs/plans/archive/2026-10-07-profilu-dizains.md, B uzd. 3. un 5. punkts.

_LV_MONTHS = (
    "janvāris", "februāris", "marts", "aprīlis", "maijs", "jūnijs",
    "jūlijs", "augusts", "septembris", "oktobris", "novembris", "decembris",
)
_LV_MONTHS_SHORT = (
    "janv.", "febr.", "marts", "apr.", "maijs", "jūn.",
    "jūl.", "aug.", "sept.", "okt.", "nov.", "dec.",
)

# Grafika sērijas (atslēga, leģendas nosaukums). Balsojumi apzināti NAV —
# simtiem mēnesī tie sabojā mērogu, un balsojums nav paša aktivitāte tādā
# pašā nozīmē (T14). Visi trīs avoti ir LV datuma kolonnas; UTC kolonnas
# (document_politicians.created_at) šeit nedrīkst nonākt (T17).
CHART_SERIES: tuple[tuple[str, str], ...] = (
    ("pos", "Pozīcijas"),
    ("speech", "Uzstāšanās debatēs"),
    ("q", "Jautājumi un pieprasījumi"),
)
CHART_MONTHS = 12
_CHART_GROUP_W = 30.0   # viewBox vienības uz mēnesi (12 × 30 = 360)
# Stabiņa platums pēc sēriju skaita: tukšas sērijas nerāda (2026-12-24).
_CHART_BAR_W = {1: 14.0, 2: 10.0, 3: 7.0}
_CHART_BAR_GAP = 1.5


def _table_exists(db: sqlite3.Connection, name: str) -> bool:
    return db.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone() is not None


def _nice_ceiling(v: int) -> tuple[int, int]:
    """Mazākais «apaļais» griestu skaitlis ≥ v un tā solis (≤ 4 iedaļas)."""
    if v <= 0:
        return 0, 1
    for exp in range(7):
        for base in (1, 2, 5):
            step = base * 10 ** exp
            if math.ceil(v / step) <= 4:
                return math.ceil(v / step) * step, step
    return v, v


def _monthly_activity(
    db: sqlite3.Connection, pid: int, today: Optional[date] = None,
) -> dict[str, Any]:
    """Pēdējo 12 mēnešu (ieskaitot tekošo) aktivitāte pa sērijām.

    Pozīcijas — ``claims.stated_at`` (claim_type='position'); uzstāšanās —
    ``saeima_debate_speeches.session_date``; iesniegtie jautājumi —
    ``saeima_questions.submitted_date`` (role='submitter', katrs jautājums
    vienreiz). Atgriež arī SVG ģeometriju (viewBox 360 × 100), lai Jinja
    tikai izvada skaitļus.
    """
    today = today or now_lv_dt().date()
    months: list[tuple[int, int]] = []
    y, m = today.year, today.month
    for _ in range(CHART_MONTHS):
        months.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    months.reverse()
    start = f"{months[0][0]:04d}-{months[0][1]:02d}-01"

    counts: dict[str, dict[str, int]] = {k: {} for k, _ in CHART_SERIES}
    sources: list[tuple[str, str]] = [("pos", """
        SELECT SUBSTR(stated_at, 1, 7) ym, COUNT(*) n FROM claims
        WHERE opponent_id = ? AND claim_type = 'position' AND stated_at >= ?
        GROUP BY ym
    """)]
    if _table_exists(db, "saeima_debate_speeches"):
        sources.append(("speech", """
            SELECT SUBSTR(session_date, 1, 7) ym, COUNT(*) n FROM saeima_debate_speeches
            WHERE politician_id = ? AND session_date >= ?
            GROUP BY ym
        """))
    if _table_exists(db, "saeima_questions") and _table_exists(db, "saeima_question_politicians"):
        sources.append(("q", """
            SELECT SUBSTR(q.submitted_date, 1, 7) ym, COUNT(*) n FROM saeima_questions q
            WHERE q.id IN (SELECT question_id FROM saeima_question_politicians
                           WHERE politician_id = ? AND role = 'submitter')
              AND q.submitted_date >= ?
            GROUP BY ym
        """))
    for key, sql in sources:
        for r in db.execute(sql, (pid, start)).fetchall():
            counts[key][r[0]] = r[1]

    peak = max((n for c in counts.values() for n in c.values()), default=0)
    ceiling, step = _nice_ceiling(peak)
    # Tikai sērijas, kurās 12 mēnešos kaut kas ir: ministram bez mandāta leģenda
    # agrāk solīja debates un jautājumus, kuru nav.
    series = [(k, label) for k, label in CHART_SERIES if counts[k]]
    n_bars = max(1, len(series))
    bar_w = _CHART_BAR_W[n_bars]
    out_months: list[dict[str, Any]] = []
    total = 0
    for i, (yy, mm) in enumerate(months):
        ym = f"{yy:04d}-{mm:02d}"
        vals = [counts[k].get(ym, 0) for k, _ in series]
        total += sum(vals)
        x0 = i * _CHART_GROUP_W + (
            _CHART_GROUP_W - n_bars * bar_w - (n_bars - 1) * _CHART_BAR_GAP) / 2
        bars = []
        for j, ((key, _label), v) in enumerate(zip(series, vals, strict=True)):
            if not v:
                continue
            h = round(v / ceiling * 100, 2)
            bars.append({"key": key, "x": round(x0 + j * (bar_w + _CHART_BAR_GAP), 2),
                         "y": round(100 - h, 2), "h": h})
        full = f"{yy}. gada {_LV_MONTHS[mm - 1]}"
        out_months.append({
            "ym": ym,
            "label": _LV_MONTHS_SHORT[mm - 1],
            "full": full,
            "counts": vals,
            "x": i * _CHART_GROUP_W,
            "bars": bars,
            "title": full + ": " + ", ".join(
                f"{label.lower()} {v}" for (_k, label), v in zip(series, vals, strict=True)
            ),
        })
    ticks = [{"value": v, "pct": round(v / ceiling * 100, 2)}
             for v in range(0, ceiling + 1, step)] if ceiling else []
    return {
        "months": out_months,
        "series": [{"key": k, "label": label} for k, label in series],
        "ticks": ticks,
        "total": total,
        "group_w": _CHART_GROUP_W,
        "bar_w": bar_w,
        "first_label": out_months[0]["full"],
        "last_label": out_months[-1]["full"],
    }


# Skaitļu joslas flīzes: (atslēga, vienskaitlis, daudzskaitlis, paskaidrojums,
# cilne, uz kuru flīze ved). Paskaidrojums — virkne vai (vsk., dsk.) pāris.
_STAT_DEFS: dict[str, tuple[str, str, str | tuple[str, str], str]] = {
    "pozicijas": ("Pozīcija", "Pozīcijas", "No ziņām un X ierakstiem", "pozicijas"),
    "balsojumi": ("Balsojums", "Balsojumi", "Saeimas sēdēs", "saeima"),
    "pretrunas": ("Pretruna", "Pretrunas", ("Apstiprināta", "Apstiprinātas"), "pretrunas"),
    "dokumenti": ("Dokuments", "Dokumenti", "Ziņās un X ierakstos", "publikacijas"),
    "x": ("X ieraksts", "X ieraksti", "Savā kontā", "publikacijas"),
    "komentari": ("Komentārs", "Komentāri", "Par citiem politiķiem", "komentari-by"),
    "saites": ("Saite", "Saites", "Ar citām personām", "saites"),
}

# Kuras flīzes kurai profila grupai (līdz 4; nulles nerāda).
_STAT_ORDER: dict[str, tuple[str, ...]] = {
    "journalist": ("x", "komentari", "dokumenti", "pretrunas"),
    "analyst": ("x", "komentari", "dokumenti", "pretrunas"),
    "organization": ("dokumenti", "pozicijas", "x", "saites"),
}
_STAT_ORDER_DEFAULT = ("pozicijas", "balsojumi", "pretrunas", "dokumenti")


def _profile_stat_tiles(
    kind: str, counts: dict[str, int], tab_set: list[str],
) -> list[dict[str, Any]]:
    """Skaitļu joslas flīzes profila grupai. Nulles izmet; tukšs saraksts =
    «Vēl nav datu» stāvoklis templotē. Flīze ved uz cilni tikai tad, ja tā
    cilne lapā ir."""
    tiles = []
    for key in _STAT_ORDER.get(kind, _STAT_ORDER_DEFAULT):
        n = int(counts.get(key) or 0)
        if n <= 0:
            continue
        sing, plur, sub, tab = _STAT_DEFS[key]
        one = n % 10 == 1 and n % 100 != 11
        if isinstance(sub, tuple):
            sub = sub[0] if one else sub[1]
        if key == "dokumenti" and tab not in tab_set:
            tab = "pozicijas"  # politiķiem ziņas + X ir zem Pozīcijām
        tiles.append({
            "key": key,
            "value": _lv_number(n, 0),
            "label": sing if one else plur,
            "sub": sub,
            "tab": tab if tab in tab_set else None,
        })
    return tiles
