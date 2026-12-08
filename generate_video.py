"""Astral Age Sprint -- video generator (my own program, run on my machine).

Renders a 45 s vertical (720x1280, 24 fps) 80s New Age space-magic fantasy
pilot, entirely procedurally: nebula skies, chrome geometry, glowing sigils,
a hooded traveller who opens and closes the film, and original synthesised
pad audio. No borrowed footage, art, music, logos or characters.

Usage:
  python3 generate_video.py --stills stills/     # the 8 judge stills
  python3 generate_video.py --video video.mp4     # full video + audio
  python3 generate_video.py --audio audio.wav     # the synth pad alone

Everything is seeded and deterministic: the same frames every run.
"""

import argparse
import functools
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 720, 1280
FPS = 24
DURATION = 45.0
N_SHOTS = 8
SHOT_LEN = DURATION / N_SHOTS

# 80s New Age palette (the brief's own look governs this surface).
INK = (8, 8, 26)          # near-black indigo sky
VIOLET = (124, 92, 255)
MAGENTA = (200, 109, 215)
CYAN = (34, 211, 238)
GOLD = (232, 184, 109)
ROSE = (244, 114, 182)
WHITE = (255, 250, 240)

SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"


def rng_for(*seeds):
    h = 2166136261
    for s in seeds:
        for b in str(s).encode():
            h ^= b
            h = (h * 16777619) & 0xFFFFFFFF
    return np.random.default_rng(h)


def smooth_noise(rng, gw, gh):
    """Low-res random grid, bicubic-upscaled to a smooth cloud field."""
    g = rng.random((gh, gw)).astype(np.float32)
    img = Image.fromarray((g * 255).astype(np.uint8)).resize(
        (W, H), Image.BICUBIC)
    a = np.asarray(img, dtype=np.float32) / 255.0
    return a


@functools.lru_cache(maxsize=16)
def _nebula_cached(seed, hues):
    """Nebula sky: layered smooth-noise clouds tinted by hue stops.

    Cached: the sky is static within a shot; motion comes from zoom and
    the animated layers pasted on top.
    """
    rng = rng_for("nebula", seed)
    base = np.zeros((H, W, 3), dtype=np.float32)
    base[:] = INK
    for i, (hue, strength) in enumerate(hues):
        n1 = smooth_noise(rng, 6, 11)
        n2 = smooth_noise(rng, 14, 25)
        field = np.clip(n1 * 0.7 + n2 * 0.5 - 0.45, 0, 1) ** 1.6
        tint = np.array(hue, dtype=np.float32)
        for c in range(3):
            base[:, :, c] += field * tint[c] * strength
    # stars
    stars = np.zeros((H, W), dtype=np.float32)
    n = 700
    xs = rng.integers(0, W, n)
    ys = rng.integers(0, H, n)
    br = rng.random(n) ** 2 * 0.9 + 0.1
    sz = rng.integers(1, 3, n)
    for x, y, b, s in zip(xs, ys, br, sz):
        stars[max(0, y - s):y + s + 1, max(0, x - s):x + s + 1] = np.maximum(
            stars[max(0, y - s):y + s + 1, max(0, x - s):x + s + 1], b)
    for c in range(3):
        base[:, :, c] += stars * 255 * 0.55
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")


def nebula(seed, hues):
    # Fresh copy every call: shots draw on the sky in place.
    return _nebula_cached(seed, hues).copy()


def glow_sprite(color, size, power=1.0):
    """Radial glow disc, RGBA."""
    y, x = np.mgrid[0:size, 0:size]
    d = np.sqrt((x - size / 2) ** 2 + (y - size / 2) ** 2) / (size / 2)
    a = np.clip(1 - d, 0, 1) ** 2.2 * 255 * power
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[:, :, 0] = color[0]
    arr[:, :, 1] = color[1]
    arr[:, :, 2] = color[2]
    arr[:, :, 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def paste_glow(img, color, cx, cy, size, power=1.0):
    sp = glow_sprite(color, size, power)
    img.paste(sp, (int(cx - size / 2), int(cy - size / 2)), sp)


def chrome_disc(img, cx, cy, r, light=(255, 255, 255), mid=(160, 170, 190),
               dark=(40, 45, 70)):
    """A chrome sphere pasted on img: numpy radial shading, bright
    off-centre highlight, cyan tint top-left, magenta tint bottom-right,
    dark rim."""
    s = r * 2 + 4
    y, x = np.mgrid[0:s, 0:s]
    nx = (x - s / 2) / r
    ny = (y - s / 2) / r
    dist = np.sqrt(nx ** 2 + ny ** 2)
    inside = dist <= 1.0
    # sphere normal z from disc distance
    nz = np.sqrt(np.clip(1 - dist ** 2, 0, 1))
    lx, ly, lz = -0.55, -0.62, 0.55
    diff = np.clip(nx * lx + ny * ly + nz * lz, 0, 1)
    spec = np.clip(nx * lx + ny * ly + nz * lz, 0, 1) ** 24
    base = np.array(mid, dtype=np.float32)
    shade = (0.30 + 0.55 * diff[..., None]) * base
    shade += spec[..., None] * 200
    # tints: cyan where the normal points up-left, magenta down-right
    tint_c = np.clip(-(nx + ny), 0, 1)[..., None] * np.array([20, 90, 110])
    tint_m = np.clip(nx + ny, 0, 1)[..., None] * np.array([90, 30, 80])
    shade = np.clip(shade + tint_c * 0.5 + tint_m * 0.5, 0, 255)
    # dark rim
    rim = np.clip((dist - 0.82) / 0.18, 0, 1)[..., None]
    shade = shade * (1 - rim * 0.7) + np.array(dark) * rim * 0.7
    arr = np.zeros((s, s, 4), dtype=np.uint8)
    arr[:, :, 0:3] = shade.astype(np.uint8)
    arr[:, :, 3] = (inside * 255).astype(np.uint8)
    sprite = Image.fromarray(arr, "RGBA")
    img.paste(sprite, (int(cx - s / 2), int(cy - s / 2)), sprite)


def chrome_shard(img, cx, cy, r, angle=0.6, color=(200, 208, 228)):
    """Small angular chrome shard (diamond), for floating debris."""
    layer = Image.new("RGBA", (r * 2 + 4, r * 2 + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = r + 2
    d.polygon([(c, 2), (c + r * 0.55, c), (c, 2 * r + 2), (c - r * 0.55, c)],
              fill=color + (255,))
    d.polygon([(c, 2), (c + r * 0.55, c), (c, 2 * r + 2)],
              fill=(240, 244, 255, 255))
    d.line([(c, 2), (c, 2 * r + 2)], fill=(255, 255, 255, 255), width=2)
    layer = layer.rotate(math.degrees(angle), resample=Image.BICUBIC,
                         center=(c, c))
    img.paste(layer, (int(cx - r - 2), int(cy - r - 2)), layer)


def split_horizontal(layer, y):
    """Split an RGBA layer into the part above y and the part at/below y."""
    top = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    top.paste(layer.crop((0, 0, layer.width, y)), (0, 0))
    bottom = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    bottom.paste(layer.crop((0, y, layer.width, layer.height)), (0, y))
    return top, bottom


def ringed_planet(img, cx, cy, r, body=(232, 184, 109), ring_col=(200, 109, 215)):
    """A banded planet with a tilted ring: the ring passes behind the
    planet at the top and in front of it at the bottom."""
    # ring, tilted
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([cx - r * 1.9, cy - r * 0.42, cx + r * 1.9, cy + r * 0.42],
               outline=ring_col + (230,), width=7)
    ring = ring.rotate(-18, center=(cx, cy), resample=Image.BICUBIC)
    ring_top, ring_bottom = split_horizontal(ring, cy)
    img.alpha_composite(ring_top)
    # planet disc with bands, clipped to the disc by a circular mask
    disc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(disc)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=body + (255,))
    for i, band in enumerate([(210, 160, 90), (240, 200, 130), (190, 140, 80)]):
        y0 = cy - r + (i + 1) * (2 * r / 4)
        d.ellipse([cx - r, y0 - r * 0.12, cx + r, y0 + r * 0.12],
                  fill=band + (255,))
    d.ellipse([cx - r * 0.55, cy - r * 0.6, cx + r * 0.1, cy - r * 0.05],
              fill=(255, 240, 200, 255))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    img.paste(disc, (0, 0), mask)
    img.alpha_composite(ring_bottom)


def sigil_layer(size, color, seed=0, rings=3, ticks=24):
    """Glowing circular sigil: concentric rings, ticks, inner star lines."""
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = size // 2
    for i in range(rings):
        r = c - 12 - i * (size // 9)
        d.ellipse([c - r, c - r, c + r, c + r], outline=color + (255,),
                  width=5 if i == 0 else 3)
    for k in range(ticks):
        a = 2 * math.pi * k / ticks
        r0 = c - 12
        r1 = c - 12 - (26 if k % 6 == 0 else 14)
        d.line([c + r0 * math.cos(a), c + r0 * math.sin(a),
                c + r1 * math.cos(a), c + r1 * math.sin(a)],
               fill=color + (255,), width=3)
    # inner star: 8-point, drawn as thick lines so it reads
    star = []
    for k in range(16):
        a = math.pi * k / 8 - math.pi / 2
        r = c * 0.52 if k % 2 == 0 else c * 0.2
        star.append((c + r * math.cos(a), c + r * math.sin(a)))
    for i in range(len(star)):
        d.line([star[i], star[(i + 1) % len(star)]], fill=color + (255,),
               width=4)
    d.ellipse([c - 10, c - 10, c + 10, c + 10], fill=color + (255,))
    layer = layer.filter(ImageFilter.GaussianBlur(1.2))
    return layer


def traveller_layer(scale=1.0, rim=CYAN, orb_color=GOLD):
    """Hooded traveller silhouette with staff and glowing orb, RGBA.

    Drawn ~360x560 at scale 1, facing the viewer, cloak to the ground.
    """
    w, h = int(360 * scale), int(560 * scale)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    s = scale
    cx = w // 2
    body = (10, 10, 24, 255)
    # cloak: shoulders to flared hem
    d.polygon([(cx - 52 * s, 150 * s), (cx + 52 * s, 150 * s),
               (cx + 95 * s, 540 * s), (cx - 95 * s, 540 * s)], fill=body)
    # hood
    d.ellipse([cx - 58 * s, 30 * s, cx + 58 * s, 150 * s], fill=body)
    d.ellipse([cx - 34 * s, 62 * s, cx + 34 * s, 128 * s], fill=(2, 2, 8, 255))
    # rim light on the cloak's left edge
    d.line([(cx - 52 * s, 150 * s), (cx - 95 * s, 540 * s)],
           fill=rim + (220,), width=max(2, int(3 * s)))
    d.arc([cx - 58 * s, 30 * s, cx + 58 * s, 150 * s], 150, 260,
          fill=rim + (200,), width=max(2, int(3 * s)))
    # staff, right hand side
    sx = cx + 78 * s
    d.line([(sx, 120 * s), (sx, 540 * s)], fill=(24, 20, 40, 255),
           width=max(3, int(6 * s)))
    layer = layer.filter(ImageFilter.GaussianBlur(0.6))
    # orb glow on the staff top (separate paste by caller if wanted)
    return layer, (int(sx), int(120 * s))


def grid_floor(img, horizon_y, color, alpha=200, p=0.0):
    """Synthwave perspective grid below horizon_y, scrolling with p."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W // 2
    for i in range(-6, 7):
        x_bottom = cx + i * 150
        d.line([(cx + i * 22, horizon_y), (x_bottom, H)],
               fill=color + (alpha,), width=2)
    y = horizon_y
    step = 26
    k = 0
    while y < H:
        d.line([(0, int(y)), (W, int(y))], fill=color + (alpha,), width=2)
        step = int(step * 1.28)
        y += step
        k += 1
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.8)))


def draw_text(img, text, cx, y, font_path, size, color, spacing=8,
              glow=None):
    font = ImageFont.truetype(font_path, size)
    widths = []
    total = 0
    for ch in text:
        wch = font.getbbox(ch)[2]
        widths.append(wch)
        total += wch + spacing
    total -= spacing
    x = cx - total // 2
    if glow is not None:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        xx = x
        for ch, wch in zip(text, widths):
            gd.text((xx, y), ch, font=font, fill=glow + (255,))
            xx += wch + spacing
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(img)
    xx = x
    for ch, wch in zip(text, widths):
        d.text((xx, y), ch, font=font, fill=color + (255,))
        xx += wch + spacing


def zoom(img, factor, cx=W // 2, cy=H // 2):
    """Slow push-in: crop a centred window and resize back to full frame."""
    cw, ch = int(W / factor), int(H / factor)
    x0 = max(0, min(W - cw, cx - cw // 2))
    y0 = max(0, min(H - ch, cy - ch // 2))
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BICUBIC)

# ---------------------------------------------------------------- shots

def shot_ridge(p, t):
    """Shot 1: hooded traveller on a ridge under a ringed planet."""
    bg = nebula("ridge", ((VIOLET, 0.55), (MAGENTA, 0.4), (CYAN, 0.22)))
    ringed_planet(bg, 530, 330, 115)
    paste_glow(bg, GOLD, 530, 330, 420, 0.5)
    bg = zoom(bg, 1.0 + 0.06 * p, cy=560)
    d = ImageDraw.Draw(bg)
    # ridge
    rng = rng_for("ridge-line")
    pts = [(0, H)]
    x = 0
    while x <= W:
        pts.append((x, 980 + int(rng.normal(0, 26))))
        x += 60
    pts.append((W, H))
    d.polygon(pts, fill=(14, 12, 30))
    # traveller, large and readable, walking slowly right, gentle bob
    trav, orb = traveller_layer(scale=0.85)
    tx = int(200 + 40 * p)
    ty = 530 + int(4 * math.sin(t * 2.2))
    bg.paste(trav, (tx, ty), trav)
    paste_glow(bg, GOLD, tx + orb[0], ty + orb[1], 90, 0.8)
    if p > 0.35:
        draw_text(bg, "ASTRAL AGE", W // 2, 120, SERIF, 64, WHITE,
                  spacing=14, glow=VIOLET)
        draw_text(bg, "a new age space fantasy", W // 2, 205, SERIF_REG, 26,
                  (210, 200, 230), spacing=4)
    return bg.convert("RGB")


def shot_torus(p, t):
    """Shot 2: chrome torus turning above a synthwave grid."""
    bg = nebula("torus", ((MAGENTA, 0.6), (VIOLET, 0.45), (CYAN, 0.3)))
    paste_glow(bg, MAGENTA, 360, 420, 700, 0.5)
    bg = zoom(bg, 1.0 + 0.05 * p, cy=500)
    grid_floor(bg, 880, CYAN, alpha=170)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # torus: two ellipses (outer chrome, inner hole) + rotating highlight
    cx, cy = 360, 430
    rx = 230
    ry = int(88 + 46 * math.sin(t * 0.9))
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
              outline=(210, 215, 235, 255), width=26)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
              outline=(255, 255, 255, 255), width=6)
    d.ellipse([cx - rx + 34, cy - ry + 34, cx + rx - 34, cy + ry - 34],
              outline=(90, 95, 130, 255), width=10)
    # highlight arc sweeping round the ring
    a0 = (t * 55) % 360
    d.arc([cx - rx, cy - ry, cx + rx, cy + ry], a0, a0 + 70,
          fill=(255, 250, 240, 255), width=8)
    layer = layer.filter(ImageFilter.GaussianBlur(1.0))
    bg.alpha_composite(layer)
    paste_glow(bg, WHITE, cx - rx + 40, cy - 30, 120, 0.6)
    # floating chrome shards (angular diamonds, not balls)
    rng = rng_for("shards")
    for i in range(7):
        sx = int(rng.integers(60, 660))
        sy = int(150 + rng.integers(0, 500) + 30 * math.sin(t + i))
        r = int(rng.integers(10, 24))
        chrome_shard(bg, sx, sy, r, angle=0.4 + 0.3 * i)
    return bg.convert("RGB")


def shot_sigil(p, t):
    """Shot 3: a glowing sigil ignites and turns."""
    bg = nebula("sigil", ((VIOLET, 0.7), (MAGENTA, 0.35)))
    bg = zoom(bg, 1.0 + 0.04 * p, cy=640)
    size = int(420 + 260 * min(1.0, p * 1.4))
    sig = sigil_layer(size, GOLD, rings=3)
    sig = sig.rotate(t * 14, resample=Image.BICUBIC, center=(size // 2, size // 2))
    glow = sig.filter(ImageFilter.GaussianBlur(14))
    bg.paste(glow, (W // 2 - size // 2, H // 2 - size // 2 - 60), glow)
    bg.paste(sig, (W // 2 - size // 2, H // 2 - size // 2 - 60), sig)
    paste_glow(bg, GOLD, W // 2, H // 2 - 60, 260, 0.55)
    # light rays
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(12):
        a = 2 * math.pi * k / 12 + t * 0.12
        d.line([(W // 2, H // 2 - 60),
                (W // 2 + 560 * math.cos(a), H // 2 - 60 + 560 * math.sin(a))],
               fill=GOLD + (36,), width=5)
    bg.alpha_composite(layer)
    # small traveller below, looking up
    trav, orb = traveller_layer(scale=0.4)
    bg.paste(trav, (300, 1000), trav)
    return bg.convert("RGB")


def shot_nebula(p, t):
    """Shot 4: drifting nebula clouds and a big chrome sphere with a ring."""
    bg = nebula("clouds", ((ROSE, 0.6), (VIOLET, 0.6), (CYAN, 0.45)))
    bg = zoom(bg, 1.06 - 0.05 * p, cy=620)  # slow pull-back
    paste_glow(bg, CYAN, 200, 300, 420, 0.4)
    paste_glow(bg, MAGENTA, 540, 900, 460, 0.4)
    # big chrome sphere, drifting down-left, with a tilted thin ring
    # (ring behind at the top, in front at the bottom)
    sx, sy = int(380 - 50 * p), int(500 + 30 * math.sin(t * 0.5))
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([sx - 250, sy - 52, sx + 250, sy + 52],
               outline=MAGENTA + (220,), width=5)
    ring = ring.rotate(-14, center=(sx, sy), resample=Image.BICUBIC)
    ring_top, ring_bottom = split_horizontal(ring, sy)
    bg.alpha_composite(ring_top)
    chrome_disc(bg, sx, sy, 170)
    bg.alpha_composite(ring_bottom)
    # sparkle stars and diamond shards around it
    d = ImageDraw.Draw(bg)
    rng = rng_for("spark")
    for i in range(14):
        x = int(rng.integers(80, 640))
        y = int(rng.integers(120, 1100))
        b = 0.5 + 0.5 * math.sin(t * 2 + i * 1.7)
        if b > 0.55:
            r = int(2 + 3 * b)
            d.ellipse([x - r, y - r, x + r, y + r],
                      fill=(255, 255, 255))
    for i, (qx, qy) in enumerate([(150, 820), (580, 260), (610, 880)]):
        chrome_shard(bg, qx, qy + int(12 * math.sin(t + i)), 16,
                     angle=0.5 + 0.4 * i)
    return bg.convert("RGB")


def shot_pyramid(p, t):
    """Shot 5: chrome pyramid and floating shards under light beams."""
    bg = nebula("pyramid", ((CYAN, 0.4), (VIOLET, 0.6), (MAGENTA, 0.3)))
    paste_glow(bg, WHITE, 360, 180, 500, 0.45)
    bg = zoom(bg, 1.0 + 0.05 * p, cy=700)
    # light beams from the top
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k, xo in enumerate([-140, -40, 80, 190]):
        d.polygon([(360 + xo, 0), (360 + xo + 60, 0),
                   (360 + xo + 260, H), (360 + xo + 120, H)],
                  fill=(200, 220, 255, 26))
    bg.alpha_composite(layer)
    # chrome pyramid
    d = ImageDraw.Draw(bg)
    cx, base = 360, 980
    top = (cx, 560 - int(30 * math.sin(t * 0.6)))
    d.polygon([top, (cx - 260, base), (cx + 260, base)],
              fill=(150, 158, 180))
    d.polygon([top, (cx, base), (cx + 260, base)], fill=(205, 210, 230))
    d.polygon([top, (cx - 260, base), (cx, base)], fill=(90, 95, 125))
    d.line([top, (cx, base)], fill=(255, 255, 255), width=3)
    paste_glow(bg, GOLD, cx, top[1], 130, 0.7)
    # shards orbiting
    for i in range(5):
        a = t * 0.5 + i * 2 * math.pi / 5
        sx = int(cx + 300 * math.cos(a))
        sy = int(760 + 120 * math.sin(a))
        chrome_shard(bg, sx, sy, 16, angle=a)
    return bg.convert("RGB")


def shot_portal(p, t):
    """Shot 6: the traveller walks through a glowing portal ring."""
    bg = nebula("portal", ((MAGENTA, 0.55), (VIOLET, 0.5), (CYAN, 0.25)))
    bg = zoom(bg, 1.0 + 0.06 * p, cy=620)
    # portal ring
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([110, 330, 610, 830], outline=CYAN + (255,), width=16)
    d.ellipse([130, 350, 590, 810], outline=(255, 255, 255, 255), width=4)
    bg.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1.5)))
    paste_glow(bg, CYAN, 360, 580, 420, 0.5)
    # traveller approaching, growing as p rises
    sc = 0.5 + 0.35 * p
    trav, orb = traveller_layer(scale=sc)
    tx = int(360 - 180 * sc)
    ty = int(1080 - 560 * sc)
    bg.paste(trav, (tx, ty), trav)
    paste_glow(bg, GOLD, tx + orb[0], ty + orb[1], 90, 0.8)
    grid_floor(bg, 1000, MAGENTA, alpha=120)
    return bg.convert("RGB")


def shot_warp(p, t):
    """Shot 7: starfield warp tunnel with sigils drifting past."""
    bg = nebula("warp", ((VIOLET, 0.6), (CYAN, 0.35)))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = rng_for("warp-lines")
    for i in range(60):
        a = rng.random() * 2 * math.pi
        r0 = 40 + rng.random() * 120
        r1 = r0 + 120 + rng.random() * 260
        x0, y0 = 360 + r0 * math.cos(a), 640 + r0 * math.sin(a) * 1.4
        x1, y1 = 360 + r1 * math.cos(a), 640 + r1 * math.sin(a) * 1.4
        d.line([(x0, y0), (x1, y1)], fill=(220, 225, 255, 150), width=2)
    bg.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.7)))
    paste_glow(bg, WHITE, 360, 640, 300, 0.6)
    # small sigils drifting at the edges
    for i, (sx, sy) in enumerate([(120, 260), (600, 420), (150, 980), (580, 1050)]):
        s = sigil_layer(120, CYAN if i % 2 == 0 else MAGENTA)
        s = s.rotate(t * 20 + i * 40, resample=Image.BICUBIC,
                     center=(60, 60))
        bg.paste(s, (sx - 60, sy - 60 + int(10 * math.sin(t + i))), s)
    return bg.convert("RGB")


def shot_finale(p, t):
    """Shot 8: the traveller close up, staff raised, sigil blooming."""
    bg = nebula("finale", ((MAGENTA, 0.5), (VIOLET, 0.6), (GOLD, 0.25)))
    bg = zoom(bg, 1.0 + 0.05 * p, cy=600)
    # blooming sigil behind the traveller
    size = int(560 + 120 * p)
    sig = sigil_layer(size, GOLD, rings=3)
    sig = sig.rotate(-t * 8, resample=Image.BICUBIC, center=(size // 2, size // 2))
    glow = sig.filter(ImageFilter.GaussianBlur(16))
    bg.paste(glow, (W // 2 - size // 2, 300), glow)
    bg.paste(sig, (W // 2 - size // 2, 300), sig)
    # traveller large, staff raised (orb high, bright flare growing)
    trav, orb = traveller_layer(scale=1.05)
    bg.paste(trav, (180, 640), trav)
    flare = 0.6 + 0.8 * p
    paste_glow(bg, GOLD, 180 + orb[0], 640 + orb[1],
               int(150 + 160 * p), flare)
    paste_glow(bg, WHITE, 180 + orb[0], 640 + orb[1],
               int(60 + 90 * p), flare)
    if p > 0.35:
        draw_text(bg, "ASTRAL AGE", W // 2, 150, SERIF, 58, WHITE,
                  spacing=12, glow=VIOLET)
        draw_text(bg, "the pilot  ·  episode one", W // 2, 225, SERIF_REG, 24,
                  (215, 205, 235), spacing=4)
    return bg.convert("RGB")


SHOTS = [shot_ridge, shot_torus, shot_sigil, shot_nebula,
         shot_pyramid, shot_portal, shot_warp, shot_finale]


def frame_at(seconds):
    """Render the frame at absolute time `seconds`."""
    idx = min(N_SHOTS - 1, int(seconds // SHOT_LEN))
    p = (seconds - idx * SHOT_LEN) / SHOT_LEN
    return SHOTS[idx](p, seconds)


def still_times():
    return [(2 * i + 1) / 16 * DURATION for i in range(8)]


# ---------------------------------------------------------------- audio

def synth_audio(path, duration=DURATION, sr=44100):
    """Original synth pad: slow chords, detuned saws, shimmer arpeggio."""
    rng = np.random.default_rng(20261208)
    n = int(duration * sr)
    t = np.arange(n) / sr
    # chord progression (Hz): Am9 - Fmaj7 - Cmaj9 - G6, one per ~11 s
    chords = [
        [110.0, 164.81, 196.0, 246.94, 293.66],   # A2 C#3? Am9: A C E G B
        [87.31, 130.81, 174.61, 220.0, 261.63],   # Fmaj7: F A C E G
        [130.81, 164.81, 196.0, 246.94, 293.66],  # Cmaj9: C E G B D
        [98.0, 146.83, 196.0, 246.94, 293.66],    # G6: G B D E
    ]
    chords[0] = [110.0, 130.81, 164.81, 196.0, 246.94]  # Am9: A C E G B
    chords[2] = [130.81, 164.81, 196.0, 246.94, 293.66]
    out = np.zeros(n)
    seg = n // 4
    for ci, chord in enumerate(chords):
        s0, s1 = ci * seg, min(n, (ci + 1) * seg)
        tt = t[s0:s1]
        env = np.minimum(1.0, np.arange(s1 - s0) / (sr * 2.5))
        env *= np.minimum(1.0, (s1 - np.arange(s0, s1)) / (sr * 2.5) + 0.4)
        env = np.clip(env, 0, 1)
        pad = np.zeros(s1 - s0)
        for f in chord:
            for det in (-0.15, 0.0, 0.15):
                ff = f * (2 ** (det / 100))
                pad += np.sin(2 * np.pi * ff * tt) * 0.16
                pad += np.sin(2 * np.pi * ff * 2 * tt) * 0.04
        # slow tremolo
        pad *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.08 * tt + ci)
        out[s0:s1] += pad * env
    # shimmer arpeggio: soft sine pings on a pentatonic ladder
    notes = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5]
    for k in range(int(duration * 2)):
        st = int((k * 0.5 + 0.25) * sr)
        ln = int(1.8 * sr)
        if st + ln > n:
            break
        f = notes[(k * 2 + 1) % len(notes)]
        tt = np.arange(ln) / sr
        ping = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.2) * 0.10
        ping += np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt * 3.0) * 0.03
        out[st:st + ln] += ping
    # airy wind: filtered noise, very quiet
    noise = rng.standard_normal(n)
    k = np.ones(2048) / 2048
    wind = np.convolve(noise, k, mode="same") * 0.05
    wind *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.03 * t)
    out += wind
    out = np.clip(out, -0.95, 0.95)
    stereo = np.stack([out, out * 0.97], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", help="directory to write the 8 still PNGs")
    ap.add_argument("--video", help="output MP4 path")
    ap.add_argument("--audio", help="output WAV path")
    ap.add_argument("--frames-dir", help="write every frame PNG here (debug)")
    args = ap.parse_args()

    if args.stills:
        os.makedirs(args.stills, exist_ok=True)
        for i, ts in enumerate(still_times()):
            img = frame_at(ts)
            path = os.path.join(args.stills, f"still-{i + 1}.png")
            img.save(path)
            print(f"still {i + 1}: t={ts:.2f}s -> {path}")
        return

    if args.audio:
        synth_audio(args.audio)
        print(f"audio -> {args.audio}")
        if not args.video:
            return

    if args.video:
        audio = args.audio or "/tmp/astral-audio.wav"
        if not os.path.exists(audio):
            synth_audio(audio)
        frames_dir = args.frames_dir
        if frames_dir:
            os.makedirs(frames_dir, exist_ok=True)
        cmd = ["ffmpeg", "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "pipe:0",
               "-i", audio,
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
               "-preset", "medium", "-movflags", "+faststart",
               "-c:a", "aac", "-b:a", "128k", "-shortest",
               args.video]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        total = int(DURATION * FPS)
        for fi in range(total):
            img = frame_at(fi / FPS)
            try:
                proc.stdin.write(img.tobytes())
            except BrokenPipeError:
                break
            if frames_dir:
                img.save(os.path.join(frames_dir, f"f{fi:04d}.png"))
            if fi % 120 == 0:
                print(f"frame {fi}/{total}", flush=True)
        proc.stdin.close()
        proc.wait()
        if proc.returncode != 0:
            print("ffmpeg failed", file=sys.stderr)
            sys.exit(1)
        print(f"video -> {args.video}")


if __name__ == "__main__":
    main()
