"""Render the "Moon diya" icon to the integration's brand folder.

Home Assistant serves custom_components/<domain>/brand/icon.png (256 px) and
icon@2x.png (512 px) in its UI. The drawing uses a 256-unit design grid:
  - crescent bowl: circle (128,148) r80 minus circle (128,120) r72, saffron
  - flame: two teardrops, red-orange outside and marigold inside

Usage:
    python tools/make_brand_icons.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "custom_components" / "hindu_tithi" / "brand"

SAFFRON = (242, 138, 30, 255)
FLAME = (228, 71, 28, 255)
FLAME_CORE = (255, 194, 61, 255)

# Bounding box of the drawing on the design grid, so the icon can be trimmed.
BOX_LEFT, BOX_TOP, BOX_RIGHT, BOX_BOTTOM = 48, 40, 208, 228
SUPERSAMPLE = 4

OUTER_FLAME = [((128, 40), (150, 74), (156, 100), (128, 128)), ((128, 128), (100, 100), (106, 74), (128, 40))]
INNER_FLAME = [((128, 78), (139, 96), (141, 110), (128, 124)), ((128, 124), (115, 110), (117, 96), (128, 78))]


def render(size: int) -> Image.Image:
    big = size * SUPERSAMPLE
    scale = big / max(BOX_RIGHT - BOX_LEFT, BOX_BOTTOM - BOX_TOP)
    off_x = (big - (BOX_RIGHT - BOX_LEFT) * scale) / 2
    off_y = (big - (BOX_BOTTOM - BOX_TOP) * scale) / 2

    def pt(x: float, y: float) -> tuple[float, float]:
        return (x - BOX_LEFT) * scale + off_x, (y - BOX_TOP) * scale + off_y

    def circle_box(cx: float, cy: float, r: float) -> list[tuple[float, float]]:
        return [pt(cx - r, cy - r), pt(cx + r, cy + r)]

    def bezier_polygon(curves) -> list[tuple[float, float]]:
        points = []
        for p0, p1, p2, p3 in curves:
            for i in range(200):
                t = i / 200
                u = 1 - t
                x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
                y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
                points.append(pt(x, y))
        return points

    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))

    bowl = Image.new("L", (big, big), 0)
    mask = ImageDraw.Draw(bowl)
    mask.ellipse(circle_box(128, 148, 80), fill=255)
    mask.ellipse(circle_box(128, 120, 72), fill=0)
    image.paste(Image.new("RGBA", (big, big), SAFFRON), (0, 0), bowl)

    draw = ImageDraw.Draw(image)
    draw.polygon(bezier_polygon(OUTER_FLAME), fill=FLAME)
    draw.polygon(bezier_polygon(INNER_FLAME), fill=FLAME_CORE)

    return image.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
        path = OUT_DIR / name
        render(size).save(path, optimize=True)
        print(f"Wrote {path} ({size}x{size})")


if __name__ == "__main__":
    main()
