#!/usr/bin/env python3
"""Genera los assets PNG necesarios para KrakenRoku (1920x1080 FHD)."""
import os
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(ROOT)
IMAGES = os.path.join(ROOT, "images")
os.makedirs(IMAGES, exist_ok=True)

LOGO_SRC = os.path.join(REPO_ROOT, "assets", "kraken-1024.png")
BG_OLED = (5, 7, 11, 255)
WHITE = (255, 255, 255, 255)


def make_centered_icon(width, height, bg, logo, logo_ratio=0.58):
    canvas = Image.new("RGBA", (width, height), bg)
    target = int(min(width, height) * logo_ratio)
    resized = logo.resize((target, target), Image.Resampling.LANCZOS)
    x = (width - target) // 2
    y = (height - target) // 2
    canvas.paste(resized, (x, y), resized)
    return canvas


def draw_icon_4x(name, size, draw_fn):
    s = size * 4
    img = Image.new("RGBA", (s, s), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    draw_fn(d, s)
    img.resize((size, size), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, name))


def make_rounded_rect(name, w, h, radius, stroke_only=False, stroke_width=4, fill_col=WHITE, outline_col=WHITE):
    scale = 2
    sw, sh, sr = w * scale, h * scale, radius * scale
    img = Image.new("RGBA", (sw, sh), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    if stroke_only:
        d.rounded_rectangle([2, 2, sw - 3, sh - 3], radius=sr, outline=outline_col, width=stroke_width * scale)
    else:
        d.rounded_rectangle([0, 0, sw - 1, sh - 1], radius=sr, fill=fill_col)
    img.resize((w, h), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, name))


def make_corner_mask(name, w, h, radius, bg_col=BG_OLED):
    """Genera máscara OLED con centro transparente y esquinas exteriores opacas para redondear pósters."""
    scale = 2
    sw, sh, sr = w * scale, h * scale, radius * scale
    img = Image.new("RGBA", (sw, sh), bg_col)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, sw - 1, sh - 1], radius=sr, fill=(0, 0, 0, 0))
    img.resize((w, h), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, name))


def make_circle(name, size):
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([2, 2, s - 3, s - 3], fill=WHITE)
    img.resize((size, size), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, name))


def make_music_placeholder(size=372):
    scale = 2
    s = size * scale
    img = Image.new("RGBA", (s, s), (11, 16, 28, 255))
    d = ImageDraw.Draw(img)
    # Disco de vinilo OLED con surcos sutiles y sello esmeralda
    d.ellipse([s * 0.10, s * 0.10, s * 0.90, s * 0.90], fill=(15, 23, 42, 255), outline=(255, 255, 255, 34), width=3)
    for r in (0.76, 0.64, 0.52):
        pad = (1.0 - r) * 0.5
        d.ellipse([s * pad, s * pad, s * (1.0 - pad), s * (1.0 - pad)], outline=(255, 255, 255, 20), width=2)
    d.ellipse([s * 0.34, s * 0.34, s * 0.66, s * 0.66], fill=(16, 185, 129, 36), outline=(52, 211, 153, 180), width=4)
    # Nota musical limpia al centro
    emerald = (52, 211, 153, 255)
    d.ellipse([s * 0.40, s * 0.53, s * 0.48, s * 0.60], fill=emerald)
    d.ellipse([s * 0.52, s * 0.50, s * 0.60, s * 0.57], fill=emerald)
    d.line([s * 0.465, s * 0.56, s * 0.465, s * 0.41], fill=emerald, width=int(s * 0.028))
    d.line([s * 0.585, s * 0.53, s * 0.585, s * 0.38], fill=emerald, width=int(s * 0.028))
    d.polygon([(s * 0.452, s * 0.41), (s * 0.598, s * 0.375), (s * 0.598, s * 0.42), (s * 0.452, s * 0.455)], fill=emerald)
    img.resize((size, size), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "music_placeholder.png"))


def make_karaoke_assets():
    # Panel OLED redondeado para Karaoke (860x880)
    scale = 2
    pw, ph, pr = 860 * scale, 880 * scale, 24 * scale
    panel = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle([2, 2, pw - 3, ph - 3], radius=pr, fill=(9, 14, 26, 214), outline=(255, 255, 255, 36), width=4)
    panel.resize((860, 880), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "karaoke_panel_860x880.png"))

    # Barra de línea activa con acento esmeralda izquierdo (796x84)
    aw, ah, ar = 796 * scale, 84 * scale, 14 * scale
    act = Image.new("RGBA", (aw, ah), (0, 0, 0, 0))
    ad = ImageDraw.Draw(act)
    ad.rounded_rectangle([0, 0, aw - 1, ah - 1], radius=ar, fill=(16, 185, 129, 42), outline=(52, 211, 153, 85), width=2)
    ad.rounded_rectangle([14 * scale, 16 * scale, 20 * scale, 68 * scale], radius=3 * scale, fill=(52, 211, 153, 255))
    act.resize((796, 84), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "karaoke_active_796x84.png"))


def make_frost_assets():
    scale = 2

    # Moonfin Frost glass panel for MovieDetailView synopsis & credits (1728x156)
    pw, ph, pr = 1728 * scale, 156 * scale, 18 * scale
    panel = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle(
        [1, 1, pw - 2, ph - 2],
        radius=pr,
        fill=(11, 17, 30, 212),
        outline=(255, 255, 255, 38),
        width=2 * scale,
    )
    panel.resize((1728, 156), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "frost_panel_1728x156.png"))

    # Moonfin Frost metadata pill (base blanco semi-opaco para teñirse limpio con blendColor en Roku)
    mw, mh, mr = 136 * scale, 34 * scale, 17 * scale
    pill = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
    md = ImageDraw.Draw(pill)
    md.rounded_rectangle(
        [1, 1, mw - 2, mh - 2],
        radius=mr,
        fill=(255, 255, 255, 165),
        outline=(255, 255, 255, 255),
        width=2 * scale,
    )
    pill.resize((136, 34), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "frost_pill_136x34.png"))

    # Dual-glow Moonfin focus ring for PosterItem (238x353)
    fw, fh, fr = 238 * scale, 353 * scale, 16 * scale
    ring = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.rounded_rectangle(
        [1, 1, fw - 2, fh - 2],
        radius=fr,
        outline=(255, 255, 255, 95),
        width=7 * scale,
    )
    rd.rounded_rectangle(
        [4, 4, fw - 5, fh - 5],
        radius=15 * scale,
        outline=(255, 255, 255, 255),
        width=4 * scale,
    )
    ring.resize((238, 353), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "focus_ring_238x353.png"))


def generate_icons():
    def search(d, s):
        d.ellipse([s*0.18, s*0.18, s*0.66, s*0.66], outline=WHITE, width=int(s*0.09))
        d.line([s*0.58, s*0.58, s*0.84, s*0.84], fill=WHITE, width=int(s*0.10))

    def home(d, s):
        d.polygon([(s*0.5, s*0.16), (s*0.14, s*0.48), (s*0.24, s*0.48), (s*0.24, s*0.84),
                   (s*0.42, s*0.84), (s*0.42, s*0.60), (s*0.58, s*0.60), (s*0.58, s*0.84),
                   (s*0.76, s*0.84), (s*0.76, s*0.48), (s*0.86, s*0.48)], fill=WHITE)

    def movies(d, s):
        d.rounded_rectangle([s*0.14, s*0.20, s*0.86, s*0.80], radius=int(s*0.08), outline=WHITE, width=int(s*0.08))
        d.line([s*0.32, s*0.20, s*0.32, s*0.80], fill=WHITE, width=int(s*0.06))
        d.line([s*0.68, s*0.20, s*0.68, s*0.80], fill=WHITE, width=int(s*0.06))
        for y in (0.38, 0.50, 0.62):
            d.line([s*0.14, s*y, s*0.32, s*y], fill=WHITE, width=int(s*0.05))
            d.line([s*0.68, s*y, s*0.86, s*y], fill=WHITE, width=int(s*0.05))

    def series(d, s):
        d.rounded_rectangle([s*0.12, s*0.22, s*0.88, s*0.72], radius=int(s*0.08), outline=WHITE, width=int(s*0.08))
        d.line([s*0.32, s*0.84, s*0.68, s*0.84], fill=WHITE, width=int(s*0.08))
        d.line([s*0.50, s*0.72, s*0.50, s*0.84], fill=WHITE, width=int(s*0.08))

    def cont(d, s):
        d.ellipse([s*0.14, s*0.14, s*0.86, s*0.86], outline=WHITE, width=int(s*0.08))
        d.polygon([(s*0.41, s*0.32), (s*0.41, s*0.68), (s*0.70, s*0.50)], fill=WHITE)

    def sparkles(d, s):
        d.polygon([(s*0.45, s*0.12), (s*0.54, s*0.38), (s*0.80, s*0.47), (s*0.54, s*0.56),
                   (s*0.45, s*0.82), (s*0.36, s*0.56), (s*0.10, s*0.47), (s*0.36, s*0.38)], fill=WHITE)
        d.polygon([(s*0.78, s*0.12), (s*0.82, s*0.22), (s*0.92, s*0.26), (s*0.82, s*0.30),
                   (s*0.78, s*0.40), (s*0.74, s*0.30), (s*0.64, s*0.26), (s*0.74, s*0.22)], fill=WHITE)

    def music(d, s):
        d.ellipse([s*0.18, s*0.62, s*0.42, s*0.84], fill=WHITE)
        d.ellipse([s*0.58, s*0.54, s*0.82, s*0.76], fill=WHITE)
        d.line([s*0.38, s*0.72, s*0.38, s*0.24], fill=WHITE, width=int(s*0.08))
        d.line([s*0.78, s*0.64, s*0.78, s*0.16], fill=WHITE, width=int(s*0.08))
        d.polygon([(s*0.35, s*0.24), (s*0.81, s*0.14), (s*0.81, s*0.27), (s*0.35, s*0.37)], fill=WHITE)

    def playlists(d, s):
        for y in (0.26, 0.46, 0.66):
            d.line([s*0.16, s*y, s*0.62, s*y], fill=WHITE, width=int(s*0.08))
        d.polygon([(s*0.70, s*0.46), (s*0.70, s*0.78), (s*0.90, s*0.62)], fill=WHITE)

    def lock(d, s):
        d.arc([s*0.30, s*0.14, s*0.70, s*0.52], start=180, end=360, fill=WHITE, width=int(s*0.08))
        d.line([s*0.30, s*0.32, s*0.30, s*0.44], fill=WHITE, width=int(s*0.08))
        d.line([s*0.70, s*0.32, s*0.70, s*0.44], fill=WHITE, width=int(s*0.08))
        d.rounded_rectangle([s*0.20, s*0.42, s*0.80, s*0.84], radius=int(s*0.08), fill=WHITE)

    def user(d, s):
        d.ellipse([s*0.34, s*0.16, s*0.66, s*0.48], fill=WHITE)
        d.chord([s*0.18, s*0.52, s*0.82, s*0.96], start=180, end=360, fill=WHITE)

    def play(d, s):
        d.polygon([(s*0.22, s*0.14), (s*0.22, s*0.86), (s*0.84, s*0.50)], fill=WHITE)

    def info(d, s):
        d.ellipse([s*0.12, s*0.12, s*0.88, s*0.88], outline=WHITE, width=int(s*0.09))
        d.ellipse([s*0.44, s*0.26, s*0.56, s*0.38], fill=WHITE)
        d.line([s*0.50, s*0.45, s*0.50, s*0.74], fill=WHITE, width=int(s*0.10))

    def prev_ic(d, s):
        d.rectangle([s*0.18, s*0.20, s*0.29, s*0.80], fill=WHITE)
        d.polygon([(s*0.80, s*0.20), (s*0.80, s*0.80), (s*0.34, s*0.50)], fill=WHITE)

    def next_ic(d, s):
        d.polygon([(s*0.20, s*0.20), (s*0.20, s*0.80), (s*0.66, s*0.50)], fill=WHITE)
        d.rectangle([s*0.71, s*0.20, s*0.82, s*0.80], fill=WHITE)

    def pause_ic(d, s):
        d.rounded_rectangle([s*0.22, s*0.18, s*0.42, s*0.82], radius=int(s*0.06), fill=WHITE)
        d.rounded_rectangle([s*0.58, s*0.18, s*0.78, s*0.82], radius=int(s*0.06), fill=WHITE)

    def shuffle_ic(d, s):
        w = int(s * 0.09)
        d.line([s*0.14, s*0.32, s*0.36, s*0.32, s*0.64, s*0.68, s*0.82, s*0.68], fill=WHITE, width=w)
        d.line([s*0.14, s*0.68, s*0.36, s*0.68, s*0.64, s*0.32, s*0.82, s*0.32], fill=WHITE, width=w)
        d.polygon([(s*0.74, s*0.18), (s*0.90, s*0.32), (s*0.74, s*0.46)], fill=WHITE)
        d.polygon([(s*0.74, s*0.54), (s*0.90, s*0.68), (s*0.74, s*0.82)], fill=WHITE)

    def close_ic(d, s):
        w = int(s * 0.11)
        d.line([s*0.24, s*0.24, s*0.76, s*0.76], fill=WHITE, width=w)
        d.line([s*0.76, s*0.24, s*0.24, s*0.76], fill=WHITE, width=w)

    def cc_ic(d, s):
        d.rounded_rectangle([s*0.10, s*0.20, s*0.90, s*0.80], radius=int(s*0.10), outline=WHITE, width=int(s*0.08))
        w = int(s * 0.08)
        d.arc([s*0.22, s*0.33, s*0.48, s*0.67], start=45, end=315, fill=WHITE, width=w)
        d.arc([s*0.52, s*0.33, s*0.78, s*0.67], start=45, end=315, fill=WHITE, width=w)

    def audio_ic(d, s):
        d.polygon([(s*0.16, s*0.40), (s*0.34, s*0.40), (s*0.54, s*0.22), (s*0.54, s*0.78), (s*0.34, s*0.60), (s*0.16, s*0.60)], fill=WHITE)
        w = int(s * 0.075)
        d.arc([s*0.48, s*0.32, s*0.74, s*0.68], start=-55, end=55, fill=WHITE, width=w)
        d.arc([s*0.44, s*0.18, s*0.88, s*0.82], start=-55, end=55, fill=WHITE, width=w)

    def bookmark(d, s):
        d.polygon([(s*0.26, s*0.14), (s*0.74, s*0.14), (s*0.74, s*0.86), (s*0.50, s*0.66), (s*0.26, s*0.86)], fill=WHITE)

    def rooms(d, s):
        d.ellipse([s*0.22, s*0.20, s*0.48, s*0.46], fill=WHITE)
        d.ellipse([s*0.58, s*0.26, s*0.78, s*0.46], fill=WHITE)
        d.chord([s*0.08, s*0.52, s*0.62, s*1.04], start=180, end=360, fill=WHITE)
        d.chord([s*0.56, s*0.54, s*0.94, s*1.02], start=180, end=360, fill=WHITE)

    def headphones(d, s):
        d.arc([s*0.14, s*0.16, s*0.86, s*0.88], start=180, end=360, fill=WHITE, width=int(s*0.09))
        d.rounded_rectangle([s*0.12, s*0.52, s*0.32, s*0.84], radius=int(s*0.07), fill=WHITE)
        d.rounded_rectangle([s*0.68, s*0.52, s*0.88, s*0.84], radius=int(s*0.07), fill=WHITE)

    def kids(d, s):
        d.ellipse([s*0.12, s*0.12, s*0.88, s*0.88], outline=WHITE, width=int(s*0.08))
        d.ellipse([s*0.32, s*0.36, s*0.43, s*0.47], fill=WHITE)
        d.ellipse([s*0.57, s*0.36, s*0.68, s*0.47], fill=WHITE)
        d.arc([s*0.30, s*0.36, s*0.70, s*0.72], start=20, end=160, fill=WHITE, width=int(s*0.08))

    def plus(d, s):
        d.line([s*0.50, s*0.18, s*0.50, s*0.82], fill=WHITE, width=int(s*0.11))
        d.line([s*0.18, s*0.50, s*0.82, s*0.50], fill=WHITE, width=int(s*0.11))

    def check(d, s):
        d.line([s*0.16, s*0.52, s*0.40, s*0.76, s*0.84, s*0.26], fill=WHITE, width=int(s*0.11), joint="curve")

    def restart(d, s):
        d.arc([s*0.16, s*0.16, s*0.84, s*0.84], start=-60, end=210, fill=WHITE, width=int(s*0.09))
        d.polygon([(s*0.06, s*0.46), (s*0.36, s*0.40), (s*0.18, s*0.70)], fill=WHITE)

    def forward(d, s):
        for x in (0.12, 0.48):
            d.polygon([(s*x, s*0.22), (s*x, s*0.78), (s*(x+0.38), s*0.50)], fill=WHITE)

    def rewind(d, s):
        for x in (0.52, 0.88):
            d.polygon([(s*x, s*0.22), (s*x, s*0.78), (s*(x-0.38), s*0.50)], fill=WHITE)

    def quality(d, s):
        for y, k in ((0.26, 0.66), (0.50, 0.34), (0.74, 0.58)):
            d.line([s*0.12, s*y, s*0.88, s*y], fill=WHITE, width=int(s*0.07))
            d.ellipse([s*(k-0.10), s*(y-0.10), s*(k+0.10), s*(y+0.10)], fill=WHITE)

    for name, fn in (("bookmark", bookmark), ("rooms", rooms), ("headphones", headphones), ("kids", kids), ("plus", plus),
                     ("check", check), ("restart", restart), ("forward", forward), ("rewind", rewind), ("quality", quality)):
        draw_icon_4x(f"ic_{name}.png", 36, fn)
    def repeat_ic(d, s):
        w = int(s * 0.08)
        d.line([(s*0.18, s*0.50), (s*0.18, s*0.30), (s*0.70, s*0.30)], fill=WHITE, width=w, joint="curve")
        d.polygon([(s*0.68, s*0.14), (s*0.68, s*0.46), (s*0.90, s*0.30)], fill=WHITE)
        d.line([(s*0.82, s*0.50), (s*0.82, s*0.70), (s*0.30, s*0.70)], fill=WHITE, width=w, joint="curve")
        d.polygon([(s*0.32, s*0.54), (s*0.32, s*0.86), (s*0.10, s*0.70)], fill=WHITE)

    draw_icon_4x("ic_repeat.png", 36, repeat_ic)
    draw_icon_4x("ic_search.png", 36, search)
    draw_icon_4x("ic_home.png", 36, home)
    draw_icon_4x("ic_movies.png", 36, movies)
    draw_icon_4x("ic_series.png", 36, series)
    draw_icon_4x("ic_continue.png", 36, cont)
    draw_icon_4x("ic_sparkles.png", 36, sparkles)
    draw_icon_4x("ic_music.png", 36, music)
    draw_icon_4x("ic_playlists.png", 36, playlists)
    draw_icon_4x("ic_lock.png", 36, lock)
    draw_icon_4x("ic_user.png", 36, user)
    draw_icon_4x("ic_play.png", 24, play)
    draw_icon_4x("ic_info.png", 24, info)
    draw_icon_4x("ic_prev.png", 26, prev_ic)
    draw_icon_4x("ic_next.png", 26, next_ic)
    draw_icon_4x("ic_pause.png", 26, pause_ic)
    draw_icon_4x("ic_shuffle.png", 26, shuffle_ic)
    draw_icon_4x("ic_cc.png", 24, cc_ic)
    draw_icon_4x("ic_audio.png", 24, audio_ic)
    draw_icon_4x("ic_close.png", 22, close_ic)


def make_tentacle():
    """Tramo de tentáculo (se repite cada vez más pequeño) y el velo que tapa la base."""
    n = 384
    grad = Image.new("RGBA", (n, n))
    stops = [(0.0, (14, 17, 20)), (0.34, (23, 27, 31)), (0.68, (34, 39, 44)), (1.0, (47, 54, 60))]
    d = ImageDraw.Draw(grad)
    for x in range(n):
        t = x / (n - 1)
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= t <= b:
                f = (t - a) / (b - a)
                d.line([(x, 0), (x, n)], fill=tuple(int(ca[i] + (cb[i] - ca[i]) * f) for i in range(3)) + (255,))
                break
    # Cónico: arriba mide lo mismo que la base del tramo siguiente (0.885), así no se ven juntas.
    mask = Image.new("L", (n, n), 0)
    md = ImageDraw.Draw(mask)
    pivot = n * 0.78
    for y in range(n):
        half = n * 0.49 * (1 - 0.115 * (pivot - y) / (n * 0.54))
        if y > pivot:
            half = n * 0.49 * max(0.0, 1 - ((y - pivot) / (n * 0.22)) ** 2) ** 0.5
        elif y < n * 0.24:
            half *= max(0.0, 1 - ((n * 0.24 - y) / (n * 0.24)) ** 2) ** 0.5
        md.line([(n / 2 - half, y), (n / 2 + half, y)], fill=255)
    seg = grad
    seg.putalpha(mask)
    d = ImageDraw.Draw(seg)
    d.ellipse([int(n * .08), int(n * .50), int(n * .38), int(n * .80)], fill=(9, 11, 13, 255), outline=(52, 59, 66, 255), width=int(n * .05))
    seg.resize((96, 96), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "tentacle_seg.png"))
    logo = Image.open(LOGO_SRC).convert("RGBA")
    logo.crop(logo.getbbox()).resize((240, 240), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "loader_logo.png"))
    fade = Image.new("RGBA", (8, 200))
    for y in range(200):
        for x in range(8):
            fade.putpixel((x, y), (5, 7, 11, int(255 * min(1.0, (y / 185) ** 1.3))))
    fade.save(os.path.join(IMAGES, "tentacle_fade.png"))


def main():
    logo = Image.open(LOGO_SRC).convert("RGBA")

    # Channel Store / Homescreen icons + Splash
    make_centered_icon(290, 218, (8, 13, 21, 255), logo, 0.62).save(os.path.join(IMAGES, "mm_icon_focus_hd.png"))
    make_centered_icon(214, 144, (8, 13, 21, 255), logo, 0.62).save(os.path.join(IMAGES, "mm_icon_focus_sd.png"))
    make_centered_icon(1920, 1080, BG_OLED, logo, 0.24).save(os.path.join(IMAGES, "splash_screen_fhd.png"))
    logo.resize((88, 88), Image.Resampling.LANCZOS).save(os.path.join(IMAGES, "kraken_logo.png"))

    # Placeholders
    Image.new("RGBA", (300, 450), (13, 18, 29, 255)).save(os.path.join(IMAGES, "poster_placeholder.png"))
    make_music_placeholder(372)

    # Monochrome icons + rounded UI graphics
    generate_icons()
    make_rounded_rect("pill_210x44.png", 210, 44, 10, stroke_only=False)
    make_rounded_rect("pill_border_210x44.png", 210, 44, 10, stroke_only=True, stroke_width=2)
    make_rounded_rect("pill_256x46.png", 256, 46, 11, stroke_only=False)
    make_rounded_rect("btn_240x48.png", 240, 48, 10, stroke_only=False)
    make_rounded_rect("btn_190x48.png", 190, 48, 10, stroke_only=False)
    make_rounded_rect("btn_170x48.png", 170, 48, 10, stroke_only=False)
    make_rounded_rect("btn_320x48.png", 320, 48, 10, stroke_only=False)
    make_rounded_rect("badge_76x26.png", 76, 26, 8, stroke_only=False)

    # Tarjetas redondeadas + anillos de foco (236x350 para grilla 6 cols + 236x236 música)
    make_corner_mask("corner_mask_230x345.png", 230, 345, 14)
    make_corner_mask("corner_mask_230x230.png", 230, 230, 14)
    make_corner_mask("corner_mask_236x350.png", 236, 350, 14)
    make_corner_mask("corner_mask_236x236.png", 236, 236, 14)
    make_corner_mask("corner_mask_330x190.png", 330, 190, 14)
    make_rounded_rect("focus_ring_338x198.png", 338, 198, 16, stroke_only=True, stroke_width=4)
    make_rounded_rect("focus_ring_238x238.png", 238, 238, 16, stroke_only=True, stroke_width=4)
    make_rounded_rect("focus_ring_244x244.png", 244, 244, 16, stroke_only=True, stroke_width=4)
    make_rounded_rect("focus_ring_244x358.png", 244, 358, 16, stroke_only=True, stroke_width=4)
    make_rounded_rect("poster_border_208x308.png", 208, 308, 14, stroke_only=True, stroke_width=2, outline_col=(255, 255, 255, 48))
    make_frost_assets()

    # Píldoras, tarjeta de episodio y panel de acceso (blancos: el color lo da blendColor)
    for w, h in ((168, 44), (260, 50), (180, 44), (360, 54), (420, 54), (200, 56), (300, 56)):
        make_rounded_rect(f"round_{w}x{h}.png", w, h, h // 2)
    make_rounded_rect("round_line_168x44.png", 168, 44, 22, stroke_only=True, stroke_width=2)
    make_rounded_rect("round_line_260x50.png", 260, 50, 25, stroke_only=True, stroke_width=2)
    make_rounded_rect("episode_card_1440x118.png", 1440, 118, 18)
    make_rounded_rect("login_card_880x580.png", 880, 580, 28)

    # Controles y panel Music / Karaoke OLED
    make_corner_mask("cover_mask_376x376.png", 376, 376, 18)
    make_rounded_rect("cover_border_384x384.png", 384, 384, 20, stroke_only=True, stroke_width=2, outline_col=(255, 255, 255, 42))
    make_circle("btn_circle_56.png", 56)
    make_rounded_rect("btn_pill_96x56.png", 96, 56, 28, stroke_only=False)
    make_rounded_rect("btn_pill_184x56.png", 184, 56, 28, stroke_only=False)
    make_karaoke_assets()

    # Player OSD & Subtitles
    make_rounded_rect("btn_pill_176x52.png", 176, 52, 26, stroke_only=False)
    make_rounded_rect("btn_pill_148x52.png", 148, 52, 26, stroke_only=False)
    make_rounded_rect("btn_pill_104x52.png", 104, 52, 26, stroke_only=False)
    make_rounded_rect("sub_box_1360x120.png", 1360, 120, 14, stroke_only=False, fill_col=(5, 7, 11, 200))

    osd_top = Image.new("RGBA", (1920, 160), (5, 7, 11, 0))
    dt = ImageDraw.Draw(osd_top)
    for y in range(160):
        alpha = int(215 * ((1.0 - y / 159.0) ** 1.25))
        dt.line([(0, y), (1919, y)], fill=(5, 7, 11, alpha))
    osd_top.save(os.path.join(IMAGES, "osd_grad_top.png"))

    osd_bot = Image.new("RGBA", (1920, 340), (5, 7, 11, 0))
    db = ImageDraw.Draw(osd_bot)
    for y in range(340):
        alpha = int(238 * ((y / 339.0) ** 1.15))
        db.line([(0, y), (1919, y)], fill=(5, 7, 11, alpha))
    osd_bot.save(os.path.join(IMAGES, "osd_grad_bottom.png"))

    # Full-bleed Hero horizontal vignette (1920x720)
    grad_h = Image.new("RGBA", (1920, 720), (5, 7, 11, 0))
    draw_h = ImageDraw.Draw(grad_h)
    for x in range(1920):
        if x < 460:
            alpha = 236
        elif x < 1560:
            t = (x - 460) / 1100.0
            alpha = int(236 * (1.0 - t) ** 1.45)
        else:
            alpha = 0
        draw_h.line([(x, 0), (x, 719)], fill=(5, 7, 11, alpha))
    grad_h.save(os.path.join(IMAGES, "hero_grad_h.png"))

    # Full-bleed Hero vertical vignette (1920x720) into clean OLED black (Prime Video style)
    grad_v = Image.new("RGBA", (1920, 720), (5, 7, 11, 0))
    draw_v = ImageDraw.Draw(grad_v)
    for y in range(720):
        if y < 110:
            alpha = int(75 * (1.0 - y / 110.0))
            col = (5, 7, 11, alpha)
        elif y < 440:
            t = (y - 110) / 330.0
            alpha = int(20 + 185 * (t ** 1.6))
            col = (5, 7, 11, alpha)
        else:
            t = min(1.0, (y - 440) / 220.0)
            alpha = int(205 + 50 * t)
            col = (5, 7, 11, min(255, alpha))
        draw_v.line([(0, y), (1919, y)], fill=col)
    grad_v.save(os.path.join(IMAGES, "hero_grad_v.png"))

    # Translucent emerald-tinted obsidian glass Sidebar (300x1080)
    sb = Image.new("RGBA", (300, 1080), (5, 11, 15, 205))
    sbd = ImageDraw.Draw(sb)
    for x in range(280, 300):
        glow_a = int(28 * ((x - 280) / 19.0))
        sbd.line([(x, 0), (x, 1079)], fill=(16, 185, 129, glow_a))
    sb.save(os.path.join(IMAGES, "sidebar_bg.png"))

    # Barra superior, botones y filas: un PNG por tamaño para que las esquinas no se deformen
    make_rounded_rect("nav_pill_784x64.png", 784, 64, 32, fill_col=(15, 23, 42, 200))
    make_circle("btn_circle_64.png", 64)
    for w, h in ((236, 54), (184, 54), (300, 64), (160, 60)):
        make_rounded_rect(f"btn_{w}x{h}.png", w, h, h // 2)
    make_rounded_rect("search_760x60.png", 760, 60, 30)
    make_rounded_rect("row_680x50.png", 680, 50, 12)
    make_rounded_rect("row_700x52.png", 700, 52, 12)
    make_rounded_rect("next_card_560x150.png", 560, 150, 20, fill_col=(10, 15, 24, 235))

    # Velo de página: oscurece izquierda y abajo sobre el arte a pantalla completa
    shade = Image.new("RGBA", (480, 270))
    px = shade.load()
    for y in range(270):
        down = max(0.0, (y / 269.0 - 0.22) / 0.33)
        for x in range(480):
            side = max(0.0, 1.0 - x / 400.0) ** 0.9
            top = 0.45 * max(0.0, 1.0 - y / 45.0)
            clear = (1.0 - min(0.90, 0.92 * side)) * (1.0 - min(0.965, down)) * (1.0 - top) * 0.92
            px[x, y] = (5, 7, 11, int(255 * (1.0 - clear)))
    shade.save(os.path.join(IMAGES, "page_shade.png"))

    make_tentacle()

    print("KrakenRoku assets generated in", IMAGES)


if __name__ == "__main__":
    main()
