# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""The NHL exit hurdle on the live season-share grid (PREREG.md M10 shipping check) and its fit file.

    python3 scripts/research/sweep_nov19/methods/hurdle_nhl_grid.py [--write | --il]   # --write: data/nhl_exit_fit.json
                                                                                  # --il: its in-league column only

Partial seasons are simulated exactly as scripts/nhl_proj_research.py partial() (same noise model, draws and seed
rule); at each share f the hurdle (stay chance x bfull refit on stayers) is scored against bfull, leave one season out.
Needs the MoneyPuck summaries in scripts/.cache/nhl/mp (nhl_players.mp_file pulls them).
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, HERE)
import harness as H  # noqa: E402
import nhl_proj_research as R  # noqa: E402
from hurdle import logit_fit  # noqa: E402

OUT = os.environ.get('METHODS_OUT', os.path.join(HERE, 'out'))
FITF = os.path.join(ROOT, 'data', 'nhl_exit_fit.json')


def sim(rs, grps, fitd, HT, rng, f):
    G = grps == ['G']
    wts, K, gpw = fitd['wts'], fitd['KG'] if G else fitd['K'], fitd['goalsPerWin']
    ns = R.noise(rs, HT)
    C1 = np.array([[ns['hh'], ns['hw']], [ns['hw'], ns['ww']]])
    n = 1 if f == 1 else R.DRAWS
    A = {k: [] for k in ('S', 'age', 'pw', 'pm', 'r', 'lt', 'grp', 'share', 'stay', 'stay3', 'y', 'key')}
    for r in rs:
        cur = HT[r['S']].get(r['key'])
        if not cur:
            continue
        hist = [HT.get(r['S'] - j, {}).get(r['key']) for j in range(len(wts))]
        den0 = sum(w * h[1] for w, h in zip(wts, hist) if h)
        num0 = sum(w * h[1] * h[0] for w, h in zip(wts, hist) if h)
        pl = fitd['w'].get('gpl' if G else 'pl', 0) + (fitd['w'].get('pD', 0) if r['grp'] == 'D' else 0)
        h = cur[1] / 3600
        if f < 1:
            E = rng.multivariate_normal([0, 0], C1 * (1 / (h * f) - 1 / h), n)
            Z = rng.normal(0, R.TSD * math.sqrt((1 - f) / f), n)
        else:
            E, Z = np.zeros((1, 2)), np.zeros(1)
        tf = cur[1] * f
        raw0 = (num0 + pl * K) / (den0 + K)
        for (eh, ew), z in zip(E, Z):
            den = den0 - (1 - f) * cur[1]
            num = num0 - cur[1] * cur[0] + tf * (cur[0] + eh)
            hpm = r['hpm'] + (num + pl * K) / (den + K) - raw0
            toi82 = r['toi82'] * math.exp(z)
            pnum = r['pmnum'] - r['war'] + (r['wh'] + ew) * tf / 3600
            pden = r['pmden'] - r['toi'] + tf / 60
            A['S'].append(r['S']); A['age'].append(r['age']); A['grp'].append(r['grp'])
            A['pw'].append((hpm - r['repl']) * toi82 / 60 / gpw)
            A['pm'].append((pnum + R.KP * R.MU[r['grp']]) / (pden + R.KP) * toi82)
            A['r'].append(hpm - r['repl']); A['lt'].append(math.log1p(toi82 / 100))
            A['share'].append(r['share']); A['stay'].append(r['stay']); A['stay3'].append(r['stay3']); A['y'].append(r['y3']); A['key'].append(r['key'])
    return {k: np.array(v) if k in ('grp', 'key') else np.array(v, float) for k, v in A.items()}, n


def haz_x(A):
    a = A['age'] - R.A0
    return np.column_stack([np.ones(len(a)), A['pw'], a, a * a, A['lt'], A['share']])


def main():
    files = R.load()
    allr = R.rows(files, 2025)
    ix = lambda S, pid: files.get(S, {}).get('_ix', {}).get(pid)
    for r in allr:
        r['stay'] = float(any(ix(r['S'] + k, r['id']) for k in (1, 2, 3)))
        r['stay3'] = float(bool(ix(r['S'] + 3, r['id'])))
        r['share'] = ((ix(r['S'], r['id']) or {}).get('gp') or 0) / R.games(r['S'])
    fitd = json.load(open(os.path.join(ROOT, 'data', 'nhl_war_fit.json')))
    HT = R.h1_tables(fitd)
    rng = np.random.default_rng(20261119)
    out = {'A0': R.A0, 'form': 'bfull', 'haz': ['1', 'pw', 'age-27', '(age-27)^2', 'ln(1+TOI82/100)', 'share of team games'],
           'note': 'p3 = stay x X(bfull) . cc; stay = logistic(((x - mu) / sd) . b); il = the chance he plays in season S+3 (same inputs, b3)'}
    ok_all = True
    for part, grps in (('skaters', ['F', 'D']), ('goalies', ['G'])):
        rs = [r for r in allr if (r['grp'] == 'G') == (part == 'goalies') and r['n3'] and r['S'] <= 2023]
        grid = []
        for f in R.FS:
            A, n = sim(rs, grps, fitd, HT, rng, f)
            S, y = A['S'], A['y']
            Xb, Xl = R.X('bfull', A, grps), haz_x(A)
            base, hur, p3 = (np.zeros(len(y)) for _ in range(3))
            for s in sorted(set(S)):
                tr, te = S != s, S == s
                base[te] = Xb[te] @ np.linalg.lstsq(Xb[tr], y[tr], rcond=None)[0]
                trs = tr & (A['stay'] > 0)
                hur[te] = logit_fit(Xl[tr], A['stay'][tr])(Xl[te]) * (Xb[te] @ np.linalg.lstsq(Xb[trs], y[trs], rcond=None)[0])
                p3[te] = logit_fit(Xl[tr], A['stay3'][tr])(Xl[te])
            d = ((hur - y) ** 2 - (base - y) ** 2).reshape(-1, n).mean(1)
            S1 = S.reshape(-1, n)[:, 0]
            ps = H.paired(d, 0 * d, S1)
            sm = [d[S1 == s].mean() for s in sorted(set(S1))]
            o = np.argsort(p3)
            bins = np.array_split(o, 10)
            cal = max(abs(p3[b].mean() - A['stay3'][b].mean()) for b in bins)
            # the same check on outcomes drawn from the predictions (one draw a player-season, repeated across his
            # partial-season draws as the real outcome is): how far a calibrated column's worst tenth misses by chance
            first = np.arange(len(p3)) % n == 0
            nul, rn = [], np.random.default_rng(1215)    # its own draws, so the fit's simulation is unchanged
            for _ in range(1000):
                yy = np.repeat((rn.random(first.sum()) < p3[first]).astype(float), n)
                nul.append(max(abs(p3[b].mean() - yy[b].mean()) for b in bins))
            null95 = float(np.quantile(nul, .95))
            # full-sample coefficients for the live column
            def lcoef(yv):
                mu, sd = Xl.mean(0), Xl.std(0)
                sd[sd == 0] = 1; mu[0], sd[0] = 0, 1
                Z = (Xl - mu) / sd
                b = np.zeros(Z.shape[1])
                for _ in range(50):
                    p = 1 / (1 + np.exp(-Z @ b))
                    st = np.linalg.solve((Z * (p * (1 - p))[:, None]).T @ Z + 1e-3 * np.eye(len(b)), Z.T @ (yv - p) - 1e-3 * b)
                    b += st
                    if np.abs(st).max() < 1e-8:
                        break
                return {'mu': [round(float(v), 5) for v in mu], 'sd': [round(float(v), 5) for v in sd], 'b': [round(float(v), 5) for v in b]}
            st = A['stay'] > 0
            g = {'f': f, 'cc': [round(float(v), 5) for v in np.linalg.lstsq(Xb[st], y[st], rcond=None)[0]], 'stay': lcoef(A['stay']), 'il': lcoef(A['stay3']),
                 'rmse': [round(float(np.sqrt(((base - y) ** 2).mean())), 4), round(float(np.sqrt(((hur - y) ** 2).mean())), 4)],
                 't': round(ps['t'], 2), 'won': int(sum(v < 0 for v in sm)), 'seasons': len(sm), 'ilMaxBinErr': round(float(cal), 3), 'ilNull95': round(null95, 3)}
            grid.append(g)
            print(part, json.dumps({k: g[k] for k in ('f', 'rmse', 't', 'won', 'seasons', 'ilMaxBinErr', 'ilNull95')}), flush=True)
        passed = all(g['t'] <= -2 and g['won'] > g['seasons'] / 2 for g in grid)
        # in-league column: the worst tenth within 5 points, or (Dec 15 2026) within what a calibrated column misses by
        # in a sample this size (95th percentile of the drawn check): 1,128 goalie-seasons put a calibrated column's
        # worst tenth 7 points off on average, so the 5-point line kept every goalie blank on sample size alone
        il_ok = all(g['ilMaxBinErr'] <= max(.05, g['ilNull95']) for g in grid)
        out[part] = {'grps': grps, 'grid': grid, 'kept': bool(passed), 'il': bool(il_ok), 'n': len(rs)}
        ok_all &= passed
        print(part, 'hurdle kept' if passed else 'hurdle NOT kept', '| in-league column', 'kept' if il_ok else 'not kept', flush=True)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, 'hurdle_nhl_grid.json'), 'w'), indent=1)
    if '--write' in sys.argv:
        json.dump(out, open(FITF, 'w'), separators=(',', ':'))
        print('wrote', FITF)
    elif '--il' in sys.argv:
        # the in-league column only: its coefficients, check and gate from this run; the p3 hurdle (cc, stay, kept)
        # keeps the run it shipped on
        cur = json.load(open(FITF))
        for part in ('skaters', 'goalies'):
            for g0, g1 in zip(cur[part]['grid'], out[part]['grid']):
                assert g0['f'] == g1['f']
                g0.update({k: g1[k] for k in ('il', 'ilMaxBinErr', 'ilNull95')})
            cur[part]['il'] = out[part]['il']
        json.dump(cur, open(FITF, 'w'), separators=(',', ':'))
        print('wrote the in-league column to', FITF)


if __name__ == '__main__':
    main()
