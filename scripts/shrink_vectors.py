"""Vienreizējs: datubāzes samazināšana 3,3 → ~1,7 GB (operatora «jā» 2026-12-10).

Ko dara vienā transakcijā:
1. `claim_vectors` uzbūvē no jauna bez balsojumu (`saeima_vote`) un bāreņu vektoriem;
2. `document_vectors` nomet (neviens to nelasa; kods vairs neraksta).
Pēc tam `VACUUM`. `DELETE` šeit nepalīdz: vec0 tabula vietu neatbrīvo, tāpēc pārbūve.

Neaiztiek nevienu citu tabulu (arī `document_chunks` un `logs`).

    .venv/Scripts/python.exe scripts/shrink_vectors.py --copy .scratch/shrink/copy.db   # mēģinājums
    .venv/Scripts/python.exe scripts/shrink_vectors.py --live                            # dzīvā DB

`--live` prasa šodienas pārbaudītu ārējo kopiju (`scripts/backup_db.py --force`) un
ekskluzīvu slēdzi: ja DB ir atvērta citā procesā, skripts apstājas un neko nemaina.
Atjaunošana: `data/rollback/2026-12/rollback_shrink_vectors_2026-12-10.sql`.
"""

from __future__ import annotations

import argparse
import hashlib
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sqlite_vec  # noqa: E402

from src.db import PRODUCTION_DB_PATH, log_action, today_lv  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

GB = 2**30
KEEP_SQL = """SELECT v.claim_id, v.embedding FROM claim_vectors v
              JOIN claims c ON c.id = v.claim_id
              WHERE c.claim_type <> 'saeima_vote' ORDER BY v.claim_id"""


def _open(path: Path, *, exclusive: bool) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=5, isolation_level=None)
    con.enable_load_extension(True)
    sqlite_vec.load(con)
    con.enable_load_extension(False)
    if exclusive:
        # Neviens cits nedrīkst turēt DB vaļā ne pārbūves, ne VACUUM laikā.
        con.execute("PRAGMA locking_mode=EXCLUSIVE")
        con.execute("BEGIN EXCLUSIVE")
        con.execute("COMMIT")
    return con


def _digest(rows: list[tuple[int, bytes]]) -> str:
    h = hashlib.sha256()
    for claim_id, emb in rows:
        h.update(str(claim_id).encode() + b":" + bytes(emb))
    return h.hexdigest()


def _other_tables(con: sqlite3.Connection) -> dict[str, int]:
    """Rindu skaits katrā tabulā, izņemot pašas vektoru tabulas."""
    names = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'claim_vectors%' "
        "AND name NOT LIKE 'document_vectors%' AND name NOT LIKE 'sqlite_%'")]
    return {n: con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in names}


def _knn(con: sqlite3.Connection, n: int) -> tuple[float, list]:
    """`search_similar_claims` vaicājums ar `n` pozīcijām, izkliedētām pa visu korpusu."""
    ids = [r[0] for r in con.execute(
        "SELECT c.id FROM claims c WHERE c.claim_type='position' "
        "AND c.id IN (SELECT rowid FROM claim_vectors_rowids) ORDER BY c.id")]
    step = max(1, len(ids) // n)
    out, t0 = [], time.perf_counter()
    for cid in ids[::step][:n]:
        pid, emb = con.execute(
            "SELECT c.opponent_id, v.embedding FROM claims c JOIN claim_vectors v "
            "ON v.claim_id=c.id WHERE c.id=?", (cid,)).fetchone()
        out.append((cid, pid, sorted((d, i) for i, d in con.execute(
            "SELECT claim_id, distance FROM claim_vectors WHERE embedding MATCH ? AND k=10 "
            "AND claim_id IN (SELECT id FROM claims WHERE opponent_id=? AND claim_type='position' "
            "AND (speaker_id IS NULL OR speaker_id=opponent_id)) ORDER BY distance",
            (emb, pid)))))
    return (time.perf_counter() - t0) * 1000 / max(1, len(out)), out


def shrink(path: Path, *, exclusive: bool, knn_n: int) -> dict:
    size0 = path.stat().st_size
    con = _open(path, exclusive=exclusive)
    total = con.execute("SELECT COUNT(*) FROM claim_vectors_rowids").fetchone()[0]
    votes = con.execute("SELECT COUNT(*) FROM claim_vectors_rowids r JOIN claims c ON c.id=r.rowid "
                        "WHERE c.claim_type='saeima_vote'").fetchone()[0]
    orphans = con.execute("SELECT COUNT(*) FROM claim_vectors_rowids "
                          "WHERE rowid NOT IN (SELECT id FROM claims)").fetchone()[0]
    keep = con.execute(KEEP_SQL).fetchall()
    print(f"claim_vectors: {total} = patur {len(keep)} + balsojumi {votes} + bāreņi {orphans}", flush=True)
    if total != len(keep) + votes + orphans or not keep:
        raise SystemExit("STOP: saskaitāmie nesakrīt — nekas nav mainīts")
    digest, tables = _digest(keep), _other_tables(con)
    ms0, knn0 = _knn(con, knn_n) if knn_n else (0.0, [])
    if knn_n:
        print(f"meklēšana pirms: {ms0:.0f} ms, {len(knn0)} vaicājumi, "
              f"{len({p for _, p, _ in knn0})} politiķi", flush=True)
    ddl = con.execute("SELECT sql FROM sqlite_master WHERE name='claim_vectors'").fetchone()[0]

    t0 = time.perf_counter()
    con.execute("BEGIN IMMEDIATE")
    try:
        con.execute("DROP TABLE claim_vectors")
        con.execute(ddl)
        con.executemany("INSERT INTO claim_vectors(claim_id, embedding) VALUES (?, ?)", keep)
        con.execute("DROP TABLE IF EXISTS document_vectors")
        if _digest(con.execute(KEEP_SQL).fetchall()) != digest:
            raise RuntimeError("paturētie vektori pēc pārbūves atšķiras")
        if _other_tables(con) != tables:
            raise RuntimeError("mainījies rindu skaits citā tabulā")
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("VACUUM")
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    secs = time.perf_counter() - t0

    ms1, knn1 = _knn(con, knn_n) if knn_n else (0.0, [])
    integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    same = _digest(con.execute(KEEP_SQL).fetchall()) == digest and _other_tables(con) == tables
    con.close()
    res = {"size_before": size0, "size_after": path.stat().st_size, "kept": len(keep),
           "removed_vote_vectors": votes, "removed_orphans": orphans, "seconds": round(secs, 1),
           "integrity": integrity, "data_identical": same, "tables_checked": len(tables),
           "knn_queries": len(knn1), "knn_identical": sum(a == b for a, b in zip(knn0, knn1, strict=True))}
    print(f"{size0 / GB:.2f} → {res['size_after'] / GB:.2f} GB, {secs:.0f} s; integrity_check: {integrity}; "
          f"paturētie vektori un {len(tables)} citu tabulu rindu skaits nemainīgi: {same}")
    if knn_n:
        print(f"meklēšana pēc: {ms1:.0f} ms; atbildes identiskas {res['knn_identical']}/{len(knn1)}")
    if integrity != "ok" or not same or res["knn_identical"] != len(knn1):
        raise SystemExit("KĻŪDA: pārbaude pēc pārbūves neizgāja — sk. rollback failu")
    return res


def _require_backup_today() -> None:
    con = sqlite3.connect(f"file:{Path(PRODUCTION_DB_PATH).as_posix()}?mode=ro", uri=True)
    row = con.execute("SELECT timestamp FROM logs WHERE action='db_backup' AND status='success' "
                      "ORDER BY id DESC LIMIT 1").fetchone()
    newest = con.execute("SELECT MAX(id), MAX(timestamp) FROM logs WHERE action <> 'db_backup'").fetchone()
    con.close()
    if not row or row[0][:10] != str(today_lv()) or (newest[1] and newest[1] > row[0]):
        raise SystemExit(f"STOP: pēdējā ārējā kopija {row and row[0]}, pēdējā cita darbība {newest[1]} — "
                         "palaid scripts/backup_db.py --force")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--copy", type=Path, help="nokopē dzīvo DB uz šo ceļu un strādā tikai ar kopiju")
    g.add_argument("--live", action="store_true", help="pārbūvē dzīvo DB")
    ap.add_argument("--knn", type=int, default=300, help="cik meklēšanas vaicājumu salīdzināt uz kopijas")
    args = ap.parse_args()
    if args.live:
        _require_backup_today()
        res = shrink(Path(PRODUCTION_DB_PATH), exclusive=True, knn_n=10)
        log_action("shrink_vectors", status="success", details=res)
        return 0
    args.copy.parent.mkdir(parents=True, exist_ok=True)
    if args.copy.exists():
        raise SystemExit(f"STOP: {args.copy} jau eksistē")
    src = sqlite3.connect(f"file:{Path(PRODUCTION_DB_PATH).as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(args.copy)
    src.backup(dst)
    dst.close()
    src.close()
    shrink(args.copy, exclusive=True, knn_n=args.knn)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
