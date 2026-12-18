#!/usr/bin/env python3
"""P1's guard (prereg.md): the audit's predict team (season n rate x n+1 snaps -> n+1 margin, slope fit without the pair,
2018-24) for the shipped pXP/60 and for pXP/60 by component. ARKV in every row is on weights fit without n and n+1; the
K, means and market slopes of each arm are fit without the target pair.
    python3 scripts/research/arkmetrics_dec17/nfl/test_p1_guard.py   -> results_p1_guard.json"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_rate as TR  # noqa: E402
A, RR, R = TR.A, TR.RR, TR.R
PPW, VALUE, HIST = A.PPW, A.VALUE, A.HIST


def comp(U):
    from collections import defaultdict
    acc = {}
    for pid, t, sh, m, g, sub, sn in U:
        if g == 'ST': continue
        pfr = pid.split('|')[0]
        a = acc.setdefault(pfr, {'av': 0.0, 'xv': 0.0, 'sn': 0.0, 'shr': 0.0, 'gs': defaultdict(float), 'ss': defaultdict(float)})
        avg = VALUE.get(sub, 0) * sh
        a['av'] += (m['avwar'] - avg) * PPW; a['xv'] += (m.get('xv', m['avwar']) - avg) * PPW
        a['sn'] += sn; a['gs'][g] += sn + .01; a['ss'][sub] += sn + .01; a['shr'] += sh
    av, xv = {}, {}
    for pfr, a in acc.items():
        if a['sn'] <= 0: continue
        g = max(a['gs'], key=a['gs'].get); sub = max(a['ss'], key=a['ss'].get)
        if g not in R.GROUPS: continue
        b = {'id': pfr, 'sub': sub, 'grp': g, 'sn': a['sn'], 'shr': a['shr']}
        av[pfr] = {**b, 'pts': a['av']}; xv[pfr] = {**b, 'pts': a['xv']}
    return av, xv


def main():
    assert A.MK.load()
    DA, DX = {}, {}
    for y in HIST:
        DA[y], DX[y] = TR.comp_rows(y)
    P = {}
    for n in A.PAIRS:
        ex = (n, n + 1)
        Un, U1 = A.units(n, 'full', ex), A.units(n + 1, 'full', ex)
        px, Dy = A.pxp_of(n, 'full', ex, n); A.add_pxp(Un, px, Dy)
        tr = [y for y in HIST[:-1] if y != n]
        par = []
        for D in (DA, DX):
            m, _, _ = RR.means(D, tr); mq = RR.mslopes(D, tr, m); par.append((RR.fit_k(D, tr, 'marcelM', m, None, None, mq=mq), m, mq))
        Da, Dx = {}, {}
        for s in (n - 2, n - 1, n):
            if s >= 2016: Da[s], Dx[s] = comp(A.units(s, 'full', ex))
        for pid, t, sh, m, g, sub, sn in Un:
            if g == 'ST': continue
            pfr = pid.split('|')[0]; r = Dy.get(pfr)
            if r is None or pfr not in px or g != r['grp'] or pfr not in Da[n]: continue
            v = .6 * RR.pred(Da, n, pfr, 'marcelM', par[0][0], par[0][1], None, None, mq=par[0][2]) + .4 * RR.pred(Dx, n, pfr, 'marcelM', par[1][0], par[1][1], None, None, mq=par[1][2])
            m['pxpC'] = v / 60 * sn / PPW
        P[n] = ((lambda mt, U=Un, n=n: A.season_D(U, A.C[(n, 'full')]['teams'], mt)), (lambda mt, U=U1, n=n: A.season_D(U, A.C[(n + 1, 'full')]['teams'], mt)))
        print('pair', n, flush=True)
    p0, e0, _ = A.predict('pxp', P); p1, e1, _ = A.predict('pxpC', P)
    d = [a - b for k in A.PAIRS for a, b in zip(e1[k], e0[k])]
    res = {'base': p0, 'byComponent': p1, 't': round(TR.tstat(d), 2), 'better': sum(1 for k in A.PAIRS if sum(e1[k]) < sum(e0[k])), 'of': len(A.PAIRS)}
    print(json.dumps(res, indent=1))
    json.dump(res, open(os.path.join(HERE, 'results_p1_guard.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
