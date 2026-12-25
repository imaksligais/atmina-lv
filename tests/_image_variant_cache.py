"""Sintēžu attēlu varianti testos: katru saspiež vienreiz, tad kopē.

Katrs `generate_public_site()` testā atjauno 20 versionētos sintēžu attēlus un
taisa tiem 4 variantus. Mērīts 2026-12-22: 301 no 766 testu procesora sekundēm.

Kešs attiecas tikai uz `wiki/synthesis/images/*.png` (pēc satura), tāpēc attēlu
testi ar saviem PNG iet caur īsto kodu. Atslēgā ir arī `src/image_variants.py`
saturs: mainīts kods nekad nedabū vecu rezultātu.
"""
from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
MASTERS_DIR = _ROOT / "wiki" / "synthesis" / "images"


def _sha(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def install(cache_root: Path) -> None:
    import src.image_variants as iv
    import src.render._assets as assets

    real = iv.make_variants
    code = _sha(Path(iv.__file__))[:12]
    masters: dict[str, str] = {}

    def make_variants_cached(png_path, **kwargs):
        png = Path(png_path)
        dest = {name: iv.variant_path(png, name) for name in iv.VARIANTS}
        master = MASTERS_DIR / png.name
        if kwargs or not master.exists() or any(p.exists() for p in dest.values()):
            return real(png, **kwargs)
        key = masters.setdefault(png.name, _sha(master))
        if _sha(png) != key:
            return real(png)
        stored = cache_root / f"{code}-{key}"
        if not stored.exists():
            real(png)
            # Trīs pytest procesi reizē: aizpilda savu mapi un pārsauc.
            own = cache_root / f"{stored.name}.{os.getpid()}"
            own.mkdir(parents=True, exist_ok=True)
            for name, path in dest.items():
                shutil.copyfile(path, own / name)
            try:
                own.rename(stored)
            except OSError:  # cits process paspēja pirmais
                shutil.rmtree(own, ignore_errors=True)
            return dest
        for name, path in dest.items():
            shutil.copyfile(stored / name, path)
        return dest

    assets._make_variants = make_variants_cached
