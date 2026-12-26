"""Raksta galva (analīzes, atradumi, sintēzes): ievads un vāks blakus virsrakstam.

Vāka PNG ar datu grafiku nes savu logo un virsrakstu, jo to rāda arī sākumlapā
un sociālajos tīklos. Rakstā virsraksts jau stāv virs tā, tāpēc lapai izgriež
tikai datus: frontmatter ``cover.crop`` / ``cover.crop_mob`` (oriģinālā PNG px).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

from PIL import Image

from src.image_variants import variant_filename

# fill = attēls aizpilda kolonnu blakus tekstam (malas drīkst apgriezt); tēmu pārim
# crop attiecas tikai uz tumšo attēlu (tur ir drukas rāmis);
# side = datu grafiks blakus tekstam, neapgriezts; wide = datu grafiks zem ievada.
LAYOUTS = ("fill", "side", "wide")
LEAD_MAX = 200
_KEYS = {"layout", "crop", "crop_mob", "note", "image"}


def keep_units(text: str) -> str:
    """Skaitlis un tā vienība paliek vienā rindā («50 000 €», «5,04 milj. €»)."""
    return re.sub(r"(?<=\d) (?=\d{3}\b|[%€]|milj\.)|(?<=milj\.) (?=€)", "\u00a0", text)


def parse_cover(name: str, fm: dict[str, Any]) -> dict[str, Any]:
    """Frontmatter ``lead`` + ``cover`` → {lead, layout, crop, crop_mob, note, image}."""
    raw = fm.get("cover") or {}
    if not isinstance(raw, dict) or set(raw) - _KEYS:
        raise ValueError(f"{name}: cover drīkst saturēt tikai {sorted(_KEYS)}")
    layout = raw.get("layout", "fill")
    if layout not in LAYOUTS:
        raise ValueError(f"{name}: cover.layout {layout!r} nav {LAYOUTS}")
    for key in ("crop", "crop_mob"):
        box = raw.get(key)
        if box is not None and not (
            isinstance(box, list) and len(box) == 4 and all(isinstance(v, int) for v in box)
            and 0 <= box[0] < box[2] and 0 <= box[1] < box[3]
        ):
            raise ValueError(f"{name}: cover.{key} jābūt [x1, y1, x2, y2] pikseļos")
    if layout != "fill" and not raw.get("crop"):
        raise ValueError(f"{name}: cover.layout {layout} prasa cover.crop (citādi lapā ir divi virsraksti)")
    lead = str(fm.get("lead") or "").strip()
    if len(lead) > LEAD_MAX:
        raise ValueError(f"{name}: lead ir {len(lead)} zīmes, atļauts {LEAD_MAX}")
    lead = lead or str(fm.get("description") or "").strip()
    return {"lead": lead, "layout": layout, "crop": raw.get("crop"), "crop_mob": raw.get("crop_mob"),
            "note": str(raw.get("note") or ""), "image": raw.get("image")}


def _crop(src: Path, box: list[int], dest: Path) -> tuple[int, int]:
    with Image.open(src) as img:
        if box[2] > img.width or box[3] > img.height:
            raise ValueError(f"{src.name}: izgriezums {box} ir ārpus attēla {img.size}")
        img.convert("RGB").crop(tuple(box)).save(dest, "WEBP", quality=90)
    return box[2] - box[0], box[3] - box[1]


def cover_context(
    cover: dict[str, Any] | None, image: str, image_light: str | None, img_dir: Path, url: str,
) -> dict[str, Any]:
    """Veidnes lauki attēlam: src, izmēri, telefona avots. Raksta ``<stem>-lapa*.webp`` mapē ``img_dir``."""
    cover = cover or {}
    light = {"light_src": f"{url}/{variant_filename(image_light, 'hero')}"} if image_light else {}
    layout = cover.get("layout", "fill")
    ctx: dict[str, Any] = {"layout": layout, "note": cover.get("note", ""), **light}
    source = cover.get("image") or image
    if source != image and not (img_dir / source).exists():
        print(f"[vāki] {source}: nav faila mapē {img_dir}, rāda {image}", file=sys.stderr)
        source = image
    stem = source.rsplit(".", 1)[0]
    if cover.get("crop"):
        if (img_dir / source).exists():
            name = f"{stem}-lapa.webp"
            ctx["width"], ctx["height"] = _crop(img_dir / source, cover["crop"], img_dir / name)
            ctx["src"] = f"{url}/{name}"
            mob = img_dir / f"{stem}-mob.png"
            if cover.get("crop_mob"):
                if mob.exists():
                    name = f"{stem}-lapa-mob.webp"
                    ctx["mob_width"], ctx["mob_height"] = _crop(mob, cover["crop_mob"], img_dir / name)
                    ctx["mob_src"] = f"{url}/{name}"
                else:
                    print(f"[vāki] {mob.name}: nav faila, telefonā rāda datora vāku", file=sys.stderr)
            return ctx
        print(f"[vāki] {source}: nav faila mapē {img_dir}, vāks nav apgriezts", file=sys.stderr)
    ctx.update(src=f"{url}/{variant_filename(source, 'hero')}", width=1280, height=720)
    return ctx
