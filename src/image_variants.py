"""Generate responsive web variants from a source brief PNG.

Source images in ``output/images/briefs/<slug>-<hash>.png`` are 1376x768 PNGs
(~700 KB each). For web delivery we emit four variants alongside each PNG:

- ``<stem>-hero.webp``  1280x720 q85 — full-bleed hero on blog-post.html
- ``<stem>-card.webp``  640x360  q85 — homepage 3-column featured grid
- ``<stem>-thumb.webp`` 320x180  q85 — analizes.html daily-card thumbs
- ``<stem>-og.jpg``     1200x630 q82 — og:image for social share previews

The DB row in ``brief_images.image_path`` continues to point at the source PNG;
templates derive variant filenames via :func:`variant_filename` (pure string op).
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from PIL import Image

VariantName = Literal["hero", "card", "thumb", "og"]

VARIANTS: dict[VariantName, dict] = {
    "hero":  {"size": (1280, 720), "fmt": "webp", "quality": 85, "crop": False},
    "card":  {"size": (640, 360),  "fmt": "webp", "quality": 85, "crop": False},
    "thumb": {"size": (320, 180),  "fmt": "webp", "quality": 85, "crop": False},
    "og":    {"size": (1200, 630), "fmt": "jpeg", "quality": 82, "crop": True},
}

_EXT = {"webp": "webp", "jpeg": "jpg"}


def variant_filename(png_filename: str, variant: VariantName) -> str:
    """Derive a variant filename from a source PNG filename (pure string op).

    >>> variant_filename("2026-04-20-dienas-parskats-abc12345.png", "hero")
    '2026-04-20-dienas-parskats-abc12345-hero.webp'
    """
    spec = VARIANTS[variant]
    ext = _EXT[spec["fmt"]]
    stem = png_filename.rsplit(".", 1)[0]
    return f"{stem}-{variant}.{ext}"


def variant_path(png_path: Path, variant: VariantName) -> Path:
    return png_path.with_name(variant_filename(png_path.name, variant))


def _cover_crop(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Scale to cover the target ratio, then center-crop to exact dimensions."""
    src_ratio = img.width / img.height
    tgt_ratio = target_w / target_h
    if src_ratio > tgt_ratio:
        new_h = target_h
        new_w = round(img.width * (target_h / img.height))
    else:
        new_w = target_w
        new_h = round(img.height * (target_w / img.width))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def _bands(light: list[bool], min_gap: int) -> list[tuple[int, int]]:
    """Posmi starp gaišajām spraugām; malas nogriež, sīkas gaišas vietas (< min_gap) neskaita."""
    out, start, gap = [], None, 0
    for i, is_light in enumerate([*light, *[True] * min_gap]):
        if is_light:
            gap += 1
            if gap == min_gap and start is not None:
                out.append((start, i - gap + 1))
                start = None
        else:
            start = i if start is None else start
            gap = 0
    return out


def panel_boxes(img: Image.Image) -> list[tuple[int, int, int, int]]:
    """Nedēļas vāka paneļi no kreisās: atdala gaišas spraugas visā augstumā, platu paneli — arī visā platumā."""
    grey = img.convert("L")
    w, h = grey.size

    def light(box: tuple[int, int, int, int], axis: int) -> list[bool]:
        part = grey.crop(box)
        if axis:
            part = part.transpose(Image.Transpose.TRANSPOSE)
        size, data = part.size, part.tobytes()
        return [min(data[x::size[0]]) > 200 for x in range(size[0])]

    gap = max(3, w // 300)
    boxes = []
    for x1, x2 in _bands(light((0, 0, w, h), 0), gap):
        if x2 - x1 < w // 12:
            continue
        rows = [r for r in _bands(light((x1, 0, x2, h), 1), gap) if r[1] - r[0] > h // 5]
        if x2 - x1 > w * 0.4 and len(rows) > 1:
            boxes += [(x1, y1, x2, y2) for y1, y2 in rows]
        else:
            boxes.append((x1, 0, x2, h))
    return boxes


def make_panels(png_path: Path, count: int) -> list[Path]:
    """Vāka paneļi kā ``<stem>-p1.webp``…; tukšs, ja attēlā nav tieši ``count`` paneļu."""
    with Image.open(png_path) as src:
        img = src.convert("RGB")
    boxes = panel_boxes(img)
    if len(boxes) != count:
        return []
    out = []
    for n, box in enumerate(boxes, 1):
        dest = png_path.with_name(f"{png_path.stem}-p{n}.webp")
        if not dest.exists() or dest.stat().st_mtime < png_path.stat().st_mtime:
            img.crop(box).save(dest, "WEBP", quality=85, method=6)
        out.append(dest)
    return out


def make_variants(
    png_path: Path | str, *, force: bool = False
) -> dict[VariantName, Path]:
    """Emit all four variants for *png_path* in the same directory.

    Existing variants are skipped when their mtime is at least the source
    PNG's mtime, unless ``force=True``. Missing or older variants are
    regenerated. Returns a mapping
    ``{variant_name: output_path}`` for every variant (existing or newly
    written).
    """
    png_path = Path(png_path)
    if not png_path.exists():
        raise FileNotFoundError(png_path)

    src = Image.open(png_path).convert("RGB")
    out: dict[VariantName, Path] = {}
    for name, spec in VARIANTS.items():
        dest = variant_path(png_path, name)  # type: ignore[arg-type]
        if dest.exists() and dest.stat().st_mtime >= png_path.stat().st_mtime and not force:
            out[name] = dest  # type: ignore[index]
            continue
        w, h = spec["size"]
        if spec["crop"]:
            img = _cover_crop(src, w, h)
        else:
            img = src.copy()
            img.thumbnail((w, h), Image.Resampling.LANCZOS)
        if spec["fmt"] == "webp":
            img.save(dest, "WEBP", quality=spec["quality"], method=6)
        else:
            # Baseline JPEG (progressive=False) — Twitter Cards historically
            # silently fail to render progressive JPEGs as og:image. The wider
            # web supports both, but the og.jpg variant exists specifically for
            # social-card previews where baseline is the safer default.
            img.save(
                dest, "JPEG",
                quality=spec["quality"], optimize=True, progressive=False,
            )
        out[name] = dest  # type: ignore[index]
    return out
