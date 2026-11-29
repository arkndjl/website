"""CREED brand grids (ST. CLAIRE > CATALOGUE > CREED). Run by hand when the list changes:

    python3 scripts/catalogue_brands.py RAW_DIR

RAW_DIR holds one large transparent render of each brand's own logo, <slug>.png. Each logo becomes one pixel logo
(lilac fill, a 1 px teal shadow, H px tall) in static/img/px/brands/<slug>.png; anti-brands are drawn larger and get a
crude hand-drawn X (lilac and aquamarine strokes on black). data/catalogue_brands.json lists the rows the page draws
(layouts/partials/catbrands.html); a brand with no logo in RAW_DIR is left out.
"""
import json, os, random, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'static', 'img', 'px', 'brands')
DATA = os.path.join(ROOT, 'data', 'catalogue_brands.json')
LIL, TEAL, AQ, BLK = (200, 199, 255), (92, 225, 198), (127, 255, 212), (0, 0, 0)
SIZE = {'brands': (22, 92), 'anti': (40, 120)}

# name, slug, link
LIST = {
"brands": [
[
"'47",
"47",
"https://www.47brand.com/"
],
[
"Kith",
"kith",
"https://kith.com/"
],
[
"Awake NY",
"awake-ny",
"https://awakenyclothing.com/"
],
[
"Ebbets Field Flannels",
"ebbets-field-flannels",
"https://www.ebbets.com/"
],
[
"Kartell",
"kartell",
"https://www.kartell.com/"
],
[
"Who Decides War",
"who-decides-war",
"https://whodecideswar.com/"
],
[
"Carhartt WIP",
"carhartt-wip",
"https://us.carhartt-wip.com/"
],
[
"Vanson Leathers",
"vanson",
"https://www.vansonleathers.com/"
],
[
"Chrome Hearts",
"chrome-hearts",
"https://www.chromehearts.com/"
],
[
"Jordan",
"jordan",
"https://www.nike.com/jordan"
],
[
"Vivienne Westwood",
"vivienne-westwood",
"https://www.viviennewestwood.com/"
],
[
"Saint Laurent",
"saint-laurent",
"https://www.ysl.com/"
],
[
"Balenciaga",
"balenciaga",
"https://www.balenciaga.com/"
],
[
"Analogue",
"analogue",
"https://www.analogue.co/"
],
[
"Alpha Industries",
"alpha-industries",
"https://www.alphaindustries.com/"
],
[
"New Era",
"new-era",
"https://www.neweracap.com/"
],
[
"New Balance",
"new-balance",
"https://www.newbalance.com/"
],
[
"Nike",
"nike",
"https://www.nike.com/"
],
[
"Nintendo",
"nintendo",
"https://www.nintendo.com/"
],
[
"Nothing",
"nothing",
"https://nothing.tech/"
],
[
"Mitchell & Ness",
"mitchell-and-ness",
"https://www.mitchellandness.com/"
],
[
"G-Shock",
"g-shock",
"https://www.gshock.com/"
],
[
"Palace",
"palace",
"https://www.palaceskateboards.com/"
],
[
"Saucony",
"saucony",
"https://www.saucony.com/"
],
[
"Hellstar",
"hellstar",
"https://hellstar.com/"
],
[
"Soulland",
"soulland",
"https://soulland.com/"
],
[
"Diesel",
"diesel",
"https://www.diesel.com/"
],
[
"8BitDo",
"8bitdo",
"https://www.8bitdo.com/"
],
[
"Mowalola",
"mowalola",
"https://www.mowalola.com/"
],
[
"Timberland",
"timberland",
"https://www.timberland.com/"
],
[
"Enfants Riches Déprimés",
"enfants-riches-deprimes",
"https://enfantsrichesdeprimes.com/"
],
[
"Sp5der",
"sp5der",
"https://sp5derworldwide.com/"
],
[
"Sanrio",
"sanrio",
"https://www.sanrio.com/"
],
[
"Ann Demeulemeester",
"ann-demeulemeester",
"https://www.anndemeulemeester.com/"
],
[
"Tom Ford",
"tom-ford",
"https://www.tomford.com/"
],
[
"Dr. Martens",
"dr-martens",
"https://www.drmartens.com/"
],
[
"Valentino",
"valentino",
"https://www.valentino.com/"
],
[
"Hatton Labs",
"hatton-labs",
"https://hattonlabs.com/"
],
[
"Prada",
"prada",
"https://www.prada.com/"
],
[
"Louis Poulsen",
"louis-poulsen",
"https://www.louispoulsen.com/"
],
[
"Rains",
"rains",
"https://www.rains.com/"
],
[
"Maison Margiela",
"maison-margiela",
"https://www.maisonmargiela.com/"
],
[
"Playboy",
"playboy",
"https://www.playboy.com/"
],
[
"Bleue Burnham",
"bleue-burnham",
"https://bleueburnham.com/"
],
[
"Werkstatt München",
"werkstatt-munchen",
"https://www.werkstatt-muenchen.com/"
],
[
"ASICS",
"asics",
"https://www.asics.com/"
],
[
"Gentle Monster",
"gentle-monster",
"https://www.gentlemonster.com/"
],
[
"Salomon",
"salomon",
"https://www.salomon.com/"
],
[
"ERL",
"erl",
"https://erl.store/"
],
[
"Gramicci",
"gramicci",
"https://gramicci.com/"
],
[
"Levi's",
"levis",
"https://www.levi.com/"
],
[
"Arc'teryx",
"arcteryx",
"https://arcteryx.com/"
],
[
"Mizuno",
"mizuno",
"https://www.mizuno.com/"
],
[
"Converse",
"converse",
"https://www.converse.com/"
],
[
"Madhappy",
"madhappy",
"https://www.madhappy.com/"
],
[
"Acne Studios",
"acne-studios",
"https://www.acnestudios.com/"
],
[
"David Yurman",
"david-yurman",
"https://www.davidyurman.com/"
],
[
"Wilson",
"wilson",
"https://www.wilson.com/"
],
[
"Teenage Engineering",
"teenage-engineering",
"https://teenage.engineering/"
],
[
"Denim Tears",
"denim-tears",
"https://denimtears.com/"
]
],
"anti": [
[
"Apple",
"apple",
"https://www.apple.com/"
],
[
"Fanatics",
"fanatics",
"https://www.fanatics.com/"
],
[
"BAPE",
"bape",
"https://us.bape.com/"
],
[
"ASSC",
"assc",
"https://antisocialsocialclub.com/"
]
]
}

# per-logo ink rules: dark = ink is the dark pixels only, crop = (x0, y0, x1, y1) share of the render, cut = coverage
# threshold for thin lines, squeeze = close wide letter spacing
OVR = {
    'g-shock': {'dark': 110}, 'dr-martens': {'dark': 60}, 'new-era': {'crop': (.5, 0, 1, .72), 'dark': 90},
    'valentino': {'cut': .22}, 'david-yurman': {'cut': .25}, 'who-decides-war': {'cut': .25, 'squeeze': 1},
    'sp5der': {'cut': .25, 'squeeze': 1}, 'ann-demeulemeester': {'cut': .3},
}


def ink_of(im, o):
    a = np.asarray(im.convert('RGBA')).astype(float)
    if 'crop' in o:
        h, w = a.shape[:2]; x0, y0, x1, y1 = o['crop']; a = a[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    al = a[..., 3]
    if 'dark' in o:
        return (al > 110) & (a[..., :3].max(-1) < o['dark'])
    if (al < 250).mean() > .05:
        return al > 110
    rgb = a[..., :3]; bd = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]); bg = np.median(bd, 0)
    return np.abs(rgb - bg).max(-1) > 60


def squeeze(ink):
    col = ink.any(0); h = ink.shape[0]; keep = []; run = 0
    for x, c in enumerate(col):
        run = 0 if c else run + 1
        if c or run <= max(2, h // 5): keep.append(x)
    return ink[:, keep]


def pixel(ink, H, W, cut):
    ys, xs = np.nonzero(ink); ink = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = ink.shape; k = min(H / h, W / w); nh, nw = max(1, round(h * k)), max(1, round(w * k))
    cov = np.asarray(Image.fromarray((ink * 255).astype(np.uint8)).resize((nw, nh), Image.BOX)) / 255.
    m = cov > cut
    o = np.zeros((nh + 1, nw + 1, 4), np.uint8)
    sh = np.zeros((nh + 1, nw + 1), bool); sh[1:, 1:] = m; o[sh] = TEAL + (255,)
    top = np.zeros_like(sh); top[:nh, :nw] = m; o[top] = LIL + (255,)
    return Image.fromarray(o)


def wob(r, a, b, n, j):
    pts = []
    for i in range(n + 1):
        t = i / n; x = a[0] + (b[0] - a[0]) * t; y = a[1] + (b[1] - a[1]) * t
        if 0 < i < n: x += r.uniform(-j, j); y += r.uniform(-j, j)
        pts.append((x, y))
    return pts


def xmark(im, seed, pad=6):
    """Two quick wobbly strokes past the logo's edges, the second scribbled back over itself, on a black underlay,
    with crayon gaps and short drips."""
    r = random.Random(seed); w, h = im.size
    W, H = w + 2 * pad, h + 2 * pad
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0)); out.alpha_composite(im, (pad, pad))
    d = ImageDraw.Draw(out)
    s1 = wob(r, (r.uniform(0, 3), r.uniform(0, 4)), (W - r.uniform(1, 4), H - r.uniform(0, 3)), 7, 2.2)
    s2 = wob(r, (W - r.uniform(1, 5), r.uniform(0, 3)), (r.uniform(2, 6), H - r.uniform(0, 4)), 7, 2.2)
    s2b = wob(r, (s2[-1][0] + 2, s2[-1][1] - 3), (s2[0][0] - 3, s2[0][1] + 2), 6, 2.0)
    for s in (s1, s2, s2b): d.line(s, fill=BLK + (255,), width=6, joint='curve')
    lay = Image.new('RGBA', out.size, (0, 0, 0, 0)); e = ImageDraw.Draw(lay)
    e.line(s1, fill=LIL + (255,), width=4, joint='curve'); e.line(s2, fill=AQ + (255,), width=3, joint='curve')
    e.line(s2b, fill=AQ + (255,), width=2, joint='curve')
    P = lay.load()
    for y in range(H):
        for x in range(W):
            if P[x, y][3] and r.random() < .16: P[x, y] = BLK + (255,)
    out.alpha_composite(lay)
    for x, y in (s1[-1], s2[-1]):
        x = int(min(W - 2, max(1, x)))
        for yy in range(int(y), min(H, int(y) + r.randint(2, 5))): out.putpixel((x, yy), BLK + (255,))
    return out


def main(raw):
    os.makedirs(OUT, exist_ok=True); data = {}
    for grp, rows in LIST.items():
        H, W = SIZE[grp]; data[grp] = []
        for i, (n, s, u) in enumerate(rows):
            f = os.path.join(raw, s + '.png')
            if not os.path.exists(f): print('no logo', s); continue
            o = OVR.get(s, {}); ink = ink_of(Image.open(f), o)
            if not ink.any(): print('empty', s); continue
            if o.get('squeeze'): ink = squeeze(ink)
            im = pixel(ink, H, W, o.get('cut', .42))
            if grp == 'anti': im = xmark(im, seed=i + 7)
            im.save(os.path.join(OUT, s + '.png')); data[grp].append({'n': n, 's': s, 'u': u, 'w': im.width, 'h': im.height})
    json.dump(data, open(DATA, 'w'), indent=1, ensure_ascii=False); open(DATA, 'a').write('\n')
    print({k: len(v) for k, v in data.items()})


if __name__ == '__main__':
    main(sys.argv[1])
