"""CATALOGUE backgrounds (Noah, Nov 29: simple, dark and glitched; no gradient, no window). Writes two pixel images, drawn at
whole multiples with image-rendering: pixelated (layouts/shortcodes/arkndjlcatalog.html, arkndjlfits.html):
  static/img/px/catalogue-glitch.png  256 x 160 tile: near-black with faint scanlines, a few torn rows shifted sideways,
                                      thin lilac / iris channel slivers (Noah, Nov 29: no green) and dead-pixel blocks
  static/img/px/catalogue-fade.png    8 x 48 strip: the caption's fade, ordered-dithered to transparent
python3 scripts/catalogue_bg.py (rerun by hand; fixed seed, so the same files each time)."""
import os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'static', 'img', 'px')
B8 = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38],
               [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
               [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64 + 1 / 128
INK = np.array((6, 5, 10)); LIL = np.array((200, 199, 255)); IRIS = np.array((91, 70, 194))


def glitch():
    w, h = 256, 160
    r = np.random.default_rng(29)
    im = np.tile(INK, (h, w, 1)).astype(float)
    im += r.normal(0, 1.6, (h, w, 1))                       # a little sensor grain
    im[::2] *= .82                                          # scanlines
    for _ in range(9):                                      # torn rows: a band of slightly lifted rows, shifted sideways
        y0, bh = r.integers(0, h), r.integers(1, 5)
        band = slice(y0, min(h, y0 + bh))
        im[band] += (r.uniform(4, 9), r.uniform(3, 7), r.uniform(7, 13))
        im[band] = np.roll(im[band], r.integers(-40, 40), axis=1)
    for _ in range(14):                                     # channel slivers: a short lilac or aquamarine line, very low
        y, x0, ln = r.integers(0, h), r.integers(0, w), r.integers(6, 46)
        c, k = (LIL, r.uniform(.07, .16)) if r.random() < .55 else (IRIS, r.uniform(.16, .3))
        xs = np.arange(x0, x0 + ln) % w
        im[y, xs] = im[y, xs] * .5 + c * k
    for _ in range(7):                                      # dead blocks
        y, x, bw, bh = r.integers(0, h), r.integers(0, w), r.integers(2, 9), r.integers(1, 3)
        im[y:y + bh, x:x + bw] = (1, 1, 3)
    Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).save(os.path.join(OUT, 'catalogue-glitch.png'))


def fade():
    h = 48
    a = np.clip(np.linspace(-.1, 2.4, h), 0, 1)[:, None]
    on = a > np.tile(B8, (h // 8, 1))
    im = np.zeros((h, 8, 4), np.uint8); im[on] = (6, 5, 10, 235)
    Image.fromarray(im).save(os.path.join(OUT, 'catalogue-fade.png'))


if __name__ == '__main__':
    glitch(); fade(); print('catalogue_bg: glitch, fade written')
