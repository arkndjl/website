#!/usr/bin/env python3
"""Dec 9 2026: the CBB game model and the ARK Ranking's margin beside the public numbers, game by game (prereg.md).
    python3 scripts/research/cbb_vs_public_dec09/compare.py   -> data/cbb_vs_public_research.json 'compare'

Systems are {game id: margin, home minus away, as it stood before the tip}. model, rank, espn and close come from the
history walk (walks.py base, test.py). Another system (KenPom, EvanMiya) is one JSON file of the same shape in
scripts/.cache/cbb/vs_public/systems/<name>.json, never committed: its numbers are licensed, only the scores are ours.
"""
import json, math, os, pickle, sys
from collections import defaultdict
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, HERE)
import cbb_games as C
import test as T
CA = os.path.join(ROOT, 'scripts', '.cache', 'cbb', 'vs_public')
OUT = os.path.join(ROOT, 'data', 'cbb_vs_public_research.json')
EDGE = 2.0


def main():
    rows = T.load('base')['rows']
    A = T.score(rows, T.BASE)
    D, X, y, S, line, d1 = A['D'], A['X'], A['y'], A['S'], A['line'], A['d1']
    games = C.load_hist(); by = defaultdict(list)
    for g in games:
        by[g['season']].append(g)
    d1s = {s: C.d1_set(v) for s, v in by.items()}
    both = d1 & np.array([g['home'] in d1s[g['season']] and g['away'] in d1s[g['season']] for g, _, _ in D])
    day = np.array(A['day'])
    je, jh, jb = T.BASE.index('eff'), T.BASE.index('home'), T.BASE.index('bpi')
    real = np.abs(X[:, jb] - X[:, je] - C.BPI_HOME * X[:, jh]) > 1e-9
    sysm = {'model': A['p'], 'rank': A['pr'], 'espn': np.where(real, X[:, jb], np.nan), 'close': line}
    sd_ = os.path.join(CA, 'systems')
    ext = []
    if os.path.isdir(sd_):
        for f in sorted(os.listdir(sd_)):
            if f.endswith('.json'):
                m = json.load(open(os.path.join(sd_, f)))
                sysm[f[:-5]] = np.array([float(m[str(i)]) if str(i) in m else np.nan for i in A['ids']]); ext.append(f[:-5])
    names = list(sysm)
    have = both & (S >= C.SCORE0) & (S <= C.LAST)
    for k in names:
        have = have & ~np.isnan(sysm[k])
    # each system's win chance: one normal around its margin, sd from its own misses on the seasons before
    ll = {}
    for k in names:
        e = sysm[k] - y; v = np.full(len(y), np.nan)
        for s in range(C.SCORE0, C.LAST + 1):
            tr = have & (S < s)
            if tr.sum() < 500:
                tr = both & (S < s) & ~np.isnan(sysm[k])
            sd = float(np.std(e[tr])) if tr.sum() > 500 else 11.3
            te = S == s
            q = np.clip(np.array([C.phi(z) for z in sysm[k][te] / sd]), 1e-6, 1 - 1e-6)
            w = (y[te] > 0).astype(float)
            v[te] = -(w * np.log(q) + (1 - w) * np.log(1 - q))
        ll[k] = v
    ae = {k: np.abs(sysm[k] - y) for k in names}

    def block(m):
        o = {'n': int(m.sum())}
        for k in names:
            o[k] = {'mae': round(float(ae[k][m].mean()), 4), 'll': round(float(ll[k][m].mean()), 5),
                    'rmse': round(float(np.sqrt(((sysm[k] - y)[m] ** 2).mean())), 4)}
            for ref in ('rank', 'model'):
                if k != ref:
                    o[k]['tMaeVs_' + ref] = round(T.ct((ae[k] - ae[ref])[m], day[m]), 2)
                    o[k]['tLlVs_' + ref] = round(T.ct((ll[k] - ll[ref])[m], day[m]), 2)
            if k != 'close':
                gap = sysm[k] - line; res = y - line
                a = m & (np.abs(gap) >= EDGE) & (res != 0)
                hit = (np.sign(gap[a]) == np.sign(res[a]))
                o[k]['ats'] = {'n': int(a.sum()), 'pct': round(float(hit.mean()), 4) if a.any() else None,
                               'z': round(float((hit.mean() - .5) / math.sqrt(.25 / a.sum())), 2) if a.any() else None}
        return o
    mon = np.array([g['date'][5:7] for g, _, _ in D])
    res = {'systems': names, 'external': ext, 'edge': EDGE,
           'all': block(have), 'tune2016_20': block(have & (S <= C.TUNE_END)), 'held2021_26': block(have & (S > C.TUNE_END)),
           'recent2025_26': block(have & (S >= 2025)), 'novDec': block(have & ((mon == '11') | (mon == '12'))),
           'janOn': block(have & ~((mon == '11') | (mon == '12'))),
           'bySeason': {int(s): block(have & (S == s)) for s in range(C.SCORE0, C.LAST + 1) if (have & (S == s)).sum() > 200}}
    R = json.load(open(OUT)) if os.path.exists(OUT) else {}
    R['compare'] = res
    json.dump(R, open(OUT, 'w'), indent=1)
    for nm in ('all', 'tune2016_20', 'held2021_26', 'recent2025_26', 'novDec', 'janOn'):
        b = res[nm]; print(nm, b['n'])
        for k in names:
            print('   %-7s mae %.3f ll %.4f' % (k, b[k]['mae'], b[k]['ll']), 'tVsRank', b[k].get('tMaeVs_rank'), 'tVsModel', b[k].get('tMaeVs_model'), 'ats', b[k].get('ats'))
    print({s: {k: v[k]['mae'] for k in names} for s, v in res['bySeason'].items()})


if __name__ == '__main__':
    main()
