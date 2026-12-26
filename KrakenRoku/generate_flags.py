"""Dibuja las banderas (simplificadas) de las colecciones por país. Uso: python3 KrakenRoku/generate_flags.py"""
import math
import os
from PIL import Image, ImageDraw

W, H, S = 240, 160, 4   # tamaño final y factor de suavizado
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'flags')
R, B, G, Y, N, K, O = '#c8202f', '#1f3f8f', '#1b7f4b', '#f6c51e', '#ffffff', '#111111', '#f28c28'


def star(d, x, y, r, c, rot=-90, pts=5, inner=0.382):
    d.polygon([(x + (r if i % 2 == 0 else r * inner) * math.cos(math.radians(rot + i * 180 / pts)),
                y + (r if i % 2 == 0 else r * inner) * math.sin(math.radians(rot + i * 180 / pts))) for i in range(pts * 2)], fill=c)


def disc(d, x, y, r, c):
    d.ellipse((x - r, y - r, x + r, y + r), fill=c)


def bands(d, colors, vertical=False, weights=None):
    weights = weights or [1] * len(colors)
    total, pos = sum(weights), 0
    for c, w in zip(colors, weights):
        a, b = pos / total, (pos + w) / total
        d.rectangle((a * W, 0, b * W, H) if vertical else (0, a * H, W, b * H), fill=c)
        pos += w


def cross(d, bg, c, inner=None, x=86, t=30, ti=14):
    d.rectangle((0, 0, W, H), fill=bg)
    for col, w in ((c, t), (inner, ti)):
        if col:
            d.rectangle((x - w / 2, 0, x + w / 2, H), fill=col)
            d.rectangle((0, H / 2 - w / 2, W, H / 2 + w / 2), fill=col)


def union(d, w, h):
    d.rectangle((0, 0, w, h), fill=B)
    for c, t in ((N, .2), (R, .08)):
        for a, b in (((0, 0), (w, h)), ((0, h), (w, 0))):
            d.line((a, b), fill=c, width=max(1, round(h * t)))
    for c, t in ((N, .32), (R, .19)):
        d.rectangle((w / 2 - h * t / 2, 0, w / 2 + h * t / 2, h), fill=c)
        d.rectangle((0, h / 2 - h * t / 2, w, h / 2 + h * t / 2), fill=c)


class Scaled:
    """Permite dibujar en coordenadas finales sobre un lienzo más grande."""
    def __init__(self, img):
        self._d = ImageDraw.Draw(img)

    @staticmethod
    def _k(v):
        return [tuple(c * S for c in p) if isinstance(p, tuple) else p * S for p in v]

    def rectangle(self, box, fill): self._d.rectangle(self._k(box), fill=fill)
    def ellipse(self, box, fill): self._d.ellipse(self._k(box), fill=fill)
    def polygon(self, pts, fill): self._d.polygon(self._k(pts), fill=fill)
    def line(self, pts, fill, width): self._d.line(self._k(pts), fill=fill, width=width * S)
    def arc(self, box, a, b, fill, width): self._d.arc(self._k(box), a, b, fill=fill, width=width * S)


def us(d):
    for i in range(13):
        d.rectangle((0, i * H / 13, W, (i + 1) * H / 13), fill=R if i % 2 == 0 else N)
    d.rectangle((0, 0, 100, H * 7 / 13), fill=B)
    for r in range(5):
        for c in range(6):
            disc(d, 10 + c * 16, 10 + r * 16.5, 3, N)


def ca(d):
    bands(d, [R, N, R], True, [1, 2, 1])
    leaf = [(0, -48), (9, -30), (20, -36), (16, -12), (30, -24), (34, -14), (48, -16), (42, 0), (48, 6), (24, 24), (27, 34), (3, 30), (3, 50)]
    d.polygon([(120 + x, 80 + y) for x, y in leaf] + [(120 - x, 80 + y) for x, y in reversed(leaf)], fill=R)


def kr(d):
    d.rectangle((0, 0, W, H), fill=N)
    disc(d, 120, 80, 38, '#0f4c9c')
    d._d.pieslice([82 * S, 42 * S, 158 * S, 118 * S], 180, 360, fill='#cd2e3a')
    disc(d, 101, 80, 19, '#cd2e3a'); disc(d, 139, 80, 19, '#0f4c9c')
    for x, y, s in ((45, 38, -1), (195, 122, -1), (195, 38, 1), (45, 122, 1)):
        for k in (-10, 0, 10):
            dx, dy = 12, 18 * s
            d.line(((x + k - dx * .9, y + s * -k * .6 - dy * .7), (x + k + dx * .9, y + s * -k * .6 + dy * .7)), fill=K, width=5)


def br(d):
    d.rectangle((0, 0, W, H), fill='#159a4a')
    d.polygon([(120, 16), (222, 80), (120, 144), (18, 80)], fill=Y)
    disc(d, 120, 80, 34, B)
    d.arc((66, 72, 174, 180), 238, 302, fill=N, width=6)


def za(d):
    bands(d, [R, B])
    d.polygon([(0, 0), (30, 0), (120, 60), (W, 60), (W, 100), (120, 100), (30, H), (0, H)], fill=N)
    d.polygon([(0, 8), (18, 8), (112, 69), (W, 69), (W, 91), (112, 91), (18, 152), (0, 152)], fill='#0b7a4b')
    d.polygon([(0, 26), (76, 80), (0, 134)], fill=Y)
    d.polygon([(0, 40), (58, 80), (0, 120)], fill=K)


def cn(d):
    d.rectangle((0, 0, W, H), fill='#dd2a1f'); star(d, 45, 42, 26, Y)
    for x, y in ((86, 16), (102, 32), (102, 54), (86, 70)):
        star(d, x, y, 8, Y)


def southern(d, c, nz=False):
    d.rectangle((0, 0, W, H), fill=B); union(d, 120, 80)
    pts = ((180, 30), (208, 66), (155, 72), (180, 128)) if not nz else ((180, 32), (206, 66), (156, 70), (180, 122))
    for x, y in pts:
        star(d, x, y, 13, N, pts=5 if nz else 7, inner=.45)
        if nz: star(d, x, y, 9, R)
    if not nz: star(d, 60, 120, 20, N, pts=7, inner=.45)


def tr(d):
    d.rectangle((0, 0, W, H), fill='#e02331'); disc(d, 90, 80, 40, N); disc(d, 101, 80, 32, '#e02331'); star(d, 145, 80, 19, N, rot=180)


def gr(d):
    for i in range(9):
        d.rectangle((0, i * H / 9, W, (i + 1) * H / 9), fill='#1a66b3' if i % 2 == 0 else N)
    u = H * 5 / 9
    d.rectangle((0, 0, u, u), fill='#1a66b3'); d.rectangle((u * .4, 0, u * .6, u), fill=N); d.rectangle((0, u * .4, u, u * .6), fill=N)


def tri(d, top, bottom, side, w=104):
    bands(d, [top, bottom]); d.polygon([(0, 0), (w, 80), (0, H)], fill=side)


def il(d):
    d.rectangle((0, 0, W, H), fill=N); d.rectangle((0, 16, W, 40), fill='#1d4fb0'); d.rectangle((0, 120, W, 144), fill='#1d4fb0')
    for rot in (-90, 90):
        p = [(120 + 28 * math.cos(math.radians(rot + a)), 80 + 28 * math.sin(math.radians(rot + a))) for a in (0, 120, 240, 0, 120)]
        d.line(p, fill='#1d4fb0', width=5)


def seq(*fs):
    return lambda d: [f(d) for f in fs]


def b(*c, v=False, w=None):
    return lambda d: bands(d, list(c), v, w)


def spot(x, y, r, c):
    return lambda d: disc(d, x, y, r, c)


def st(x, y, r, c):
    return lambda d: star(d, x, y, r, c)


FLAGS = {
    'US': us, 'CA': ca, 'KR': kr, 'BR': br, 'ZA': za, 'CN': cn, 'TR': tr, 'GR': gr, 'IL': il,
    'GB': lambda d: union(d, W, H), 'AU': lambda d: southern(d, N), 'NZ': lambda d: southern(d, R, True),
    'MX': seq(b('#0b6b4a', N, '#ce1f34', v=True), spot(120, 80, 20, '#8a6a3a'), spot(120, 76, 11, '#5b7f3a')),
    'JP': seq(b(N), spot(120, 80, 46, '#c3143a')), 'FR': b('#21418f', N, '#e0303d', v=True), 'IT': b('#12905a', N, '#cf2d3a', v=True),
    'ES': seq(b('#b01c26', '#f4c01e', '#b01c26', w=[1, 2, 1]), spot(76, 80, 15, '#b01c26'), spot(76, 80, 8, '#f4c01e')),
    'DE': b(K, '#d3222c', '#f7c81e'), 'AR': seq(b('#74acdf', N, '#74acdf'), spot(120, 80, 15, '#f0b031')),
    'CL': seq(b(N, '#d52b1e'), lambda d: d.rectangle((0, 0, 80, 80), fill='#1a4aa0'), st(40, 41, 22, N)),
    'CO': b('#f8cf1b', '#1d3f94', '#cc2131', w=[2, 1, 1]), 'VE': seq(b('#f8cf1b', '#1d3f94', '#cc2131'), lambda d: [star(d, 120 + 34 * math.cos(math.radians(a)), 96 + 34 * math.sin(math.radians(a)), 6, N) for a in range(190, 351, 23)]),
    'PE': b('#d6202f', N, '#d6202f', v=True), 'CU': seq(b('#1d3f94', N, '#1d3f94', N, '#1d3f94'), lambda d: d.polygon([(0, 0), (108, 80), (0, H)], fill='#cc2131'), st(38, 81, 22, N)),
    'UY': seq(b(N, '#2f6fc0', N, '#2f6fc0', N, '#2f6fc0', N, '#2f6fc0', N), lambda d: d.rectangle((0, 0, 88, 88), fill=N), spot(44, 44, 22, '#f0b031')),
    'HK': seq(b('#de2110'), lambda d: [disc(d, 120 + 26 * math.cos(math.radians(a)), 80 + 26 * math.sin(math.radians(a)), 17, N) for a in range(-90, 270, 72)], spot(120, 80, 9, '#de2110')),
    'TW': seq(b('#e0202c'), lambda d: d.rectangle((0, 0, 120, 80), fill='#1c2f8f'), lambda d: star(d, 60, 40, 28, N, pts=12, inner=.62)),
    'IN': seq(b('#f59331', N, '#138a3d'), spot(120, 80, 21, '#1b2f86'), spot(120, 80, 16, N), spot(120, 80, 5, '#1b2f86'), lambda d: [d.line(((120, 80), (120 + 17 * math.cos(math.radians(a)), 80 + 17 * math.sin(math.radians(a)))), fill='#1b2f86', width=1) for a in range(0, 360, 15)]),
    'SE': lambda d: cross(d, '#1a66a8', '#fccd18'), 'DK': lambda d: cross(d, '#c8202f', N, t=24), 'NO': lambda d: cross(d, '#ba1c30', N, '#14295c'),
    'FI': lambda d: cross(d, N, '#1f3f86', t=36), 'IS': lambda d: cross(d, '#1b4f9c', N, '#d8232f'), 'PL': b(N, '#d9203c'), 'RU': b(N, '#1d4aa8', '#d4261c'),
    'IR': seq(b('#239f45', N, '#d9201f'), spot(120, 80, 14, '#d9201f'), spot(120, 80, 8, N), lambda d: d.rectangle((118, 66, 122, 96), fill='#d9201f')),
    'BE': b(K, '#f8d530', '#e8303b', v=True), 'NL': b('#ad1d29', N, '#1f4488'), 'LU': b('#ea2a38', N, '#1fa2dc'), 'AT': b('#e52a38', N, '#e52a38'),
    'CH': seq(b('#d8232a'), lambda d: d.rectangle((104, 32, 136, 128), fill=N), lambda d: d.rectangle((72, 64, 168, 96), fill=N)),
    'IE': b('#1a9a60', N, '#fb8a3c', v=True), 'TH': b('#a41c31', N, '#2c2a4a', N, '#a41c31', w=[1, 1, 2, 1, 1]), 'ID': b('#ce1427', N),
    'CZ': lambda d: tri(d, N, '#d7151c', '#17457c'), 'PH': lambda d: (tri(d, '#1a3fa0', '#cc1d2b', N), disc(d, 36, 80, 15, Y)), 'HU': b('#cc2b3d', N, '#457050'), 'RO': b('#1c3a8a', '#f8cf1b', '#cc2131', v=True),
    'UA': b('#1c5cb8', '#fcd612'), 'PT': seq(b('#0a6a38', '#e0261c', v=True, w=[2, 3]), spot(96, 80, 26, Y), spot(96, 80, 15, '#e0261c'), spot(96, 80, 9, N)),
    'VN': seq(b('#d8251d'), st(120, 84, 44, '#fcee21')), 'EG': seq(b('#cc1a2b', N, K), spot(120, 80, 13, '#c29a2e')), 'NG': b('#138a50', N, '#138a50', v=True),
}

if __name__ == '__main__':
    for code, draw in FLAGS.items():
        big = Image.new('RGB', (W * S, H * S), N)
        draw(Scaled(big))
        big.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, code + '.png'), optimize=True)
    print(len(FLAGS), 'banderas')
