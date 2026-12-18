#!/usr/bin/env python3
"""NHL ARKMETRICS audit (Dec 17 2026), the team half of prereg.md: R2 (season n rates x season n+1 ice time against
season n+1 goal differential a game, the Nov 24 harness), the skater guard for the passing forms, and R3 (the
descriptive WAR's offense and defense parts against goals for and against).

    python3 scripts/research/arkmetrics_dec17/nhl/team.py    # -> team.json (read by pack.py)

The board's pWAR and the new form are scored on calibration coefficients fit without the scored season's rows. Movers'
ice time by team is the club-stats split (warm.py). 2026-27 is never read."""
import gzip
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', '..', 'team_adj_nov24'))
import core
import score as SC
from score import P, D, H, FIT, LAST, BASE, SHIP

SEAS = list(range(P.FIRST, LAST + 1)); PAIRS = list(range(P.FIRST, LAST))
LO = 300 / 60
NEST = json.load(gzip.open(P.NESTED, 'rt'))
REPL, GPW = FIT['desc']['repl'], FIT['goalsPerWin']
PV = FIT['desc']['penValue']


def main():
    Dt = SC.Data()
    SK = {S: P.skaters(S) for S in range(P.FIRST - 1, LAST + 1)}
    GK = {S: P.goalies(S) for S in range(P.FIRST - 1, LAST + 1)}
    RES = {S: P.team_results(S) for S in SEAS}
    base = {}
    for S in SEAS:
        sk = [dict(r) for r in SK[S]]; gk = [dict(r) for r in GK[S]]
        parts = P.describe_split(S, sk, gk, PV[str(S)], SC.SPLIT[str(S)])
        gf, ga, gp = defaultdict(float), defaultdict(float), defaultdict(int)
        for g in D.games(S):
            if g['type'] != 2 or not g['final']:
                continue
            hs, as_ = g['hs'], g['as']
            if (g['per'] or 3) >= 5:            # a shootout winner's extra goal comes out
                if hs > as_: hs -= 1
                else: as_ -= 1
            gf[g['h']] += hs; ga[g['h']] += as_; gf[g['a']] += as_; ga[g['a']] += hs; gp[g['h']] += 1; gp[g['a']] += 1
        base[S] = {'parts': [(x['id'], x['tm'], x['toi'] / 3600) for x in parts],
                   'team': {t: (gd * n, n) for t, (gd, ppg, n) in RES[S].items()},
                   'grp': {r['id']: r['pos'] for r in sk + gk}, 'dr': {r['id']: r['dr'] for r in sk + gk},
                   'toi': {r['id']: r['toi'] for r in sk + gk},
                   'side': {t: (sum(x['do'] * x['toi'] / 3600 for x in parts if x['tm'] == t) / gp[t],
                                sum(x['dd'] * x['toi'] / 3600 for x in parts if x['tm'] == t) / gp[t], gf[t] / gp[t], ga[t] / gp[t]) for t in gp}}
    print('desc done', flush=True)

    def hpm(S):
        """raw ARKHPM through season S on the weights known then (the Nov 24 audit's pWAR row)"""
        fitd = dict(FIT, w=NEST[str(S)]['w']); wts = tuple(FIT['wts'])
        six = {Y: {r['id']: r for r in SK[Y]} for Y in range(S - len(wts) + 1, S + 1) if Y in SK}
        gix = {Y: {r['id']: r for r in GK[Y]} for Y in range(S - len(wts) + 1, S + 1) if Y in GK}
        out = {}
        for rows, idx in ((SK[S], six), (GK[S], gix)):
            v = {r['id']: P.rate(r, P.history(r['id'], idx, S + 1, wts), fitd)[0] for r in rows}
            tt = sum(r['toi'] for r in rows); mu = sum(v[r['id']] * r['toi'] for r in rows) / tt
            out.update({k: x - mu for k, x in v.items()})
        return out

    FIT_ROWS = {g: Dt.rows(g) for g in 'FDG'}

    def cal(forms):
        """{season: {pid: goals a 60 over average}} from the calibration forms, coefficients fit without that season"""
        V = {S: {} for S in SEAS}
        for g, cols in forms.items():
            S_, y, w, col, mk = SC.mats(FIT_ROWS[g]); X = mk(cols)
            for S in SEAS:
                c = H.wfit(X[S_ != S], y[S_ != S], w[S_ != S])
                for i, p in Dt.F[S].items():
                    if p['grp'] != g or not p['toi']:
                        continue
                    r = Dt.feat(g, S, i, p)
                    if r:
                        V[S][i] = float(c[0] + sum(a * r[k] for a, k in zip(c[1:], cols))) * GPW + REPL[g]
        return V

    def marcel_war(S):
        out = {}
        for g in 'FDG':
            for i, p in Dt.F[S].items():
                if p['grp'] == g and p['toi']:
                    out[i] = H.marcel(Dt.F, S, p, lambda x: x['war'], 1600.0, SC.MW, SC.CAL['mu'][g]) * GPW + REPL[g]
        return out

    M = {'WAR (descriptive)': {S: base[S]['dr'] for S in SEAS},
         'pWAR raw ARKHPM (nested weights)': {S: hpm(S) for S in SEAS},
         'pWAR (board, LOSO coefficients)': cal(BASE),
         'pWAR (new form, LOSO coefficients)': cal(dict(BASE, **SHIP)),
         'Marcel WAR': {S: marcel_war(S) for S in SEAS},
         'MoneyPuck game score a 60': {S: {i: x['gs'] for i, x in Dt.SX[S].items()} for S in SEAS}}
    print('metrics', flush=True)

    def Dn(S, val):
        b = base[S]
        return {'parts': b['parts'], 'val': val, 'team': b['team'], 'grp': b['grp']}

    def score(V):
        per = {}
        for n in PAIRS:
            vn = V[n]; nx = Dn(n + 1, V[n + 1]); expo = defaultdict(float)
            for pid, t, x in base[n]['parts']: expo[pid] += x
            gf, af = core.fillv(vn, expo, base[n]['grp'], LO)
            fill = {pid: gf.get(base[n + 1]['grp'].get(pid), af) for pid, t, x in nx['parts'] if pid not in vn}
            per[n] = [(x, y) for t, x, y, _ in core.centred(nx, n + 1, vn, fill)]
        return per

    rng = np.random.default_rng(0)
    BS = [rng.choice(PAIRS, len(PAIRS)) for _ in range(2000)]
    res, PER = {'asof': '2026-12-17', 'pairs': len(PAIRS), 'R2': {}}, {}
    for k, V in M.items():
        per = PER[k] = score(V)
        T = np.array([r for n in PAIRS for r in per[n]])
        bs = [core.r2(*zip(*[r for n in b for r in per[n]])) for b in BS]
        res['R2'][k] = {'predictTeam': round(core.r2(T[:, 0], T[:, 1]), 4), 'teamSeasons': int(len(T)),
                        'ci90': [round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)]}
        print(k, res['R2'][k], flush=True)

    def pairdiff(a, b):
        d = np.array([core.r2(*zip(*PER[a][n])) - core.r2(*zip(*PER[b][n])) for n in PAIRS])
        return {'t': round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2), 'pairsBetter': int((d > 0).sum()), 'pairs': len(d)}

    bk, nk = 'pWAR (board, LOSO coefficients)', 'pWAR (new form, LOSO coefficients)'
    res['guard'] = dict(pairdiff(nk, bk), before=res['R2'][bk]['predictTeam'], after=res['R2'][nk]['predictTeam'])
    res['guard']['ok'] = bool(res['guard']['after'] >= res['guard']['before'] - .005)
    res['boardVsRaw'] = dict(pairdiff(bk, 'pWAR raw ARKHPM (nested weights)'), before=res['R2']['pWAR raw ARKHPM (nested weights)']['predictTeam'], after=res['R2'][bk]['predictTeam'])
    res['boardVsMarcel'] = dict(pairdiff(bk, 'Marcel WAR'), before=res['R2']['Marcel WAR']['predictTeam'], after=res['R2'][bk]['predictTeam'])
    print('guard', res['guard'], 'board vs raw', res['boardVsRaw'], 'board vs Marcel', res['boardVsMarcel'], flush=True)
    # ---- R3: sides, same season, slope held out by season
    res['R3'] = {}
    for nm, j, sgn in (('offense (go) against goals for a game', 0, 1), ('defense (gd, goalies in it) against goals against a game', 1, -1)):
        rows = []
        for S in SEAS:
            v = list(base[S]['side'].values())
            mx = np.mean([a[j] for a in v]); my = np.mean([a[2 + j] for a in v])
            rows += [(S, a[j] - mx, sgn * (a[2 + j] - my)) for a in v]
        R = np.array(rows); sse = sst = 0.0
        for S in SEAS:
            o, a = R[R[:, 0] != S], R[R[:, 0] == S]
            b = float(np.dot(o[:, 1], o[:, 2]) / np.dot(o[:, 1], o[:, 1]))
            sse += float(((a[:, 2] - b * a[:, 1]) ** 2).sum()); sst += float((a[:, 2] ** 2).sum())
        res['R3'][nm] = {'describe': round(core.r2(R[:, 1], R[:, 2]), 4), 'describeHeld': round(1 - sse / sst, 4), 'teamSeasons': int(len(R))}
        print(nm, res['R3'][nm], flush=True)
    json.dump(res, open(os.path.join(HERE, 'team.json'), 'w'), indent=1)
    print('wrote team.json')


if __name__ == '__main__':
    main()
