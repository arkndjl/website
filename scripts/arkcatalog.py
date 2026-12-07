#!/usr/bin/env python3
"""ARKCATALOG (ST. CLAIRE > ARKCATALOG, /stclaire/arkcatalog/): Noah's wardrobe keeps and wish list clothing.

Source: the ARK project's wardrobe/catalog.json (one row an item: id, status keep | xmas, wave, cat, brand, name,
price, was, size, url, img, cut, bg). Each piece is cut out (cut = the wardrobe cutout, else the photo's own alpha, else rembg) and
saved as a transparent webp (static/img/arkcatalog/<slug>.webp); data/arkcatalog.json lists them in the
page's row format (img, name, brand, cat, u, d) plus grp, o (catalog order), the packed grid cell (r, c, w, h). layouts/shortcodes/arkndjlcatalog.html draws the page. Run by hand after each wave:

  python3 scripts/arkcatalog.py [path/to/catalog.json]      default /mnt/project-files/wardrobe/catalog.json
  python3 scripts/arkcatalog.py --recut                     cuts every piece again (new pieces are cut either way)
  python3 scripts/arkcatalog.py --test                      checks data/arkcatalog.json and its images
Then python3 scripts/catalogue_check.py (build gate) for clean cuts.
"""
import json, os, re, sys
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'arkcatalog.json')
IMG = os.path.join(ROOT, 'static', 'img', 'arkcatalog')
SRC = '/mnt/project-files/wardrobe/catalog.json'

CAT = {'shoes': 'shoes', 'cap': 'accessories', 'hat': 'accessories', 'sleeves': 'accessories', 'ring': 'accessories', 'necklace': 'accessories', 'bag': 'accessories', 'belt': 'accessories', 'wallet': 'accessories', 'small': 'accessories', 'slippers': 'shoes', 'slides': 'shoes', 'sunglasses': 'accessories', 'pendant': 'accessories', 'bracelet': 'accessories', 'earrings': 'accessories', 'watch': 'accessories',
       'cologne': 'products', 'fragrance': 'products', 'tech': 'products', 'decor': 'other', 'furniture': 'other', 'lamp': 'other', 'music': 'products'}   # page categories; the rest are clothes
TYPE = {'tee': 'top', 'longsleeve': 'top', 'jersey': 'top', 'shirt': 'top', 'hoodie': 'top', 'sweater': 'top', 'jacket': 'outer', 'coat': 'outer',
        'pants': 'bottom', 'shorts': 'bottom', 'sweatpants': 'bottom', 'jeans': 'bottom', 'shoes': 'shoes', 'cap': 'cap', 'hat': 'cap',
        'ring': 'jewelry', 'necklace': 'jewelry', 'bracelet': 'jewelry', 'pendant': 'jewelry', 'earrings': 'jewelry', 'watch': 'jewelry', 'cologne': 'fragrance', 'fragrance': 'fragrance',
        'tech': 'tech', 'decor': 'home', 'furniture': 'home', 'lamp': 'home', 'music': 'music'}


# ---- tiles: each piece is a transparent cutout (static/img/arkcatalog/<slug>.webp, longest side 900), shown on black and
# placed on a 6-column grid (r, c = top-left cell, w x h cells), packed here with no holes. Shapes match the wardrobe
# reference page (wardrobe/arkcatalog_build.py).
RECUT = False   # --recut: cut every piece again (overwrites hand-cleaned cuts; run scripts/catalogue_check.py after)
# New York teams only (Noah, Dec 7 2026): a piece whose name or store link names a team from outside New York stays out of the
# catalogue, its outfits and RATINGS. A team word with a New York place in the same name or link (New York Giants, Brooklyn
# Dodgers) stays, and so do college teams (Noah kept the UNC jacket); nicknames New York shares (Giants, Rangers, Jets, Kings) are left off the list for that reason.
AWAY = re.compile(r'\b(' + '|'.join([
    'chicago', 'orlando', 'toronto', 'vancouver', 'tampa', 'boston', 'philadelphia', 'los angeles', 'san francisco', 'miami',
    'atlanta', 'houston', 'dallas', 'denver', 'seattle', 'montreal', 'pittsburgh', 'baltimore', 'cleveland', 'cincinnati',
    'milwaukee', 'minnesota', 'st louis', 'kansas city', 'san diego', 'oakland', 'phoenix', 'arizona', 'portland', 'sacramento',
    'utah', 'memphis', 'new orleans', 'oklahoma city', 'indiana', 'charlotte', 'hurricanes', 'panthers', 'washington', 'buffalo', 'calgary',
    'edmonton', 'winnipeg', 'ottawa', 'nashville', 'vegas', 'anaheim', 'san jose', 'columbus', 'green bay', 'jacksonville',
    'tennessee', 'new england', 'colorado', 'texas', 'florida', 'golden state',
    'bulls', 'magic', 'raptors', 'canucks', 'white sox', 'red sox', 'cubs', 'rays', 'lakers', 'celtics', 'warriors', 'heat',
    'sixers', '76ers', 'pistons', 'tigers', 'red wings', 'lions', 'bruins', 'blackhawks', 'maple leafs', 'canadiens', 'cowboys',
    'eagles', 'patriots', 'steelers', 'packers', 'braves', 'astros', 'phillies', 'cardinals', 'orioles', 'mariners']) + r')\b')
HOME = re.compile(r'\b(new york|brooklyn|bronx|queens|harlem|nyc|ny)\b')


def away(i):
    """True for a piece tied to a team from outside New York (its name, brand and store link)."""
    t = re.sub(r'[^a-z0-9]+', ' ', ' '.join([i.get('name', ''), i.get('brand', ''), i.get('url') or i.get('u') or '']).lower())
    t = t.replace('www', ' ').replace('https', ' ')
    return bool(AWAY.search(t)) and not HOME.search(t)


MIN_COVER = .15   # opaque share of a cutout's bbox; below it the cut is redone (rembg keys out black leather, Nov 29)


def cover(im):
    """Opaque share (alpha > 40) inside the bbox of everything visible (alpha > 10)."""
    a = np.array(im.convert('RGBA'))[:, :, 3]
    bb = Image.fromarray(((a > 10) * 255).astype('uint8')).getbbox()
    return float((a[bb[1]:bb[3], bb[0]:bb[2]] > 40).mean()) if bb else 0.0


def _clean(a):
    m = a[:, :, 3] > 40
    lab, n = ndimage.label(ndimage.binary_dilation(m, iterations=3))
    if n > 1:   # keep the garment, drop stray captions and price tags
        sz = ndimage.sum(m, lab, range(1, n + 1)); keep = np.isin(lab, 1 + np.where(sz >= .08 * sz.max())[0])
        a[:, :, 3] = np.where(keep, a[:, :, 3], 0)
    return Image.fromarray(a)


def cutout(path):
    """Returns (image, thin). The photo's own alpha when it has one (a cut from the wardrobe), else rembg. A result under
    MIN_COVER is redone: own alpha -> rembg; rembg -> the photo opaque, cropped to its bbox. thin = 1 when a thin piece
    (chains, clear acrylic) keeps its own low-cover alpha because rembg did no better; --test lets only those through."""
    src = Image.open(path)
    own = src.mode == 'RGBA' and (np.array(src)[:, :, 3] < 10).mean() > .01   # a flat piece with only rounded corners clear (Diesel card holder) is still a cut
    def rembg(im):
        from rembg import remove, new_session
        return remove(im.convert('RGB'), session=new_session('isnet-general-use'))
    im = _clean(np.array(src.convert('RGBA') if own else rembg(src)))
    thin = 0
    if cover(im) < MIN_COVER:
        if own:
            alt = _clean(np.array(rembg(src)))
            if cover(alt) > cover(im) and cover(alt) >= MIN_COVER: im = alt
            else: thin = 1
        else:   # rembg keyed out the piece: keep the photo opaque
            im = src.convert('RGBA')
    im = im.crop(im.getbbox())
    im.thumbnail((900, 900), Image.LANCZOS)
    return im, thin


# tile shape options by category: (cols, rows) on a 6-column grid. pack() picks one per item so the grid has no holes.
VAR = {'jacket': [(3, 3), (4, 3), (3, 2), (4, 2)], 'hoodie': [(3, 3), (4, 3), (3, 2)],
       'sweatpants': [(2, 3), (2, 4), (3, 3)], 'sleeves': [(2, 3), (2, 2), (3, 2)],
       'shoes': [(3, 2), (4, 2), (2, 2)], 'ring': [(2, 2), (3, 2), (2, 3)], 'earrings': [(2, 2), (3, 2)], 'cap': [(2, 2), (3, 2), (2, 3)],
       'jeans': [(2, 3), (2, 4), (3, 3)], 'bag': [(3, 2), (4, 2), (2, 2), (2, 3)],
       'small': [(2, 2), (2, 3), (3, 2)],
       'necklace': [(2, 3), (2, 4)], 'bracelet': [(3, 2), (2, 2)], 'tech': [(2, 2), (3, 2), (2, 3)],
       'decor': [(3, 2), (4, 2), (3, 3)], 'furniture': [(3, 2), (4, 2), (3, 3)], 'cologne': [(2, 3), (2, 2)], 'lamp': [(2, 3), (2, 4)], 'sunglasses': [(3, 2), (4, 2)], 'watch': [(2, 3), (2, 2)], 'shorts': [(3, 2), (2, 2)], 'socks': [(2, 3), (2, 2)], 'book': [(2, 3), (2, 2)]}
DEF = [(2, 2), (3, 2), (2, 3), (3, 3)]
COLS = 6

def pack(items, look=4, limit=200000):
    """Depth-first fill of the first empty cell; keeps item order within a small look-ahead window."""
    best = [None]; nodes = [0]
    def first_empty(occ):
        r = 0
        while True:
            for c in range(COLS):
                if (r, c) not in occ: return r, c
            r += 1
    def ok(occ, r, c, w, h):
        return c + w <= COLS and all((r + a, c + b) not in occ for a in range(h) for b in range(w))
    def go(occ, queue, placed):
        nodes[0] += 1
        if nodes[0] > limit: return False
        if not queue:
            bottom = max(r + h for _, r, c, w, h in placed)
            if len(occ) == bottom * COLS: best[0] = list(placed); return True
            return False
        r, c = first_empty(occ)
        for qi in range(min(look, len(queue))):
            it = queue[qi]
            for w, h in VAR.get(it['cat'], DEF):
                if ok(occ, r, c, w, h):
                    cells = {(r + a, c + b) for a in range(h) for b in range(w)}
                    placed.append((it, r, c, w, h))
                    if go(occ | cells, queue[:qi] + queue[qi + 1:], placed): return True
                    placed.pop()
        return False
    if go(frozenset(), list(items), []): return best[0]
    # fallback: one shape each, CSS dense flow
    return [(it, None, None, *VAR.get(it['cat'], DEF)[0]) for it in items]


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def build(src):
    d = json.load(open(src))
    base = os.path.dirname(os.path.abspath(src))
    os.makedirs(IMG, exist_ok=True)
    rows, groups = [], {}
    for i in d['items']:
        if away(i): continue   # New York teams only
        if i['status'] != 'keep': g, t, k = 'wish-list', 'wish list', -1
        elif isinstance(i.get('wave'), int): g, t, k = 'wave-%d' % i['wave'], 'wave %d' % i['wave'], i['wave']
        elif re.fullmatch(r'c\d+w\d+', str(i.get('wave'))):   # later cycles: "c2w1" = cycle 2, wave 1
            cy, wv = map(int, re.findall(r'\d+', i['wave'])); g, t, k = 'c%d-wave-%d' % (cy, wv), 'cycle %d wave %d' % (cy, wv), 100 * cy + wv
        else: g, t, k = 'added', 'added', 0   # pieces Noah added himself (wave "added")
        groups.setdefault(g, {'id': g, 't': t, 'n': 0, 'k': k})
        groups[g]['n'] += 1
        name = re.sub(r'\s*\(size[^)]*\)', '', i['name'])   # sizes stay out of the public repo
        s = slug(i['brand'] + ' ' + name)
        src_img = i.get('cut') or i['img']
        if '/' not in src_img: src_img = 'img/' + src_img
        out_img = os.path.join(IMG, s + '.webp')
        if os.path.exists(out_img) and not RECUT:   # keep cuts already in the repo (hand-cleaned ones pass scripts/catalogue_check.py)
            thin = int(cover(Image.open(out_img)) < MIN_COVER)
        else:
            cut, thin = cutout(os.path.join(base, src_img))
            cut.save(out_img, 'WEBP', quality=88, method=6)
        nm = i['name'].lower()   # the page's category; the tile shape stays the source cat
        kind = 'sunglasses' if 'sunglasses' in nm else 'fragrance' if re.search(r'parfum|eau de|toilette|cologne', nm) else 'pendant' if 'pendant' in nm else 'lamp' if re.search(r'\blamp\b', nm) else 'music' if re.search(r'\b(\d?lp|vinyl|cassette|cd)\b', nm) else i['cat']
        r = {'id': i['id'], 'grp': g, 'img': s + '.webp', 'name': name, 'brand': i['brand'],
             'cat': CAT.get(kind, 'clothes'), 'u': i['url'], 'd': i.get('added') or d.get('updated'),
             'type': TYPE.get(kind, 'acc'), 'shape': i['cat']}
        if thin: r['thin'] = 1
        if isinstance(i.get('price'), str):   # a price in another currency ("€130"): shown as written, no dollar filters
            r['pt'] = i['price']
            if isinstance(i.get('was'), str): r['ptw'] = i['was']   # the price before a sale, as written
        elif i.get('price') is not None: r['price'] = i['price']
        else: r['tbd'] = 1   # price not checked yet: the tag reads TBD
        if isinstance(i.get('was'), (int, float)) and 'price' in r: r['was'] = i['was']
        rows.append(r)
    order = sorted(groups.values(), key=lambda g: -g['k'])   # newest wave first, wish list last
    placed = pack([dict(r, cat=r['shape']) for r in rows])   # catalog order, a small look-ahead to fill holes
    by = {r['id']: r for r in rows}; rows = []
    for n, (it, gr, gc, w, h) in enumerate(placed):
        r = by[it['id']]; r.pop('shape')
        r.update(o=n, w=w, h=h)
        if gr is not None: r.update(r=gr + 1, c=gc + 1)
        rows.append(r)
    for g in order: g.pop('k')
    out = {'about': 'ARKCATALOG: one row a piece, written by scripts/arkcatalog.py from the wardrobe catalog (do not hand-edit). img = file in static/img/arkcatalog/, name, brand, cat (clothes, shoes, accessories, products, other), u = link, d = date added, price / was = store price and the price before a sale (pt / ptw = a price and its pre-sale price as written in another currency; tbd = 1: price not checked yet), grp = shelf (wave-N, cC-wave-N for later cycles, added, wish-list), o = catalog order; thin = 1: a thin piece (chain, clear acrylic) whose cut covers under 15% of its box; r / c = grid row / column (1-based, 6 columns), w x h = span in cells.',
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
        for k in ('id', 'grp', 'name', 'brand', 'cat', 'u', 'img', 'd', 'o', 'w', 'h'):
            assert k in r, (r.get('id'), k)
        assert r['grp'] in gid, r['id']
        assert not away(r), '%s: a team from outside New York' % r['id']
        assert r['u'].startswith('https://'), r['id']
        assert r['cat'] in ('clothes', 'shoes', 'accessories', 'products', 'other'), r['id']
        assert os.path.exists(os.path.join(IMG, r['img'])), r['img']
        c = cover(Image.open(os.path.join(IMG, r['img'])))
        assert c >= MIN_COVER or r.get('thin'), '%s: cutout covers %.1f%% of its box (broken alpha?)' % (r['img'], 100 * c)
    assert sum(g['n'] for g in d['groups']) == len(d['items'])
    cells = [(r['r'] + a, r['c'] + b) for r in d['items'] if 'r' in r for a in range(r['h']) for b in range(r['w'])]
    assert len(cells) == len(set(cells)), 'tiles overlap'
    print('ok: %d items' % len(d['items']))


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--test' in a: test()
    else:
        RECUT = '--recut' in a; a = [x for x in a if x != '--recut']
        build(a[0] if a else SRC)
