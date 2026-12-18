#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""NBA D-ARKPM round 2 (Nov 30 2026): can the defensive half lead D-DPM and D-BPM by more?

Test (as scripts/nba_side_research.py): season-n D-ARKPM x share of season-(n+1) team minutes x 5 against the team's
season-(n+1) defense, nine pairs. Every candidate changes the box blend and is then team-adjusted again, so the
same-season fit stays whole. Leave one pair out: parameters are picked on the other eight, the held-out pair is scored,
predictions pooled. Pass: P(better than live D-ARKPM) >= .9 over 2,000 resamples of the pairs and more pairs won than lost.
  A  box terms: the blend plus b x (steal %, block %, defensive rebound %, fouls, on-court plus-minus, on-off, centre
     share), each centred on the team, b by ridge on next season's team defense
  B  minutes shrink of every row's defensive blend toward the low-minute mean (k minutes)
  C  the team adjustment handed out by minutes a game to the power g instead of evenly
  D  blend weight on D-DPM by minutes (w for regulars, BPM-heavier or lighter below 1,000 minutes)
-> scripts/research/dxpm_nov30/round2.json   python3 scripts/research/dxpm_nov30/round2.py [/mnt/project-files]"""
import json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_pxpm_research as R
PF = '/mnt/project-files'
num = lambda s: pd.to_numeric(s.astype(str).str.replace('+', '', regex=False), errors='coerce')
SD = os.environ.get('SIDE', 'd')
T = R.T.copy(); T['d'] = num(T.def_rtg); T['o'] = num(T.off_rtg); LG = T.groupby('year')[['o', 'd']].mean()
DEF = {(r.year, r.tm): (r.o - LG.o[r.year] if SD == 'o' else LG.d[r.year] - r.d) for r in T.itertuples()}
FE = {'d': ['stl_pct', 'blk_pct', 'drb_pct', 'pf_per_poss', 'plus_minus_on', 'plus_minus_net', 'pct_5'],
      'o': ['ast_pct', 'usg_pct', 'ts_pct', 'orb_pct', 'tov_pct', 'fg3a_per_fga_pct', 'fta_per_fga_pct', 'plus_minus_on', 'plus_minus_net']}[SD]
KEY, TKEY, DK, BK = SD + 'xpm', 't' + SD + 'xpm', SD + 'dpm', SD + 'bpm'
A = pd.read_csv(f'{PF}/cbb/xpm/players.csv', low_memory=False, usecols=lambda c: c in ['year', 'pid', 'tm', 'mp', 'games', 'pct_5'] + FE)
for c in FE + ['mp', 'games']: A[c] = num(A[c])
A['pct_5'] = A.pct_5.fillna(0)
tot = A[A.tm.astype(str).str.match(r'^\dTM$|^TOT$')]; one = A[~A.pid.isin(tot.pid) | True]
FT = {}
for r in pd.concat([A[~A.tm.astype(str).str.match(r'^\dTM$|^TOT$')], tot]).itertuples():      # the season-total row wins
    FT[(r.year, r.pid)] = r
ST = {}                                                                                        # (year, pid) -> [(tm, mp)]
for r in R.P.itertuples(): ST.setdefault((r.year, r.pid), []).append((r.tm, r.mp))
YEARS = range(2011, 2026)


def base(n): return {pid: p[KEY] for pid, p in R.S[n]['p'].items() if p.get(KEY) is not None}


def adjust(vals, n, g=0.0):
    """team adjustment on the defensive side: every stint's team moves so its minutes-weighted value x 5 is its defense;
    g > 0 hands the move out by minutes a game ** g (mean 1 over the team's minutes)"""
    mp, sm, wsum = {}, {}, {}
    mpg = {pid: R.S[n]['p'][pid]['mp'] / max(R.S[n]['p'][pid].get('g') or 1, 1) for pid in vals}
    for pid, v in vals.items():
        for t, m in ST.get((n, pid), []):
            mp[t] = mp.get(t, 0) + m; sm[t] = sm.get(t, 0) + m * v; wsum[t] = wsum.get(t, 0) + m * mpg[pid] ** g
    adj = {t: DEF[(n, t)] / 5 - sm[t] / mp[t] for t in mp if (n, t) in DEF and mp[t]}
    out = {}
    for pid, v in vals.items():
        st = [(adj[t] * (mpg[pid] ** g) / (wsum[t] / mp[t]), m) for t, m in ST.get((n, pid), []) if t in adj and m]
        w = sum(m for _, m in st); out[pid] = v + (sum(a * m for a, m in st) / w if w else 0.0)
    return out


def rows(vals, n):
    fill = np.mean([v for pid, v in vals.items() if R.S[n]['p'][pid]['mp'] < 500]); q = {}
    for r in R.P[R.P.year == n + 1].itertuples():
        q[r.tm] = q.get(r.tm, 0.0) + vals.get(r.pid, fill) * 5 * r.mp / R.TMP[(n + 1, r.tm)]
    return [(q[t], DEF[(n + 1, t)]) for t in sorted(q) if (n + 1, t) in DEF]


def zfeat(n):
    """feature columns (z over the season, minutes-weighted), missing = 0"""
    ids = list(base(n)); mp = np.array([R.S[n]['p'][i]['mp'] for i in ids], float); out = {}
    for c in FE:
        x = np.array([getattr(FT.get((n, i)), c, np.nan) if (n, i) in FT else np.nan for i in ids], float)
        ok = ~np.isnan(x); mu = np.average(x[ok], weights=mp[ok]); sd = np.sqrt(np.average((x[ok] - mu) ** 2, weights=mp[ok]))
        z = np.where(ok, (x - mu) / sd, 0.0)
        z = z * mp / (mp + 250)                                  # a 30-minute rate says little
        out[c] = dict(zip(ids, z.tolist()))
    return out


def score(Q, pk):
    return np.array([R.r2(sum((Q[n] for n in p), [])) for p in pk])


def verdict(Q, B, pk):
    a, b = score(Q, pk), score(B, pk)
    return {'team': round(R.r2(sum(Q.values(), [])), 4), 'live': round(R.r2(sum(B.values(), [])), 4), 'p_better': round(float((a > b).mean()), 3),
            'pairsBetter': int(sum(R.r2(Q[n]) > R.r2(B[n]) for n in R.TEAMPAIRS)), 'of': len(R.TEAMPAIRS)}


def main():
    rng = np.random.default_rng(0); pk = [rng.choice(R.TEAMPAIRS, len(R.TEAMPAIRS)) for _ in range(2000)]
    B0 = {n: base(n) for n in R.TEAMPAIRS}; LIVE = {n: rows(adjust(B0[n], n), n) for n in R.TEAMPAIRS}
    site = {n: rows({pid: p[TKEY] for pid, p in R.S[n]['p'].items() if p.get(TKEY) is not None}, n) for n in R.TEAMPAIRS}
    res = {'side': SD, 'pairs': R.TEAMPAIRS, 'live': round(R.r2(sum(LIVE.values(), [])), 4), 'siteFile': round(R.r2(sum(site.values(), [])), 4)}
    print('live rebuilt', res['live'], 'site file', res['siteFile'], flush=True)
    # A: box terms. value = adjust(b) + sum_j beta_j x adjust-centred z_j  (the adjustment is linear)
    Z = {n: zfeat(n) for n in R.TEAMPAIRS}
    X = {}
    for n in R.TEAMPAIRS:
        cols = [LIVE[n]]
        for c in FE:
            zc = adjust(Z[n][c], n); z0 = adjust({k: 0.0 for k in zc}, n)
            cols.append(rows({k: zc[k] - z0[k] for k in zc}, n))
        X[n] = (np.array([[c[i][0] for c in cols] for i in range(len(LIVE[n]))]), np.array([r[1] for r in LIVE[n]]))
    def fit(tr, lam, use):
        x = np.vstack([X[n][0][:, [0] + [j + 1 for j in use]] for n in tr]); y = np.concatenate([X[n][1] for n in tr])
        P_ = np.eye(x.shape[1]) * lam; P_[0, 0] = 0
        return np.linalg.solve(x.T @ x + P_, x.T @ y)
    res['A'] = {}
    def loo(use, lams=(0, 30, 100, 300, 1000)):
        Q, picks = {}, {}
        for h in R.TEAMPAIRS:
            tr = [n for n in R.TEAMPAIRS if n != h]
            def inner(lam):                                    # leave one of the eight out to pick the ridge
                q = []
                for v in tr:
                    b = fit([n for n in tr if n != v], lam, use); q += list(zip(X[v][0][:, [0] + [j + 1 for j in use]] @ b, X[v][1]))
                return R.r2(q)
            lam = max(lams, key=inner); b = fit(tr, lam, use); picks[h] = [lam] + [round(float(v / b[0]), 3) for v in b[1:]]
            Q[h] = list(zip((X[h][0][:, [0] + [j + 1 for j in use]] @ b).tolist(), X[h][1].tolist()))
        return Q, picks
    Q, picks = loo(list(range(len(FE)))); res['A']['all'] = {**verdict(Q, LIVE, pk), 'picks': picks, 'terms': FE}
    print('A all', {k: v for k, v in res['A']['all'].items() if k != 'picks'}, flush=True)
    for j, c in enumerate(FE):
        Q, picks = loo([j]); res['A'][c] = {**verdict(Q, LIVE, pk), 'beta': round(float(np.mean([p[1] for p in picks.values()])), 3)}
        print('A', c, res['A'][c], flush=True)
    # B: minutes shrink of the whole defensive blend
    def shrunk(n, k):
        b = B0[n]; P_ = R.S[n]['p']; mu = np.mean([v for pid, v in b.items() if P_[pid]['mp'] < 500])
        return {pid: (P_[pid]['mp'] * v + k * mu) / (P_[pid]['mp'] + k) for pid, v in b.items()}
    def grid(name, make, pars):
        G = {p: {n: rows(make(n, p), n) for n in R.TEAMPAIRS} for p in pars}; Q, picks = {}, {}
        for h in R.TEAMPAIRS:
            best = max(pars, key=lambda p: R.r2(sum((G[p][n] for n in R.TEAMPAIRS if n != h), []))); picks[h] = best; Q[h] = G[best][h]
        res[name] = {**verdict(Q, LIVE, pk), 'picks': picks, 'grid': {str(p): round(R.r2(sum(G[p].values(), [])), 4) for p in pars}}
        print(name, res[name], flush=True)
    grid('B', lambda n, k: adjust(shrunk(n, k), n), (0, 50, 100, 200, 400, 800))
    grid('C', lambda n, g: adjust(B0[n], n, g), (0, .25, .5, 1.0, -.5))
    def wblend(n, p):
        w, lo = p; P_ = R.S[n]['p']; out = {}
        for pid, v in B0[n].items():
            q = P_[pid]
            if q.get(DK) is None or q.get(BK) is None: out[pid] = v; continue
            ww = w if q['mp'] >= 1000 else lo
            out[pid] = ww * q[DK] + (1 - ww) * q[BK]
        return adjust(out, n)
    grid('D', wblend, [(w, lo) for w in (.3, .4, .5, .6, .7, .8, .9) for lo in (.3, .5, .7, .9)])
    json.dump(res, open(os.path.join(HERE, f'round2_{SD}.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
