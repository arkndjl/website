# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family C (prereg.md): the 32 compensatory picks projected from free agency, scored on the 2020-26 drafts.

    python3 scripts/research/mock_logic_dec21/comp.py     (pandas + pyarrow; caches in scripts/.cache/draft) -> comp.json
"""
import collections, json, math, os, re, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_comp_picks as C
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'mocks_dec07'))
YEARS = list(range(2020, 2027))


def main():
    H = C.history(); real = {y: C.awarded(y) for y in YEARS}
    for y in YEARS: print(y, sum(real[y].values()), sorted(collections.Counter(r for (t, r), n in real[y].items() for _ in range(n)).items()))
    grid = C.grid()
    sse = lambda p, y: sum((p.get((t, r), 0) - real[y].get((t, r), 0)) ** 2 for t in C.TEAMS for r in range(3, 8))
    P = {(i, y): C.project(H, y, g) for i, g in enumerate(grid) for y in YEARS}
    out = {}
    for y in YEARS:
        tr = [k for k in YEARS if k != y]
        b = min(range(len(grid)), key=lambda i: sum(sse(P[(i, k)], k) for k in tr))
        avg = {(t, r): np.mean([sum(real[k].get((u, r), 0) for u in C.TEAMS) for k in tr]) / 32 for t in C.TEAMS for r in range(3, 8)}
        p = P[(b, y)]
        hit = sum(min(p.get(k, 0), n) for k, n in real[y].items())
        tm = lambda q: collections.Counter({t: sum(q.get((t, r), 0) for r in range(3, 8)) for t in C.TEAMS})
        # overall slot of the regular picks in rounds 4-7: comp picks awarded before them
        slot = lambda q: np.mean([abs(sum(q.get((t, r), 0) for t in C.TEAMS for r in range(3, rd)) - sum(real[y].get((t, r), 0) for t in C.TEAMS for r in range(3, rd))) for rd in range(4, 8)])
        out[y] = dict(set=grid[b], none=sse({}, y), avg=round(float(sse(avg, y)), 2), rule=sse(p, y), n=sum(p.values()), real=sum(real[y].values()), teamRound=hit,
                      team=sum((tm(p) & tm(real[y])).values()), slotNone=round(float(slot({})), 1), slotRule=round(float(slot(p)), 1))
        print(y, out[y])
    t = lambda a, b: (lambda d: round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2))(np.array([out[y][a] - out[y][b] for y in YEARS], float))
    res = {'_readme': 'prereg.md family C: squared error of projected compensatory picks by team and round (settings fit on the other drafts), against none (the mock before) and the league average.',
           'perDraft': out, 'sum': {k: round(sum(out[y][k] for y in YEARS), 1) for k in ('none', 'avg', 'rule', 'teamRound', 'team', 'real')},
           'tNone': t('none', 'rule'), 'tAvg': t('avg', 'rule'), 'wonNone': sum(out[y]['rule'] < out[y]['none'] for y in YEARS), 'wonAvg': sum(out[y]['rule'] < out[y]['avg'] for y in YEARS),
           'slotErr': [round(float(np.mean([out[y][k] for y in YEARS])), 1) for k in ('slotNone', 'slotRule')], 'of': len(YEARS)}
    best = min(range(len(grid)), key=lambda i: sum(sse(P[(i, k)], k) for k in YEARS)); res['fit'] = grid[best]
    json.dump(res, open(os.path.join(HERE, 'comp.json'), 'w'), indent=1); print({k: v for k, v in res.items() if k != 'perDraft'})


if __name__ == '__main__': main()
