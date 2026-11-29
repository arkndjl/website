"""CATALOGUE backgrounds (Noah, Nov 29: gothic and distorted, not a backlit gradient). Writes three pixel images, drawn at whole
multiples with image-rendering: pixelated in layouts/shortcodes/arkndjlcatalog.html:
  static/img/px/catalogue-stone.png  128 x 128 tile: dark violet stone, fractal noise ordered-dithered into five shades, hairline cracks
  static/img/px/catalogue-arch.png   a lancet window behind each piece: two lights under a pointed arch and a quatrefoil, the glow
                                     dithered from the sill up, tracery left dark; transparent outside the stone frame
  static/img/px/catalogue-fade.png   1 x 48 strip: the caption's fade, dithered to transparent
python3 scripts/catalogue_bg.py (rerun by hand; fixed seed, so the same files each time)."""
import os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'static', 'img', 'px')
B8 = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38],
               [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
               [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64 + 1 / 128
STONE = [(6, 5, 10), (11, 9, 18), (17, 14, 27), (24, 20, 38), (33, 27, 52)]
GLOW = [(0, 0, 0, 0), (20, 17, 31, 255), (30, 25, 46, 255), (42, 35, 64, 255), (58, 49, 88, 255)]


def bayer(h, w):
    return np.tile(B8, (h // 8 + 1, w // 8 + 1))[:h, :w]


def fbm(n, seed, oct=5):
    """tileable fractal noise in [0, 1]: sums of random periodic sinusoid grids"""
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n * 2 * np.pi
    f = np.zeros((n, n))
    for o in range(oct):
        k = 2 ** o
        for _ in range(3):
            a, b = r.integers(-k - 1, k + 2, 2)
            f += np.sin(a * x + b * y + r.uniform(0, 6.3)) / (o + 1.4) ** 1.3
    f -= f.min(); return f / f.max()


def quant(v, levels, th):
    return np.clip(np.floor(v * (levels - 1) + th), 0, levels - 1).astype(int)


def stone():
    n = 128
    v = fbm(n, 7) * .75 + fbm(n, 11, 3) * .25
    v = (v - .25) / .75
    idx = quant(np.clip(v, 0, 1) * .8, len(STONE), bayer(n, n))
    im = np.array(STONE, np.uint8)[idx]
    c = fbm(n, 23, 4)                             # cracks: thin contour lines of a second noise field
    crack = np.abs(c - .5) < .012
    im[crack] = (4, 3, 7)
    im[np.roll(crack, 1, 0) & ~crack & (idx >= 2)] = (40, 34, 62)   # a lit lip under each crack
    Image.fromarray(im).save(os.path.join(OUT, 'catalogue-stone.png'))


def pointed(x, y, cx, a, spring, k=1.0):
    """inside an equilateral pointed arch (k=1; >1 = a sharper lancet) of half width a, springing at y=spring"""
    R = 2 * a * k
    top = ((x - (cx - a + R)) ** 2 + (y - spring) ** 2 <= R ** 2) & ((x - (cx + a - R)) ** 2 + (y - spring) ** 2 <= R ** 2)
    return (np.abs(x - cx) <= a) & ((y >= spring) | top)


def edge(m):
    return m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))


def arch():
    w, h = 72, 112
    y, x = np.mgrid[0:h, 0:w].astype(float)
    cx, a, spring = (w - 1) / 2, w / 2 - 3, 66
    inside = pointed(x, y, cx, a, spring) & (y <= h - 4)
    # glow: brightest low in the window, fading upward and out to the sides, a little uneven
    g = (1 - np.abs(x - cx) / (w / 2)) * .5 + (y / h) * .6 + fbm(112, 3, 3)[:h, :w] * .25 - .22
    idx = quant(np.clip(g, 0, 1), len(GLOW), bayer(h, w))
    idx[inside & (idx == 0)] = 1
    idx[~inside] = 0
    tr = edge(inside)                             # tracery: the frame, two lancet lights, a mullion and a quatrefoil
    sa = a / 2 - 1
    for sx in (cx - a / 2, cx + a / 2):
        tr |= edge(pointed(x, y, sx, sa, spring + 6, 1.1) & (y <= h - 4))
    tr |= (np.abs(x - cx) < .6) & (y >= spring - 2)
    qy = spring - 26
    for dx, dy in ((0, -5), (0, 5), (-5, 0), (5, 0)):
        d = np.sqrt((x - cx - dx) ** 2 + (y - qy - dy) ** 2); tr |= np.abs(d - 4.6) < .7
    im = np.array(GLOW, np.uint8)[idx]
    im[tr & inside] = (5, 4, 9, 255)
    Image.fromarray(im).save(os.path.join(OUT, 'catalogue-arch.png'))


def fade():
    h = 48
    a = np.clip(np.linspace(-.1, 2.4, h), 0, 1)[:, None]
    on = a > bayer(h, 8)[:, :8]
    im = np.zeros((h, 8, 4), np.uint8); im[on] = (7, 6, 11, 235)
    Image.fromarray(im).save(os.path.join(OUT, 'catalogue-fade.png'))


if __name__ == '__main__':
    stone(); arch(); fade(); print('catalogue_bg: stone, arch, fade written')
