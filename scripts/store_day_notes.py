"""Rutīnas 5.–6. solis: dienas piezīmes un spriedzes no viena JSON faila.

Aizstāj skriptu, ko orķestrators kopš 2026-11 katrā rutīnā rakstīja no jauna.
Bez `--apply` neko neraksta: pārbauda visu partiju un izdrukā saucējus.

  {"notes":    [{"topic": "Transports", "content": "Tendence (YYYY-MM-DD, …): …", "source": null, "docs": [187254]}],
   "tensions": [{"proposal": 1088, "type": "spriedze", "topic": "…", "description": "…"},
                {"source_pid": 144, "target_pid": 10, "type": "uzbrukums", "topic": "…", "doc": 187254, "description": "…"}],
   "reject":   [1089, 1090]}

Pārbaudes: kanoniska tēma, bez iekšējiem #ID, diakritika, `lint_lv_style` (tostarp ≤120 vārdi blokā), teikumi ≤30 vārdiem, pēdiņās tikai avota
vārdi (piezīmei — pret `docs` dokumentiem; ja to nav, pēdiņas saskaita kā nepārbaudītas), avota dokuments un
priekšlikums eksistē, spriedzes avots nav par vecu, neviens ieraksts failā nav divreiz. Jebkurš atradums → nekas netiek glabāts (kods 1).
Nozīmes salīdzināšana ar avotu (darbības vārda spēks, daudzums) paliek orķestratoram un otram lasītājam.
Atkārtots `--apply` jau glabātās rindas izlaiž, tāpēc pēc kļūmes to drīkst palaist vēlreiz.

Usage:
  .venv/Scripts/python.exe scripts/store_day_notes.py .scratch/notes-2026-12-22.json           # tikai pārbauda
  .venv/Scripts/python.exe scripts/store_day_notes.py .scratch/notes-2026-12-22.json --apply
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.saites_accept import accept, reject  # noqa: E402
from src.db import TENSION_MAX_SOURCE_AGE_DAYS, get_db, store_tension  # noqa: E402
from src.lv_style import lint_lv_style, long_sentences  # noqa: E402
from src.quality import validate_lv_diacritics  # noqa: E402
from src.support import unverbatim_quotes  # noqa: E402
from src.tools import store_context_note  # noqa: E402
from src.topic_map import TOPIC_GROUPS, normalize_topic  # noqa: E402

TYPES = ("atbalsts", "uzbrukums", "spriedze")
KEYS = {"notes", "tensions", "reject"}
NOTE_KEYS = {"topic", "content", "source", "docs"}
TENSION_KEYS = {"proposal", "source_pid", "target_pid", "type", "topic", "doc", "description"}


def _text_problems(text: str, topic: str) -> list[str]:
    ok, reason = validate_lv_diacritics(text)
    out = [] if ok else [f"diakritika: {reason}"]
    if normalize_topic(topic) not in TOPIC_GROUPS:
        out.append(f"tēma «{topic}» nav kanoniska (src/topic_map.py)")
    out += [f"iekšējais ID tekstā: {m}" for m in re.findall(r"#\d+", text)]
    out += [f"{i['rule']}: {i['match']} — {i['suggestion']}" for i in lint_lv_style(text)]
    out += [f"teikumā {n} vārdi (≤30): «{start}…»" for n, start in long_sentences(text)]
    if "NEEDS_REVIEW" in text:
        out.append("tekstā ir NEEDS_REVIEW")
    return out


def _resolve(db, t: dict) -> dict | None:
    """Spriedzes avots un puses; priekšlikumam tās nosaka `tension_proposals`."""
    if t.get("proposal"):
        t = dict(t)
        p = db.execute("SELECT document_id, source_pid, target_pid, status FROM tension_proposals WHERE id = ?",
                       (t["proposal"],)).fetchone()
        if p is None:
            return None
        t.update(doc=p["document_id"], source_pid=p["source_pid"], target_pid=p["target_pid"], status=p["status"])
    d = db.execute("SELECT source_url, title, content FROM documents WHERE id = ?", (t.get("doc"),)).fetchone()
    known = db.execute("SELECT COUNT(*) FROM tracked_politicians WHERE id IN (?, ?)",
                       (t.get("source_pid"), t.get("target_pid"))).fetchone()[0]
    if d is None or not d["source_url"] or known != 2:
        return None
    return {**t, "url": d["source_url"], "text": f"{d['title'] or ''} {d['content'] or ''}"}


def _stored(db, item: dict) -> bool:
    if "content" in item:
        return bool(db.execute("SELECT 1 FROM context_notes WHERE note_type = 'context' AND content = ?",
                               (item["content"],)).fetchone())
    return bool(db.execute("SELECT 1 FROM political_tensions WHERE source_pid = ? AND target_pid = ? AND description = ?",
                           (item["source_pid"], item["target_pid"], item["description"])).fetchone())


def check(db, data: dict) -> tuple[list[dict], list[str]]:
    """(spriedzes ar atrisinātu avotu, problēmas). Problēma aptur visu partiju."""
    problems = [f"nezināma atslēga «{k}» — tās saturs netiktu glabāts" for k in sorted(set(data) - KEYS)]
    for name, items, keys in (("piezīme", data.get("notes", []), NOTE_KEYS), ("spriedze", data.get("tensions", []), TENSION_KEYS)):
        problems += [f"{name} {i}: nezināma atslēga «{k}»" for i, x in enumerate(items, 1) for k in sorted(set(x) - keys)]
    for i, n in enumerate(data.get("notes", []), 1):
        if not n.get("topic") or not n.get("content"):
            problems.append(f"piezīme {i}: vajag topic un content")
            continue
        problems += [f"piezīme {i} ({n['topic']}): {p}" for p in _text_problems(n["content"], n["topic"])]
        if n.get("docs"):
            rows = db.execute(f"SELECT title, content FROM documents WHERE id IN ({','.join('?' * len(n['docs']))})",
                              n["docs"]).fetchall()
            if len(rows) != len(set(n["docs"])):
                problems.append(f"piezīme {i}: no `docs` {n['docs']} DB ir tikai {len(rows)}")
            text = " ".join(f"{r['title'] or ''} {r['content'] or ''}" for r in rows)
            problems += [f"piezīme {i}: pēdiņās nav avota vārdi: «{q}»" for q in unverbatim_quotes(n["content"], text)]
    for name, key in (("piezīme", "content"), ("spriedze", "description")):
        texts = [x.get(key) for x in data.get("notes" if key == "content" else "tensions", []) if x.get(key)]
        problems += [f"{name} failā ir divreiz: «{t[:50]}…»" for t in sorted({t for t in texts if texts.count(t) > 1})]
    for pid in data.get("reject", []):
        p = db.execute("SELECT status FROM tension_proposals WHERE id = ?", (pid,)).fetchone()
        if p is None or p["status"] not in ("pending", "rejected"):
            problems.append(f"noraidāmais priekšlikums {pid}: " + (f"jau ir «{p['status']}»" if p else "nav atrasts"))
    tensions = []
    for i, raw in enumerate(data.get("tensions", []), 1):
        if not raw.get("topic") or not raw.get("description") or raw.get("type") not in TYPES:
            problems.append(f"spriedze {i}: vajag topic, description un type no {TYPES}")
            continue
        t = _resolve(db, raw)
        if t is None:
            problems.append(f"spriedze {i}: nav priekšlikuma, dokumenta (ar saiti) vai politiķa")
            continue
        if t.get("proposal") and t["status"] != "pending" and not _stored(db, t):
            problems.append(f"spriedze {i}: priekšlikums {t['proposal']} jau ir «{t['status']}»")
        found = _text_problems(t["description"], t["topic"])
        # Tā pati robeža, ko `store_tension()` piemēro tikai pēc tam, kad piezīmes jau ir DB.
        age = db.execute("SELECT julianday('now') - MAX(julianday(published_at)) FROM documents WHERE source_url = ?",
                         (t["url"],)).fetchone()[0]
        if age is not None and age > TENSION_MAX_SOURCE_AGE_DAYS and not _stored(db, t):
            found.append(f"avots ir {age:.0f} dienas vecs (≤{TENSION_MAX_SOURCE_AGE_DAYS})")
        if "\n" in t["description"]:
            found.append("aprakstam jābūt vienā rindā")
        found += [f"pēdiņās nav avota vārdi: «{q}»" for q in unverbatim_quotes(t["description"], t["text"])]
        problems += [f"spriedze {i}: {p}" for p in found]
        tensions.append(t)
    return tensions, problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--apply", action="store_true", help="glabāt (bez tā — tikai pārbaude)")
    a = ap.parse_args(argv)
    data = json.loads(a.file.read_text(encoding="utf-8-sig"))
    notes, rejects = data.get("notes", []), data.get("reject", [])
    db = get_db()
    tensions, problems = check(db, data)
    print(f"pārbaudītas: piezīmes {len(notes)}, spriedzes {len(data.get('tensions', []))}, "
          f"noraidāmie priekšlikumi {len(rejects)}; problēmas {len(problems)}")
    for p in problems:
        print(f"  - {p}")
    unchecked = [i for i, n in enumerate(notes, 1) if "«" in (n.get("content") or "") and not n.get("docs")]
    if unchecked:
        print(f"PĒDIŅAS NEPĀRBAUDĪTAS piezīmēs {unchecked}: pieliec `docs` vai salīdzini pats")
    if problems:
        db.close()
        return 1
    if not a.apply:
        db.close()
        print("Nekas nav glabāts. Kad otrs lasītājs ir salīdzinājis tekstus ar avotiem: --apply")
        return 0
    todo_notes = [n for n in notes if not _stored(db, n)]
    todo_tensions = [t for t in tensions if not _stored(db, t)]
    done_rejects = {r[0] for r in db.execute("SELECT id FROM tension_proposals WHERE status = 'rejected'")} & set(rejects)
    db.close()
    failed, note_ids, tension_ids, rejected = [], [], [], 0
    for n in todo_notes:
        r = json.loads(store_context_note(topic=normalize_topic(n["topic"]), content=n["content"], source=n.get("source")))
        if "note_id" in r:
            note_ids.append(r["note_id"])
        else:
            failed.append(f"piezīme «{n['content'][:50]}»: {r}")
    for t in todo_tensions:
        try:
            if t.get("proposal"):
                tension_ids.append(accept(None, t["proposal"], t["topic"], t["description"], t["type"]))
            else:
                tension_ids.append(store_tension(t["source_pid"], t["target_pid"], t["topic"], t["description"],
                                                 tension_type=t["type"], source_url=t["url"]))
        except (ValueError, SystemExit) as e:
            failed.append(f"spriedze «{t['description'][:50]}»: {e}")
    for pid in [p for p in rejects if p not in done_rejects]:
        try:
            reject(None, pid)
            rejected += 1
        except SystemExit as e:
            failed.append(str(e))
    print(f"piezīmes: glabātas {len(note_ids)} {note_ids}, jau bija {len(notes) - len(todo_notes)}, iecerētas {len(notes)}")
    print(f"spriedzes: glabātas {len(tension_ids)} {tension_ids}, jau bija {len(tensions) - len(todo_tensions)}, "
          f"iecerētas {len(tensions)}")
    print(f"noraidīti priekšlikumi: {rejected}, jau bija {len(done_rejects)}, iecerēti {len(rejects)}")
    for f in failed:
        print(f"  NAV GLABĀTS: {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
