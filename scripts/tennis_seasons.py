#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Tennis season values (ARKSV a season, peak Elo of the year) -> scripts/data/tennis_seasons.json.gz, the seasons the
frozen archive does not finish (2026 on) for players > charts and the all-time lists.

    python3 scripts/tennis_seasons.py           # tennis.yml, after tennis_data.py and tennis_model.py
    python3 scripts/tennis_seasons.py --test

values() is the one season formula, read by scripts/alltime.py on the archive (1968 to 2025) and here on the site's own
match history, which goes on where the archive stopped in May 2026. A season is listed from 10 matches, and carries the
era-adjusted v from 20, once 50 players have that many."""
import datetime as dt
import gzip
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, 'data', 'tennis_seasons.json.gz')
FROM = 2026              # the archive's last season stops in May 2026: this file holds every season from it on
LIST = 10
LEVELS = 'GMAFD'         # tour-level main draws and team ties, the archive's main file (no Olympics)
ORD = {'Q1': 0, 'Q2': 1, 'Q3': 2, 'R128': 3, 'R64': 4, 'R32': 5, 'R16': 6, 'RR': 6, 'QF': 7, 'SF': 8, 'BR': 8, 'F': 9}


def values(M, list_n=20):
    """M: (date yyyymmdd, round order, winner, loser, Slam, winner's name, loser's name) in order -> a row a player
    season. The formula is described at alltime.tennis_players."""
    import numpy as np
    E, N, name = defaultdict(lambda: 1500.0), Counter(), {}
    yr_peak, yr_end, yr_n = {}, {}, Counter()
    faced = defaultdict(list)       # (player, year) -> [(won, the opponent's Elo before the match)]
    for d, _, w, l, g, wn, ln in M:
        y = int(str(d)[:4]); name[w] = wn; name[l] = ln
        ew, el = E[w], E[l]; pw = 1 / (1 + 10 ** ((el - ew) / 400))
        faced[(w, y)].append((1, el)); faced[(l, y)].append((0, ew))
        kw = 250 / (N[w] + 5) ** .4 * (1.1 if g else 1); kl = 250 / (N[l] + 5) ** .4 * (1.1 if g else 1)
        E[w] = ew + kw * (1 - pw); E[l] = el - kl * (1 - pw); N[w] += 1; N[l] += 1
        for p in (w, l):
            yr_n[(p, y)] += 1; yr_end[(p, y)] = E[p]
            if N[p] >= 40: yr_peak[(p, y)] = max(yr_peak.get((p, y), 0), E[p])
    by = defaultdict(list)
    for (p, y), n in yr_n.items():
        if n >= 20: by[y].append(yr_end[(p, y)])
    repl, sv, svy = {}, {}, defaultdict(list)
    lo = defaultdict(list)
    for (p, y), n in yr_n.items():
        if n >= 10: lo[y].append(yr_end[(p, y)])
    for y, L in lo.items():
        L = sorted(L, reverse=True)
        repl[y] = float(np.median(L[100:150] if len(L) >= 150 else L[2 * len(L) // 3:]))
    for (p, y), n in yr_n.items():
        if n >= min(20, list_n) and y in repl:
            sv[(p, y)] = sum(won - 1 / (1 + 10 ** ((eo - repl[y]) / 400)) for won, eo in faced[(p, y)])
            if n >= 20: svy[y].append(sv[(p, y)])
    out = []
    for (p, y), e in yr_end.items():
        n = yr_n[(p, y)]
        if (p, y) not in sv: continue
        pk = yr_peak.get((p, y))
        r = dict(id=p, n=name[p], y=y, sv=round(sv[(p, y)], 1), raw=round(pk) if pk else None)
        L = sorted(by.get(y, []), reverse=True)
        if len(L) >= 50 and n >= 20:
            top = L[:100]; sd = float(np.std(top)); line = L[19]
            V = sorted(svy[y], reverse=True); z = (sv[(p, y)] - V[19]) / float(np.std(V[:100]))
            r.update(v=z, cv=max(0.0, z), ev=(pk - line) / sd if pk else None, ecv=max(0.0, (e - line) / sd))
        elif list_n >= 20: continue
        if list_n < 20: r['m'] = n
        out.append(r)
    return out


def rows_of(tour, rows, players):
    """the site's history as values() reads it: archive ids without the tour letter, so they join the archive's rows"""
    nm = lambda p: (players.get(p) or {}).get('n') or p  # noqa: E731
    M = [(r[0], ORD.get(r[4], 5), r[7][1:], r[8][1:], r[2] == 'G', nm(r[7]), nm(r[8])) for r in rows
         if r[1] == tour and r[2] in LEVELS and r[2] and not r[4].startswith('Q1') and r[4] not in ('Q2', 'Q3', 'Q4')
         and 'W/O' not in (r[9] or '')]
    M.sort(key=lambda m: (m[0], m[1]))
    return M


def build():
    import tennis_data as T
    rows, players, _ = T.load()
    r3 = lambda L: [{k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()} for r in L]  # noqa: E731
    out = {'asof': dt.date.today().isoformat(), 'from': FROM}
    with gzip.open(os.path.join(HERE, 'data', 'alltime_src.json.gz'), 'rt') as fh: src = json.load(fh)
    for tour in ('atp', 'wta'):
        V = values(rows_of(tour, rows, players), LIST)
        # this history starts in 2005 and the archive's in 1968, so its Elo sits lower by about the same for everyone:
        # the median gap on the last season both hold goes back on the year's peak
        old = {r['id']: r['raw'] for r in src[tour] if r['y'] == FROM - 1 and r.get('raw')}
        gap = sorted(old[r['id']] - r['raw'] for r in V if r['y'] == FROM - 1 and r['raw'] and r['id'] in old)
        gap = gap[len(gap) // 2] if gap else 0
        print(tour, 'peak Elo', gap, 'under the archive')
        for r in V:
            if r['raw']: r['raw'] += gap
        out[tour] = r3([r for r in V if r['y'] >= FROM])
        print(tour, Counter(r['y'] for r in out[tour]))
    with gzip.GzipFile(OUT, 'wb', mtime=0) as fh:
        fh.write(json.dumps(out, separators=(',', ':')).encode())


def read(tour):
    """this file's seasons of a tour, [] when it has not been written"""
    try:
        with gzip.open(OUT, 'rt') as fh: return json.load(fh)[tour]
    except (OSError, ValueError, KeyError): return []


def join(src, tour):
    """the archive's seasons with those from FROM on taken from this file (the archive's 2026 stops in May)"""
    new = read(tour)
    if not new: return src
    return [r for r in src if r['y'] < FROM] + new


def _test():
    M = []
    for i in range(60):
        for j in range(12): M.append((20240101 + j, 5, str(i), str((i + 1 + j) % 60), False, f'p{i}', f'p{(i + 1 + j) % 60}'))
    M.sort(key=lambda m: m[0])
    a, b = values(M), values(M + [(20250101, 5, '1', '2', False, 'p1', 'p2')] * 10, LIST)
    assert len(a) == 60 and all('v' in r for r in a)
    late = [r for r in b if r['y'] == 2025]
    assert len(late) == 2 and all('v' not in r and r['m'] == 10 for r in late), 'ten matches: a value, no era read'
    assert [r['sv'] for r in a] == [r['sv'] for r in b if r['y'] == 2024]
    print('tennis_seasons.py --test: ok')


if __name__ == '__main__':
    _test() if '--test' in sys.argv else build()
