#!/usr/bin/env python3
"""AURELION — The Unfinished Sigil (V3 revision, parent lane).

V3 craft fixes over V2: the sigil's inner motif is an 8-point astral
star grown stroke by stroke (no borrowed hexagram); the traveller
stays lit and mask-readable in the Warden confrontation and the gate
climax instead of collapsing into a black silhouette; the hood is
tall and pointed so the silhouette reads "hooded traveller"; the
Warden wears an elongated finned helm with a T-visor; the opening
still halos the traveller's head with the broken sigil ring while
the staff-star ignites; the finale title sits on a soft dark band.

Procedural generator for a 60-second vertical pilot of an 80s New Age
space-magic fantasy series. Everything is drawn and synthesized by this
program: the hooded traveller Kael Aurelion, the Mirror Warden, the
nebula skies of Veyra, chrome sacred geometry, glowing sigils, crystals,
and a synth-pad score. No borrowed art, music, logos, or characters.

V2 craft fixes over V1 (R1 rank 518/2588, 63.35%): every shot now has its
own scale and composition (hero close-up, vast wide, mask close-up,
low-angle Warden reveal, diagonal action, crystal-sea eruption, gate
opening, rhyming wide finale); the traveller is built with a draped hood,
shoulders, a sleeved arm on the staff, flowing cloak folds and dual rim
light; the sigil is drawn thick and large so its eight strokes read at
thumbnail size; each shot carries its own nebula hue and chrome geometry.

Output: video.mp4 (720x1280, H.264 + AAC, 60 s) in this directory.
Run:    python3 make_video.py          # full video
        python3 make_video.py --stills # only the 8 judge stills + sheet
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
SS = 2
SEED = 1984

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_MP4 = os.path.join(HERE, "video.mp4")
OUT_WAV = os.path.join(HERE, "_score.wav")

DEEP = (8, 4, 30)
VIOLET = (74, 24, 140)
MAGENTA = (210, 44, 150)
PINK = (255, 120, 200)
TEAL = (18, 190, 195)
CYAN = (130, 245, 255)
GOLD = (255, 205, 95)
CLOAK = (16, 105, 118)
CLOAK_D = (7, 44, 58)
CLOAK_L = (38, 150, 158)
LINING = (185, 36, 122)
MASK = (245, 220, 158)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def clamp01(x):
    return max(0.0, min(1.0, x))


def smooth(a, b, x):
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def nebula_layer(w, h, palette, seed, core_xy=(0.5, 0.35)):
    r = np.random.RandomState(seed)
    base = np.zeros((h, w, 3), np.float32)
    base[:] = np.array(DEEP, np.float32)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    base += (yy ** 1.6) * np.array(palette[0], np.float32)[None, None, :] * 0.55
    sw, sh = w // 6, h // 6
    acc = np.zeros((sh, sw, 3), np.float32)
    xs = np.linspace(0, 1, sw, dtype=np.float32)[None, :]
    ys = np.linspace(0, 1, sh, dtype=np.float32)[:, None]
    for i in range(26):
        cx, cy = r.uniform(-0.1, 1.1), r.uniform(-0.05, 1.0)
        sx, sy = r.uniform(0.10, 0.42), r.uniform(0.08, 0.30)
        col = np.array(palette[i % len(palette)], np.float32)
        g = np.exp(-(((xs - cx) / sx) ** 2 + ((ys - cy) / sy) ** 2))
        acc += g[:, :, None] * col[None, None, :] * r.uniform(0.35, 0.85)
    for i in range(5):
        cx = core_xy[0] + r.uniform(-0.25, 0.25)
        cy = core_xy[1] + r.uniform(-0.2, 0.3)
        s = r.uniform(0.05, 0.13)
        # Warm brass-white cores at lower gain: cosmic glow with depth,
        # not blown candy washes.
        col = np.array(lerp(palette[1], (255, 238, 205), 0.38), np.float32)
        g = np.exp(-(((xs - cx) / s) ** 2 + ((ys - cy) / s) ** 2))
        acc += g[:, :, None] * col[None, None, :] * 0.62
    for i in range(7):
        cx, cy = r.uniform(0, 1), r.uniform(0, 1)
        sx, sy = r.uniform(0.05, 0.16), r.uniform(0.02, 0.06)
        g = np.exp(-(((xs - cx) / sx) ** 2 + ((ys - cy) / sy) ** 2))
        acc *= (1 - g[:, :, None] * 0.55)
    up = np.array(Image.fromarray(np.clip(acc, 0, 255).astype(np.uint8)).resize(
        (w, h), Image.BICUBIC), np.float32)
    img = Image.fromarray(np.clip(base + up, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(420):
        x, y = r.uniform(0, w), r.uniform(0, h)
        rad = r.choice([1, 1, 1, 2, 2, 3])
        d.ellipse([x - rad, y - rad, x + rad, y + rad],
                  fill=(255, 255, 255, int(r.uniform(90, 255))))
    for _ in range(14):
        x, y = r.uniform(0, w), r.uniform(0, h * 0.8)
        L = r.uniform(6, 14)
        d.line([x - L, y, x + L, y], fill=(255, 255, 255, 200), width=1)
        d.line([x, y - L, x, y + L], fill=(255, 255, 255, 200), width=1)
    return img


def chrome_gradient(w, h):
    arr = np.zeros((h, w, 3), np.uint8)
    for y in range(h):
        t = y / max(h - 1, 1)
        if t < 0.30:
            c = lerp((235, 245, 255), (150, 180, 205), t / 0.30)
        elif t < 0.52:
            c = lerp((150, 180, 205), (70, 95, 125), (t - 0.30) / 0.22)
        elif t < 0.62:
            c = lerp((70, 95, 125), (240, 250, 255), (t - 0.52) / 0.10)
        else:
            c = lerp((240, 250, 255), (95, 125, 155), (t - 0.62) / 0.38)
        arr[y, :] = c
    return Image.fromarray(arr)


def chrome_shape(w, h, draw_fn):
    mask = Image.new("L", (w, h), 0)
    draw_fn(ImageDraw.Draw(mask), 255, None, 1)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(chrome_gradient(w, h), (0, 0), mask)
    draw_fn(ImageDraw.Draw(out), None, (225, 240, 255, 220), 2)
    return out


def crystal(w, h, tint):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w // 2
    pts = [(cx, 2), (w - 3, h * 0.34), (w - 8, h - 2), (8, h - 2), (3, h * 0.34)]
    d.polygon(pts, fill=tint + (235,))
    d.polygon([(cx, 2), (w - 3, h * 0.34), (cx, h * 0.5)],
              fill=lerp(tint, (255, 255, 255), 0.45) + (235,))
    d.polygon([(cx, 2), (3, h * 0.34), (cx, h * 0.5)],
              fill=lerp(tint, (10, 10, 40), 0.35) + (235,))
    d.line([(cx, 2), (cx, h - 2)], fill=(255, 255, 255, 160), width=2)
    d.polygon(pts, outline=(255, 255, 255, 200), width=2)
    return img


def crystal_field(w, h, seed, base_y, tint, n=11, scale=1.0):
    r = np.random.RandomState(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for i in range(n):
        cw = int(r.uniform(34, 96) * scale)
        ch = int(cw * r.uniform(1.1, 2.1))
        x = int(r.uniform(-20, w - cw + 20))
        y = int(base_y - ch + r.uniform(-6, 14))
        img.alpha_composite(crystal(cw, ch, tint), (x, y))
    return img


def draw_traveller(scale=1.0, pose="hero", sway=0.0, star_glow=1.0,
                   silhouette=False):
    s = SS * scale
    cw, ch = int(360 * s), int(760 * s)
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cw * 0.46
    head_cy = ch * 0.20
    head_r = 52 * s
    hem_y = ch * 0.985
    sh_y = ch * 0.30
    sway_px = sway * 14 * s
    cloak = (10, 14, 30) if silhouette else CLOAK
    cloak_d = (6, 8, 20) if silhouette else CLOAK_D
    cloak_l = (24, 30, 54) if silhouette else CLOAK_L
    lining = (30, 16, 44) if silhouette else LINING
    if not silhouette:
        aura = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(aura).ellipse(
            [cx - 150 * s, head_cy - 170 * s, cx + 170 * s, hem_y],
            fill=(120, 60, 200, 46))
        img.alpha_composite(aura.filter(ImageFilter.GaussianBlur(30 * s)))
        d = ImageDraw.Draw(img)
    body = [(cx - 58 * s, sh_y), (cx - 86 * s, ch * 0.52),
            (cx - 104 * s + sway_px, hem_y), (cx - 30 * s + sway_px, hem_y),
            (cx + 6 * s + sway_px * 0.5, hem_y - 26 * s),
            (cx + 44 * s + sway_px, hem_y), (cx + 96 * s + sway_px, hem_y),
            (cx + 74 * s, ch * 0.50), (cx + 56 * s, sh_y),
            (cx + 30 * s, sh_y - 34 * s), (cx - 32 * s, sh_y - 34 * s)]
    d.polygon(body, fill=cloak + (255,))
    for fx, wd, col in [(-0.55, 10, cloak_d), (-0.18, 7, cloak_l),
                        (0.16, 9, cloak_d), (0.48, 6, cloak_l)]:
        x0 = cx + fx * 120 * s
        d.line([(x0, ch * 0.38), (x0 + sway_px + fx * 26 * s, hem_y - 8 * s)],
               fill=col + (200,), width=max(2, int(wd * s)))
    d.polygon([(cx - 100 * s + sway_px, hem_y), (cx + 94 * s + sway_px, hem_y),
               (cx + 88 * s + sway_px, hem_y - 26 * s),
               (cx - 92 * s + sway_px, hem_y - 26 * s)], fill=lining + (255,))
    sash_y = ch * 0.545
    d.polygon([(cx - 80 * s, sash_y), (cx + 72 * s, sash_y - 14 * s),
               (cx + 74 * s, sash_y + 12 * s), (cx - 78 * s, sash_y + 26 * s)],
              fill=lining + (255,))
    if not silhouette:
        bx, by = cx - 6 * s, sash_y + 4 * s
        d.ellipse([bx - 15 * s, by - 15 * s, bx + 15 * s, by + 15 * s],
                  fill=GOLD + (255,), outline=(255, 240, 200, 255), width=2)
        d.line([(bx, by - 9 * s), (bx, by + 9 * s)], fill=(120, 60, 10, 255),
               width=max(2, int(3 * s)))
        d.line([(bx - 9 * s, by), (bx + 9 * s, by)], fill=(120, 60, 10, 255),
               width=max(2, int(3 * s)))
    d.line([(cx - 58 * s, sh_y), (cx - 86 * s, ch * 0.52),
            (cx - 104 * s + sway_px, hem_y)],
           fill=(PINK if not silhouette else (90, 60, 120)) + (255,),
           width=max(2, int(4 * s)))
    d.line([(cx + 56 * s, sh_y), (cx + 74 * s, ch * 0.50),
            (cx + 96 * s + sway_px, hem_y)],
           fill=(CYAN if not silhouette else (60, 90, 120)) + (255,),
           width=max(2, int(4 * s)))
    staff_x = cx + 118 * s
    hand_y = ch * (0.34 if pose == "raised" else 0.46)
    d.line([(cx + 44 * s, sh_y + 10 * s), (staff_x - 6 * s, hand_y)],
           fill=cloak + (255,), width=max(3, int(26 * s)))
    d.line([(cx + 44 * s, sh_y + 2 * s), (staff_x - 6 * s, hand_y - 8 * s)],
           fill=(CYAN if not silhouette else (60, 90, 120)) + (255,),
           width=max(2, int(3 * s)))
    d.ellipse([staff_x - 11 * s, hand_y - 11 * s, staff_x + 11 * s,
               hand_y + 11 * s],
              fill=(MASK if not silhouette else (40, 36, 60)) + (255,))
    # Tall pointed hood so the silhouette reads "hooded traveller",
    # never a haircut: peak above the mask, tails past the shoulders.
    hood = [(cx - head_r * 1.62, head_cy + head_r * 1.85),
            (cx - head_r * 1.42, head_cy - head_r * 0.55),
            (cx - head_r * 0.55, head_cy - head_r * 1.75),
            (cx + head_r * 0.18, head_cy - head_r * 2.15),
            (cx + head_r * 0.85, head_cy - head_r * 1.55),
            (cx + head_r * 1.45, head_cy - head_r * 0.45),
            (cx + head_r * 1.58, head_cy + head_r * 1.85),
            (cx + head_r * 0.72, head_cy + head_r * 1.08),
            (cx - head_r * 0.78, head_cy + head_r * 1.08)]
    d.polygon(hood, fill=cloak_d + (255,))
    d.line(hood[:5], fill=(PINK if not silhouette else (90, 60, 120)) + (255,),
           width=max(2, int(4 * s)))
    d.ellipse([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r],
              fill=(8, 6, 22, 255))
    d.pieslice([cx - head_r * 1.02, head_cy - head_r * 1.02,
                cx + head_r * 1.02, head_cy + head_r * 1.02],
               start=95, end=265,
               fill=(MASK if not silhouette else (52, 48, 74)) + (255,))
    d.ellipse([cx - head_r * 0.42, head_cy - head_r * 0.98,
               cx + head_r * 1.05, head_cy + head_r * 0.98],
              fill=(8, 6, 22, 255))
    if not silhouette:
        for ex in (-0.28, 0.30):
            exx, eyy = cx + ex * head_r, head_cy - head_r * 0.05
            d.ellipse([exx - 5 * s, eyy - 5 * s, exx + 5 * s, eyy + 5 * s],
                      fill=(255, 230, 150, 255))
            d.line([(exx - 11 * s, eyy), (exx + 11 * s, eyy)],
                   fill=(255, 210, 110, 200), width=max(1, int(2 * s)))
            d.line([(exx, eyy - 11 * s), (exx, eyy + 11 * s)],
                   fill=(255, 210, 110, 200), width=max(1, int(2 * s)))
    ring = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rx, ry = head_r * 2.05, head_r * 0.52
    rd.ellipse([cx - rx, head_cy - head_r * 1.28 - ry,
                cx + rx, head_cy - head_r * 1.28 + ry],
               outline=(225, 240, 255, 255), width=max(2, int(5 * s)))
    ring = ring.rotate(-14, resample=Image.BICUBIC, center=(cx, head_cy))
    img.alpha_composite(ring)
    d = ImageDraw.Draw(img)
    top_y = head_cy - head_r * 1.9
    d.line([(staff_x, top_y + 16 * s), (staff_x, hem_y - 4 * s)],
           fill=(200, 220, 240, 255), width=max(2, int(5 * s)))
    d.ellipse([staff_x - 26 * s, top_y - 26 * s, staff_x + 26 * s,
               top_y + 26 * s], outline=(225, 240, 255, 255),
              width=max(2, int(4 * s)))
    if star_glow > 0:
        glow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        gr = 44 * s * star_glow
        ImageDraw.Draw(glow).ellipse(
            [staff_x - gr, top_y - gr, staff_x + gr, top_y + gr],
            fill=(255, 220, 130, 130))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(12 * s)))
        d = ImageDraw.Draw(img)
        for ang in (0, 90, 45, 135):
            L = (30 if ang in (0, 90) else 20) * s * star_glow
            dx = math.cos(math.radians(ang)) * L
            dy = math.sin(math.radians(ang)) * L
            d.line([(staff_x - dx, top_y - dy), (staff_x + dx, top_y + dy)],
                   fill=(255, 245, 200, 255), width=max(2, int(3 * s)))
        d.ellipse([staff_x - 8 * s, top_y - 8 * s, staff_x + 8 * s,
                   top_y + 8 * s], fill=(255, 250, 220, 255))
    return img


def draw_warden(scale=1.0, crack=0.0):
    s = SS * scale
    cw, ch = int(380 * s), int(640 * s)
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    cx = cw * 0.5
    robe = chrome_shape(cw, ch, lambda d, fill, outline, width: d.polygon(
        [(cx - 70 * s, ch * 0.30), (cx + 70 * s, ch * 0.30),
         (cx + 120 * s, ch * 0.98), (cx - 120 * s, ch * 0.98)],
        fill=fill, outline=outline, width=width))
    img.alpha_composite(robe)
    d = ImageDraw.Draw(img)
    for fx in (-0.5, -0.18, 0.18, 0.5):
        x = cx + fx * 150 * s
        d.line([(x, ch * 0.34), (x + fx * 60 * s, ch * 0.96)],
               fill=(40, 60, 90, 160), width=max(2, int(3 * s)))
    # Chrome panel seams + a bright core so the robe reads as armour.
    for fy in (0.52, 0.68, 0.84):
        half = (70 + (fy - 0.30) * 74) * s
        d.line([(cx - half, ch * fy), (cx + half, ch * fy)],
               fill=(70, 95, 130, 170), width=max(2, int(3 * s)))
    d.ellipse([cx - 27 * s, ch * 0.40, cx + 27 * s, ch * 0.40 + 54 * s],
              fill=CYAN + (255,), outline=(255, 255, 255, 255),
              width=max(2, int(3 * s)))
    d.ellipse([cx - 11 * s, ch * 0.40 + 16 * s, cx + 11 * s,
               ch * 0.40 + 38 * s], fill=(255, 255, 255, 255))
    hr = 52 * s
    hy = ch * 0.20
    # Elongated helm with a central fin: a guardian's helmet, not a ball.
    head = chrome_shape(cw, ch, lambda d, fill, outline, width: d.ellipse(
        [cx - hr * 0.82, hy - hr * 1.30, cx + hr * 0.82, hy + hr * 1.05],
        fill=fill, outline=outline, width=width))
    img.alpha_composite(head)
    d = ImageDraw.Draw(img)
    d.polygon([(cx - 9 * s, hy - hr * 1.22), (cx + 9 * s, hy - hr * 1.22),
               (cx, hy - hr * 1.85)], fill=(225, 240, 255, 255))
    d.ellipse([cx - hr * 1.7, hy - hr * 0.30, cx + hr * 1.7, hy + hr * 0.30],
              outline=(225, 240, 255, 255), width=max(2, int(5 * s)))
    # dark T-visor face plate + crown spikes + glowing eye slit
    d.polygon([(cx - hr * 0.66, hy - hr * 0.55), (cx + hr * 0.66, hy - hr * 0.55),
               (cx + hr * 0.40, hy + hr * 0.85), (cx - hr * 0.40, hy + hr * 0.85)],
              fill=(24, 34, 58, 255))
    for ang in (-55, -28, 28, 55):
        x0 = cx + math.sin(math.radians(ang)) * hr * 0.72
        y0 = hy - math.cos(math.radians(ang)) * hr * 1.05
        x1 = cx + math.sin(math.radians(ang)) * hr * 1.30
        y1 = hy - math.cos(math.radians(ang)) * hr * 1.55
        d.line([(x0, y0), (x1, y1)], fill=(225, 240, 255, 255),
               width=max(2, int(4 * s)))
    d.line([(cx - hr * 0.52, hy - hr * 0.05), (cx + hr * 0.52, hy - hr * 0.05)],
           fill=CYAN + (255,), width=max(3, int(8 * s)))
    d.line([(cx, hy - hr * 0.05), (cx, hy + hr * 0.62)],
           fill=CYAN + (255,), width=max(3, int(6 * s)))
    d.ellipse([cx - 8 * s, hy - hr * 0.05 - 8 * s, cx + 8 * s,
               hy - hr * 0.05 + 8 * s], fill=(255, 255, 255, 255))
    # shoulder pauldrons
    for sgn in (-1, 1):
        px = cx + sgn * 78 * s
        d.ellipse([px - 42 * s, ch * 0.28, px + 42 * s, ch * 0.28 + 56 * s],
                  fill=(150, 180, 205, 255), outline=(225, 240, 255, 255),
                  width=max(2, int(3 * s)))
    sx, sy, sr = cx - 118 * s, ch * 0.52, 74 * s
    shield = chrome_shape(cw, ch, lambda d, fill, outline, width: d.ellipse(
        [sx - sr, sy - sr, sx + sr, sy + sr], fill=fill,
        outline=outline, width=width))
    img.alpha_composite(shield)
    d = ImageDraw.Draw(img)
    d.ellipse([sx - sr * 0.72, sy - sr * 0.72, sx + sr * 0.72, sy + sr * 0.72],
              outline=(255, 255, 255, 200), width=max(2, int(3 * s)))
    d.ellipse([sx - 12 * s, sy - 12 * s, sx + 12 * s, sy + 12 * s],
              fill=CYAN + (255,))
    if crack > 0:
        r = np.random.RandomState(7)
        for _ in range(int(9 * crack) + 3):
            ang = r.uniform(0, 2 * math.pi)
            L = sr * r.uniform(0.4, 0.95) * crack
            d.line([(sx, sy), (sx + math.cos(ang) * L, sy + math.sin(ang) * L)],
                   fill=(20, 30, 50, 255), width=max(1, int(2 * s)))
    return img


def draw_sigil(strokes, size=460, rot=0.0, pulse=0.0):
    s = SS
    sz = int(size * s)
    img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = sz / 2
    R = sz * 0.40
    wdt = max(4, int(sz * 0.045))
    d.ellipse([c - R, c - R, c + R, c + R], outline=(160, 200, 255, 70),
              width=max(2, wdt // 3))
    for i in range(strokes):
        a0 = -90 + i * 45 + 4
        a1 = -90 + (i + 1) * 45 - 4
        col = GOLD if i % 2 == 0 else CYAN
        d.arc([c - R, c - R, c + R, c + R], start=a0, end=a1,
              fill=col + (255,), width=wdt)
        mid = math.radians((a0 + a1) / 2)
        px, py = c + math.cos(mid) * R, c + math.sin(mid) * R
        d.ellipse([px - wdt * 0.7, py - wdt * 0.7, px + wdt * 0.7,
                   py + wdt * 0.7], fill=(255, 255, 255, 255))
    # Inner star grows with the strokes: a 4-point star at 3 strokes,
    # completed into an 8-point astral star at 6 — one tracked motif.
    if strokes >= 3:
        star4 = []
        for k in range(8):
            a = math.radians(-90 + k * 45)
            rr = R * 0.66 if k % 2 == 0 else R * 0.26
            star4.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
        d.polygon(star4, outline=GOLD + (255,), width=max(3, wdt - 2))
    if strokes >= 6:
        star4b = []
        for k in range(8):
            a = math.radians(-90 + 22.5 + k * 45)
            rr = R * 0.52 if k % 2 == 0 else R * 0.21
            star4b.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
        d.polygon(star4b, outline=CYAN + (255,), width=max(3, wdt - 2))
        d.ellipse([c - wdt * 0.9, c - wdt * 0.9, c + wdt * 0.9, c + wdt * 0.9],
                  fill=(255, 250, 220, 255))
    if strokes >= 8:
        for i in range(8):
            a = math.radians(i * 45)
            d.line([(c + math.cos(a) * R * 1.06, c + math.sin(a) * R * 1.06),
                    (c + math.cos(a) * R * 1.22, c + math.sin(a) * R * 1.22)],
                   fill=GOLD + (255,), width=wdt)
    out = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    out.alpha_composite(img.filter(ImageFilter.GaussianBlur(sz * 0.012)))
    out.alpha_composite(img)
    if rot:
        out = out.rotate(rot, resample=Image.BICUBIC, expand=False)
    return out.resize((int(size), int(size)), Image.LANCZOS)


def pyramid(w, h):
    return chrome_shape(w, h, lambda d, fill, outline, width: d.polygon(
        [(w * 0.5, 4), (w - 4, h - 4), (4, h - 4)],
        fill=fill, outline=outline, width=width))


def gate_rings(w, h, openness):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = w / 2, h / 2
    for i, rr in enumerate((0.46, 0.36, 0.26)):
        R = w * rr
        col = (225, 240, 255, 255) if i % 2 == 0 else (170, 205, 235, 255)
        d.ellipse([cx - R, cy - R * 1.18, cx + R, cy + R * 1.18],
                  outline=col, width=max(3, int(w * 0.012)))
    if openness > 0.05:
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        R = w * 0.24 * openness
        ImageDraw.Draw(glow).ellipse(
            [cx - R, cy - R * 1.2, cx + R, cy + R * 1.2],
            fill=(255, 220, 140, int(120 * openness)))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(w * 0.03)))
    return img


def ridge(w, h, seed, tint):
    r = np.random.RandomState(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(0, h)]
    x = 0
    while x < w:
        pts.append((x, h - r.uniform(h * 0.25, h * 0.75)))
        x += r.uniform(w * 0.08, w * 0.16)
    pts.append((w, h))
    d.polygon(pts, fill=(16, 10, 40, 255))
    img.alpha_composite(crystal_field(w, h, seed + 5, h * 0.98, tint, n=9))
    return img


def aurora(w, h, phase):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for band, col in enumerate([(80, 255, 190), (130, 245, 255), (255, 120, 200)]):
        top, bot = [], []
        for x in range(0, w + 20, 20):
            y = h * (0.16 + band * 0.07) + math.sin(x / w * 5 + phase + band) * h * 0.05
            top.append((x, y))
            bot.append((x, y + h * 0.10))
        d.polygon(top + bot[::-1], fill=col + (52,))
    return img.filter(ImageFilter.GaussianBlur(10))


def light_pillars(w, h, t):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = np.random.RandomState(31)
    for i in range(9):
        x = w * (0.08 + i * 0.105) + r.uniform(-8, 8)
        hh = h * r.uniform(0.35, 0.8) * (0.7 + 0.3 * math.sin(t * 2 + i))
        col = GOLD if i % 2 == 0 else CYAN
        d.polygon([(x - 13, h), (x, h - hh), (x + 13, h)], fill=col + (120,))
    return img.filter(ImageFilter.GaussianBlur(4))


def beam(p0, p1, width, colour):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line([p0, p1], fill=colour + (255,), width=width)
    d.line([p0, p1], fill=(255, 255, 255, 255), width=max(2, width // 3))
    return img.filter(ImageFilter.GaussianBlur(3))


def sparks(cx, cy, seed, n=26, spread=120):
    r = np.random.RandomState(seed)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for _ in range(n):
        a = r.uniform(0, 2 * math.pi)
        L = r.uniform(8, spread)
        x, y = cx + math.cos(a) * L, cy + math.sin(a) * L
        d.line([(cx, cy), (x, y)], fill=(255, 230, 160, 220), width=2)
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 255, 255, 255))
    return img


def paste_center(base, layer, cx, cy):
    base.alpha_composite(layer, (int(cx - layer.width / 2),
                                 int(cy - layer.height / 2)))


def fit_h(layer, target_h):
    w = int(layer.width * target_h / layer.height)
    return layer.resize((w, int(target_h)), Image.LANCZOS)


def paste_h(base, layer, cx, cy, target_h):
    paste_center(base, fit_h(layer, target_h), cx, cy)


def title_text(img, alpha):
    if alpha <= 0:
        return
    d = ImageDraw.Draw(img, "RGBA")
    try:
        big = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 54)
        small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 21)
    except Exception:
        big = small = ImageFont.load_default()
    a = int(255 * clamp01(alpha))
    # Soft dark band behind the title so it reads clean at thumbnail size.
    band = Image.new("RGBA", (W, int(H * 0.13)), (4, 2, 16, int(150 * clamp01(alpha))))
    img.alpha_composite(band.filter(ImageFilter.GaussianBlur(18)),
                        (0, int(H * 0.855)))
    d = ImageDraw.Draw(img, "RGBA")
    d.text((W / 2, H * 0.905), "AURELION", font=big, anchor="mm",
           fill=(255, 232, 170, a))
    d.text((W / 2, H * 0.945), "THE UNFINISHED SIGIL", font=small, anchor="mm",
           fill=(220, 235, 255, a))


PALETTES = [
    [(86, 18, 116), (186, 38, 138), (228, 108, 188), VIOLET],
    [(10, 78, 108), (16, 168, 178), (96, 218, 232), (42, 42, 132)],
    [(66, 20, 126), (176, 72, 178), (96, 218, 232), VIOLET],
    [(38, 30, 110), (104, 124, 204), (186, 38, 138), (24, 24, 76)],
    [(102, 28, 98), (186, 38, 138), GOLD, VIOLET],
    [(14, 92, 116), (16, 168, 178), GOLD, (62, 46, 142)],
    [(112, 66, 30), GOLD, (186, 38, 138), (70, 38, 116)],
    [(84, 20, 124), (186, 38, 138), (96, 218, 232), GOLD],
]
CORE_XY = [(0.62, 0.30), (0.5, 0.28), (0.5, 0.4), (0.5, 0.3),
           (0.4, 0.35), (0.5, 0.3), (0.5, 0.42), (0.5, 0.3)]


def build_backgrounds():
    bgs = []
    for i in range(SHOTS):
        bg = nebula_layer(W, H, PALETTES[i], SEED + i * 13, CORE_XY[i]).convert("RGBA")
        if i == 0:
            paste_center(bg, pyramid(430, 380), W * 0.80, H * 0.36)
            bg.alpha_composite(ridge(W, 300, 3, (120, 90, 200)), (0, H - 300))
        elif i == 1:
            paste_center(bg, gate_rings(420, 500, 0.12), W * 0.5, H * 0.36)
            bg.alpha_composite(ridge(W, 340, 9, (60, 170, 190)), (0, H - 340))
        elif i == 3:
            paste_center(bg, gate_rings(640, 760, 0.05), W * 0.5, H * 0.36)
        elif i == 5:
            bg.alpha_composite(ridge(W, 360, 21, (200, 160, 80)), (0, H - 360))
        elif i == 6:
            paste_center(bg, gate_rings(680, 800, 0.85), W * 0.5, H * 0.40)
            bg.alpha_composite(ridge(W, 260, 33, (140, 100, 200)), (0, H - 260))
        elif i == 7:
            paste_center(bg, pyramid(430, 380), W * 0.80, H * 0.36)
            bg.alpha_composite(ridge(W, 300, 3, (120, 90, 200)), (0, H - 300))
        bgs.append(bg)
    return bgs


def render_shot(shot, frac, t, bgs, cache):
    frame = bgs[shot].copy()
    sway = math.sin(t * 1.4) * 0.6
    if shot == 0:
        # Opening grab: the broken sigil ring halos the traveller's head
        # while the staff-star ignites — character + promise in still 1.
        paste_center(frame, draw_sigil(1, size=640, rot=0), W * 0.46, H * 0.30)
        frame.alpha_composite(beam((W * 0.86, H * 0.06), (W * 0.60, H * 0.24),
                                   7, (255, 240, 190)))
        paste_h(frame, draw_traveller(scale=1.0, pose="raised", sway=sway,
                                      star_glow=1.1 + frac * 0.9),
                W * 0.44, H * 0.64, 1060)
        frame.alpha_composite(crystal_field(W, 240, 51, 235, (220, 120, 220), n=7),
                              (0, H - 240))
    elif shot == 1:
        # Wide beat, not a pause: the staff-star fires a beam that
        # ignites the second sigil stroke inside the gate rings.
        paste_center(frame, draw_sigil(2, size=430, rot=0), W * 0.5, H * 0.15)
        d = ImageDraw.Draw(frame, "RGBA")
        d.polygon([(W * 0.30, H), (W * 0.47, H * 0.60), (W * 0.53, H * 0.60),
                   (W * 0.70, H)], fill=(180, 230, 255, 70))
        paste_h(frame, draw_traveller(scale=1.0, pose="raised", sway=sway,
                                      star_glow=1.5), W * 0.5, H * 0.74, 560)
        frame.alpha_composite(beam((W * 0.56, H * 0.55), (W * 0.5, H * 0.20),
                                   9, GOLD))
        frame.alpha_composite(sparks(W * 0.5, H * 0.20, int(t * 4) % 83, n=30,
                                     spread=130))
        frame.alpha_composite(crystal_field(W, 200, 77, 195, (140, 230, 240), n=9),
                              (0, H - 200))
    elif shot == 2:
        paste_center(frame, draw_sigil(3, size=600, rot=0), W * 0.5, H * 0.30)
        paste_h(frame, draw_traveller(scale=1.0, pose="hero", sway=sway * 0.3,
                                      star_glow=1.2), W * 0.5, H * 0.70, 1120)
    elif shot == 3:
        flick = 3 if frac < 0.5 else 4
        paste_center(frame, draw_sigil(flick, size=380, rot=0), W * 0.30, H * 0.16)
        paste_h(frame, cache["warden_big"], W * 0.62, H * 0.54, 980)
        # Traveller stays lit and readable against the Warden — the
        # confrontation needs both characters built, not a black cut-out.
        paste_h(frame, draw_traveller(scale=1.0, pose="raised", sway=sway,
                                      star_glow=1.2),
                W * 0.25, H * 0.74, 660)
    elif shot == 4:
        paste_center(frame, draw_sigil(5, size=400, rot=0), W * 0.28, H * 0.16)
        paste_h(frame, cache["warden_big"], W * 0.68, H * 0.56, 940)
        paste_h(frame, draw_traveller(scale=1.0, pose="raised", sway=sway * 1.4,
                                      star_glow=1.6), W * 0.26, H * 0.68, 860)
        frame.alpha_composite(beam((W * 0.40, H * 0.42), (W * 0.54, H * 0.54),
                                   11, CYAN))
        frame.alpha_composite(sparks(W * 0.54, H * 0.54, int(t * 4) % 97))
    elif shot == 5:
        # Eruption beat: the sixth stroke lands, crystals burst upward
        # and the Warden's shield cracks under the light.
        frame.alpha_composite(light_pillars(W, H, t), (0, 0))
        paste_center(frame, draw_sigil(6, size=460, rot=0), W * 0.42, H * 0.17)
        paste_h(frame, draw_warden(scale=1.0, crack=0.4 + frac * 0.6),
                W * 0.72, H * 0.62, 820)
        paste_h(frame, draw_traveller(scale=1.0, pose="raised", sway=sway,
                                      star_glow=1.6), W * 0.28, H * 0.70, 800)
        frame.alpha_composite(beam((W * 0.40, H * 0.46), (W * 0.60, H * 0.56),
                                   10, GOLD))
        frame.alpha_composite(sparks(W * 0.60, H * 0.56, int(t * 5) % 71, n=36,
                                     spread=150))
        frame.alpha_composite(crystal_field(W, 300, 91, 295, (255, 205, 95),
                                            n=10, scale=1.5), (0, H - 300))
    elif shot == 6:
        paste_center(frame, draw_sigil(7, size=500, rot=0), W * 0.5, H * 0.17)
        # Gate opening: traveller faces the viewer, staff raised into the
        # light — the mask and halo stay readable at the climax.
        paste_h(frame, draw_traveller(scale=1.0, pose="raised", sway=sway,
                                      star_glow=1.7),
                W * 0.5, H * 0.73, 800)
        frame.alpha_composite(sparks(W * 0.5, H * 0.40, int(t * 3) % 89, n=34,
                                     spread=190))
    else:
        frame.alpha_composite(aurora(W, H, t * 0.4), (0, 0))
        pulse = 0.5 + 0.5 * math.sin(t * 2)
        paste_center(frame, draw_sigil(8, size=630, rot=0, pulse=pulse),
                     W * 0.5, H * 0.27)
        paste_h(frame, draw_traveller(scale=1.0, pose="raised", sway=sway,
                                      star_glow=1.5), W * 0.5, H * 0.70, 730)
        title_text(frame, smooth(0.35, 0.6, frac))
    frame.alpha_composite(cache["vignette"])
    return frame.convert("RGB")


def make_vignette():
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt(((xx - W / 2) / (W * 0.72)) ** 2 + ((yy - H / 2) / (H * 0.72)) ** 2)
    alpha = np.clip((dist - 0.75) * 160, 0, 110).astype(np.uint8)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img.paste(Image.new("RGBA", (W, H), (0, 0, 10, 255)), (0, 0),
              Image.fromarray(alpha))
    return img


def render_frame(t, bgs, cache):
    shot = min(SHOTS - 1, int(t / SHOT_LEN))
    lt = t - shot * SHOT_LEN
    frac = lt / SHOT_LEN
    frame = render_shot(shot, frac, t, bgs, cache)
    if shot < SHOTS - 1 and lt > SHOT_LEN - 0.6:
        nxt = render_shot(shot + 1, 0.0, (shot + 1) * SHOT_LEN, bgs, cache)
        frame = Image.blend(frame, nxt, (lt - (SHOT_LEN - 0.6)) / 0.6)
    return frame


def synth_score(path):
    sr = 44100
    n = int(sr * (DURATION + 2.0))
    out = np.zeros(n, np.float32)
    chords = [[57, 64, 69, 76], [53, 60, 65, 72], [55, 62, 67, 74],
              [50, 57, 62, 69], [57, 64, 69, 76], [53, 60, 65, 72],
              [55, 62, 67, 74], [57, 64, 69, 76]]

    def freq(m):
        return 440.0 * 2 ** ((m - 69) / 12)

    def pad(f, start, length, gain, detune):
        i0 = int(start * sr)
        m = int(length * sr)
        tt = np.arange(m) / sr
        env = np.minimum(1, tt / 1.5) * np.minimum(1, (length - tt) / 1.5)
        sig = (np.sin(2 * np.pi * f * tt) + 0.6 * np.sin(2 * np.pi * f * 2 * tt)
               + 0.3 * np.sin(2 * np.pi * f * (1 + detune) * tt)) * env * gain
        return i0, m, sig.astype(np.float32)

    for ci, chord in enumerate(chords):
        start = ci * SHOT_LEN
        for note in chord:
            for det in (-0.0015, 0.0015):
                i0, m, sig = pad(freq(note), start, SHOT_LEN + 2.0, 0.05, det)
                out[i0:i0 + m] += sig
        i0, m, sig = pad(freq(chord[0] - 12), start, SHOT_LEN + 2.0, 0.09, 0.0)
        out[i0:i0 + m] += sig
        r = np.random.RandomState(100 + ci)
        for s in range(5):
            st = start + s * (SHOT_LEN / 5) + r.uniform(0, 0.1)
            i0, m, sig = pad(freq(chord[s % len(chord)] + 12), st, 1.6, 0.035, 0.0)
            out[i0:i0 + m] += sig
    tt = np.arange(n) / sr
    gliss = np.sin(2 * np.pi * (220 + 440 * np.clip((tt - 52) / 8, 0, 1)) * tt)
    out += (gliss * np.clip((tt - 52) / 8, 0, 1) * 0.02).astype(np.float32)
    out = out[:int(sr * DURATION)]
    out *= 0.8 / max(1e-6, np.abs(out).max())
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((out * 32767).astype(np.int16).tobytes())


def build_cache():
    return {"warden_big": draw_warden(scale=1.0, crack=0.0),
            "vignette": make_vignette()}


def stills_and_sheet(bgs, cache):
    stills = []
    for i in range(SHOTS):
        stills.append(render_frame((i + 0.5) * DURATION / SHOTS, bgs, cache))
    sheet = Image.new("RGB", (1004, 886), (0, 0, 0))
    tw, th = 251, 443
    for i, st in enumerate(stills):
        sheet.paste(st.resize((tw, th), Image.LANCZOS),
                    ((i % 4) * tw, (i // 4) * th))
    return stills, sheet


def main():
    bgs = build_backgrounds()
    cache = build_cache()
    if "--stills" in sys.argv:
        stills, sheet = stills_and_sheet(bgs, cache)
        sheet.save(os.path.join(HERE, "keyframes.jpg"), quality=90)
        for i, st in enumerate(stills):
            st.save(os.path.join(HERE, f"_still{i}.jpg"), quality=90)
        print("stills + sheet written")
        return
    synth_score(OUT_WAV)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", OUT_WAV, "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "19", "-c:a", "aac", "-shortest", OUT_MP4],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)
    total = int(DURATION * FPS)
    for f in range(total):
        proc.stdin.write(render_frame(f / FPS, bgs, cache).tobytes())
        if f % 240 == 0:
            print(f"frame {f}/{total}", flush=True)
    proc.stdin.close()
    proc.wait()
    subprocess.run(
        ["ffmpeg", "-y", "-i", OUT_MP4, "-vf",
         "select='eq(n\\,90)+eq(n\\,270)+eq(n\\,450)+eq(n\\,630)+"
         "eq(n\\,810)+eq(n\\,990)+eq(n\\,1170)+eq(n\\,1350)',"
         "tile=4x2:padding=0:margin=0", "-vsync", "0",
         os.path.join(HERE, "_sheet_raw.png")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    Image.open(os.path.join(HERE, "_sheet_raw.png")).resize(
        (1004, 886), Image.LANCZOS).save(
        os.path.join(HERE, "keyframes.jpg"), quality=90)
    print("video + sheet written")


if __name__ == "__main__":
    main()
