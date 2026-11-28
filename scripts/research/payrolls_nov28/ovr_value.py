# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR in payroll efficiency (Nov 28 2026, Noah: "retest OVR in other models/metrics/sections"). The same walk-forward test as
test.py (win% in s+1 from win% s and payroll s+1, first 4 seasons fit only), with the s+1 roster's value in s read from OVR's
rate instead of the descriptive value:
  valueO    base + the s+1 roster's OVR value in s (NBA (z - replacement) x minutes / 48, NHL z x TOI / 60; z = scripts/ovr.py zof)
  surplusO  base + that value at the league's $ a unit of it, less pay above the minimum, over the cap
against the live surplus form (descriptive value) and base. NBA and NHL (the leagues with past OVR rates).
python3 scripts/research/payrolls_nov28/ovr_value.py -> research/payroll_efficiency.json 'ovr'"""
import gzip, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import test as T0
import ovr as OV

OUT = os.path.join(ROOT, 'research', 'payroll_efficiency.json')


def omap(lg):
    fit = json.load(open(os.path.join(ROOT, 'data', 'ovr_fit.json'))); par = fit['par']; K = fit['anchors']; V = {}
    if lg == 'nba':
        F = OV.nba_files()
        for s in F:
            for r in OV.nba_rows(s, F):
                z = OV.zof(par['nba'], r)
                if z is not None: V[(s, str(r['id']))] = (z - K['nba']['r']) * r['n'] / 48
    else:
        F = OV.nhl_files()
        for s in F:
            for r in OV.nhl_rows(s, F):
                z = OV.zof(par['nhl'][r['grp']], r)
                if z is not None: V[(s, str(r['id']))] = z * r['n'] / 60
    return V


def run(lg):
    P = json.load(gzip.open(os.path.join(HERE, f'panel_{lg}.json.gz')))
    T, rate = T0.team_seasons(P); V = defaultdict(float)
    for t in T.values():
        for q in t['pl']: V[(t['s'], q['id'])] += q['v'] or 0
    O = omap(lg)
    rateO = {}
    for s in {k[0] for k in T}:
        a = sum(t['above'] for t in T.values() if t['s'] == s)
        v = sum(max(O.get((s, str(q['id'])), 0.0), 0.0) for t in T.values() if t['s'] == s for q in t['pl'])
        rateO[s] = a / v if v > 0 else None
    rows = []
    for (s, tm), n in T.items():
        p = T.get((s - 1, tm))
        if not p or rate.get(s - 1) is None or not rateO.get(s - 1): continue
        mn = n['mn']
        ret_v = sum(V.get((s - 1, q['id']), 0.0) for q in n['pl'])
        ret_o = sum(O.get((s - 1, str(q['id'])), 0.0) for q in n['pl'])
        ret_a = sum(max((q['pay'] if q['pay'] is not None else mn) - mn, 0) for q in n['pl'])
        rows.append({'s': s, 'y': n['wp'], 'wp0': p['wp'], 'pay1': n['pay'] / n['cap'],
                     'surp': (rate[s - 1] * ret_v - ret_a) / n['cap'], 'surpO': (rateO[s - 1] * ret_o - ret_a) / n['cap'],
                     'retv': ret_v / n['cap'] * rate[s - 1], 'retO': ret_o / n['cap'] * rateO[s - 1]})
    forms = {'base': lambda r: [1, r['wp0'], r['pay1']], 'surplus': lambda r: [1, r['wp0'], r['pay1'], r['surp']],
             'value': lambda r: [1, r['wp0'], r['pay1'], r['retv']], 'surplusO': lambda r: [1, r['wp0'], r['pay1'], r['surpO']], 'valueO': lambda r: [1, r['wp0'], r['pay1'], r['retO']]}
    ys = sorted({r['s'] for r in rows}); test_years = ys[4:]
    err = defaultdict(list); by = defaultdict(dict)
    for y in test_years:
        tr = [r for r in rows if r['s'] < y]; te = [r for r in rows if r['s'] == y]
        for k, f in forms.items():
            w = T0.ols([f(r) for r in tr], [r['y'] for r in tr]); e = [abs(r['y'] - T0.pred(w, f(r))) for r in te]
            err[k] += e; by[k][y] = sum(e) / len(e)
    res = {'n': len(err['base']), 'years': f'{test_years[0]}-{test_years[-1]}', 'mae': {k: round(sum(v) / len(v), 4) for k, v in err.items()}}
    for k, b in (('surplusO', 'base'), ('valueO', 'base'), ('surplusO', 'surplus'), ('valueO', 'value'), ('valueO', 'surplus')):
        d = [a - c for a, c in zip(err[k], err[b])]; won = sum(1 for y in test_years if by[k][y] < by[b][y])
        res[f'{k}_vs_{b}'] = {'t': round(T0.tstat(d), 2), 'won': f'{won}/{len(test_years)}', 'pass': T0.tstat(d) <= -2 and won * 2 > len(test_years)}
    return res


if __name__ == '__main__':
    A = json.load(open(OUT)); A.setdefault('ovr', {})
    for lg in sys.argv[1:] or ['nba', 'nhl']:
        A['ovr'][lg] = run(lg); print(lg, json.dumps(A['ovr'][lg]), flush=True)
    json.dump(A, open(OUT, 'w'), indent=1)
