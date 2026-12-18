#!/usr/bin/env python3
"""ARKMETRICS NFL (Dec 17 2026), D1, P1 and P2 of prereg.md, on the Nov 24 audit's harness and board replays.
    D1  ARKV a 60 snaps over the average regular against rXP/60: held-out describe (weeks 1-9 -> weeks 10+ team points)
    P1  pXP/60 by component: the shipped form on the AV part and on the ARKV part, then .6 / .4
    P2  pXP/60 season weights by group
Needs: python3 scripts/nfl_xv.py --prep; scripts/research/metric_audit_nov24/nfl/prep.py and sv_prep.py (scripts/.cache/nfl).
    python3 scripts/research/arkmetrics_dec17/nfl/test_rate.py   -> results_rate.json"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'metric_audit_nov24', 'nfl'))
import audit as A  # noqa: E402  (loads the caches)
RR, R, core = A.RR, A.R, A.core
PPW, VALUE, YS, HIST = A.PPW, A.VALUE, A.YS, A.HIST
QUAL = .4


def tstat(d, w=None):
    d = np.array(d, float)
    if w is None:
        return float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
    w = np.array(w, float); m = (w * d).sum() / w.sum()
    se = math.sqrt((w * w * (d - m) ** 2).sum()) / w.sum()
    return float(m / se)


# ------------------------------------------------------------------ D1
def with_parts(U, teams=None):
    """adds xvr (ARKV over the average regular) and avr (AV WAR over it); the *_q twins only on rows qualified in the capture"""
    for pid, t, sh, m, g, sub, sn in U:
        if g == 'ST':
            continue
        avg = VALUE.get(sub, 0) * sh
        m['avr'] = m['avwar'] - avg
        if 'xv' in m:
            m['xvr'] = m['xv'] - avg
        if teams is not None:
            tg = teams.get(t.split('|')[0], {}).get('g') or 0
            if tg and sh * 17 / tg >= QUAL:
                m['rxp_q'] = m['rxp']; m['avr_q'] = m['avr']
                if 'xv' in m:
                    m['xvr_q'] = m['xvr']; m['xv_q'] = m['xv']
                m['board_q'] = m['board']
    return U


def d1():
    U_full, U_h1, EXPO2, T2 = {}, {}, {}, {}
    for y in YS:
        U_full[y] = with_parts(A.units(y, 'full', (y,)), A.C[(y, 'full')]['teams'])
        U_h1[y] = with_parts(A.units(y, 'h1', (y,)), A.C[(y, 'h1')]['teams'])
        e_full = defaultdict(float); e_h1 = defaultdict(float)
        for pid, t, sh, *_ in U_full[y]: e_full[(pid, t)] += sh
        for pid, t, sh, *_ in U_h1[y]: e_h1[(pid, t)] += sh
        EXPO2[y] = {k: max(0.0, v - e_h1.get(k, 0.0)) for k, v in e_full.items()}
        tf, th = A.C[(y, 'full')]['teams'], A.C[(y, 'h1')]['teams']
        T2[y] = {t: {'g': tf[t]['g'] - th.get(t, {}).get('g', 0), 'pf': tf[t]['pf'] - th.get(t, {}).get('pf', 0), 'pa': tf[t]['pa'] - th.get(t, {}).get('pa', 0)} for t in tf}
    DF = {y: (lambda m, y=y: A.season_D(U_full[y], A.C[(y, 'full')]['teams'], m)) for y in YS}
    DH = {y: (lambda m, y=y: A.season_D(U_h1[y], T2[y], m, EXPO2[y])) for y in YS}
    out, E = {}, {}
    for mt in ('rxp', 'xvr', 'avr', 'xv', 'board', 'rxp_q', 'xvr_q', 'avr_q', 'xv_q', 'board_q'):
        d, e = A.describe(mt, DF, DH)
        out[mt] = {'R2': d['R2'], 'heldR2': d['heldR2'], 'ci': d['heldCorr2ci']}; E[mt] = e
        print('D1', mt, out[mt], flush=True)

    def paired(new, old):
        d = [a - b for y in YS for a, b in zip(E[new][y], E[old][y])]
        return {'t': round(tstat(d), 2), 'better': sum(1 for y in YS if sum(E[new][y]) < sum(E[old][y])), 'of': len(YS), 'n': len(d)}
    out['xvr_q vs rxp_q'] = paired('xvr_q', 'rxp_q'); out['xvr vs rxp'] = paired('xvr', 'rxp')
    out['xvr_q vs avr_q'] = paired('xvr_q', 'avr_q')
    return out


# ------------------------------------------------------------------ component rate rows
def comp_rows(y):
    """{pfr: row} for the AV part and the ARKV part of season y's rate (ARKV on weights fit without y; no ARKV = the AV part)"""
    acc = {}
    for pid, t, sh, m, g, sub, sn in A.units(y, 'full', (y,)):
        if g == 'ST':
            continue
        pfr = pid.split('|')[0]
        a = acc.setdefault(pfr, {'av': 0.0, 'xv': 0.0, 'sn': 0.0, 'shr': 0.0, 'gs': defaultdict(float), 'ss': defaultdict(float)})
        avg = VALUE.get(sub, 0) * sh
        a['av'] += (m['avwar'] - avg) * PPW; a['xv'] += (m.get('xv', m['avwar']) - avg) * PPW
        a['sn'] += sn; a['gs'][g] += sn + .01; a['ss'][sub] += sn + .01; a['shr'] += sh
    av, xv = {}, {}
    for pfr, a in acc.items():
        if a['sn'] <= 0:
            continue
        g = max(a['gs'], key=a['gs'].get); sub = max(a['ss'], key=a['ss'].get)
        if g not in R.GROUPS:
            continue
        b = {'id': pfr, 'sub': sub, 'grp': g, 'sn': a['sn'], 'shr': a['shr']}
        av[pfr] = {**b, 'pts': a['av']}; xv[pfr] = {**b, 'pts': a['xv']}
    return av, xv


WTS = ((.7, .5), (.5, .25), (.9, .8), (.35, .1), (1.0, 1.0))


def fit_kw(D, ys, m, mq):
    """P2: per group, K and the season weights together on the training pairs"""
    by = defaultdict(list)
    for y, pid, t, sn in RR.pairs(D, ys):
        by[D[y][pid]['grp']].append((y, pid, t, sn))
    K, WT = {}, {}
    for g in R.GROUPS:
        best = None
        for w in WTS:
            for k in RR.KS:
                s = sum(sn * (RR.pred(D, y, pid, 'marcelM', {g: k}, m, None, None, wts=(1.0,) + w, mq=mq) - t) ** 2 for y, pid, t, sn in by[g])
                if best is None or s < best[0]:
                    best = (s, k, w)
        K[g], WT[g] = best[1], best[2]
    return K, WT


def p12():
    assert A.MK.load(), 'market files'
    DB = A.DB_
    DA, DX = {}, {}
    for y in HIST:
        DA[y], DX[y] = comp_rows(y)
    # the identity the candidate rests on: rXP = .6 AV part + .4 ARKV part
    chk = max(abs(DB[y][p]['pts'] - (.6 * DA[y][p]['pts'] + (.4 * DX[y][p]['pts'] if y >= 2018 else .4 * DA[y][p]['pts']))) for y in HIST for p in DB[y])
    print('identity max abs diff (points)', round(chk, 6), flush=True)
    T = HIST[:-1]
    rows = []      # (season, snaps next, err base, err P1, err P2, group)
    picks = {'P1': {}, 'P2': {}}
    for ty in T:
        tr = [y for y in T if y != ty]
        m, b, xb = RR.means(DB, tr); mq = RR.mslopes(DB, tr, m)
        K = RR.fit_k(DB, tr, 'marcelM', m, b, xb, mq=mq)
        ma, _, _ = RR.means(DA, tr); mqa = RR.mslopes(DA, tr, ma); Ka = RR.fit_k(DA, tr, 'marcelM', ma, None, None, mq=mqa)
        mx, _, _ = RR.means(DX, tr); mqx = RR.mslopes(DX, tr, mx); Kx = RR.fit_k(DX, tr, 'marcelM', mx, None, None, mq=mqx)
        K2, WT = fit_kw(DB, tr, m, mq)
        picks['P1'][ty] = {'Kav': Ka, 'Kxv': Kx}; picks['P2'][ty] = {'K': K2, 'w': WT}
        for y, pid, t, sn in RR.pairs(DB, [ty]):
            g = DB[y][pid]['grp']
            p0 = RR.pred(DB, y, pid, 'marcelM', K, m, b, xb, mq=mq)
            p1 = .6 * RR.pred(DA, y, pid, 'marcelM', Ka, ma, None, None, mq=mqa) + .4 * RR.pred(DX, y, pid, 'marcelM', Kx, mx, None, None, mq=mqx)
            p2 = RR.pred(DB, y, pid, 'marcelM', K2, m, None, None, wts=(1.0,) + WT[g], mq=mq)
            rows.append((ty, sn, (p0 - t) ** 2, (p1 - t) ** 2, (p2 - t) ** 2, g, DB[y][pid]['shr']))
        print('fold', ty, 'K', K, 'Kav', Ka, 'Kxv', Kx, 'W', WT, flush=True)
    w = np.array([r[1] for r in rows]); e0 = np.array([r[2] for r in rows]); e1 = np.array([r[3] for r in rows]); e2 = np.array([r[4] for r in rows])
    ssn = np.array([r[0] for r in rows]); grp = np.array([r[5] for r in rows]); q = np.array([r[6] for r in rows]) >= QUAL
    wm = lambda e, k=None: float((w * e)[k].sum() / w[k].sum()) if k is not None else float((w * e).sum() / w.sum())  # noqa: E731

    def summ(e):
        wins = sum(1 for y in T if wm(e, ssn == y) < wm(e0, ssn == y))
        return {'wmse': round(wm(e), 4), 'base': round(wm(e0), 4), 't': round(tstat(e - e0, w), 2), 'wins': wins, 'of': len(T),
                'wmseQual': round(wm(e, q), 4), 'baseQual': round(wm(e0, q), 4), 'tQual': round(tstat((e - e0)[q], w[q]), 2),
                'byGroup': {g: {'base': round(wm(e0, grp == g), 4), 'after': round(wm(e, grp == g), 4), 't': round(tstat((e - e0)[grp == g], w[grp == g]), 2)} for g in R.GROUPS},
                'bySeason': {str(y): [round(wm(e0, ssn == y), 4), round(wm(e, ssn == y), 4)] for y in T}}
    out = {'n': len(rows), 'identity': round(chk, 6), 'P1': summ(e1), 'P2': summ(e2),
           'picks': {k: {str(y): v for y, v in d.items()} for k, d in picks.items()}}
    # year-to-year reliability of each rate, players qualified in both seasons (2018 on: the ARKV seasons)
    rel = {}
    for name, D in (('rXP/60', DB), ('ARKV rate', DX), ('AV rate', DA)):
        xs, ys_, ws, byg = [], [], [], defaultdict(lambda: ([], [], []))
        for y in range(2018, 2025):
            for pid, r in D[y].items():
                n = D[y + 1].get(pid)
                if n and n['grp'] == r['grp'] and r['shr'] >= QUAL and n['shr'] >= QUAL:
                    xs.append(R.rate(r)); ys_.append(R.rate(n)); ws.append(1.0)
                    for k, v in zip(byg[r['grp']], (R.rate(r), R.rate(n), 1.0)): k.append(v)
        rel[name] = {'r': round(core.wcorr(xs, ys_, ws), 3), 'n': len(xs), 'byGroup': {g: round(core.wcorr(*byg[g]), 3) for g in R.GROUPS if len(byg[g][0]) > 20}}
    out['reliability'] = rel
    return out


if __name__ == '__main__':
    res = {'D1': d1()}
    res.update(p12())
    json.dump(res, open(os.path.join(HERE, 'results_rate.json'), 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('P1', 'P2', 'reliability')}, indent=1)[:3000])
