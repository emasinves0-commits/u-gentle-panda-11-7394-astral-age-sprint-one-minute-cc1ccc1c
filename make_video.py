#!/usr/bin/env python3
"""AURELION — The Unfinished Sigil.

Procedural generator for a 60-second vertical pilot of an 80s New Age
space-magic fantasy series. Everything is drawn and synthesized by this
program: the hooded traveller Kael Aurelion, the Mirror Warden, the
nebula skies of Veyra, chrome sacred geometry, glowing sigils, crystals,
and a synth-pad score. No borrowed art, music, logos, or characters.

The story the eight shots tell: Kael carries an unfinished sigil — a
broken ring of eight strokes. Each shot completes one more stroke. The
Mirror Warden tries to close the Star Gate before the ring is whole.
In the final shot the sigil completes, the sky answers, and the framing
rhymes with the first shot so the traveller is remembered.

Output: video.mp4 (720x1280, H.264 + AAC, 60 s) in this directory.
Run:    python3 make_video.py
Needs:  Pillow, numpy, ffmpeg on PATH.
"""

import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 720, 1280
FPS = 24
DURATION = 60.0
SHOTS = 8
SHOT_LEN = DURATION / SHOTS
SS = 2  # supersampling factor for character / sigil layers
SEED = 1984

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_MP4 = os.path.join(HERE, "video.mp4")
OUT_WAV = os.path.join(HERE, "_score.wav")

rng = np.random.RandomState(SEED)

# ---------------------------------------------------------------- palette
DEEP = (10, 6, 34)
VIOLET = (58, 16, 110)
MAGENTA = (196, 38, 140)
PINK = (255, 110, 190)
TEAL = (16, 170, 180)
CYAN = (110, 240, 255)
GOLD = (255, 196, 86)
AMBER = (255, 170, 60)
CLOAK = (14, 92, 104)
CLOAK_D = (8, 48, 62)
LINING = (168, 30, 110)
MASK = (240, 214, 150)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def smooth(a, b, x):
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- nebula
def nebula_layer(w, h, hue_mix, seed):
    """Airbrushed nebula: layered radial colour clouds over deep space."""
    r = np.random.RandomState(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base = np.zeros((h, w, 3), np.float32)
    top = np.array(lerp(DEEP, VIOLET, hue_mix), np.float32)
    bot = np.array(lerp(VIOLET, DEEP, hue_mix), np.float32)
    t = (yy / h)[..., None]
    base[:] = top[None, None, :] * (1 - t) + bot[None, None, :] * t
    palettes = [
        [MAGENTA, VIOLET, PINK, (90, 40, 180), TEAL, (30, 90, 200)],
        [TEAL, CYAN, (30, 90, 200), VIOLET, MAGENTA, PINK],
        [VIOLET, MAGENTA, (90, 40, 180), PINK, TEAL, CYAN],
        [(30, 90, 200), TEAL, VIOLET, MAGENTA, CYAN, PINK],
        [MAGENTA, PINK, VIOLET, TEAL, (90, 40, 180), CYAN],
        [GOLD, MAGENTA, PINK, VIOLET, TEAL, (90, 40, 180)],
        [CYAN, TEAL, (255, 230, 170), MAGENTA, VIOLET, PINK],
        [MAGENTA, PINK, TEAL, CYAN, VIOLET, GOLD],
    ]
    palette = palettes[int(hue_mix * 8) % 8] if hue_mix < 1 else palettes[0]
    for i in range(26):
        cx, cy = r.uniform(0, w), r.uniform(0, h)
        rad = r.uniform(w * 0.18, w * 0.55)
        col = np.array(palette[i % len(palette)], np.float32)
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)
        g = np.exp(-d2 * 2.2)[..., None]
        base += g * col[None, None, :] * r.uniform(0.16, 0.42)
    for i in range(4):  # bright nebula cores
        cx, cy = r.uniform(w * 0.15, w * 0.85), r.uniform(h * 0.1, h * 0.75)
        rad = r.uniform(w * 0.08, w * 0.16)
        col = np.array([PINK, CYAN, GOLD, (255, 255, 255)][i], np.float32)
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)
        base += np.exp(-d2 * 2.6)[..., None] * col[None, None, :] * 0.35
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
    img = img.filter(ImageFilter.GaussianBlur(6))
    return img.convert("RGBA")


def starfield(w, h, seed, n=240):
    r = np.random.RandomState(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for _ in range(n):
        x, y = r.uniform(0, w), r.uniform(0, h)
        s = r.uniform(0.6, 2.4)
        a = int(r.uniform(90, 255))
        tint = [(255, 255, 255), (200, 230, 255), (255, 230, 200)][r.randint(3)]
        d.ellipse([x - s, y - s, x + s, y + s], fill=tint + (a,))
    for _ in range(26):  # bright stars with cross flares
        x, y = r.uniform(0, w), r.uniform(0, h * 0.8)
        L = r.uniform(7, 16)
        d.line([x - L, y, x + L, y], fill=(255, 255, 255, 150), width=1)
        d.line([x, y - L, x, y + L], fill=(255, 255, 255, 150), width=1)
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255, 255))
    return img


def chrome_gradient(w, h, horizontal=False):
    """80s chrome: dark / bright / horizon / cyan bands."""
    stops = [(0.0, (24, 30, 52)), (0.30, (120, 140, 170)), (0.46, (245, 250, 255)),
             (0.52, (90, 110, 140)), (0.62, (40, 60, 90)), (0.78, (150, 220, 240)),
             (1.0, (30, 40, 70))]
    n = w if horizontal else h
    ramp = np.zeros((n, 3), np.float32)
    for i in range(n):
        t = i / max(1, n - 1)
        for j in range(len(stops) - 1):
            if stops[j][0] <= t <= stops[j + 1][0]:
                f = (t - stops[j][0]) / (stops[j + 1][0] - stops[j][0])
                ramp[i] = [stops[j][1][k] + (stops[j + 1][1][k] - stops[j][1][k]) * f
                           for k in range(3)]
                break
    arr = np.tile(ramp[:, None, :], (1, w, 1)) if not horizontal else \
        np.tile(ramp[None, :, :], (h, 1, 1))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def chrome_shape(size, draw_fn):
    """Render a chrome-filled shape: draw_fn(mask_draw, w, h) paints white."""
    w, h = size
    mask = Image.new("L", (w, h), 0)
    draw_fn(ImageDraw.Draw(mask), w, h)
    grad = chrome_gradient(w, h)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    edge = mask.filter(ImageFilter.FIND_EDGES).point(lambda v: min(255, v * 2))
    hi = Image.new("RGBA", (w, h), (220, 245, 255, 255))
    out.paste(hi, (0, 0), edge)
    return out


def crystal(w, h, tint):
    """A faceted crystal shard with a lit edge and a glowing base."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tip = (w * 0.5, 0)
    left = (w * 0.08, h * 0.42)
    right = (w * 0.92, h * 0.42)
    bl = (w * 0.22, h)
    br = (w * 0.78, h)
    mid = (w * 0.5, h * 0.42)
    dark = lerp(tint, DEEP, 0.45)
    light = lerp(tint, (255, 255, 255), 0.45)
    d.polygon([tip, left, mid], fill=dark + (255,))
    d.polygon([tip, mid, right], fill=light + (255,))
    d.polygon([left, bl, mid], fill=lerp(dark, DEEP, 0.3) + (255,))
    d.polygon([mid, br, right], fill=tint + (255,))
    d.line([tip, mid], fill=(255, 255, 255, 230), width=max(2, w // 40))
    d.line([tip, left], fill=(255, 255, 255, 140), width=max(1, w // 60))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([w * 0.1, h * 0.8, w * 0.9, h * 1.05], fill=tint + (120,))
    glow = glow.filter(ImageFilter.GaussianBlur(w // 8))
    glow.alpha_composite(img)
    return glow


def crystal_field(w, h, seed, base_y, tint, n=9, scale=1.0):
    r = np.random.RandomState(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for i in range(n):
        cw = int(r.uniform(40, 110) * scale)
        ch = int(cw * r.uniform(1.4, 2.6))
        x = int((i + r.uniform(0.1, 0.9)) * w / n - cw / 2)
        c = crystal(cw, ch, tint)
        img.alpha_composite(c, (x, int(base_y - ch + r.uniform(-6, 42))))
    return img


# ---------------------------------------------------------------- traveller
def _bell_points(cx, top_y, hem_y, top_half, hem_half, sway_px, n=14):
    """Curved cloak silhouette: narrow shoulders flaring to a wide hem."""
    pts = []
    for i in range(n + 1):
        t = i / n
        y = top_y + (hem_y - top_y) * t
        half = top_half + (hem_half - top_half) * (t ** 1.35)
        pts.append((cx - half + sway_px * t, y))
    for i in range(n, -1, -1):
        t = i / n
        y = top_y + (hem_y - top_y) * t
        half = top_half + (hem_half - top_half) * (t ** 1.35)
        pts.append((cx + half + sway_px * t, y))
    return pts


def _sparkle(d, x, y, r, colour, alpha=255):
    """Four-point star sparkle (concave diamond)."""
    pts = [(x, y - r), (x + r * 0.22, y - r * 0.22), (x + r, y), (x + r * 0.22, y + r * 0.22),
           (x, y + r), (x - r * 0.22, y + r * 0.22), (x - r, y), (x - r * 0.22, y - r * 0.22)]
    d.polygon(pts, fill=colour + (alpha,))


def draw_traveller(scale=1.0, pose="hero", sway=0.0, star_glow=1.0, bust=False):
    """Kael Aurelion, the hooded traveller.

    Design locks (identical in every shot so the character is remembered):
    bell-shaped teal cloak with magenta lining and sash, rounded cowl hood
    under a tilted chrome halo-ring, pale-gold crescent mask with two amber
    sparkle eyes, and a staff whose chrome torus traps a small white star.
    Drawn supersampled, then downscaled for clean edges.
    """
    w, h = int(440 * SS), int(660 * SS)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w // 2
    sway_px = int(sway * 12 * SS)
    raise_arm = 1.0 if pose in ("raise", "finale") else 0.0
    walk = 1.0 if pose == "walk" else 0.0
    hem_y = h - 8 * SS
    shoulder_y = int(h * 0.36)

    # soft aura behind the figure so the silhouette lifts off the nebula
    aura = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ad = ImageDraw.Draw(aura)
    ad.ellipse([cx - 150 * SS, int(h * 0.04), cx + 150 * SS, int(h * 0.96)],
               fill=(120, 220, 255, 46))
    img.alpha_composite(aura.filter(ImageFilter.GaussianBlur(30 * SS)))
    d = ImageDraw.Draw(img)

    # cloak: curved bell, teal gradient body, magenta lining at the hem
    outer = _bell_points(cx, shoulder_y, hem_y, 58 * SS, 118 * SS, sway_px)
    d.polygon(outer, fill=CLOAK_D + (255,))
    inner = _bell_points(cx, shoulder_y + 10 * SS, hem_y - 4 * SS, 48 * SS, 104 * SS, sway_px)
    d.polygon(inner, fill=CLOAK + (255,))
    # lit centre panel
    panel = _bell_points(cx, shoulder_y + 16 * SS, hem_y - 30 * SS, 26 * SS, 52 * SS, sway_px)
    d.polygon(panel, fill=lerp(CLOAK, CYAN, 0.16) + (255,))
    # magenta lining band + tattered hem points
    d.polygon([(cx - 104 * SS + sway_px, hem_y - 30 * SS), (cx + 104 * SS + sway_px, hem_y - 30 * SS),
               (cx + 112 * SS + sway_px, hem_y), (cx - 112 * SS + sway_px, hem_y)],
              fill=LINING + (255,))
    for tx in (-70, -24, 22, 68):
        d.polygon([(cx + tx * SS + sway_px, hem_y - 2 * SS),
                   (cx + (tx + 12) * SS + sway_px, hem_y - 2 * SS),
                   (cx + (tx + 6) * SS + sway_px, hem_y + 8 * SS)], fill=LINING + (255,))
    # fold shading following the bell curve
    for fx in (-44, -18, 10, 36):
        pts = []
        for i in range(9):
            t = i / 8
            y = shoulder_y + 24 * SS + (hem_y - shoulder_y - 50 * SS) * t
            x = cx + fx * SS * (1 + 0.9 * t) + sway_px * t
            pts.append((x, y))
        d.line(pts, fill=lerp(CLOAK, DEEP, 0.4) + (150,), width=4 * SS)
    # rim light: cyan left edge, magenta right edge
    left_edge = [(cx - (58 + 60 * (i / 10) ** 1.35) * SS + sway_px * (i / 10),
                  shoulder_y + (hem_y - shoulder_y) * (i / 10)) for i in range(11)]
    right_edge = [(cx + (58 + 60 * (i / 10) ** 1.35) * SS + sway_px * (i / 10),
                   shoulder_y + (hem_y - shoulder_y) * (i / 10)) for i in range(11)]
    d.line(left_edge, fill=CYAN + (210,), width=4 * SS)
    d.line(right_edge, fill=PINK + (190,), width=4 * SS)
    # magenta sash across the chest
    d.polygon([(cx - 50 * SS, shoulder_y + 58 * SS), (cx + 50 * SS, shoulder_y + 96 * SS),
               (cx + 50 * SS, shoulder_y + 118 * SS), (cx - 50 * SS, shoulder_y + 80 * SS)],
              fill=LINING + (255,))
    # gold clasp ring with a star, on the sash
    clasp_y = shoulder_y + 88 * SS
    d.ellipse([cx - 15 * SS, clasp_y - 15 * SS, cx + 15 * SS, clasp_y + 15 * SS],
              outline=GOLD + (255,), width=4 * SS)
    _sparkle(d, cx, clasp_y, 9 * SS, (255, 255, 255))

    # hood: rounded cowl draping over the shoulders
    hood_top = int(h * 0.075)
    hood_pts = []
    for i in range(21):
        a = math.pi * (i / 20)
        x = cx + math.cos(a) * 62 * SS
        y = shoulder_y + 14 * SS - math.sin(a) * (shoulder_y - hood_top)
        hood_pts.append((x, y))
    d.polygon(hood_pts, fill=CLOAK + (255,))
    # hood highlight sweep (upper-left light)
    hl = []
    for i in range(11):
        a = math.pi * (0.55 + 0.4 * (i / 10))
        x = cx + math.cos(a) * 56 * SS
        y = shoulder_y + 10 * SS - math.sin(a) * (shoulder_y - hood_top - 8 * SS)
        hl.append((x, y))
    d.line(hl, fill=lerp(CLOAK, CYAN, 0.45) + (255,), width=6 * SS)
    # inner hood shadow ring around the face
    face_y = hood_top + 62 * SS
    d.ellipse([cx - 40 * SS, face_y - 44 * SS, cx + 40 * SS, face_y + 48 * SS],
              fill=(18, 12, 34, 255))

    # crescent mask: pale-gold crescent cradling the dark face
    mask_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    md = ImageDraw.Draw(mask_layer)
    md.ellipse([cx - 38 * SS, face_y - 42 * SS, cx + 38 * SS, face_y + 46 * SS],
               fill=MASK + (255,))
    md.ellipse([cx - 22 * SS, face_y - 40 * SS, cx + 44 * SS, face_y + 42 * SS],
               fill=(0, 0, 0, 0))
    # punch the bite out via alpha
    bite = Image.new("L", (w, h), 255)
    bd = ImageDraw.Draw(bite)
    bd.ellipse([cx - 22 * SS, face_y - 40 * SS, cx + 44 * SS, face_y + 42 * SS], fill=0)
    alpha = mask_layer.getchannel("A")
    from PIL import ImageChops
    mask_layer.putalpha(ImageChops.multiply(alpha, bite))
    img.alpha_composite(mask_layer)
    d = ImageDraw.Draw(img)
    # amber sparkle eyes with glow
    eye_glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    eg = ImageDraw.Draw(eye_glow)
    for ex in (-15, 15):
        eg.ellipse([cx + ex * SS - 12 * SS, face_y - 10 * SS, cx + ex * SS + 12 * SS, face_y + 14 * SS],
                   fill=AMBER + (110,))
    img.alpha_composite(eye_glow.filter(ImageFilter.GaussianBlur(6 * SS)))
    d = ImageDraw.Draw(img)
    for ex in (-15, 15):
        _sparkle(d, cx + ex * SS, face_y + 2 * SS, 8 * SS, AMBER)
        d.ellipse([cx + ex * SS - 2 * SS, face_y, cx + ex * SS + 2 * SS, face_y + 4 * SS],
                  fill=(255, 255, 255, 255))

    # chrome halo-ring ABOVE the hood, tilted like a planet's ring
    ring = chrome_shape((int(200 * SS), int(64 * SS)),
                        lambda dd, ww, hh: dd.ellipse([4, hh * 0.30, ww - 4, hh * 0.70],
                                                      outline=(255,), width=7 * SS))
    ring = ring.rotate(12, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(ring, (cx - ring.width // 2, hood_top - 44 * SS))
    d = ImageDraw.Draw(img)

    # staff: dark rod, slim chrome torus, trapped white star
    hand_x = cx + int((72 + 34 * raise_arm) * SS)
    hand_y = int(shoulder_y + (74 - 150 * raise_arm) * SS + walk * 8 * SS * math.sin(sway * 6))
    top_y = max(int(34 * SS), hand_y - int(205 * SS))
    d.line([hand_x, hem_y - 12 * SS, hand_x, top_y + 24 * SS],
           fill=(42, 32, 54, 255), width=6 * SS)
    d.line([hand_x, hem_y - 12 * SS, hand_x, top_y + 24 * SS],
           fill=(140, 118, 180, 150), width=2 * SS)
    torus = chrome_shape((int(58 * SS), int(58 * SS)),
                         lambda dd, ww, hh: dd.ellipse([5, 5, ww - 5, hh - 5],
                                                       outline=(255,), width=6 * SS))
    img.alpha_composite(torus, (hand_x - torus.width // 2, top_y - 4 * SS))
    d = ImageDraw.Draw(img)
    d.line([cx + 46 * SS, shoulder_y + 30 * SS, hand_x, hand_y],
           fill=CLOAK + (255,), width=15 * SS)
    d.line([cx + 46 * SS, shoulder_y + 30 * SS, hand_x, hand_y],
           fill=PINK + (120,), width=3 * SS)
    d.ellipse([hand_x - 8 * SS, hand_y - 8 * SS, hand_x + 8 * SS, hand_y + 8 * SS],
              fill=MASK + (255,))
    star_c = (hand_x, top_y + 25 * SS)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    R = int((30 + 34 * star_glow) * SS)
    gd.ellipse([star_c[0] - R, star_c[1] - R, star_c[0] + R, star_c[1] + R],
               fill=(255, 240, 200, int(130 * star_glow)))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(15 * SS)))
    d = ImageDraw.Draw(img)
    _sparkle(d, star_c[0], star_c[1], int(17 * SS * (0.6 + 0.4 * star_glow)), (255, 252, 230))
    d.ellipse([star_c[0] - 4 * SS, star_c[1] - 4 * SS, star_c[0] + 4 * SS, star_c[1] + 4 * SS],
              fill=(255, 255, 255, 255))

    if bust:
        img = img.crop((cx - 170 * SS, 0, cx + 170 * SS, int(h * 0.55)))
        # fade the bottom edge into transparency so the bust floats in nebula
        fade = Image.new("L", (img.width, img.height), 255)
        fd = ImageDraw.Draw(fade)
        for yy in range(img.height):
            a = 255 if yy < img.height * 0.72 else int(255 * (1 - (yy - img.height * 0.72) / (img.height * 0.28)))
            fd.line([(0, yy), (img.width, yy)], fill=a)
        from PIL import ImageChops as _IC
        img.putalpha(_IC.multiply(img.getchannel("A"), fade))
    out_w, out_h = int(img.width / SS * scale), int(img.height / SS * scale)
    return img.resize((out_w, out_h), Image.LANCZOS), (star_c[0] / SS * scale, star_c[1] / SS * scale)


def draw_warden(scale=1.0, crack=0.0, shield_up=True):
    """The Mirror Warden: faceted chrome figure with shoulder yoke, ring
    belt, horizontal ring-halo, cyan core, and a round mirror shield.
    Faceless — two thin cyan eye-slits. Built from vertical chrome facets
    so it reads as a constructed statue, not a flat slab."""
    w, h = int(380 * SS), int(620 * SS)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cx = w // 2
    shoulder_y = int(h * 0.30)
    hem_y = h - 6 * SS
    # robe: three vertical chrome facets (dark / bright / mid)
    robe = [(cx - 86 * SS, shoulder_y), (cx + 86 * SS, shoulder_y),
            (cx + 108 * SS, hem_y), (cx - 108 * SS, hem_y)]
    base = chrome_shape((w, h), lambda dd, ww, hh: dd.polygon(robe, fill=(255,)))
    img.alpha_composite(base)
    d = ImageDraw.Draw(img)
    d.polygon([(cx - 86 * SS, shoulder_y), (cx - 26 * SS, shoulder_y),
               (cx - 34 * SS, hem_y), (cx - 108 * SS, hem_y)], fill=(52, 70, 100, 255))
    d.polygon([(cx + 30 * SS, shoulder_y), (cx + 86 * SS, shoulder_y),
               (cx + 108 * SS, hem_y), (cx + 40 * SS, hem_y)], fill=(96, 120, 150, 255))
    d.line([cx - 26 * SS, shoulder_y, cx - 34 * SS, hem_y], fill=(235, 248, 255, 230), width=3 * SS)
    d.line([cx + 30 * SS, shoulder_y, cx + 40 * SS, hem_y], fill=(235, 248, 255, 180), width=3 * SS)
    # shoulder yoke: wide chrome collar
    yoke = chrome_shape((int(240 * SS), int(56 * SS)),
                        lambda dd, ww, hh: dd.polygon(
                            [(0, hh), (ww * 0.18, 0), (ww * 0.82, 0), (ww, hh)], fill=(255,)))
    img.alpha_composite(yoke, (cx - yoke.width // 2, shoulder_y - 30 * SS))
    d = ImageDraw.Draw(img)
    # ring belt
    belt_y = int(h * 0.58)
    d.rectangle([cx - 96 * SS, belt_y, cx + 96 * SS, belt_y + 14 * SS], fill=(200, 225, 245, 255))
    d.rectangle([cx - 96 * SS, belt_y + 5 * SS, cx + 96 * SS, belt_y + 8 * SS], fill=(70, 95, 130, 255))
    # arms: left arm holds the shield forward, right arm hangs
    d.line([cx + 78 * SS, shoulder_y + 10 * SS, cx + 104 * SS, int(h * 0.62)],
           fill=(120, 145, 175, 255), width=16 * SS)
    d.line([cx - 78 * SS, shoulder_y + 10 * SS, cx - 118 * SS, int(h * 0.46)],
           fill=(140, 165, 195, 255), width=16 * SS)
    # head: chrome oval, faceless, cyan eye-slits
    head = chrome_shape((int(118 * SS), int(148 * SS)),
                        lambda dd, ww, hh: dd.ellipse([4, 4, ww - 4, hh - 4], fill=(255,)))
    img.alpha_composite(head, (cx - head.width // 2, int(h * 0.045)))
    d = ImageDraw.Draw(img)
    ey = int(h * 0.155)
    for ex in (-22, 22):
        d.line([cx + (ex - 12) * SS, ey, cx + (ex + 12) * SS, ey], fill=CYAN + (255,), width=4 * SS)
    # horizontal ring-halo (contrasts Kael's tilted ring)
    ring = chrome_shape((int(214 * SS), int(56 * SS)),
                        lambda dd, ww, hh: dd.ellipse([4, hh * 0.30, ww - 4, hh * 0.70],
                                                      outline=(255,), width=7 * SS))
    img.alpha_composite(ring, (cx - ring.width // 2, int(h * 0.012)))
    d = ImageDraw.Draw(img)
    # chest core
    cy = int(h * 0.43)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([cx - 34 * SS, cy - 34 * SS, cx + 34 * SS, cy + 34 * SS], fill=CYAN + (90,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(10 * SS)))
    d = ImageDraw.Draw(img)
    d.ellipse([cx - 15 * SS, cy - 15 * SS, cx + 15 * SS, cy + 15 * SS], fill=CYAN + (255,))
    d.ellipse([cx - 24 * SS, cy - 24 * SS, cx + 24 * SS, cy + 24 * SS],
              outline=(210, 245, 255, 220), width=3 * SS)
    if shield_up:
        sx, sy = cx - int(128 * SS), int(h * 0.47)
        R = int(72 * SS)
        shield = Image.new("RGBA", (R * 2, R * 2), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shield)
        for rr in range(R, 0, -5):
            t = rr / R
            sd.ellipse([R - rr, R - rr, R + rr, R + rr],
                       fill=lerp((245, 252, 255), (80, 120, 170), t) + (255,))
        sd.ellipse([R - R * 0.6, R - R * 0.78, R + R * 0.05, R - R * 0.1],
                   fill=(255, 255, 255, 130))
        sd.ellipse([2, 2, R * 2 - 2, R * 2 - 2], outline=(235, 248, 255, 255), width=6 * SS)
        if crack > 0:
            r2 = np.random.RandomState(7)
            for i in range(int(4 + crack * 7)):
                ang = r2.uniform(0, 6.28)
                x2 = R + math.cos(ang) * R * (0.35 + 0.6 * crack) * r2.uniform(0.6, 1.0)
                y2 = R + math.sin(ang) * R * (0.35 + 0.6 * crack) * r2.uniform(0.6, 1.0)
                mx = R + math.cos(ang + 0.35) * R * 0.35
                my = R + math.sin(ang + 0.35) * R * 0.35
                sd.line([R, R, mx, my, x2, y2], fill=(16, 26, 46, 255), width=4 * SS)
                sd.line([mx, my, mx + math.cos(ang + 1.1) * R * 0.22,
                         my + math.sin(ang + 1.1) * R * 0.22], fill=(16, 26, 46, 255), width=3 * SS)
        img.alpha_composite(shield, (sx - R, sy - R))
    out_w, out_h = int(img.width / SS * scale), int(img.height / SS * scale)
    return img.resize((out_w, out_h), Image.LANCZOS)


# ---------------------------------------------------------------- sigil
_SIGIL_CACHE = {}


def draw_sigil(strokes, size=420, rot=0.0, complete_pulse=0.0):
    key = (strokes, size, round(complete_pulse * 4))
    base = _SIGIL_CACHE.get(key)
    if base is None:
        base = _draw_sigil_base(strokes, size, complete_pulse)
        _SIGIL_CACHE[key] = base
    if rot % 360 == 0:
        return base
    return base.rotate(rot % 360, resample=Image.BICUBIC)


def _draw_sigil_base(strokes, size=420, complete_pulse=0.0):
    """The unfinished sigil: a ring of 8 strokes that completes one stroke
    per shot. Stroke 3 adds the inner triangle; stroke 8 lights the
    centre star. Original geometric glyphs only (ticks, dots, triangles).
    """
    s = int(size * SS)
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = s / 2
    R = s * 0.40
    width = max(3, int(11 * SS))
    # faint full ring ghost so the missing strokes read as "unfinished"
    d.ellipse([c - R, c - R, c + R, c + R], outline=(160, 200, 255, 95), width=width)
    for i in range(8):
        a0 = -90 + i * 45
        if i < strokes:
            col = lerp(CYAN, GOLD, i / 7.0)
            d.arc([c - R, c - R, c + R, c + R], start=a0 + 4, end=a0 + 41,
                  fill=col + (255,), width=width)
            # glyph tick at the stroke's middle
            am = math.radians(a0 + 22.5)
            gx, gy = c + math.cos(am) * R * 0.82, c + math.sin(am) * R * 0.82
            if i % 3 == 0:
                d.polygon([(gx, gy - 9 * SS), (gx - 8 * SS, gy + 7 * SS),
                           (gx + 8 * SS, gy + 7 * SS)], fill=col + (255,))
            elif i % 3 == 1:
                d.ellipse([gx - 5 * SS, gy - 5 * SS, gx + 5 * SS, gy + 5 * SS], fill=col + (255,))
            else:
                d.line([gx - 8 * SS, gy, gx + 8 * SS, gy], fill=col + (255,), width=3 * SS)
                d.line([gx, gy - 8 * SS, gx, gy + 8 * SS], fill=col + (255,), width=3 * SS)
    if strokes >= 3:
        pts = []
        for k in range(3):
            a = math.radians(-90 + k * 120)
            pts.append((c + math.cos(a) * R * 0.58, c + math.sin(a) * R * 0.58))
        d.polygon(pts, outline=GOLD + (230,), width=max(2, int(4 * SS)))
    if strokes >= 8:
        L = R * (0.30 + 0.10 * complete_pulse)
        d.line([c - L, c, c + L, c], fill=(255, 255, 255, 255), width=5 * SS)
        d.line([c, c - L, c, c + L], fill=(255, 255, 255, 255), width=5 * SS)
        d.ellipse([c - 10 * SS, c - 10 * SS, c + 10 * SS, c + 10 * SS], fill=GOLD + (255,))
    glow = img.filter(ImageFilter.GaussianBlur(10 * SS))
    out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(img)
    return out.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- scenes
BW, BH = 800, 1422  # background canvas (zoom headroom over 720x1280)


def pyramid(w, h):
    """Floating chrome pyramid: bright left facet, darker right facet,
    a small orbiting ring, and a glow pool beneath."""
    img = Image.new("RGBA", (w, int(h * 1.18)), (0, 0, 0, 0))
    left = chrome_shape((w, h), lambda dd, ww, hh: dd.polygon(
        [(ww * 0.5, 0), (ww * 0.5, hh), (0, hh)], fill=(255,)))
    right = chrome_shape((w, h), lambda dd, ww, hh: dd.polygon(
        [(ww * 0.5, 0), (ww, hh), (ww * 0.5, hh)], fill=(255,)))
    right = right.point(lambda v: int(v * 0.62))
    img.alpha_composite(left)
    img.alpha_composite(right)
    d = ImageDraw.Draw(img)
    d.line([w * 0.5, 0, w * 0.5, h], fill=(255, 255, 255, 220), width=3)
    d.line([w * 0.5, 0, 0, h], fill=(220, 245, 255, 180), width=2)
    d.line([w * 0.5, 0, w, h], fill=(220, 245, 255, 140), width=2)
    ring = chrome_shape((int(w * 0.52), int(w * 0.16)),
                        lambda dd, ww, hh: dd.ellipse([3, hh * 0.3, ww - 3, hh * 0.7],
                                                      outline=(255,), width=5))
    img.alpha_composite(ring, (int(w * 0.24), int(h * 0.42)))
    glow = Image.new("RGBA", (w, int(h * 0.3)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([w * 0.18, 0, w * 0.82, h * 0.24], fill=(140, 220, 255, 90))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(12)), (0, h))
    return img


def gate_rings(w, h, openness):
    """Concentric chrome gate rings; openness 0=closed disc, 1=open."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    c = (w / 2, h / 2)
    for i, fr in enumerate((0.48, 0.38, 0.28)):
        R = w * fr
        ring = chrome_shape((int(R * 2) + 8, int(R * 2) + 8),
                            lambda dd, ww, hh: dd.ellipse([5, 5, ww - 5, hh - 5],
                                                          outline=(255,), width=9))
        img.alpha_composite(ring, (int(c[0] - ring.width / 2), int(c[1] - ring.height / 2)))
    d = ImageDraw.Draw(img)
    inner = w * 0.24 * (0.25 + 0.75 * openness)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([c[0] - inner, c[1] - inner, c[0] + inner, c[1] + inner],
               fill=(255, 230, 170, int(120 + 120 * openness)))
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)
    d.ellipse([c[0] - inner * 0.55, c[1] - inner * 0.55, c[0] + inner * 0.55, c[1] + inner * 0.55],
              fill=(255, 250, 230, int(200 * openness + 40)))
    return img


def ridge(w, h, seed):
    """Dark crystal ridge silhouette the traveller stands on."""
    r = np.random.RandomState(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(0, h)]
    x = 0
    while x < w:
        pts.append((x, h - r.uniform(h * 0.25, h * 0.55)))
        x += r.uniform(30, 90)
    pts.append((w, h))
    d.polygon(pts, fill=(16, 10, 38, 255))
    d.line(pts[1:], fill=CYAN + (120,), width=3)
    return img


def aurora(w, h, phase):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for band, col in enumerate((TEAL, MAGENTA, CYAN)):
        pts = []
        for x in range(0, w + 20, 20):
            y = h * (0.10 + band * 0.07) + math.sin(x / w * 6.28 + phase + band) * 26
            pts.append((x, y))
        for x in range(w, -20, -20):
            y = h * (0.20 + band * 0.07) + math.sin(x / w * 6.28 + phase + band) * 26
            pts.append((x, y))
        d.polygon(pts, fill=col + (46,))
    return img.filter(ImageFilter.GaussianBlur(14))


def build_backgrounds():
    bgs = []
    hues = [0.02, 0.14, 0.27, 0.39, 0.52, 0.64, 0.77, 0.89]
    for i in range(SHOTS):
        bg = nebula_layer(BW, BH, hues[i], SEED + i * 13)
        bg.alpha_composite(starfield(BW, BH, SEED + 100 + i))
        bgs.append(bg)
    # shot 1 & 8: chrome pyramid + crystal ridge (the rhyming frame)
    for i in (0, 7):
        pyr = pyramid(380, 340)
        bgs[i].alpha_composite(pyr, (BW - 430, int(BH * 0.30)))
        bgs[i].alpha_composite(ridge(BW, 300, SEED + 5), (0, BH - 300))
        bgs[i].alpha_composite(crystal_field(BW, 260, SEED + i, 260, TEAL, n=8, scale=0.9),
                               (0, BH - 270))
    # shot 2: causeway crystals + distant gate
    bgs[1].alpha_composite(gate_rings(360, 360, 0.15), (BW // 2 - 180, int(BH * 0.16)))
    bgs[1].alpha_composite(crystal_field(BW, 420, SEED + 2, 420, CYAN, n=11, scale=1.1),
                           (0, BH - 430))
    # shot 4/5/7: the Star Gate large
    for i, op in ((3, 0.1), (4, 0.25), (6, 1.0)):
        bgs[i].alpha_composite(gate_rings(560, 560, op), (BW // 2 - 280, int(BH * 0.10)))
        bgs[i].alpha_composite(crystal_field(BW, 300, SEED + i, 300, MAGENTA, n=9, scale=0.9),
                               (0, BH - 310))
    # shot 6: crystal sea
    bgs[5].alpha_composite(crystal_field(BW, 560, SEED + 6, 560, GOLD, n=13, scale=1.5),
                           (0, BH - 570))
    return bgs


def light_pillars(w, h, t):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = np.random.RandomState(SEED + 6)
    for i in range(9):
        x = (i + 0.5) * w / 9 + r.uniform(-16, 16)
        flick = 0.6 + 0.4 * math.sin(t * 3.1 + i * 1.7)
        ww = 9 + 6 * flick
        d.rectangle([x - ww, h * 0.25, x + ww, h], fill=(255, 236, 190, int(55 * flick)))
        d.rectangle([x - ww * 0.35, h * 0.25, x + ww * 0.35, h], fill=(255, 250, 230, int(120 * flick)))
    return img.filter(ImageFilter.GaussianBlur(6))


def beam(p0, p1, width, colour, alpha):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line([p0, p1], fill=colour + (alpha,), width=width)
    d.line([p0, p1], fill=(255, 255, 255, min(255, alpha + 60)), width=max(2, width // 3))
    return img.filter(ImageFilter.GaussianBlur(3))


_PR = np.random.RandomState(SEED + 77)
_PX = _PR.uniform(0, W, 70)
_PY = _PR.uniform(0, H, 70)
_PS = _PR.uniform(8, 30, 70)
_PP = _PR.uniform(0, 6.28, 70)


def particles(t, n=70):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    xs, ys, sp, ph = _PX, _PY, _PS, _PP
    for i in range(n):
        x = (xs[i] + math.sin(t * 0.7 + ph[i]) * 14) % W
        y = (ys[i] - t * sp[i]) % H
        s = 1.6 + 1.4 * math.sin(t * 2 + ph[i])
        a = int(90 + 70 * math.sin(t * 2.3 + ph[i]))
        d.ellipse([x - s, y - s, x + s, y + s], fill=(220, 245, 255, max(0, a)))
    return img


def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xx - W / 2) / (W / 2)
    dy = (yy - H / 2) / (H / 2)
    v = np.clip(1 - 0.42 * (dx * dx + dy * dy), 0, 1)
    return v[..., None]


VIG = vignette()
# Static grain (one fixed noise field): animated per-frame grain destroys
# H.264 inter-frame prediction and balloons the file past the 100 MiB cap.
GRAIN = np.random.RandomState(SEED + 5).normal(0, 1.6, (H, W, 1)).astype(np.float32)


def finish(frame, t):
    arr = np.asarray(frame).astype(np.float32)
    arr *= VIG
    arr = np.clip(arr + GRAIN, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def title_text(img, alpha):
    if alpha <= 0:
        return img
    d = ImageDraw.Draw(img, "RGBA")
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 44)
        small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 25)
    except Exception:
        font = ImageFont.load_default()
        small = font
    a = int(255 * alpha)
    d.text((W // 2, H - 210), "AURELION", font=font, anchor="mm",
           fill=(255, 240, 210, a), stroke_width=2, stroke_fill=(20, 10, 40, a))
    d.text((W // 2, H - 158), "THE UNFINISHED SIGIL", font=small, anchor="mm",
           fill=(190, 240, 255, a), stroke_width=1, stroke_fill=(20, 10, 40, a))
    return img


def paste_center(base, layer, cx, cy):
    base.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)))


def render_frame(t, bgs, cache):
    shot = min(SHOTS - 1, int(t / SHOT_LEN))
    lt = t - shot * SHOT_LEN
    frac = lt / SHOT_LEN
    # slow push-in: crop the oversized background
    zoom = 1.0 + 0.07 * frac
    cw, ch = int(BW / zoom), int(BH / zoom)
    ox, oy = (BW - cw) // 2, (BH - ch) // 2
    frame = bgs[shot].crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.LANCZOS)
    sway = t * 0.9

    if shot == 0:
        ignite = smooth(0.9, 2.0, lt)
        trav, star = cache["hero"]
        paste_center(frame, trav, W * 0.42, H * 0.585)
        sig = draw_sigil(1, size=300, rot=t * 6)
        sx, sy = W * 0.42 + star[0] - trav.width / 2, H * 0.585 + star[1] - trav.height / 2
        if ignite > 0:
            paste_center(frame, sig, sx, sy - 150)
    elif shot == 1:
        trav, _ = cache["walk"]
        x = W * (0.28 + 0.22 * frac)
        bob = math.sin(t * 5.2) * 5
        paste_center(frame, trav, x, H * 0.60 + bob)
        paste_center(frame, draw_sigil(2, size=275, rot=t * 6), W * 0.72, H * 0.185)
    elif shot == 2:
        trav, _ = cache["bust"]
        paste_center(frame, trav, W * 0.5, H * 0.52)
        paste_center(frame, draw_sigil(3, size=340, rot=t * 5), W * 0.5, H * 0.20)
    elif shot == 3:
        ward = cache["warden0"]
        paste_center(frame, ward, W * 0.56, H * 0.52)
        trav, _ = cache["hero_small"]
        paste_center(frame, trav, W * 0.25, H * 0.72)
        flick = 0.78 + 0.22 * math.sin(t * 9)
        sig = draw_sigil(3, size=230, rot=t * 6)
        sig.putalpha(sig.getchannel("A").point(lambda v: int(v * flick)))
        paste_center(frame, sig, W * 0.24, H * 0.44)
    elif shot == 4:
        ward = cache["warden0"]
        paste_center(frame, ward, W * 0.70, H * 0.48)
        trav, star = cache["raise"]
        paste_center(frame, trav, W * 0.26, H * 0.62)
        sx = W * 0.26 + star[0] - trav.width / 2
        sy = H * 0.62 + star[1] - trav.height / 2
        frame.alpha_composite(beam((sx, sy), (W * 0.60, H * 0.45), 20, CYAN, 190))
        paste_center(frame, draw_sigil(5, size=280, rot=t * 7), sx + 10, sy - 165)
    elif shot == 5:
        frame.alpha_composite(light_pillars(W, H, t))
        crack = smooth(1.0, 5.0, lt)
        ward = draw_warden(scale=0.92, crack=crack)
        paste_center(frame, ward, W * 0.68, H * 0.44)
        trav, _ = cache["raise"]
        paste_center(frame, trav, W * 0.32, H * 0.60)
        paste_center(frame, draw_sigil(6, size=320, rot=t * 7), W * 0.34, H * 0.165)
    elif shot == 6:
        trav, _ = cache["raise"]
        x = W * (0.38 + 0.10 * frac)
        paste_center(frame, trav, x, H * 0.62)
        paste_center(frame, draw_sigil(7, size=330, rot=t * 6), W * 0.5, H * 0.16)
    else:
        frame.alpha_composite(aurora(W, H, t * 0.6))
        trav, star = cache["hero"]
        paste_center(frame, trav, W * 0.42, H * 0.585)
        pulse = 0.5 + 0.5 * math.sin(t * 2.2)
        sx = W * 0.42 + star[0] - trav.width / 2
        sy = H * 0.585 + star[1] - trav.height / 2
        paste_center(frame, draw_sigil(8, size=380, rot=t * 5, complete_pulse=pulse), sx + 26, sy - 215)
        title_text(frame, smooth(3.2, 4.4, lt))

    frame.alpha_composite(particles(t))

    # crossfade into the next shot's first moments
    if shot < SHOTS - 1 and lt > SHOT_LEN - 0.6:
        nxt = render_frame_shot_only(shot + 1, 0.0, bgs, cache)
        a = (lt - (SHOT_LEN - 0.6)) / 0.6
        frame = Image.blend(frame.convert("RGB"), nxt, a).convert("RGBA")
    return finish(frame.convert("RGB"), t)


def render_frame_shot_only(shot, lt, bgs, cache):
    t = shot * SHOT_LEN + lt
    frame = bgs[shot].resize((W, H), Image.LANCZOS)
    if shot == 1:
        trav, _ = cache["walk"]
        paste_center(frame, trav, W * 0.30, H * 0.60)
    elif shot == 2:
        trav, _ = cache["bust"]
        paste_center(frame, trav, W * 0.5, H * 0.52)
    elif shot == 3:
        paste_center(frame, cache["warden0"], W * 0.56, H * 0.52)
    elif shot == 4:
        trav, _ = cache["raise"]
        paste_center(frame, trav, W * 0.30, H * 0.62)
    elif shot == 5:
        trav, _ = cache["raise"]
        paste_center(frame, trav, W * 0.32, H * 0.60)
    elif shot == 6:
        trav, _ = cache["raise"]
        paste_center(frame, trav, W * 0.38, H * 0.62)
    elif shot == 7:
        trav, _ = cache["hero"]
        paste_center(frame, trav, W * 0.42, H * 0.62)
    return finish(frame.convert("RGB"), t)


# ---------------------------------------------------------------- score
def synth_score(path):
    """Original synth-pad score: slow New Age chords, one per shot, with a
    soft pentatonic arpeggio and a finale shimmer. Pure numpy synthesis."""
    sr = 44100
    n = int(sr * DURATION)
    t = np.arange(n) / sr
    left = np.zeros(n)
    right = np.zeros(n)

    def note_freq(midi):
        return 440.0 * 2 ** ((midi - 69) / 12.0)

    # Am9 - Fmaj7 - Cmaj9 - G6 - Am9 - Fmaj7 - Cmaj9 - Am9(add9 finale)
    chords = [[57, 60, 64, 71, 76], [53, 57, 60, 64, 69], [48, 55, 59, 62, 67],
              [55, 59, 62, 64, 71], [57, 60, 64, 71, 76], [53, 57, 60, 64, 69],
              [48, 55, 59, 62, 67], [57, 60, 64, 71, 76, 79]]

    def pad(freq, start, dur, gain, detune):
        i0 = int(start * sr)
        i1 = min(n, int((start + dur) * sr))
        tt = np.arange(i1 - i0) / sr
        env = np.minimum(1, tt / 2.2) * np.minimum(1, (dur - tt) / 2.2 + 0.15)
        env = np.clip(env, 0, 1) ** 1.5
        sig = (np.sin(2 * np.pi * freq * (1 + detune) * tt) +
               0.6 * np.sin(2 * np.pi * freq * 2.001 * tt) +
               0.3 * np.sin(2 * np.pi * freq * 0.5 * tt))
        # gentle lowpass for the 80s pad warmth (two box-filter passes,
        # vectorized; a per-sample Python loop would take minutes)
        k = 24
        kernel = np.ones(k) / k
        out = np.convolve(sig, kernel, mode="same")
        out = np.convolve(out, kernel, mode="same")
        return i0, i1, out * env * gain * 1.6

    for ci, chord in enumerate(chords):
        start = ci * SHOT_LEN
        for k, midi in enumerate(chord):
            f = note_freq(midi)
            for side, det in ((0, 0.0012), (1, -0.0012)):
                i0, i1, sig = pad(f, start, SHOT_LEN + 2.0, 0.055, det)
                if side == 0:
                    left[i0:i1] += sig
                else:
                    right[i0:i1] += sig
        # deep root
        i0, i1, sig = pad(note_freq(chord[0] - 12), start, SHOT_LEN + 2.0, 0.10, 0.0)
        left[i0:i1] += sig
        right[i0:i1] += sig

    # soft arpeggio plucks (pentatonic over each chord)
    r = np.random.RandomState(SEED + 31)
    for ci, chord in enumerate(chords):
        steps = 10
        for s in range(steps):
            start = ci * SHOT_LEN + s * (SHOT_LEN / steps) + r.uniform(0, 0.1)
            midi = chord[r.randint(len(chord))] + 12
            f = note_freq(midi)
            i0 = int(start * sr)
            dur = 1.4
            i1 = min(n, i0 + int(dur * sr))
            tt = np.arange(i1 - i0) / sr
            env = np.exp(-tt * 3.2) * np.minimum(1, tt * 40)
            sig = (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2 * tt)) * env * 0.05
            pan = 0.5 + 0.35 * math.sin(s * 1.3)
            left[i0:i1] += sig * (1 - pan)
            right[i0:i1] += sig * pan

    # finale shimmer: slow rising sine gliss under the completed sigil
    i0 = int(52.5 * sr)
    tt = np.arange(n - i0) / sr
    f = 880 * (2 ** (tt / 7.5))
    phase = 2 * np.pi * np.cumsum(f) / sr
    sig = np.sin(phase) * np.minimum(1, tt / 2.0) * np.exp(-tt * 0.25) * 0.03
    left[i0:] += sig
    right[i0:] += sig

    stereo = np.stack([left, right], axis=1)
    peak = np.max(np.abs(stereo)) + 1e-9
    stereo = stereo / peak * 0.82
    pcm = (stereo * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- main
def main():
    print("building backgrounds...")
    bgs = build_backgrounds()
    print("drawing cast...")
    cache = {
        "hero": draw_traveller(scale=1.55, pose="hero", star_glow=1.0),
        "walk": draw_traveller(scale=1.35, pose="walk", sway=0.4, star_glow=0.8),
        "bust": draw_traveller(scale=2.15, pose="hero", star_glow=0.9, bust=True),
        "raise": draw_traveller(scale=1.5, pose="raise", star_glow=1.0),
        "hero_small": draw_traveller(scale=1.05, pose="hero", star_glow=0.7),
        "warden0": draw_warden(scale=1.25, crack=0.0),
    }
    print("synthesizing score...")
    synth_score(OUT_WAV)

    total = int(DURATION * FPS)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", OUT_WAV,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
           "-maxrate", "6M", "-bufsize", "12M",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
           OUT_MP4]
    print(f"rendering {total} frames -> {OUT_MP4}")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(total):
            frame = render_frame(i / FPS, bgs, cache)
            proc.stdin.write(frame.tobytes())
            if i % 240 == 0:
                print(f"  frame {i}/{total}")
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        print("ffmpeg failed", file=sys.stderr)
        return 1
    os.unlink(OUT_WAV)
    print(OUT_MP4)
    return 0


if __name__ == "__main__":
    sys.exit(main())
