#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""OVR as an input to the pro team builder verdicts (Nov 28 2026, Noah: "see if we can use overall in verdicts for team builder").

The live verdict reads the priced projection (three seasons' value = c0 + c1 v + c2 cost, by age group, walk-forward) against
the replacement line at his position (replace.py, the live line per league). The variant adds his OVR rate z at the end of
season s (scripts/ovr.py zof on that season's file: NBA pARKPM form, NHL pWAR on a full season by F / D / G) and a flag for
players with no rate. Scored the same way: right call (projection >= line, against what three seasons returned) on every
held-out season, paired t on the right-call indicator, seasons won. NFL has no past pXP/60 files before 2023, so no verdict row
(s + 3 <= 2025) has a rate: not run.

    python3 scripts/research/pro_builder_nov28/ovr_input.py -> research/pro_builder_replace.json 'ovrInput'"""
import json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import replace as RP
from replace import ols, pred, tstat, BINS
import ovr as OV


def zmap(lg):
    fit = json.load(open(os.path.join(ROOT, 'data', 'ovr_fit.json'))); par = fit['par']; K = fit['anchors']
    Z = {}
    if lg == 'nba':
        F = OV.nba_files()
        for s in F:
            for r in OV.nba_rows(s, F): Z[(s, str(r['id']))] = OV.zof(par['nba'], r)
    else:
        F = OV.nhl_files()
        for s in F:
            for r in OV.nhl_rows(s, F):
                Z[(s, str(r['id']))] = OV.zof(par['nhl'][r['grp']], r) * K['nhl']['toi'][r['grp']] / 60
    return Z


def run(lg, line):
    RP.LINE = line
    rows, last = RP.rows_of(lg)
    Z = zmap(lg)
    for r in rows:
        z = Z.get((r['s'], str(r['id'])))
        r['z'], r['hz'] = (z, 1.0) if z is not None else (0.0, 0.0)
    years = sorted({r['s'] for r in rows}); first = years[5]
    LT, PT = RP.lines(rows)
    H = {'base': [], 'ovr': [], 'swap': []}; by = defaultdict(lambda: defaultdict(list))
    forms = {'base': lambda r: [1, r['v'], r['c']], 'ovr': lambda r: [1, r['v'], r['c'], r['z'], r['hz']],
             'swap': lambda r: [1, r['z'], r['c'], r['hz']]}
    for y in years:
        if y < first: continue
        tr = [r for r in rows if r['s'] + 3 <= y]; te = [r for r in rows if r['s'] == y]
        if not te or len(tr) < 200: continue
        L, Lp = RP.lines(tr)
        for m, xp in forms.items():
            wf = ols([xp(r) for r in tr], [r['sum3'] for r in tr])
            W = {b: (ols([xp(r) for r in tr if r['b'] == b], [r['sum3'] for r in tr if r['b'] == b])
                     if sum(1 for r in tr if r['b'] == b) > 40 else wf) for b in range(len(BINS))}
            for r in te:
                truth = r['sum3'] >= pred(LT.get(r['pos'], PT), [1, r['c']])
                h = 1.0 if (pred(W[r['b']], xp(r)) - pred(L.get(r['pos'], Lp), [1, r['c']]) >= 0) == truth else 0.0
                H[m].append(h); by[y][m].append(h)
    res = {'line': line, 'n': len(H['base']), 'years': f'{min(by)}-{max(by)}', 'acc': {m: round(sum(h) / len(h), 4) for m, h in H.items()}}
    for m in ('ovr', 'swap'):      # ovr: OVR beside this season's value; swap: OVR in place of it
        d = [a - b for a, b in zip(H[m], H['base'])]
        won = sum(1 for y in by if sum(by[y][m]) > sum(by[y]['base'])); lost = sum(1 for y in by if sum(by[y][m]) < sum(by[y]['base']))
        res[m] = {'t': round(tstat(d), 2), 'won': won, 'lost': lost, 'of': len(by), 'pass': tstat(d) >= 2 and won * 2 > len(by)}
    res['pass'] = res['ovr']['pass'] or res['swap']['pass']
    return res


if __name__ == '__main__':
    OUT = RP.OUT; A = json.load(open(OUT)); A.setdefault('ovrInput', {})
    for lg in sys.argv[1:] or ['nba', 'nhl']:
        A['ovrInput'][lg] = run(lg, A[lg]['line'])
        print(lg, A['ovrInput'][lg], flush=True)
    json.dump(A, open(OUT, 'w'), indent=1)
