#!/usr/bin/env python3
"""ARKCATALOG (ST. CLAIRE > ARKCATALOG, /stclaire/arkcatalog/): Noah's wardrobe keeps and wish list clothing.

Source: the ARK project's wardrobe/catalog.json (one row an item: id, status keep | xmas, wave, cat, brand, name,
price, was, size, url, img, cut, bg). Each piece is cut out (cut = the wardrobe cutout, else the photo's own alpha, else rembg) and
set on a generated pixel ground (static/img/arkcatalog/<slug>.webp, 720 x 900); data/arkcatalog.json lists them in the
page's row format (img, name, brand, cat, u, d) plus grp / o: newest wave first, wish list last, tops > outerwear > caps >
shoes > the rest within each (o = that order). layouts/shortcodes/arkndjlcatalog.html draws the page. Run by hand after each wave:

  python3 scripts/arkcatalog.py [path/to/catalog.json]      default /mnt/project-files/wardrobe/catalog.json
  python3 scripts/arkcatalog.py --test                      checks data/arkcatalog.json and its images
"""
import colorsys, hashlib, json, os, re, sys
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'arkcatalog.json')
IMG = os.path.join(ROOT, 'static', 'img', 'arkcatalog')
SRC = '/mnt/project-files/wardrobe/catalog.json'

CAT = {'shoes': 'shoes', 'cap': 'accessories', 'hat': 'accessories', 'sleeves': 'accessories', 'ring': 'accessories', 'necklace': 'accessories', 'bag': 'accessories'}   # page categories; the rest are clothes
TYPE = {'tee': 'top', 'jersey': 'top', 'shirt': 'top', 'hoodie': 'top', 'sweater': 'top', 'jacket': 'outer', 'coat': 'outer',
        'pants': 'bottom', 'shorts': 'bottom', 'sweatpants': 'bottom', 'jeans': 'bottom', 'shoes': 'shoes', 'cap': 'cap', 'hat': 'cap'}


# ---- tiles: the piece cut out of its photo, on a generated pixel ground (one of four motifs, seeded by its slug,
# tinted by its own colour; greens go teal), with a hard shadow. Needs Pillow, numpy, scipy; rembg for photos with no alpha.
W, H, PX = 720, 900, 6           # tile size, pixel size of the generated ground
K = np.array([14, 11, 22]); D = np.array([36, 26, 58]); P = np.array([87, 6, 140]); L = np.array([200, 199, 255]); A = np.array([127, 255, 212])
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16

_sess = None
def cutout(path):
    im = Image.open(path)
    if im.mode == 'RGBA' and (np.array(im)[:, :, 3] < 10).mean() > .05:
        im = im.convert('RGBA')
    else:
        global _sess
        from rembg import remove, new_session
        _sess = _sess or new_session('isnet-general-use')
        im = remove(im.convert('RGB'), session=_sess)
    a = np.array(im)
    m = a[:, :, 3] > 40
    lab, n = ndimage.label(ndimage.binary_dilation(m, iterations=3))
    if n > 1:   # keep the garment, drop stray captions and price tags
        sz = ndimage.sum(m, lab, range(1, n + 1)); keep = np.isin(lab, 1 + np.where(sz >= .08 * sz.max())[0])
        a[:, :, 3] = np.where(keep, a[:, :, 3], 0)
    im = Image.fromarray(a)
    return im.crop(im.getbbox())

def accent(im):
    a = np.array(im.convert('RGBA')).reshape(-1, 4); a = a[a[:, 3] > 200][:, :3] / 255.
    hs = np.array([colorsys.rgb_to_hsv(*c) for c in a[::max(1, len(a) // 4000)]])
    sat = hs[(hs[:, 1] > .35) & (hs[:, 2] > .25)]
    if len(sat) > .04 * len(hs):
        h = np.median(sat[:, 0])
        if .17 < h < .45: return A * 1.0   # no green on the site: greens become the teal
        return np.array(colorsys.hsv_to_rgb(h, .75, .85)) * 255
    return None

def dither(v, col0, col1):
    """v in [0,1] on the low-res grid -> two-colour ordered dither"""
    h, w = v.shape
    t = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w]
    on = v > t
    return np.where(on[..., None], col1, col0)

def ground(seed, acc):
    rng = np.random.default_rng(int(hashlib.md5(seed.encode()).hexdigest()[:8], 16))
    w, h = W // PX, H // PX
    y, x = np.mgrid[0:h, 0:w]; cx, cy = w / 2, h * .48
    c1 = acc if acc is not None else [P, L, A][rng.integers(3)]
    motif = rng.integers(4)
    r = np.hypot((x - cx) / w, (y - cy) / h)
    if motif == 0:      # orb: dithered glow behind the piece
        v = np.clip(1.05 - r * 2.1, 0, 1) ** 1.3
        img = dither(v, K, D); img = np.where((dither(np.clip(v * 1.4 - .55, 0, 1), 0, 1) > 0), np.array(c1) * .8 + P * .2, img)
    elif motif == 1:    # rings: concentric pixel squares
        q = np.maximum(abs(x - cx) / w, abs(y - cy) / h)
        band = (np.floor(q * 18) % 2 == 0) & (q < .48)
        img = np.where(band[..., None], D, K); img = np.where(((np.floor(q * 18) % 6 == 0) & (q < .48))[..., None], np.array(c1) * .55 + K * .45, img)
    elif motif == 2:    # halftone: dot field fading upward
        g = 6; dx = (x % g) - g / 2 + .5; dy = (y % g) - g / 2 + .5
        rad = (y / h) ** 1.2 * g * .55
        dot = np.hypot(dx, dy) < rad
        img = np.where(dot[..., None], np.array(c1) * .5 + D * .5, K)
        img = np.where((np.hypot(dx, dy) < rad * .5)[..., None], np.array(c1) * .85 + K * .15, img)
    else:               # horizon: dithered bands and a sun
        v = np.clip((y / h - .25) * 1.4, 0, 1)
        img = dither(v, K, D)
        sun = np.hypot((x - cx) / w, (y - h * .42) / w) < .3
        stripes = (np.floor(y / 3) % 2 == 0) | (y < h * .42)
        img = np.where((sun & stripes)[..., None], np.array(c1) * .8 + P * .2, img)
    # pixel stars
    for _ in range(14):
        sx, sy = rng.integers(2, w - 2), rng.integers(2, h - 2)
        img[sy, sx] = L if rng.random() < .6 else A
    big = Image.fromarray(img.astype(np.uint8)).resize((W, H), Image.NEAREST)
    return big

def tile(path, dst, seed, bg=None):
    im = cutout(path)
    acc = np.array([int(bg[i:i + 2], 16) for i in (1, 3, 5)]) if bg else accent(im)
    g = ground(seed, acc).convert('RGBA')
    im.thumbnail((int(W * .8), int(H * .72)), Image.LANCZOS)
    x0, y0 = (W - im.width) // 2, int(H * .53 - im.height / 2)
    # hard pixel shadow: the silhouette offset down-right in black
    a = im.split()[3].point(lambda v: 255 if v > 100 else 0)
    sh = Image.new('RGBA', im.size, (8, 6, 14, 255)); sh.putalpha(a)
    g.alpha_composite(sh, (x0 + 14, y0 + 14))
    g.alpha_composite(im, (x0, y0))
    g.convert('RGB').save(dst, 'WEBP', quality=88, method=6)


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def build(src):
    d = json.load(open(src))
    base = os.path.dirname(os.path.abspath(src))
    os.makedirs(IMG, exist_ok=True)
    rows, groups = [], {}
    for i in d['items']:
        g = 'wave-%d' % i['wave'] if i['status'] == 'keep' else 'wish-list'
        groups.setdefault(g, {'id': g, 't': 'wave %d' % i['wave'] if g != 'wish-list' else 'wish list', 'n': 0,
                              'k': i.get('wave', 0) if g != 'wish-list' else -1})
        groups[g]['n'] += 1
        s = slug(i['brand'] + ' ' + i['name'])
        src_img = i.get('cut') or i['img']
        if '/' not in src_img: src_img = 'img/' + src_img
        tile(os.path.join(base, src_img), os.path.join(IMG, s + '.webp'), s, i.get('bg'))
        r = {'id': i['id'], 'grp': g, 'img': s + '.webp', 'name': i['name'], 'brand': i['brand'],
             'cat': CAT.get(i['cat'], 'clothes'), 'u': i['url'], 'd': i.get('added') or d.get('updated'),
             'type': TYPE.get(i['cat'], 'acc')}
        rows.append(r)
    order = sorted(groups.values(), key=lambda g: -g['k'])   # newest wave first, wish list last
    gk = {g['id']: n for n, g in enumerate(order)}
    tk = {'top': 0, 'outer': 1, 'cap': 2, 'bottom': 3, 'shoes': 4, 'acc': 5}
    rows.sort(key=lambda r: (gk[r['grp']], tk.get(r['type'], 9)))
    for n, r in enumerate(rows): r['o'] = n
    for g in order: g.pop('k')
    out = {'about': 'ARKCATALOG: one row a piece, written by scripts/arkcatalog.py from the wardrobe catalog (do not hand-edit). img = file in static/img/arkcatalog/, name, brand, cat (clothes, shoes, accessories, products, other), u = link, d = date added, grp = shelf (wave-N, wish-list), o = catalog order.',
           'asof': d.get('updated'), 'groups': order, 'items': rows}
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=1)
    open(OUT, 'a').write('\n')
    keep = {r['img'] for r in rows}
    for f in os.listdir(IMG):
        if f.endswith('.webp') and f not in keep: os.remove(os.path.join(IMG, f))
    print('%d items, %d groups -> %s' % (len(rows), len(order), os.path.relpath(OUT, ROOT)))


def test():
    d = json.load(open(OUT))
    gid = {g['id'] for g in d['groups']}
    assert d['items'], 'no items'
    for r in d['items']:
        for k in ('id', 'grp', 'name', 'brand', 'cat', 'u', 'img', 'd', 'o'):
            assert k in r, (r.get('id'), k)
        assert r['grp'] in gid, r['id']
        assert r['u'].startswith('https://'), r['id']
        assert r['cat'] in ('clothes', 'shoes', 'accessories', 'products', 'other'), r['id']
        assert os.path.exists(os.path.join(IMG, r['img'])), r['img']
    assert sum(g['n'] for g in d['groups']) == len(d['items'])
    print('ok: %d items' % len(d['items']))


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--test' in a: test()
    else: build(a[0] if a else SRC)
