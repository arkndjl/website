#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""arkpm_layer_prereg.md: the models that read ARKPM or VORA, on the number with the lineup layer against the one before it.
python3 scripts/research/flagship_dec23/arkpm_layer.py [pxpm] [awards] [level] -> arkpm_layer.json"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..')); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
OUT = os.path.join(HERE, 'arkpm_layer.json')
import nba_xpm as X                                                                         # noqa: E402


def tt(d): d = np.asarray(d, float); return round(float(d.mean() / (d.std(ddof=1) / len(d) ** .5)), 2)


def pxpm():
    """pARKPM with its defensive side on D-ARKPM before the layer (live) and after it"""
    argv, sys.argv = sys.argv, sys.argv[:1]
    import nba_pxpm_research as R
    sys.argv = argv
    base = X.dboard; lay = lambda p: p['tdxpm'] if p.get('tdxpm') is not None else p['dxpm']
    PP = list(range(2014, 2026)); TP = [n for n in R.TEAMPAIRS if n in PP]; V = {}
    for k, f in (('before', base), ('layered', lay)):
        X.dboard = f; V[k] = {}
        for n in PP:
            hist = (X.pxpm_hist(n), X.shrink_prior(n)); g = R.S[n]['g']
            V[k][n] = {i: X.pxpm(dict(p), g, hist, n)['sxpm'] for i, p in R.S[n]['p'].items()}
    X.dboard = base; A, C = V['before'], V['layered']
    d = [R.rmse(R.pl_rows(C[n], n)) - R.rmse(R.pl_rows(A[n], n)) for n in PP]; Ta, Tc = ({n: R.team_rows(q[n], n) for n in TP} for q in (A, C))
    pool = lambda q, k: R.r2(sum((q[n] for n in k), [])); rng = np.random.default_rng(0); bk = [rng.choice(TP, len(TP)) for _ in range(2000)]
    r = {'player': [round(R.rmse(sum((R.pl_rows(q[n], n) for n in PP), [])), 4) for q in (A, C)], 't': tt(d), 'won': int(sum(x < 0 for x in d)), 'of': len(d),
         'team': [round(pool(q, TP), 4) for q in (Ta, Tc)], 'p': round(float(np.mean([pool(Tc, k) > pool(Ta, k) for k in bk])), 3),
         'pairsWon': sum(R.r2(Tc[n]) > R.r2(Ta[n]) for n in TP), 'pairs': len(TP)}
    r['pass'] = r['t'] <= -2 and r['p'] >= .9; return r


def awards():
    """the MVP and DPOY voter models on both numbers, a season left out"""
    import awards_nba as NB, awards_research as AR, awards_engine as E
    out = {}; real, keep = NB.xpm, NB.before; res = {}
    def before(s):
        q = {}
        for i, p in real(s).items():
            o, d, x = X.nolayer(p); q[i] = dict(p, toxpm=o, tdxpm=d, txpm=x, vorx=X.nolayer_vorx(p)) if x is not None else p
        return q
    for k, f in (('before', before), ('layered', real)):
        NB.xpm = f; NB.before = lambda r: (r.get('tdxpm', r.get('dxpm', 0)) or 0, r.get('txpm', r.get('xpm', 0)) or 0, r.get('vorx', 0) or 0); races = NB.seasons_data()
        for aw, cols, null in (('mvp', NB.MVP_COLS, ['rvorx']), ('dpoy', NB.DPOY_COLS, ['rdxpm'])):
            S = [s for s, _, _ in races[aw]]; rr = lambda cs: [([[r[c] for c in cs] for r in p], o) for _, p, o in races[aw]]
            res[k, aw] = E.loso(rr(cols), S, l2=AR.L2, depth=3); res[k, aw, 'null'] = E.loso(rr(null), S, l2=AR.L2, depth=3)
    NB.xpm, NB.before = real, keep
    for aw in ('mvp', 'dpoy'):
        q = {}
        for lab, key in (('model', ()), ('metric alone', ('null',))):
            a, c = res[('before', aw) + key], res[('layered', aw) + key]; pr = E.paired(c, a)
            q[lab] = {'before': AR.summarise(a), 'layered': AR.summarise(c), 'gain': pr['gain'], 't': pr['t'], 'wins': pr['wins'], 'n': len(a)}
        q['pass'] = q['model']['t'] >= 2; out[aw] = q
    return out


def level():
    """freely available players' ARKPM (24+, under 250 MP the season before), the last three finished seasons and all since 2013-14"""
    S = {y: {p['id']: p for p in json.load(open(os.path.join(X.OUT, f'{y}.json')))['players'] if not p.get('pr') and p.get('txpm') is not None} for y in range(2013, 2027)}; r = {}
    for k, f in (('before', lambda p: X.nolayer(p)[2]), ('layered', lambda p: p['txpm'])):
        by = {}
        for y in range(2014, 2027):
            q = [(f(p), p['mp']) for i, p in S[y].items() if (p.get('age') or 0) >= 24 and (S[y - 1].get(i) or {'mp': 0})['mp'] < 250 and p['mp']]
            by[y] = sum(a * b for a, b in q) / sum(b for _, b in q)
        r[k] = {'last3': round(np.mean([by[y] for y in (2024, 2025, 2026)]), 3), 'all': round(np.mean(list(by.values())), 3)}
    r['line'] = X.VORX_REP; r['keep'] = bool(abs(r['layered']['last3'] - X.VORX_REP) <= .3); return r


if __name__ == '__main__':
    J = json.load(open(OUT)) if os.path.exists(OUT) else {}
    for k in sys.argv[1:] or ('pxpm', 'awards', 'level'):
        J[k] = globals()[k](); print(k, json.dumps(J[k], indent=1), flush=True)
    json.dump(J, open(OUT, 'w'), indent=1)
