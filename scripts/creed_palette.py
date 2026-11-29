"""CATALOGUE > CREED palette: the exact shades of Noah's colours, read from the cutouts.

Noah named lilac, black, grey, white, navy, iridescent and platinum (Nov 29); royal blue and pink are added because they are
the next most common colours in the catalogue (data/catalogue_colors.json). For each colour: every piece whose catalogue
colour is that colour, its solid pixels (alpha over 200) that fall in the colour's own buckets (catalogue_colors.buckets),
the median of those pixels in OKLab for each piece, then the median across pieces (one piece one vote), with the 20th and
80th percentile lightness of the pieces as the dark and light shades. Lilac has no catalogue bucket of its own, so it is
every solid pixel in the catalogue at OKLab hue 285-335, chroma .04-.17 and L over .62. Iridescent is the oval coffee
table's hue bands (30 degree bands of OKLab hue, each band's median) as a gradient.
Iris is the site's own iris (#5b46c2, Noah Nov 29), not read from a cutout.
Writes data/creed_palette.json. python3 scripts/creed_palette.py [--test]
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import catalogue_colors as cc  # noqa: E402

# name, catalogue colours of the pieces, pixel buckets read
SW = [('black', ['black'], ['black']), ('grey', ['grey'], ['grey']), ('white', ['white'], ['white']),
      ('platinum', ['silver'], ['grey', 'white']), ('navy', ['navy'], ['navy', 'black']), ('lilac', None, None), ('iris', None, None),
      ('iridescent', None, None), ('royal blue', ['blue'], ['blue']), ('pink', ['pink'], ['pink'])]
IRIS = '#5b46c2'
IRID = 'acrylic-iridescent-oval-coffee-table.webp'


def oklab(rgb):
    import numpy as np
    def lin(c): return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    r, g, b = [lin(rgb[:, i] / 255.) for i in range(3)]
    l = np.cbrt(.4122214708 * r + .5363325363 * g + .0514459929 * b)
    m = np.cbrt(.2119034982 * r + .6806995451 * g + .1073969566 * b)
    s = np.cbrt(.0883024619 * r + .2817188376 * g + .6299787005 * b)
    return np.stack([.2104542553 * l + .7936177850 * m - .0040720468 * s, 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s,
                     .0259040371 * l + .7827717662 * m - .8086757660 * s], 1)


def hexo(c):
    L, a, b = [float(x) for x in c]
    l, m, s = (L + .3963377774 * a + .2158037573 * b) ** 3, (L - .1055613458 * a - .0638541728 * b) ** 3, (L - .0894841775 * a - 1.2914855480 * b) ** 3
    rgb = [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
           -.0041960863 * l - .7034186147 * m + 1.7076147010 * s]
    def g(v): return 12.92 * v if v <= .0031308 else 1.055 * max(v, 0) ** (1 / 2.4) - .055
    return '#' + ''.join('%02x' % round(min(1, max(0, g(v))) * 255) for v in rgb)


def pixels():
    import numpy as np
    from PIL import Image
    col = json.load(open(os.path.join(ROOT, 'data', 'catalogue_colors.json')))
    names = {it['img']: it['name'] for it in json.load(open(os.path.join(ROOT, 'data', 'arkcatalog.json'))).get('items', [])}
    per = {}
    for img, f in col.items():
        p = os.path.join(ROOT, 'static', 'img', 'arkcatalog', img)
        if not os.path.exists(p) or img not in names:
            continue
        im = Image.open(p).convert('RGBA'); im.thumbnail((200, 200))
        a = np.asarray(im).reshape(-1, 4); px = a[a[:, 3] > 200][:, :3].astype(float)
        if len(px) < 50:
            continue
        per[img] = (f, cc.buckets(px)[0], oklab(px), names[img])
    return per


def lch(lab):
    import numpy as np
    return np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360, np.hypot(lab[:, 1], lab[:, 2])


def swatch(per, fams, bucks):
    import numpy as np
    meds, who = [], []
    for img, (f, out, lab, nm) in per.items():
        if f not in fams:
            continue
        m = np.isin(out, bucks)
        if m.sum() < 30:
            continue
        meds.append(np.median(lab[m], 0)); who.append(nm)
    meds = np.array(meds); md = np.median(meds, 0); lo, hi = np.percentile(meds[:, 0], [20, 80])
    return {'hex': hexo(md), 'light': hexo([hi, md[1], md[2]]), 'dark': hexo([lo, md[1], md[2]]), 'n': len(meds)}


def lilac(per):
    import numpy as np
    keep, n = [], 0
    for img, (f, out, lab, nm) in per.items():
        h, C = lch(lab); m = (h > 285) & (h < 335) & (C > .04) & (C < .17) & (lab[:, 0] > .62)
        if m.sum() > 200:
            n += 1
        keep.append(lab[m])
    a = np.concatenate(keep); md = np.median(a, 0); lo, hi = np.percentile(a[:, 0], [20, 80])
    return {'hex': hexo(md), 'light': hexo([hi, md[1], md[2]]), 'dark': hexo([lo, md[1], md[2]]), 'n': n}


def iridescent(per):
    import numpy as np
    lab = per[IRID][2]; h, C = lch(lab); m = C > .03; stops = []
    for lo in range(0, 360, 30):
        k = m & (h >= lo) & (h < lo + 30)
        if k.sum() > len(lab) * .02:
            stops.append((lo, hexo(np.median(lab[k], 0))))
    # start the gradient at the violet band so it runs violet, rose, gold, green, mint around the wheel
    stops.sort(key=lambda s: (s[0] - 300) % 360)
    hx = [s[1] for s in stops]
    return {'hex': hx[0], 'stops': hx, 'n': 1}


def run():
    per = pixels(); out = []
    for name, fams, bucks in SW:
        s = {'hex': IRIS, 'light': IRIS, 'dark': IRIS, 'n': 0} if name == 'iris' else lilac(per) if name == 'lilac' else iridescent(per) if name == 'iridescent' else swatch(per, fams, bucks)
        out.append(dict(name=name, **s))
    json.dump({'about': 'scripts/creed_palette.py', 'colors': out}, open(os.path.join(ROOT, 'data', 'creed_palette.json'), 'w'), indent=1)
    for s in out:
        print(f"{s['name']:11} {s['hex']} {s.get('light', '')} {s.get('dark', '')} n={s['n']}")


def test():
    import numpy as np
    for c in ['#202020', '#e6e6e6', '#33508b', '#afa0c1']:
        rgb = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)]], float)
        assert hexo(oklab(rgb)[0]) == c, c
    print('creed_palette: tests pass')


if __name__ == '__main__':
    test() if '--test' in sys.argv else run()
