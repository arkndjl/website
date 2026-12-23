#!/usr/bin/env python3
"""Logos too dark to read on the site's windows (Iowa, the Jazz, Michigan State) get a thin pale rim, in full colour.

Reads every team logo the data files name (ESPN's) and every one kept in static/img, looks at the edge of each mark
against the window colour, and lists the ones that mostly cannot be seen in data/dark_logos.json. assets/js/logorim.js puts
the rim on them on every page, and the GFX cards draw it from the same list (rimLogo in assets/js/gfx.js).

  python3 scripts/dark_logos.py          rewrite the list (by hand, after new teams or logos)
  python3 scripts/dark_logos.py --list   print the scores only
"""
import concurrent.futures as cf, io, json, pathlib, re, sys, urllib.request
import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
WIN = (0x36, 0x2A, 0x52)            # between the window face and the dark well
CONTRAST, EDGE, WHOLE = 2.2, .35, .5  # a pixel is seen at 2.2 to 1; under 35% of the edge and 50% of the mark seen = a rim
ADD = {f"{d}/{n}" for d in ("ncaa/500", "img/cfb/logos") for n in (26, 145)}   # thin scripts that pass on colour and still cannot be read (UCLA, Ole Miss)
SKIP = {"img/cs2/1nt"}              # 1NT's own logo is never touched
LOCAL = ("nfl", "nba", "nhl", "cfb/logos", "cs2", "soccer", "soccer/tm", "hockey", "gleague")
ESPN = re.compile(r"/i/teamlogos/(ncaa|nba|nfl|nhl|soccer)/500/(?:scoreboard/)?([A-Za-z0-9]+)\.png")


def lum(a):
    a = np.asarray(a, float) / 255
    a = np.where(a <= .03928, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    return a @ np.array([.2126, .7152, .0722])


def seen(raw):
    """Shares of the mark's edge and of the whole mark that stand out from the window; None when there is no mark to read."""
    im = Image.open(io.BytesIO(raw)).convert("RGBA")
    im.thumbnail((64, 64))
    im2 = Image.new("RGBA", (im.width + 4, im.height + 4))
    im2.paste(im, (2, 2))
    px, al = np.array(im2), im2.split()[3].point(lambda v: 255 if v > 240 else 0)      # solid pixels only: a resized logo's half-clear fringe reads lighter than it is
    edge = (np.array(al) > 0) & (np.array(al.filter(ImageFilter.MinFilter(3))) == 0)
    if edge.sum() < 20:
        return None
    b = lum(WIN)

    def share(mask):
        a = lum(px[..., :3][mask])
        return round(float(((np.maximum(a, b) + .05) / (np.minimum(a, b) + .05) > CONTRAST).mean()), 2)
    return share(edge), share(np.array(al) > 0)


def espn():
    out = set()
    for d in ("data", "static/data"):
        for f in (ROOT / d).rglob("*.json"):
            t = f.read_text(errors="ignore")
            if "/i/teamlogos/" in t:
                out.update(f"{lg}/500/{n}" for lg, n in ESPN.findall(t))
    return sorted(out)


def fetch(key):
    u = f"https://a.espncdn.com/combiner/i?img=/i/teamlogos/{key}.png&w=80&h=80"
    try:
        return key, seen(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read())
    except Exception:
        return key, None


def main():
    got = {}
    with cf.ThreadPoolExecutor(24) as ex:
        keys = espn()
        got.update(ex.map(fetch, keys))
    missed = sum(v is None for v in got.values())
    if missed > len(keys) * .05:
        sys.exit(f"{missed} of {len(keys)} logos did not load; nothing written")
    for d in LOCAL:
        for f in sorted((ROOT / "static/img" / d).glob("*.*")):
            if f.suffix in (".png", ".webp"):
                try:
                    got[f"img/{d}/{f.stem}"] = seen(f.read_bytes())
                except Exception:
                    pass
    dark = sorted(k for k, v in got.items() if k in ADD or v is not None and v[0] < EDGE and v[1] < WHOLE and k not in SKIP)
    print(f"{len(got)} logos read, {missed} not loaded, {len(dark)} get a rim")
    if "--list" in sys.argv:
        for k in dark:
            print(*got[k], k)
        return
    out = {}
    for k in dark:
        d, name = k.rsplit("/", 1)
        out.setdefault(d, []).append(name)
    (ROOT / "data/dark_logos.json").write_text(json.dumps({d: " ".join(v) for d, v in out.items()}, indent=1) + "\n")


if __name__ == "__main__":
    main()
