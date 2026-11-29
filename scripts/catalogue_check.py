"""CATALOGUE cutout check (build gate): every piece in data/arkcatalog.json must be a clean cut.

Fails when a cutout has
  holes  parts of the piece knocked out to the background (a hole closed in on every side by the piece, over HOLE of its area),
  bleed  a see-through piece that should be solid (over BLEED of it, rim aside, partly clear),
  small  too little of a picture to show (longest side under MIN_PX),
  edge   stray specks of the photo's background (over SPECK of the cut in bits under 5% the size of the piece),
  margin a crop that is not tight and even: MARGIN clear pixels on every side of what shows (scripts/catalogue_refine.py sets it).
A piece with real gaps (a chain, a bracelet, a bag strap) is named in OPEN and a clear one (acrylic, glass) in CLEAR, after a
look by eye. python3 scripts/catalogue_check.py [--all] prints every piece's numbers; --test runs the checks on made-up cuts.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOLE, BLEED, MIN_PX, SPECK = .004, .05, 300, .02
MARGIN = 4           # clear pixels around every cut (Nov 29 2026), so no piece touches its image's edge
# real gaps, checked by eye Nov 29 2026
OPEN = {
    'vivienne-westwood-mini-bas-relief-chain-bracelet-platinum-crystal.webp',
    'jewels-for-men-round-diamond-sterling-stud-0-11-ct-single.webp', 'rimowa-original-cross-body-bag-black-aluminium-sold-out.webp',
    'rimowa-original-cross-body-bag-silver-aluminium-sold-out.webp', 'cote-ciel-hyco-m-smooth-black.webp',
    'john-hardy-curb-chain-bracelet-sterling-11-mm.webp',
    'kith-x-knicks-2026-nba-champions-mug.webp', 'kith-x-wilson-knicks-mini-hoop.webp', 'kith-x-knicks-2026-nba-champions-teddy-bear-sold-out.webp',
    'porter-yoshida-tanker-fanny-pack-black.webp', 'vivienne-westwood-max-small-backpack-black-croc.webp', 'acne-studios-mohair-ear-flap-beanie-light-pink.webp', 'bikerringshop-cuban-link-chain-10-mm-sterling.webp', 'kartell-bourgie-lamp-chromed.webp',
    'nike-shox-nz-met-silver-and-black.webp', 'timberland-premium-6-inch-boot-black-nubuck.webp', 'bikerringshop-heavy-curb-bracelet-sterling.webp', 'akila-stereo-matte-silver-and-iris.webp', 'nothing-headphone-a-pink.webp',
    'bikerringshop-curb-link-wallet-chain-sterling-silver.webp', 'bikerringshop-tribal-hammered-id-bracelet-sterling-silver.webp', 'kartell-lantern-lamp-crystal.webp', 'kartell-lantern-lamp-smoked.webp', 'kartell-lantern-lamp-mauve.webp',
    'chrome-hearts-mini-extra-fancy-link-bracelet-sterling-silver.webp', 'vitaly-kusari-bracelet-stainless-steel.webp',
    'hatton-labs-silver-rope-chain-sterling-20-in.webp', 'chrome-hearts-cross-dog-tag-pendant-necklace-sterling-silver.webp',
    'vivienne-westwood-man-new-tiny-orb-pendant-oxi-silver.webp', 'chrome-hearts-fleur-de-lis-pendant-sterling-silver-pre-owned.webp',
    'chrome-hearts-double-floral-cross-ring-sterling-silver.webp', 'chrome-hearts-plus-wave-ring-sterling-silver.webp',
    'rains-valera-shoulder-bag-large-black.webp', 'ann-demeulemeester-medium-shoulder-bag-dialogue-lines-print.webp',
    'nothing-headphone-1-white.webp', 'kartell-bourgie-lamp-crystal.webp', 'kartell-battery-lamp-crystal.webp',
    'kartell-battery-lamp-blue.webp', 'kartell-invisible-table-low-crystal.webp', 'new-balance-9060r-bright-lavender-dark-silver-metallic.webp',
    'kith-x-knicks-basketball-pouch-clear-black.webp', 'bleue-burnham-oak-silver-ring-sterling-silver.webp',
    'chrome-hearts-oval-star-ring-sterling-silver-pre-owned.webp', 'vivienne-westwood-solid-orb-earrings-platinum.webp',
    'kartell-victoria-ghost-chairs-set-of-2-smoke-grey.webp', 'vivienne-westwood-slim-squire-crossbody-off-black.webp',
    'maple-double-link-bracelet-925-silver.webp',
}
CLEAR = {'kartell-victoria-ghost-chairs-set-of-2-smoke-grey.webp', 'acrylic-iridescent-oval-coffee-table.webp', 'kartell-invisible-table-low-crystal.webp', 'kartell-bourgie-lamp-crystal.webp', 'kartell-battery-lamp-crystal.webp'}


def measure(im):
    import numpy as np
    from scipy import ndimage as nd
    a = np.asarray(im.convert('RGBA'))[..., 3]
    op = a > 128
    if not op.any():
        return {'holes': 1.0, 'bleed': 1.0, 'px': max(a.shape), 'speck': 1.0}
    filled = nd.binary_fill_holes(op)
    lab, n = nd.label(filled & ~op)
    big = 0
    if n:
        sz = nd.sum(np.ones_like(lab), lab, range(1, n + 1))
        big = sz[sz > filled.sum() * .0005].sum()
    lab2, n2 = nd.label(op)
    sz2 = nd.sum(op, lab2, range(1, n2 + 1)) if n2 else [0]
    inner = nd.binary_erosion(a > 10, iterations=3)   # what shows, without its soft 3 px rims
    return {'holes': round(float(big / filled.sum()), 4),
            'bleed': round(float((inner & (a < 235)).sum() / max(inner.sum(), 1)), 4),
            'px': int(max(a.shape)),
            'speck': round(float(sum(x for x in sz2 if x < .05 * max(sz2)) / max(sum(sz2), 1)), 4)}


def margin(im):
    """Clear pixels left, top, right, bottom of what shows (alpha over 10)."""
    import numpy as np
    a = np.asarray(im.convert('RGBA'))[..., 3] > 10
    if not a.any():
        return [0, 0, 0, 0]
    ys, xs = np.where(a)
    return [int(xs.min()), int(ys.min()), int(a.shape[1] - 1 - xs.max()), int(a.shape[0] - 1 - ys.max())]


def problems(name, m, thin=False):
    out = []
    if m['holes'] > HOLE and name not in OPEN and not thin:
        out.append(f"holes {m['holes']:.1%} of the piece knocked out")
    if m['bleed'] > BLEED and name not in CLEAR and not thin:
        out.append(f"bleed {m['bleed']:.0%} half clear")
    if m['px'] < MIN_PX:
        out.append(f"small {m['px']} px")
    if m['speck'] > SPECK and name not in OPEN and not thin:
        out.append(f"edge {m['speck']:.0%} of the cut in loose bits")
    if 'margin' in m and m['margin'] != [MARGIN] * 4:
        out.append(f"margin {m['margin']} px, not {MARGIN} on every side (run python3 scripts/catalogue_refine.py)")
    return out


def check(show=False):
    from PIL import Image
    d = json.load(open(os.path.join(ROOT, 'data', 'arkcatalog.json')))
    errs = []
    for it in d.get('items', []):
        p = os.path.join(ROOT, 'static', 'img', 'arkcatalog', it['img'])
        if not os.path.exists(p):
            errs.append(f"{it['img']}: missing"); continue
        m = measure(Image.open(p))
        m['margin'] = margin(Image.open(p))
        bad = problems(it['img'], m, bool(it.get('thin')))
        if show:
            print(f"{'BAD ' if bad else 'ok  '}{m['holes']:.4f} {m['bleed']:.3f} {m['speck']:.3f} {m['px']:4} {it['img']}")
        errs += [f"{it['img']}: {b}" for b in bad]
    return errs


def test():
    import numpy as np
    from PIL import Image
    def cut(fn):
        a = np.zeros((400, 400, 4), np.uint8); a[..., :3] = 120; fn(a); return Image.fromarray(a)
    def solid(a): a[50:350, 50:350, 3] = 255
    def holed(a): solid(a); a[150:250, 150:250, 3] = 0
    def ghost(a): solid(a); a[50:350, 50:350, 3] = 120
    def speck(a): solid(a); a[0:20, 0:150, 3] = 255
    assert not problems('x', measure(cut(solid))), 'solid'
    assert any('holes' in p for p in problems('x', measure(cut(holed)))), 'holes'
    assert not problems(next(iter(OPEN)), measure(cut(holed))), 'open'
    assert any('bleed' in p for p in problems('x', measure(cut(ghost)))), 'bleed'
    assert any('edge' in p for p in problems('x', measure(cut(speck)))), 'speck'
    def tight(a): a[MARGIN:400 - MARGIN, MARGIN:400 - MARGIN, 3] = 255
    assert margin(cut(solid)) == [50, 50, 50, 50] and margin(cut(tight)) == [MARGIN] * 4, 'margin'
    assert any('margin' in p for p in problems('x', dict(measure(cut(solid)), margin=margin(cut(solid))))), 'margin flagged'
    print('catalogue_check: tests pass')


if __name__ == '__main__':
    if '--test' in sys.argv:
        test(); sys.exit(0)
    e = check(show='--all' in sys.argv)
    for x in e:
        print('CATALOGUE cut:', x)
    print(f'catalogue_check: {len(e)} bad cut(s)' if e else 'catalogue_check: every cut clean')
    sys.exit(1 if e else 0)
