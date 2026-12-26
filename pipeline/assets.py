"""
pipeline/assets.py - Procedural glossy aura sticker PNGs & font provisioning.

Generates crisp 512x512 RGBA meme/aura stickers with zero copyrighted assets:
  - aura_blue_emoji : Glossy blue aura smirk face (inspired by viral Indian aura edits)
  - skull           : Stylized dark sigma skull with glowing cyan eyes
  - crown           : Metallic gold aura crown with radial glow
  - none            : Disables sticker overlay

Also ensures a bold condensed TTF font (Anton / Oswald / DejaVu Sans Condensed)
is available locally for libass neon-glow captions.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Optional

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

BASE_DIR = Path(__file__).resolve().parent.parent
STICKERS_DIR = BASE_DIR / "assets" / "stickers"
FONTS_DIR = BASE_DIR / "assets" / "fonts"

ANTON_FONT_URL = (
    "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf"
)
OSWALD_FONT_URL = (
    "https://github.com/google/fonts/raw/main/ofl/oswald/Oswald%5Bwght%5D.ttf"
)


def ensure_caption_font() -> str:
    """Downloads Anton-Regular.ttf into assets/fonts if absent; returns font family name."""
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    anton_path = FONTS_DIR / "Anton-Regular.ttf"
    if anton_path.exists() and anton_path.stat().st_size > 20_000:
        return "Anton"

    for url, filename, family in [
        (ANTON_FONT_URL, "Anton-Regular.ttf", "Anton"),
        (OSWALD_FONT_URL, "Oswald.ttf", "Oswald"),
    ]:
        try:
            resp = requests.get(url, timeout=20)
            if resp.status_code == 200 and len(resp.content) > 20_000:
                out = FONTS_DIR / filename
                out.write_bytes(resp.content)
                return family
        except Exception:
            continue

    # Fallback to system fonts present on Ubuntu / macOS
    for path, family in [
        ("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf", "DejaVu Sans Condensed"),
        ("/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf", "Liberation Sans Narrow"),
        ("/System/Library/Fonts/Supplemental/Impact.ttf", "Impact"),
    ]:
        if os.path.exists(path):
            return family
    return "DejaVu Sans"


def _radial_glow(size: int, center_rgb: tuple[int, int, int], radius_ratio: float = 0.44) -> Image.Image:
    """Creates a smooth radial RGBA glow layer."""
    y, x = np.ogrid[:size, :size]
    cx = cy = size / 2.0
    dist = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / (size * radius_ratio)
    alpha = np.clip(1.0 - dist, 0.0, 1.0) ** 2.1
    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    rgba[..., 0] = center_rgb[0]
    rgba[..., 1] = center_rgb[1]
    rgba[..., 2] = center_rgb[2]
    rgba[..., 3] = (alpha * 220).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def _build_aura_blue_emoji(size: int = 512) -> Image.Image:
    """Glossy blue orb with cool smug aura eyes, raised brow, and smirk."""
    canvas = _radial_glow(size, (37, 99, 235), radius_ratio=0.49)

    # 3D glossy blue sphere
    y, x = np.ogrid[:size, :size]
    cx = cy = size / 2.0
    r = size * 0.31
    nx = (x - cx) / r
    ny = (y - cy) / r
    d2 = nx * nx + ny * ny
    inside = d2 <= 1.0
    nz = np.sqrt(np.clip(1.0 - d2, 0.0, 1.0))

    # Light direction upper-left
    lx, ly, lz = -0.35, -0.45, 0.82
    diffuse = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    hx, hy, hz = lx, ly, lz + 1.0
    hnorm = math.sqrt(hx * hx + hy * hy + hz * hz)
    spec = np.clip((nx * hx + ny * hy + nz * hz) / hnorm, 0.0, 1.0) ** 28.0
    rim = np.clip(1.0 - nz, 0.0, 1.0) ** 3.2

    sphere = np.zeros((size, size, 4), dtype=np.uint8)
    base_r = 12 + diffuse * 55 + spec * 200 + rim * 60
    base_g = 38 + diffuse * 125 + spec * 210 + rim * 120
    base_b = 110 + diffuse * 145 + spec * 160 + rim * 145
    sphere[..., 0] = np.clip(base_r, 0, 255).astype(np.uint8)
    sphere[..., 1] = np.clip(base_g, 0, 255).astype(np.uint8)
    sphere[..., 2] = np.clip(base_b, 0, 255).astype(np.uint8)

    # Soft anti-aliased edge
    edge = np.clip((1.0 - np.sqrt(d2)) * 28.0, 0.0, 1.0)
    sphere[..., 3] = (edge * 255).astype(np.uint8)
    canvas.alpha_composite(Image.fromarray(sphere, mode="RGBA"))

    # Crisp dark facial features on top
    face = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(face)

    # Thick slanted sunglasses/brows vibe (smug sigma look)
    ink = (8, 16, 48, 245)
    # Left & right narrow slanted eyes with glowing white glint
    draw.polygon([(165, 224), (236, 240), (228, 260), (168, 250)], fill=ink)
    draw.polygon([(276, 240), (347, 220), (344, 248), (284, 260)], fill=ink)
    # Subtle inner eye cyan highlights
    draw.ellipse((194, 239, 212, 252), fill=(186, 230, 253, 255))
    draw.ellipse((300, 239, 318, 252), fill=(186, 230, 253, 255))

    # Raised eyebrows
    draw.line([(152, 198), (238, 218)], fill=ink, width=16)
    draw.line([(274, 214), (360, 186)], fill=ink, width=16)

    # Confident smirk curve
    smirk_pts = []
    for i in range(40):
        t = i / 39.0
        px = 186 + t * 142
        py = 316 + 18 * math.sin(t * math.pi) - 24 * (t ** 2)
        smirk_pts.append((px, py))
    draw.line(smirk_pts, fill=ink, width=16, joint="curve")

    # Small corner crease on smirk
    draw.line([(316, 286), (336, 304)], fill=ink, width=10)

    canvas.alpha_composite(face)
    return canvas


def _build_skull(size: int = 512) -> Image.Image:
    """Stylized metallic-white sigma skull with glowing cyan eyes."""
    canvas = _radial_glow(size, (14, 165, 233), radius_ratio=0.46)
    skull = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(skull)

    # Cranium + cheekbones + jaw
    bone = (232, 236, 242, 255)
    shade = (155, 165, 182, 255)
    outline = (10, 12, 20, 255)
    d.ellipse((132, 104, 380, 326), fill=bone, outline=outline, width=10)
    d.rounded_rectangle((176, 280, 336, 392), radius=34, fill=bone, outline=outline, width=10)
    # Cheekbone hollow shading
    d.ellipse((138, 248, 198, 308), fill=shade)
    d.ellipse((314, 248, 374, 308), fill=shade)
    # Teeth lines
    for tx in (210, 240, 270, 300):
        d.line([(tx, 338), (tx, 384)], fill=outline, width=9)
    d.line([(184, 354), (328, 354)], fill=outline, width=6)

    # Dark eye sockets
    d.ellipse((166, 194, 238, 266), fill=(12, 16, 28, 255))
    d.ellipse((274, 194, 346, 266), fill=(12, 16, 28, 255))
    # Inverted heart nose
    d.polygon([(256, 256), (232, 304), (256, 294), (280, 304)], fill=(12, 16, 28, 255))

    # Glowing eyes layer
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((184, 212, 222, 248), fill=(56, 189, 248, 255))
    gd.ellipse((290, 212, 328, 248), fill=(56, 189, 248, 255))
    glow_blur = glow.filter(ImageFilter.GaussianBlur(radius=14))

    canvas.alpha_composite(skull)
    canvas.alpha_composite(glow_blur)
    canvas.alpha_composite(glow)
    return canvas


def _build_crown(size: int = 512) -> Image.Image:
    """Glossy golden aura crown."""
    canvas = _radial_glow(size, (245, 158, 11), radius_ratio=0.45)
    crown = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(crown)

    pts = [
        (112, 340),
        (92, 178),
        (188, 248),
        (256, 128),
        (324, 248),
        (420, 178),
        (400, 340),
    ]
    d.polygon(pts, fill=(250, 204, 21, 255), outline=(66, 32, 6, 255), width=12)
    # Bottom band
    d.rounded_rectangle((112, 316, 400, 370), radius=16, fill=(217, 119, 6, 255), outline=(66, 32, 6, 255), width=10)
    # Jewels
    for cx, cy, col in [
        (186, 343, (56, 189, 248, 255)),
        (256, 343, (236, 72, 153, 255)),
        (326, 343, (56, 189, 248, 255)),
        (92, 174, (254, 240, 138, 255)),
        (256, 124, (254, 240, 138, 255)),
        (420, 174, (254, 240, 138, 255)),
    ]:
        d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=col, outline=(66, 32, 6, 255), width=5)

    canvas.alpha_composite(crown)
    return canvas


def ensure_sticker(pack: str = "aura_blue_emoji") -> Optional[str]:
    """Generates (if missing) and returns the PNG path for the requested sticker pack."""
    if not pack or pack == "none":
        return None
    STICKERS_DIR.mkdir(parents=True, exist_ok=True)
    builders = {
        "aura_blue_emoji": _build_aura_blue_emoji,
        "skull": _build_skull,
        "crown": _build_crown,
    }
    builder = builders.get(pack, _build_aura_blue_emoji)
    out = STICKERS_DIR / f"{pack if pack in builders else 'aura_blue_emoji'}.png"
    if not out.exists() or out.stat().st_size < 1000:
        img = builder(512)
        img.save(out, format="PNG")
    return str(out)


if __name__ == "__main__":
    print("Font:", ensure_caption_font())
    for name in ("aura_blue_emoji", "skull", "crown"):
        print("Sticker:", name, "->", ensure_sticker(name))
