"""CATALOGUE primary colour: each piece's main colour from its cutout, for the colour row in the filter bar.

The store's own colour name in the piece's file name wins (navy, royal blue, lilac, sterling silver, crystal), team and
product names aside (White Sox, Blue Demon). Without one, every solid pixel of a cut (alpha over 200) is put in one named colour by hue, saturation and value; the piece's colour is the
one with the most pixels, or "multi" when no colour holds MULTI of the piece and the top two are far apart in hue.
Writes data/catalogue_colors.json ({img: colour}). python3 scripts/catalogue_colors.py [--all] [--test]
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDER = ['black', 'white', 'grey', 'silver', 'clear', 'navy', 'blue', 'purple', 'pink', 'red', 'orange', 'yellow', 'green', 'brown', 'cream', 'multi']
MULTI = .4
WORDS = {'black': 'black', 'white': 'white', 'grey': 'grey', 'gray': 'grey', 'silver': 'silver', 'sterling': 'silver',
         'platinum': 'silver', 'stainless': 'silver', 'crystal': 'clear', 'clear': 'clear', 'navy': 'navy', 'blue': 'blue',
         'purple': 'purple', 'lavender': 'purple', 'lilac': 'purple', 'pink': 'pink', 'red': 'red', 'orange': 'orange',
         'clementine': 'orange', 'yellow': 'yellow', 'green': 'green', 'brown': 'brown', 'tan': 'brown', 'cream': 'cream',
         'iridescent': 'multi', 'kindling': 'brown'}
NOT = re.compile(r'white-sox|red-sox|blue-jays|black-yankees|blue-demon|blue-flame|whole-lotta-red|black-cat')


def named(img):
    s = NOT.sub('', img.rsplit('.', 1)[0])
    for w in s.split('-'):
        if w in WORDS:
            return WORDS[w]
    return None


def buckets(rgb):
    import numpy as np
    r, g, b = [rgb[:, i] / 255. for i in range(3)]
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    v, c = mx, mx - mn
    s = np.where(mx > 0, c / np.maximum(mx, 1e-6), 0)
    h = np.zeros_like(v)
    k = c > 1e-6
    rr, gg, bb = (mx == r) & k, (mx == g) & k & (mx != r), (mx == b) & k & (mx != r) & (mx != g)
    h[rr] = ((g - b)[rr] / c[rr]) % 6
    h[gg] = (b - r)[gg] / c[gg] + 2
    h[bb] = (r - g)[bb] / c[bb] + 4
    h = h * 60
    out = np.full(v.shape, 'grey', dtype=object)
    neutral = (s < .14) | (c < .07)
    out[neutral & (v >= .8)] = 'white'
    out[neutral & (v < .8) & (v >= .25)] = 'grey'
    bl = (h >= 200) & (h < 255) & ~neutral   # dark blue reads navy down to a lower value than other hues read black
    out[((v < .2) & ~bl) | (bl & (v < .12)) | (neutral & (v < .25))] = 'black'
    col = ~neutral & ((v >= .2) | (bl & (v >= .12)))
    def put(m, name): out[col & m] = name
    put((h < 15) | (h >= 345), 'red')
    put((h >= 15) & (h < 40), 'orange')
    put((h >= 40) & (h < 65), 'yellow')
    put((h >= 65) & (h < 170), 'green')
    put((h >= 170) & (h < 255), 'blue')
    put((h >= 200) & (h < 255) & (v < .4), 'navy')
    put((h >= 255) & (h < 300), 'purple')
    put((h >= 300) & (h < 345), 'pink')
    put((h >= 345) & (v > .75) & (s < .5), 'pink')
    put((h >= 10) & (h < 50) & ((v < .6) | (s < .55)), 'brown')
    put((h >= 25) & (h < 65) & (s < .32) & (v >= .72), 'cream')
    return out, h


HUE = {'red': 0, 'orange': 28, 'yellow': 52, 'green': 120, 'blue': 210, 'navy': 225, 'purple': 275, 'pink': 320, 'brown': 30, 'cream': 45}


def colour(im):
    import numpy as np
    im = im.convert('RGBA'); im.thumbnail((240, 240))
    a = np.asarray(im).reshape(-1, 4)
    px = a[a[:, 3] > 200][:, :3].astype(float)
    if len(px) < 50:
        return 'multi', {}
    out, _ = buckets(px)
    names, n = np.unique(out, return_counts=True)
    share = dict(zip(names.tolist(), (n / n.sum()).round(3).tolist()))
    top = sorted(share, key=share.get, reverse=True)
    best = top[0]
    if share[best] < MULTI and len(top) > 1:
        a1, a2 = HUE.get(best), HUE.get(top[1])
        if a1 is not None and a2 is not None and min(abs(a1 - a2), 360 - abs(a1 - a2)) > 60 and share[top[1]] > .2:
            best = 'multi'
    return best, share


def run(show=False):
    from PIL import Image
    d = json.load(open(os.path.join(ROOT, 'data', 'arkcatalog.json')))
    res = {}
    for it in d.get('items', []):
        p = os.path.join(ROOT, 'static', 'img', 'arkcatalog', it['img'])
        if not os.path.exists(p):
            continue
        c, sh = colour(Image.open(p))
        c = named(it['img']) or c
        res[it['img']] = c
        if show:
            print(f"{c:7} {' '.join(f'{k}:{v:.2f}' for k, v in sorted(sh.items(), key=lambda x: -x[1])[:3]):40} {it['img']}")
    json.dump(dict(sorted(res.items())), open(os.path.join(ROOT, 'data', 'catalogue_colors.json'), 'w'), indent=0)
    print('catalogue_colors:', len(res), 'pieces')


def test():
    import numpy as np
    from PIL import Image
    def solid(c):
        a = np.zeros((100, 100, 4), np.uint8); a[..., :3] = c; a[..., 3] = 255; return Image.fromarray(a)
    for c, want in [((10, 10, 12), 'black'), ((245, 245, 240), 'white'), ((128, 128, 130), 'grey'), ((25, 35, 80), 'navy'),
                    ((40, 90, 200), 'blue'), ((200, 30, 30), 'red'), ((240, 150, 190), 'pink'), ((120, 60, 170), 'purple'),
                    ((40, 140, 60), 'green'), ((110, 70, 40), 'brown'), ((235, 222, 195), 'cream')]:
        got = colour(solid(c))[0]
        assert got == want, (c, got, want)
    assert named('ebbets-field-flannels-chicago-white-sox-1967-wool-varsity-jacket.webp') is None
    assert named('awake-ny-x-vanson-bones-hoodie-navy.webp') == 'navy'
    assert named('who-decides-war-live-mind-hooded-pullover-black-lilac.webp') == 'black'
    print('catalogue_colors: tests pass')


if __name__ == '__main__':
    if '--test' in sys.argv:
        test(); sys.exit(0)
    run('--all' in sys.argv)
