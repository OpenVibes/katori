#!/usr/bin/env python3
"""Generate Katori brand icons from a single geometry: steel bowl from above with a 3/4 beet arc.

    python3 brand/make-brand.py    (needs Pillow)

Writes brand/{icon.svg,icon-1024.png,icon-256.png,apple-touch-icon.png,favicon.png,favicon-16.png},
brand/android/ic_launcher_{foreground,monochrome}.xml, brand/android/ic_notification.xml,
and copies web icons into katori/web/{app,landing}/.
"""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

BG = "#1F2627"
BOWL_INNER = "#171C1D"
RING = "#DDE3E2"
BEET = "#E8588A"

CX, CY = 512.0, 512.0
RING_R = 320.0
RING_W = 72.0
ARC_R = 222.0
ARC_W = 68.0


def build_svg(*, small: bool = False, rounded: bool = True) -> str:
    rx = ' rx="228"' if rounded else ""
    rw = 88 if small else RING_W
    aw = 82 if small else ARC_W
    ar = 216 if small else ARC_R
    inner = "" if small else f'<circle cx="{CX:g}" cy="{CY:g}" r="{RING_R - RING_W / 2:g}" fill="{BOWL_INNER}"/>'
    sx, sy = CX, CY - ar
    ex, ey = CX - ar, CY
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
        f'<rect width="1024" height="1024"{rx} fill="{BG}"/>'
        f'{inner}'
        f'<circle cx="{CX:g}" cy="{CY:g}" r="{RING_R:g}" fill="none" stroke="{RING}" stroke-width="{rw:g}"/>'
        f'<path d="M{sx:g} {sy:g}A{ar:g} {ar:g} 0 1 1 {ex:g} {ey:g}" fill="none" stroke="{BEET}" '
        f'stroke-width="{aw:g}" stroke-linecap="round"/>'
        f'</svg>\n'
    )


def render_png(size: int, *, rounded: bool = True, small: bool = False) -> Image.Image:
    scale = 4 if size >= 128 else 8
    dim = size * scale
    k = dim / 1024.0
    im = Image.new("RGBA", (dim, dim), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    radius = round(228 * k) if rounded else 0
    if rounded:
        draw.rounded_rectangle([0, 0, dim - 1, dim - 1], radius=radius, fill=BG)
    else:
        draw.rectangle([0, 0, dim - 1, dim - 1], fill=BG)

    rw = (88.0 if small else RING_W) * k
    aw = (82.0 if small else ARC_W) * k
    rr = RING_R * k
    ar = (216.0 if small else ARC_R) * k
    cx, cy = CX * k, CY * k

    if not small:
        ir = rr - rw / 2.0
        draw.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=BOWL_INNER)

    # Thick outer steel ring
    outer_r = rr + rw / 2.0
    draw.ellipse([cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r], outline=RING, width=max(1, round(rw)))

    # 3/4 beet progress arc starting at top (-90 deg) clockwise to left (180 deg) with rounded caps
    steps = max(360, dim // 2)
    cap_r = aw / 2.0
    for i in range(steps + 1):
        ang = math.radians(-90.0 + 270.0 * (i / steps))
        px = cx + ar * math.cos(ang)
        py = cy + ar * math.sin(ang)
        draw.ellipse([px - cap_r, py - cap_r, px + cap_r, py + cap_r], fill=BEET)

    return im.resize((size, size), Image.Resampling.LANCZOS)


def android_vector(scale: float, size: int, mono: bool, box: int) -> str:
    c = box / 2.0
    rr = round(RING_R * scale, 2)
    rw = round((84 if mono else RING_W) * scale, 2)
    ar = round(ARC_R * scale, 2)
    aw = round((78 if mono else ARC_W) * scale, 2)
    ring_col = "#FFFFFFFF" if mono else RING
    arc_col = "#FFFFFFFF" if mono else BEET
    ring_path = f"M{c:g},{c - rr:g}a{rr:g},{rr:g} 0 1,0 0,{2 * rr:g}a{rr:g},{rr:g} 0 1,0 0,{-2 * rr:g}z"
    arc_path = f"M{c:g},{c - ar:g}A{ar:g},{ar:g} 0 1,1 {c - ar:g},{c:g}"
    return (
        f'<vector xmlns:android="http://schemas.android.com/apk/res/android" '
        f'android:width="{size}dp" android:height="{size}dp"\n'
        f'    android:viewportWidth="{box}" android:viewportHeight="{box}">\n'
        f'    <path android:strokeColor="{ring_col}" android:strokeWidth="{rw:g}"\n'
        f'        android:pathData="{ring_path}"/>\n'
        f'    <path android:strokeColor="{arc_col}" android:strokeWidth="{aw:g}" android:strokeLineCap="round"\n'
        f'        android:pathData="{arc_path}"/>\n'
        f'</vector>\n'
    )


def main() -> None:
    svg_text = build_svg()
    (HERE / "icon.svg").write_text(svg_text, encoding="utf-8")

    outputs = [
        ("icon-1024.png", render_png(1024)),
        ("icon-256.png", render_png(256)),
        ("apple-touch-icon.png", render_png(180, rounded=False).convert("RGB")),
        ("favicon.png", render_png(32, small=True)),
        ("favicon-16.png", render_png(16, small=True)),
    ]
    for name, img in outputs:
        img.save(HERE / name)

    android_dir = HERE / "android"
    android_dir.mkdir(exist_ok=True)
    (android_dir / "ic_launcher_foreground.xml").write_text(android_vector(0.0625, 108, False, 108), encoding="utf-8")
    (android_dir / "ic_launcher_monochrome.xml").write_text(android_vector(0.0625, 108, True, 108), encoding="utf-8")
    (android_dir / "ic_notification.xml").write_text(android_vector(0.025, 24, True, 24), encoding="utf-8")

    for site in ("app", "landing"):
        dest = ROOT / "katori" / "web" / site
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "icon.svg").write_text(svg_text, encoding="utf-8")
        for name, img in outputs:
            if name != "icon-1024.png":
                img.save(dest / name)


if __name__ == "__main__":
    main()
