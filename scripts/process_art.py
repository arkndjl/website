#!/usr/bin/env python3
"""Pixel art for Process (/process/), drawn on small grids with scripts/pixelart.py's helpers and written as animated
sprites in the px__f frame format (style.css):

  layouts/partials/px/hero-process.html        the process.exe hero: a monitor whose bar chart builds, one bar failing,
                                              a check when it is done, and a log window scrolling beside it (8 frames)
  layouts/partials/px/phil-<tab>.html          one 32 x 32 sprite a Philosophy tab (4 frames)

Every sprite is lit from the top left (highlight on the top and left edges, shade on the right and bottom, iris the
shade of lilac) and sits centred on its grid: the hero two clear pixels on every side, the Philosophy sprites three
or more, the same left as right and top as bottom over the whole loop (`--check` prints the margins).

    python3 scripts/process_art.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixelart import Grid, animated  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PX = os.path.join(ROOT, 'layouts', 'partials', 'px')

K = '#241a3a'      # win-dark
D = '#3a2d56'      # win-well
B = '#4a3b6b'      # background
U = '#5b46c2'      # iris: title bars, the shade of lilac
M = '#6d6a9e'      # dim lilac
L = '#c8c7ff'      # lilac
P = '#b46cff'      # purple
T = '#7fffd4'      # teal
TS = '#4fc4a6'     # teal shade
F = '#ff9ec7'      # pink (failed)
FS = '#d977a8'     # pink shade
FH = '#ffe0ee'     # pink highlight
W = '#ffffff'
PL = '#b9f2ff'     # platinum
PD = '#7fcbe6'     # platinum shade


def line(g, x0, y0, x1, y1, c):
    n = max(abs(x1 - x0), abs(y1 - y0)) or 1
    for i in range(n + 1):
        g.set(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), c)


def solid(test, w=32, h=32, n=3):
    """The pixels of a shape given as test(x, y): each pixel is sampled n x n and kept on a majority."""
    on = set()
    for y in range(h):
        for x in range(w):
            hit = sum(test(x + (i + .5) / n, y + (j + .5) / n) for i in range(n) for j in range(n))
            if hit * 2 > n * n:
                on.add((x, y))
    return on


def lit(g, on, fill, hi, sh):
    """Fill a pixel set lit from the top left: the edges facing the light in hi, the edges facing away in sh."""
    for (x, y) in on:
        c = fill
        if (x - 1, y) not in on or (x, y - 1) not in on:
            c = hi
        if (x + 1, y) not in on or (x, y + 1) not in on:
            c = sh
        g.set(x, y, c)


def hero():
    """64 x 40: the monitor on x 2-44 and the log window on x 47-61, y 2-37."""
    heights = [6, 10, 5, 13, 9, 16]
    frames = []
    for k in range(8):
        g = Grid(64, 40)
        # monitor: lilac rim, dim bezel shaded in iris on the far edges, sunken screen
        g.rect(2, 2, 43, 31, L); g.rect(3, 3, 41, 29, M)
        g.rect(43, 4, 1, 28, U); g.rect(4, 31, 40, 1, U)
        g.rect(5, 5, 37, 23, K); g.rect(5, 5, 37, 1, D); g.rect(5, 5, 1, 23, D)
        g.rect(6, 29, 6, 1, U)                                       # badge
        g.rect(38, 29, 3, 1, T if k % 2 else D)                      # power led
        g.rect(19, 33, 9, 2, M); g.rect(27, 33, 1, 2, U)             # neck
        g.rect(13, 35, 21, 1, L); g.rect(13, 36, 21, 1, M); g.rect(13, 37, 21, 1, U)
        # chart: two grid lines, the axes, six bars standing on the baseline
        for y in (13, 19):
            g.rect(9, y, 31, 1, D)
        g.rect(8, 8, 1, 18, M); g.rect(8, 25, 32, 1, M)
        for i, h in enumerate(heights):
            if i <= k:
                x = 10 + i * 5
                hh = h if i < k or k >= 6 else max(2, h // 2)          # the newest bar is still rising
                g.rect(x, 25 - hh, 3, hh, F if i == 2 else T)
                g.rect(x + 2, 25 - hh, 1, hh, FS if i == 2 else TS)
                g.rect(x, 25 - hh, 3, 1, W if i != 2 else FH)
        if k >= 6 and k % 2 == 0:                                     # a check when the run is done
            for (x, y) in ((18, 9), (19, 10), (20, 11), (21, 10), (22, 9), (23, 8), (24, 7)):
                g.set(x, y, T); g.set(x, y + 1, T)
        if k % 2 == 0:
            g.rect(10, 7, 3, 1, L)                                    # cursor
        # log window: iris title bar, rows scrolling under it
        g.rect(47, 4, 15, 29, L); g.rect(48, 5, 13, 27, D); g.rect(48, 5, 13, 3, U); g.rect(48, 8, 13, 1, K)
        g.rect(49, 6, 4, 1, W); g.rect(58, 6, 2, 1, L)
        verdict = [T, P, F, T, T, P, T, F, T]
        lens = [9, 6, 8, 5, 9, 7, 4, 8, 6]
        for j in range(8):
            y = 10 + j * 3 - (k % 3)
            if 10 <= y <= 30:
                i = (j + k // 3) % len(lens)
                g.set(49, y, verdict[i]); g.rect(51, y, lens[i], 1, L if j else W)
        frames.append(g)
    return frames


def scale():
    """Scales tipping between a teal pan and an iris one: x 2-29, y 3-28."""
    out = []
    for k, tilt in enumerate((-2, 0, 2, 0)):
        g = Grid(32, 32)
        g.rect(10, 26, 12, 1, L); g.rect(8, 27, 16, 1, L); g.rect(8, 28, 16, 1, M)
        g.rect(15, 6, 1, 20, L); g.rect(16, 6, 1, 20, M)
        line(g, 5, 10 + tilt, 26, 10 - tilt, M); line(g, 5, 9 + tilt, 26, 9 - tilt, W)
        g.rect(14, 4, 4, 3, U); g.rect(15, 3, 2, 1, U); g.set(15, 4, L)       # pivot
        for (cx, side, c, s) in ((6, 1, T, TS), (25, -1, U, D)):
            cy = 9 + tilt * side
            line(g, cx, cy + 2, cx - 3, cy + 7, M); line(g, cx, cy + 2, cx + 3, cy + 7, M)
            g.rect(cx - 4, cy + 8, 9, 1, L); g.rect(cx - 3, cy + 9, 7, 1, c); g.rect(cx - 2, cy + 10, 5, 1, s)
        out.append(g)
    return out


def hourglass():
    """An hourglass running out beside the count it builds: glass x 4-21, gauge x 25-27, y 3-28."""
    out = []
    for k in range(4):
        g = Grid(32, 32)
        for y0 in (3, 26):
            g.rect(4, y0, 18, 2, L); g.rect(4, y0 + 2, 18, 1, M); g.rect(21, y0, 1, 2, M)
        for y in range(6, 26):
            w = abs(y - 15.5) * 0.75 + 1
            x0, x1 = round(13 - w), round(13 + w)
            g.set(x0 - 1, y, L); g.set(x1, y, U)
            if 7 + k * 2 <= y < 15:
                g.rect(x0, y, x1 - x0, 1, W if y == 7 + k * 2 else T)
            if y > 16 and y >= 24 - k * 2:
                g.rect(x0, y, x1 - x0, 1, W if y == 24 - k * 2 else T)
        for y in range(15, 24 - k * 2):
            g.set(12 + (y + k) % 2, y, T)
        h = 2 + k * 6                                                 # the count that builds
        g.rect(25, 6, 3, 20, D); g.rect(25, 26 - h, 3, h, U); g.rect(25, 27 - h, 1, h - 1, L); g.rect(25, 26 - h, 3, 1, T)
        out.append(g)
    return out


def projection():
    """Steps built one by one toward the star, the ones still to come outlined in iris: x 3-28, y 3-28."""
    out = []
    tops = [25, 23, 21, 18, 15, 11]
    for k in range(4):
        g = Grid(32, 32)
        g.rect(3, 28, 26, 1, M)
        n = 3 + k
        for i, y in enumerate(tops):
            x, below = 4 + i * 4, tops[i - 1] if i else 28
            if i < n:
                g.rect(x, y, 4, 28 - y, PL if i == 5 else T)
                g.rect(x, y, 1, below - y, W); g.rect(x, y, 4, 1, W)
                if i == n - 1:
                    g.rect(x + 3, y + 1, 1, 27 - y, PD if i == 5 else TS)
            else:
                g.rect(x, y, 4, 1, U); g.rect(x, y, 1, below - y, U)
                if i == 5:
                    g.rect(x + 3, y, 1, 28 - y, U)
        tw = PL if k % 2 else W                                       # the star at 80
        g.set(26, 5, tw); g.rect(25, 6, 3, 1, tw); g.set(26, 7, tw)
        if k % 2 == 0:
            g.set(26, 3, L); g.set(24, 6, L); g.set(28, 6, L)
        out.append(g)
    return out


def globe():
    """A turning globe, its iris rim lit from the top left: x 4-27, y 4-27."""
    out = []
    ring = solid(lambda x, y: (x - 16) ** 2 + (y - 16) ** 2 <= 12 ** 2)
    core = solid(lambda x, y: (x - 16) ** 2 + (y - 16) ** 2 <= 11 ** 2)
    for k in range(4):
        g = Grid(32, 32)
        for (x, y) in ring:
            g.set(x, y, L if x + y < 27 else U)
        for (x, y) in core:
            g.set(x, y, U if y in (8, 13, 18, 23) else D)
        for m in range(4):
            ph = (m / 4 + k / 16) * math.pi
            for y in range(5, 27):
                w = math.sqrt(max(0, 11 ** 2 - (y + 0.5 - 16) ** 2))
                x = int(16 + w * math.cos(ph))
                if (x, y) in core:
                    g.set(x, y, T if m == 0 else L)
        out.append(g)
    return out


def shipping():
    """An iris box under the stamp, then passed or failed: x 4-27, y 3-28."""
    out = []
    for k in range(4):
        g = Grid(32, 32)
        g.rect(5, 14, 22, 15, U); g.rect(5, 14, 22, 1, D); g.rect(26, 15, 1, 14, D); g.rect(5, 28, 22, 1, D)
        g.rect(15, 15, 2, 13, L)
        g.rect(4, 10, 24, 4, L); g.rect(4, 10, 24, 1, W); g.rect(4, 13, 24, 1, M); g.rect(27, 11, 1, 3, M)
        g.rect(15, 11, 2, 2, M)
        sy = 5 if k == 0 else 8
        if k < 2:                                                    # the stamp coming down
            g.rect(15, sy - 2, 2, 2, L); g.rect(12, sy, 8, 1, L); g.rect(12, sy + 1, 8, 1, M)
        if k == 2:
            for (x, y) in ((11, 21), (12, 22), (13, 23), (14, 22), (15, 21), (16, 20), (17, 19), (18, 18)):
                g.rect(x, y, 2, 2, T)
        if k == 3:
            for d in range(7):
                g.rect(12 + d, 18 + d, 2, 2, F); g.rect(18 - d, 18 + d, 2, 2, F)
        out.append(g)
    return out


def gear(g, cx, cy, r_in, r_out, teeth, rot, hole, fill, sh):
    """A gear lit from the top left: a tooth centred on rot and on every pitch after it, half a pitch wide; the rim
    away from the light in sh, the bore cut out with its lit lip in sh too."""
    pitch = 2 * math.pi / teeth

    def test(x, y):
        a = (math.atan2(y - cy, x - cx) - rot) % pitch / pitch
        return math.hypot(x - cx, y - cy) <= (r_out if a < .25 or a > .75 else r_in)
    on = solid(test)
    bore = solid(lambda x, y: math.hypot(x - cx, y - cy) <= hole)
    lit(g, on, fill, fill, sh)
    for (x, y) in bore:
        g.set(x, y, K)
    for (x, y) in on - bore:
        if (x + 1, y) in bore or (x, y + 1) in bore:
            g.set(x, y, W)
        elif (x - 1, y) in bore or (x, y - 1) in bore:
            g.set(x, y, sh)


def friction():
    """Two gears in mesh, a quarter pitch a frame, a spark where the teeth meet: x 3-28, y 3-28."""
    out = []
    for k in range(4):
        g = Grid(32, 32)
        gear(g, 12, 12, 6.5, 9, 8, math.pi / 4 + k * math.pi / 16, 2.5, L, U)
        gear(g, 22.5, 22.5, 4.5, 6.5, 6, math.pi / 12 - k * math.pi / 12, 1.5, T, TS)
        if k % 2:
            g.set(18, 17, W); g.set(17, 18, PL)                      # a spark where they meet
        out.append(g)
    return out


def heart():
    """A beating heart over its pulse line: x 3-28, y 3-28."""
    out = []
    for k in range(4):
        g = Grid(32, 32)
        s, cy = (8.6, 13.8) if k in (0, 2) else (7.2, 13.8)

        def test(x, y):
            u, v = (x - 16) / s, -(y - cy) / s
            return (u * u + v * v - 1) ** 3 - u * u * v ** 3 <= 0
        on = solid(test)
        lit(g, on, F, F, FS)
        x0, y0 = min(x for x, y in on), min(y for x, y in on)
        g.rect(x0 + 3, y0 + 3, 2, 3, FH); g.set(x0 + 5, y0 + 2, FH)
        g.rect(3, 26, 26, 1, T)                                      # the pulse line, its beat moving right
        g.rect(7 + k * 6, 23, 1, 3, T); g.rect(8 + k * 6, 27, 1, 2, T)
        out.append(g)
    return out


def die():
    """A die bouncing through four faces: x 6-25, y 3-28, the pips two in from each edge of the face."""
    pips = {1: [(1, 1)], 2: [(0, 0), (2, 2)], 3: [(0, 0), (1, 1), (2, 2)], 4: [(0, 0), (2, 0), (0, 2), (2, 2)],
            5: [(0, 0), (2, 0), (1, 1), (0, 2), (2, 2)], 6: [(0, 0), (2, 0), (0, 1), (2, 1), (0, 2), (2, 2)]}
    out = []
    for k, (face, dy) in enumerate(((5, 0), (2, -4), (6, -1), (3, 0))):
        g = Grid(32, 32)
        y0 = 7 + dy
        g.rect(6, y0, 20, 20, L); g.rect(7, y0 + 1, 17, 17, W)
        g.rect(24, y0 + 1, 1, 18, M); g.rect(7, y0 + 18, 18, 1, M); g.rect(25, y0, 1, 20, U); g.rect(6, y0 + 19, 20, 1, U)
        for (x, y) in ((6, y0), (25, y0), (6, y0 + 19), (25, y0 + 19)):
            g.set(x, y, None)
        for (i, j) in pips[face]:
            g.rect(9 + i * 5, y0 + 3 + j * 5, 3, 3, U)
        w = 20 - abs(dy) * 2
        g.rect(16 - w // 2, 28, w, 1, D)                             # shadow
        out.append(g)
    return out


PHIL = {'predict and describe': scale, 'count and rate': hourglass, 'projection': projection, 'one framework': globe,
        'shipping': shipping, 'friction': friction, 'human': heart, 'skin in the game': die}


def slug(t):
    return t.replace(' ', '-')


def margins(frames):
    """Clear pixels left, right, top and bottom of everything drawn over the whole loop."""
    w, h = frames[0].w, frames[0].h
    pts = [(x, y) for g in frames for y in range(h) for x in range(w) if g.px[y][x] is not None]
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    return min(xs), w - 1 - max(xs), min(ys), h - 1 - max(ys)


def main():
    art = {'hero-process': hero()}
    art.update({f'phil-{slug(tab)}': fn() for tab, fn in PHIL.items()})
    if '--check' in sys.argv:
        for name, frames in art.items():
            le, ri, to, bo = margins(frames)
            print(f'{name:28s} left {le} right {ri} top {to} bottom {bo}' + ('' if le == ri and to == bo else '  OFF CENTRE'))
        return
    for name, frames in art.items():
        html = animated(name, frames, len(frames))
        if name.startswith('phil-'):
            html = html.replace('class="px px--phil-', 'class="px px--phil px--phil-')
        with open(os.path.join(PX, f'{name}.html'), 'w') as f:
            f.write(html)
    print(f'process art: hero + {len(PHIL)} philosophy sprites')


if __name__ == '__main__':
    main()
