#!/usr/bin/env python3
"""CATALOGUE cutout finish: clean rim, no loose bits, tight crop, even margin (static/img/arkcatalog/*.webp).

Run after scripts/arkcatalog.py cuts a new piece and before scripts/catalogue_check.py:

  python3 scripts/catalogue_refine.py            pieces that have no even margin yet (new cuts)
  python3 scripts/catalogue_refine.py --all      every piece again
  python3 scripts/catalogue_refine.py NAME ...   pieces whose file name holds NAME
  python3 scripts/catalogue_refine.py --test

What it does to a cut, in order:
  rim     the cutouts keep the store photo under their clear pixels, so the photo's background is known. In a band 2.5 px
          inside and 1.5 px outside the edge, alpha is set again from how far each pixel sits between that background and the
          piece's own colour 4 px in, and the background is taken out of the half-clear pixels' colour (no light halo on black).
          Skipped where piece and background are too close to tell apart, for CLEAR pieces, and when no photo is left under the cut.
  specks  loose bits under 0.4% of the largest part are dropped (not for OPEN pieces: chains, straps).
  crop    cropped to what shows, then MARGIN clear pixels on every side (the build gate checks the margin).
It never moves a piece's outline by more than the band, fills nothing and removes no part of a piece: leftover background
inside a cut (a floor shadow, a model's neck) is fixed by hand, piece by piece, after a look. Segmentation models and
colour floods were both tried for that on Nov 29 2026 and removed parts of pieces more often than background.

Nothing outside the image file changes: same name, same piece, so data/arkcatalog.json and the outfit layout
(layouts/shortcodes/arkndjlfits.html reads each cut's alpha box and outline in the browser) need no edit.
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalogue_check as cc

ROOT = cc.ROOT
IMG = os.path.join(ROOT, 'static', 'img', 'arkcatalog')
MARGIN = cc.MARGIN
BAND_IN, BAND_OUT, CORE, SPECK = 2.5, 1.5, 4, .004
MIN_SEP = 40          # RGB distance between the piece's colour and the background before the rim is touched


def refine(im, name=''):
    a = np.asarray(im.convert('RGBA')).astype(np.float32)
    rgb, A = a[..., :3].copy(), a[..., 3] / 255.
    M = A > .5
    out0 = A == 0
    photo = out0.sum() > 200 and rgb[out0].mean() > 8           # the store photo is still under the clear pixels
    far = nd.binary_erosion(~nd.binary_dilation(M, iterations=2) & out0, iterations=3)
    newA = A.copy()
    if photo and far.sum() >= 200 and name not in cc.CLEAR:
        i = nd.distance_transform_edt(~far, return_distances=False, return_indices=True)
        bg = rgb[i[0], i[1]]
        bg = np.stack([nd.uniform_filter(bg[..., c], 9) for c in range(3)], -1)
        din, dout = nd.distance_transform_edt(M), nd.distance_transform_edt(~M)
        band = ((din > 0) & (din <= BAND_IN)) | ((dout > 0) & (dout <= BAND_OUT))
        core = din >= CORE
        if core.sum() > 50:
            j = nd.distance_transform_edt(~core, return_distances=False, return_indices=True)
            d = rgb[j[0], j[1]] - bg
            den = (d * d).sum(-1)
            est = np.clip(((rgb - bg) * d).sum(-1) / np.maximum(den, 1), 0, 1)
            ok = band & (den > MIN_SEP ** 2)
            newA = np.where(ok, np.minimum(A, np.clip(est * 1.15, 0, 1)), A)
            semi = (newA > .02) & (newA < .98) & ok
            un = (rgb - (1 - newA[..., None]) * bg) / np.maximum(newA[..., None], .05)
            rgb = np.where(semi[..., None], np.clip(un, 0, 255), rgb)
    if name not in cc.OPEN and name not in cc.CLEAR:
        lb, n = nd.label(newA > .04)
        if n > 1:
            sz = nd.sum(newA > .5, lb, range(1, n + 1))
            newA = np.where(np.isin(lb, [k + 1 for k, s in enumerate(sz) if s < SPECK * sz.max()]), 0, newA)
    newA = np.where(newA < .04, 0, newA)
    ys, xs = np.where(newA > .04)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    o = np.zeros((y1 - y0 + 2 * MARGIN, x1 - x0 + 2 * MARGIN, 4), np.uint8)
    o[MARGIN:-MARGIN, MARGIN:-MARGIN, :3] = np.round(rgb[y0:y1, x0:x1])
    o[MARGIN:-MARGIN, MARGIN:-MARGIN, 3] = np.round(newA[y0:y1, x0:x1] * 255)
    return Image.fromarray(o, 'RGBA')


def save(im, path):
    im.save(path, 'WEBP', quality=92, method=6, exact=True)     # exact keeps the photo under the clear pixels


def test():
    a = np.zeros((300, 300, 4), np.uint8)
    a[..., :3] = 240                                            # light studio background
    a[60:240, 80:220, :3] = (30, 40, 90); a[60:240, 80:220, 3] = 255
    a[58:60, 80:220, 3] = 255                                   # two rows of background left on the top edge
    a[5:8, 5:8, 3] = 255                                        # a loose bit
    o = np.asarray(refine(Image.fromarray(a)))
    assert cc.margin(Image.fromarray(o)) == [MARGIN] * 4, 'margin'
    assert o.shape[0] <= 180 + 2 * MARGIN + 1 and o.shape[1] == 140 + 2 * MARGIN, ('crop, speck and halo rows gone', o.shape)
    vis = o[..., 3] > 128
    assert o[..., :3][vis].max() < 140, 'no background colour left on the piece'
    p = np.asarray(refine(Image.fromarray(o)))
    assert p.shape == o.shape and np.abs(p[..., 3].astype(int) - o[..., 3]).mean() < .5, 'a second run changes nothing'
    print('catalogue_refine: tests pass')


if __name__ == '__main__':
    if '--test' in sys.argv:
        test(); sys.exit(0)
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    n = 0
    for it in json.load(open(os.path.join(ROOT, 'data', 'arkcatalog.json')))['items']:
        p = os.path.join(IMG, it['img'])
        if args and not any(x in it['img'] for x in args):
            continue
        im = Image.open(p)
        if not args and '--all' not in sys.argv and cc.margin(im) == [MARGIN] * 4:
            continue
        save(refine(im, it['img']), p); n += 1
        print('refined', it['img'])
    print(f'catalogue_refine: {n} piece(s)')
