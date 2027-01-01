#!/usr/bin/env python
"""Mēneša kārtošana: veci `.scratch` darba faili uz auksto arhīvu citā diskā.

    .venv/Scripts/python.exe scripts/archive_scratch.py            # tikai parāda
    .venv/Scripts/python.exe scripts/archive_scratch.py --apply    # pārvieto

Pārvieto `.scratch` ierakstus, kuros par `--days` (14) vecāks ir viss: gan failu datumi, gan laiks,
kad tie te nonākuši. Mērķis ir `D:/atmina-archive/scratch-<GGGG-MM>/<nosaukums>` (mēnesis = jaunākais
fails). Paliek rutīnas mapes un viss, ko nosauc dzīvs fails vai atmiņa. Avotu dzēš tikai tad, kad katra
faila SHA-256 arhīvā sakrīt un avots pa to laiku nav mainījies; saraksts ir `MANIFEST.sha256` turpat.
Saitēm (junction, symlink) neseko un tās nekopē.
Ko var uztaisīt no jauna (priekšskatījumi, DB kopijas), reizi nedēļā dzēš `clean_scratch.py`.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.rotate_migrations import LIVE  # noqa: E402

SCRATCH = ROOT / ".scratch"
ARCHIVE = Path("D:/atmina-archive")
MEMORY = Path.home() / ".claude" / "projects" / "E--atmina" / "memory"
KEEP = {"drafts", "backup_tmp", "stance-check", "check-tests"}  # raksta rutīna un testi
_REF = re.compile(r"\.scratch[\\/]+([^\s\\/`'\"),;:\]»«|]+)")


def long(path: Path) -> str:
    """Windows: bez šī priedēkļa ceļš virs 260 zīmēm nav ne lasāms, ne dzēšams."""
    return "\\\\?\\" + str(Path(path).resolve()) if os.name == "nt" else str(path)


def live_names() -> set[str]:
    """`.scratch` ieraksti, ko nosauc kods, prompti, dzīvie dokumenti vai atmiņa."""
    out = subprocess.run(["git", "ls-files", "-z", "--", *LIVE, "docs/drafts", "scripts/oneoff-content"],
                         cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")
    files = [ROOT / f for f in out.split("\0") if f] + list(MEMORY.glob("*.md"))
    return {m.rstrip(".*") for f in files if f.is_file()
            for m in _REF.findall(f.read_text(encoding="utf-8", errors="ignore"))}


def files_in(path: str) -> list[str]:
    """Visi faili zem mapes; saites izlaiž."""
    found, stack = [], [path]
    while stack:
        with os.scandir(stack.pop()) as it:
            for e in it:
                if e.is_symlink() or e.is_junction():
                    continue
                (stack if e.is_dir(follow_symlinks=False) else found).append(e.path)
    return found


def state(path: str) -> tuple[int, int, int]:
    """(izmērs, mainīts, radīts). Radīšanas laiks ir tikai Windows; citur 0."""
    st = os.stat(path)
    return st.st_size, st.st_mtime_ns, getattr(st, "st_birthtime_ns", 0)


def snapshot(entry: Path) -> dict[str, tuple[int, int, int]]:
    base = long(entry)
    return {path: state(path) for path in (files_in(base) if entry.is_dir() else [base])}


def sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def copy_verified(src: str, dst: str) -> str:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    digest = sha256(src)
    if sha256(dst) != digest:
        raise OSError(f"kopija nesakrīt: {dst}")
    return digest


def remove(path: str) -> None:
    os.chmod(path, stat.S_IRWXU)  # «tikai lasāmu» failu (piem., git objektu) Windows citādi nedzēš
    os.unlink(path)


def prune(path: str) -> None:
    """Tukšās mapes un saites prom. Ja mapē ir fails, `rmdir` atsakās, un tas paliek."""
    with os.scandir(path) as it:
        entries = list(it)
    for e in entries:
        if e.is_symlink() or e.is_junction():
            os.unlink(e.path)
        elif e.is_dir(follow_symlinks=False):
            prune(e.path)
    os.chmod(path, stat.S_IRWXU)
    os.rmdir(path)


def discard(part: Path) -> None:
    """Nepabeigta kopija prom; kamēr tā ir, avots ir vesels."""
    if part.is_dir():
        for f in files_in(long(part)):
            remove(f)
        prune(long(part))
    elif part.exists():
        remove(long(part))


def move(entry: Path, before: dict[str, tuple[int, int, int]], target: Path, part: Path) -> None:
    """Nokopē malā (`part`), pārbauda katru failu, ieliek arhīvā un tad dzēš tikai pārbaudītos."""
    base = long(entry)
    discard(part)
    try:
        part.mkdir(parents=True) if entry.is_dir() else part.parent.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(8) as pool:
            digests = list(pool.map(lambda f: copy_verified(f, long(part) + f[len(base):]), before))
        if snapshot(entry) != before:
            raise OSError("saturs mainījās kopēšanas laikā; paliek, kur bija")
        target.parent.mkdir(parents=True, exist_ok=True)
        os.rename(long(part), long(target))
    except BaseException:
        discard(part)
        raise
    with open(target.parent / "MANIFEST.sha256", "a", encoding="utf-8", newline="\n") as m:
        for src, digest in zip(before, digests, strict=True):
            m.write(f"{digest}  {target.name}{src[len(base):]}\n".replace("\\", "/"))
    for f, was in before.items():
        if state(f) != was:
            raise OSError(f"arhīvā ir, bet avots tikko mainījās un paliek: {f}")
        remove(f)
    if entry.is_dir():
        prune(base)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    ap.add_argument("--apply", action="store_true", help="pārvietot (citādi tikai parāda)")
    ap.add_argument("--days", type=float, default=14, help="pārvietot vecākus par tik dienām")
    ap.add_argument("--to", type=Path, default=ARCHIVE, help="aukstā arhīva mape")
    args = ap.parse_args(argv)

    keep, cutoff = KEEP | live_names(), time.time() - args.days * 86400
    moved = stays = size = count = 0
    failed = []
    for entry in sorted(SCRATCH.iterdir()):
        if entry.is_symlink() or entry.is_junction():
            stays += 1
            continue
        before, st = snapshot(entry), entry.stat()
        newest = max((m for _, m, _ in before.values()), default=st.st_mtime_ns) / 1e9
        # Šodien nokopētas mapes failiem datumi var būt veci, tāpēc skatās arī, kad tie te radīti.
        made = max([c for *_, c in before.values()] + [getattr(st, "st_birthtime_ns", 0)]) / 1e9
        if entry.name in keep or max(newest, made) > cutoff:
            stays += 1
            continue
        target = args.to / time.strftime("scratch-%Y-%m", time.localtime(newest)) / entry.name
        while target.exists():
            target = target.with_name(target.name + "-2")
        if args.apply:
            try:
                move(entry, before, target, args.to / ".nepabeigts" / entry.name)
            except OSError as e:
                failed.append(f"{entry.name}: {e}")
                continue
        moved, size, count = moved + 1, size + sum(n for n, *_ in before.values()), count + len(before)
    with suppress(OSError):
        (args.to / ".nepabeigts").rmdir()
    print(f"{'Pārvietoti' if args.apply else 'Pārvietotu'} {moved} ieraksti ({count} faili, {size / 1e9:.2f} GB) uz "
          f"{args.to}; paliek {stays}, neizdevās {len(failed)}."
          + ("" if args.apply else " Nekas nav pārvietots; pārvieto ar --apply."))
    for line in failed:
        print("NEIZDEVĀS", line)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
