#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKMETRICS audit, NBA (Dec 17 2026): T1-T4 of prereg.md on the pARKPM harness (scripts/nba_pxpm_research.py).

  T1  pARKPM with three-point luck taken out of the offensive read
  T2  pARKPM's defensive read with the opponents' three-point luck taken out of the team anchor
  T3  O-ARKPM's team adjustment handed out by usage (and, beside it, a share of the adjustment kept)
  T4  pARKPM interval: a spread by sample against one spread for everyone
Every setting is picked leaving one season pair out. No 2026-27 file is read (R.S stops at 2026).
  python3 scripts/research/arkmetrics_dec17/nba/tests.py [/mnt/project-files] -> t1_t4.json"""
import json, math, os, re, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_pxpm_research as R
import nba_xpm as X
PF = R.PF
num = lambda s: pd.to_numeric(s.astype(str).str.replace('+', '', regex=False), errors='coerce')
A = pd.read_csv(f'{PF}/cbb/xpm/players.csv', low_memory=False,
                usecols=['year', 'pid', 'tm', 'mp', 'fg3_per_poss', 'fg3a_per_poss', 'ft_pct', 'fta_per_poss', 'usg_pct'])
for c in A.columns[3:]: A[c] = num(A[c])
TOT = A.tm.astype(str).str.match(r'^\dTM$|^TOT$')
ST = A[~TOT]                                               # stints (one row a team)
T = R.T.copy(); T['o'], T['d'] = num(T.off_rtg), num(T.def_rtg); T['g'] = T.wins + T.losses
LG = T.groupby('year')[['o', 'd']].mean()
SIDE = {'o': {(r.year, r.tm): r.o - LG.o[r.year] for r in T.itertuples()}, 'd': {(r.year, r.tm): LG.d[r.year] - r.d for r in T.itertuples()}}
PAIRS, TP = R.PLPAIRS, R.TEAMPAIRS
YEARS = range(2010, 2027)


def tstat(d):
    d = np.asarray(d, float); s = d.std(ddof=1)
    return float(d.mean() / (s / len(d) ** .5)) if s > 0 else 0.0


def wrmse(rows):
    a = np.array(rows, float); return float((np.sum(a[:, 2] * (a[:, 0] - a[:, 1]) ** 2) / a[:, 2].sum()) ** .5)


def wcorr(rows):
    a = np.array(rows, float); w = a[:, 2]; x, y = a[:, 0] - np.average(a[:, 0], weights=w), a[:, 1] - np.average(a[:, 1], weights=w)
    return float((w * x * y).sum() / ((w * x * x).sum() * (w * y * y).sum()) ** .5)


def side_rows(vals, n, sd):
    fill = np.mean([v for pid, v in vals.items() if R.S[n]['p'][pid]['mp'] < 500]); rows = {}
    for r in R.P[R.P.year == n + 1].itertuples():
        rows[r.tm] = rows.get(r.tm, 0.0) + vals.get(r.pid, fill) * 5 * r.mp / R.TMP[(n + 1, r.tm)]
    return [(rows[t], SIDE[sd][(n + 1, t)]) for t in rows if (n + 1, t) in SIDE[sd]]


# ---- pARKPM rebuilt from the season files (nba_xpm.pxpm), with a hook on each season's offensive and defensive read
def pxpm(n, fo=None, fd=None, sides=False):
    """pid -> pARKPM of season n, unrounded. fo / fd(season, pid, row) -> the O / D read of that season's row"""
    fo = fo or (lambda y, pid, p: p['oxpm']); fd = fd or (lambda y, pid, p: X.dboard(p))
    g = R.S[n]['g']; cv = R.CV[n]; out = {}
    for pid, p in R.S[n]['p'].items():
        m = p['mp']; lm = math.log(1 + m * 82 / max(g, 1) / 100)
        rows = [(1.0, n, p)] + [(w, n - j, R.S[n - j]['p'][pid]) for j, w in ((1, X.PXPM_W[1]), (2, X.PXPM_W[2])) if n - j in R.S and pid in R.S[n - j]['p']]
        v = []
        for f, side in ((fo, 'o'), (fd, 'd')):
            a, b = X.PXPM_MU[side]; nu, de = X.PXPM_K * (a + b * lm), X.PXPM_K
            for w, y, q in rows: nu += w * q['mp'] * f(y, pid, q); de += w * q['mp']
            v.append(nu / de)
        ag = cv(p['age'] + 1) if cv and p.get('age') else 0.0
        o, d = v[0] + .75 * ag, v[1] + .25 * ag
        out[pid] = (o, d) if sides else o + d
    return out


def score_p(V):
    """V: {n: pid -> value}. per-pair player RMSE (fifteen pairs), per-pair team net R2 (nine pairs)"""
    return ({n: wrmse(R.pl_rows(V[n], n)) for n in PAIRS}, {n: R.r2(R.team_rows(V[n], n)) for n in TP})


def pooled_rmse(V, pairs): return wrmse(sum((R.pl_rows(V[n], n) for n in pairs), []))
def pooled_r2(Q, pairs): return R.r2(sum((Q[n] for n in pairs), []))


def lopo(grid, score, pairs, better):
    """grid key -> {pair: rows}; returns {pair: picked key} choosing on the other pairs by the pooled score"""
    pick = {}
    for h in pairs:
        oth = [n for n in pairs if n != h]
        pick[h] = better(grid, key=lambda k: score(grid[k], oth))
    return pick


# ---- T1: three-point luck out of the offensive read
def shoot(y):
    """pid -> (3PA, 3PM, FT% shrunk, 3PA per 100) for season y (the TOT row for a mover; attempts from per-100 rates at
    100 possessions a 48)"""
    d = A[A.year == y]; out = {}
    lgft = np.average(d.ft_pct.fillna(.75), weights=(d.fta_per_poss.fillna(0) * d.mp / 48).clip(lower=1e-9))
    for r in d.sort_values('tm', key=lambda s: ~s.astype(str).str.match(r'^\dTM$|^TOT$')).itertuples():
        if r.pid in out or not r.mp: continue
        a3 = (r.fg3a_per_poss or 0) * r.mp / 48 if r.fg3a_per_poss == r.fg3a_per_poss else 0.0
        m3 = (r.fg3_per_poss or 0) * r.mp / 48 if r.fg3_per_poss == r.fg3_per_poss else 0.0
        fta = (r.fta_per_poss or 0) * r.mp / 48 if r.fta_per_poss == r.fta_per_poss else 0.0
        ft = ((r.ft_pct if r.ft_pct == r.ft_pct else lgft) * fta + 50 * lgft) / (fta + 50)
        out[r.pid] = (a3, m3, ft, r.fg3a_per_poss if r.fg3a_per_poss == r.fg3a_per_poss else 0.0)
    return out


SH = {y: shoot(y) for y in YEARS}


def prior_fit(years):
    """3P% = a + b x FT% on players with 200+ threes attempted, the given seasons"""
    x, yv, w = [], [], []
    for y in years:
        for a3, m3, ft, _ in SH[y].values():
            if a3 >= 200: x.append(ft); yv.append(m3 / a3); w.append(a3)
    b, a = np.polyfit(x, yv, 1, w=np.sqrt(w)); return float(a), float(b)


def luck(y, k, ab):
    a, b = ab; out = {}
    for pid, (a3, m3, ft, per) in SH[y].items():
        if a3 <= 0: out[pid] = 0.0; continue
        exp = (m3 + k * (a + b * ft)) / (a3 + k)
        out[pid] = 3 * per * (m3 / a3 - exp)                  # points a 100 possessions he is on the floor
    return out


def t1():
    res = {'grid': {}}; G = {}
    # the prior's line uses only seasons up to the one it is applied to (walk forward within the history)
    AB = {y: prior_fit([s for s in YEARS if s <= y]) for y in YEARS}
    for k in (150, 300, 600):
        L = {y: luck(y, k, AB[y]) for y in YEARS}
        for lam in (0, .25, .5, .75, 1):
            if lam == 0 and k != 150: continue
            V = {n: pxpm(n, fo=lambda y, pid, p, L=L, lam=lam: p['oxpm'] - lam * L[y].get(pid, 0.0)) for n in PAIRS}
            G[(lam, k)] = V
            res['grid'][f'{lam}|{k}'] = {'rmse': round(pooled_rmse(V, PAIRS), 4), 'team': round(pooled_r2({n: R.team_rows(V[n], n) for n in TP}, TP), 4)}
            print('T1', lam, k, res['grid'][f'{lam}|{k}'], flush=True)
    base = G[(0, 150)]
    pick = {h: min((k for k in G if k[0] > 0), key=lambda k: pooled_rmse(G[k], [n for n in PAIRS if n != h])) for h in PAIRS}
    b = {n: wrmse(R.pl_rows(base[n], n)) for n in PAIRS}; c = {n: wrmse(R.pl_rows(G[pick[n]][n], n)) for n in PAIRS}
    held = {n: G[pick[n]][n] for n in PAIRS}
    tb = pooled_r2({n: R.team_rows(base[n], n) for n in TP}, TP)
    # team guard: the pick for a team pair comes from the player pairs other than that season
    tc = pooled_r2({n: R.team_rows(held[n], n) for n in TP}, TP)
    d = [c[n] - b[n] for n in PAIRS]
    res.update({'before': round(pooled_rmse(base, PAIRS), 4), 'after': round(pooled_rmse(held, PAIRS), 4), 't': round(tstat(d), 2),
                'k_n': f'{sum(x < 0 for x in d)}/{len(d)}', 'picks': sorted({f'{k[0]}|{k[1]}' for k in pick.values()}),
                'guard_team': [round(tb, 4), round(tc, 4)], 'prior': [round(v, 4) for v in AB[2025]]})
    res['pass'] = bool(res['t'] <= -2 and sum(x < 0 for x in d) > len(d) / 2 and tc >= tb - .003)
    return res


# ---- T2: opponents' three-point luck out of the defensive anchor
def opp3(y):
    """team -> Lt, points a 100 possessions the opponents' three-point shooting was over the league (+ = unlucky defense)"""
    h = open(os.path.join(X.CACHE, f'lg_{y}.html'), encoding='utf-8', errors='replace').read()
    i = h.find('id="totals-opponent"'); tb = h[i:].split('</table>')[0]; rows = {}
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', tb, re.S):
        c = dict(re.findall(r'data-stat="([^"]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
        t = re.search(r'/teams/(\w+)/', c.get('team', ''))
        if not t: continue
        rows[t.group(1)] = (float(X.cell(c['opp_fg3'])), float(X.cell(c['opp_fg3a'])))
    lg = sum(a for a, b in rows.values()) / sum(b for a, b in rows.values()); out = {}
    for r in T[T.year == y].itertuples():
        if r.tm not in rows: continue
        m, a = rows[r.tm]; poss = r.pace * r.g
        out[r.tm] = 3 * (a / poss * 100) * (m / a - lg)
    return out


def t2():
    O3 = {y: opp3(y) for y in YEARS}
    print('T2 opp3 teams', {y: len(v) for y, v in O3.items()}, 'sd', round(float(np.std([v for y in O3 for v in O3[y].values()])), 3), flush=True)
    LP = {}                                                 # (y, pid) -> stint-weighted team luck / 5
    for y in YEARS:
        d = ST[ST.year == y]
        for pid, g in d.groupby('pid'):
            w = [(O3[y].get(t), m) for t, m in zip(g.tm, g.mp) if O3[y].get(t) is not None and m]
            if w: LP[(y, pid)] = sum(l * m for l, m in w) / sum(m for l, m in w) / 5
    res = {'grid': {}}; G = {}
    for lam in (0, .25, .5, .75, 1):
        V = {n: pxpm(n, fd=lambda y, pid, p, lam=lam: X.dboard(p) + lam * LP.get((y, pid), 0.0), sides=True) for n in PAIRS}
        G[lam] = V
        Qd = {n: side_rows({p: v[1] for p, v in V[n].items()}, n, 'd') for n in TP}
        res['grid'][str(lam)] = {'teamD': round(pooled_r2(Qd, TP), 4),
                                 'team': round(pooled_r2({n: R.team_rows({p: v[0] + v[1] for p, v in V[n].items()}, n) for n in TP}, TP), 4),
                                 'rmse': round(pooled_rmse({n: {p: v[0] + v[1] for p, v in V[n].items()} for n in PAIRS}, PAIRS), 4)}
        print('T2', lam, res['grid'][str(lam)], flush=True)
    QD = {lam: {n: side_rows({p: v[1] for p, v in G[lam][n].items()}, n, 'd') for n in TP} for lam in G}
    pick = {h: max((l for l in G if l > 0), key=lambda l: pooled_r2(QD[l], [n for n in TP if n != h])) for h in TP}
    b = {n: R.r2(QD[0][n]) for n in TP}; c = {n: R.r2(QD[pick[n]][n]) for n in TP}; d = [c[n] - b[n] for n in TP]
    heldQ = {n: QD[pick[n]][n] for n in TP}
    lam_all = max((l for l in G if l > 0), key=lambda l: pooled_r2(QD[l], TP))
    tot = lambda lam: {n: {p: v[0] + v[1] for p, v in G[lam][n].items()} for n in PAIRS}
    res.update({'before': round(pooled_r2(QD[0], TP), 4), 'after': round(pooled_r2(heldQ, TP), 4), 't': round(tstat(d), 2),
                'k_n': f'{sum(x > 0 for x in d)}/{len(d)}', 'picks': sorted({str(v) for v in pick.values()}),
                'guard_team': [res['grid']['0']['team'], res['grid'][str(lam_all)]['team']],
                'guard_rmse': [res['grid']['0']['rmse'], res['grid'][str(lam_all)]['rmse']], 'lam_all': lam_all})
    res['pass'] = bool(res['t'] >= 2 and sum(x > 0 for x in d) >= 6 and res['guard_team'][1] >= res['guard_team'][0]
                       and res['guard_rmse'][1] <= res['guard_rmse'][0] + .003)
    return res


# ---- T3: O-ARKPM's team adjustment by usage
def oxpm_adj(y, g=0.0, s=1.0):
    """pid -> O-ARKPM of season y with the team adjustment handed out by (usage / team mean)^g, a share s of it kept"""
    P = R.S[y]['p']; d = ST[ST.year == y]; lo = LG.o[y]
    usg = {}; st = {}
    for r in d.itertuples():
        if r.pid in P and r.mp:
            st.setdefault(r.pid, []).append((r.tm, r.mp, r.usg_pct if r.usg_pct == r.usg_pct else 20.0))
    adj = {}
    for t in set(d.tm):
        rows = [(pid, m, u) for pid, l in st.items() for tt, m, u in l if tt == t]
        mp = sum(m for _, m, _ in rows)
        if not mp or (y, t) not in SIDE['o']: continue
        A_t = SIDE['o'][(y, t)] / 5 - sum(m * P[pid]['oxpm'] for pid, m, _ in rows) / mp
        mu = sum(m * u for _, m, u in rows) / mp
        den = sum(m * (u / mu) ** g for _, m, u in rows) / mp
        adj[t] = (A_t, mu, den)
    out = {}
    for pid, l in st.items():
        w = [(adj[t][0] * (u / adj[t][1]) ** g / adj[t][2], m) for t, m, u in l if t in adj]
        if not w: continue
        out[pid] = P[pid]['oxpm'] + s * sum(a * m for a, m in w) / sum(m for a, m in w)
    return out


def t3():
    res = {'grid': {}, 'share': {}}
    chk = oxpm_adj(2025); live = R.field(2025, 'toxpm')
    res['rebuild_check'] = round(float(np.mean([abs(chk[p] - live[p]) for p in chk if p in live])), 3)
    nx = lambda n, k: [(None)]
    def guard(V):
        out = []
        for tk in ('obpm', 'odpm'):
            out.append(wcorr(sum(([(V[n][pid], q[tk], q['mp']) for pid, q in R.S[n + 1]['p'].items()
                                   if q['mp'] >= 250 and pid in V[n] and q.get(tk) is not None] for n in PAIRS), [])))
        return float(np.mean(out))
    Q, GV = {}, {}
    for g in (0, .5, 1, 1.5):
        V = {n: oxpm_adj(n, g) for n in PAIRS}; GV[g] = V
        Q[g] = {n: side_rows(V[n], n, 'o') for n in TP}
        res['grid'][str(g)] = {'teamO': round(pooled_r2(Q[g], TP), 4), 'playerR': round(guard(V), 4)}
        print('T3 g', g, res['grid'][str(g)], flush=True)
    for s in (0, .25, .5, .75):
        V = {n: oxpm_adj(n, 0, s) for n in PAIRS}; q = {n: side_rows(V[n], n, 'o') for n in TP}
        res['share'][str(s)] = {'teamO': round(pooled_r2(q, TP), 4), 'playerR': round(guard(V), 4),
                                't_vs_live': round(tstat([R.r2(q[n]) - R.r2(Q[0][n]) for n in TP]), 2),
                                'k_n': f'{sum(R.r2(q[n]) > R.r2(Q[0][n]) for n in TP)}/9'}
        print('T3 share', s, res['share'][str(s)], flush=True)
    pick = {h: max((g for g in Q if g > 0), key=lambda g: pooled_r2(Q[g], [n for n in TP if n != h])) for h in TP}
    d = [R.r2(Q[pick[n]][n]) - R.r2(Q[0][n]) for n in TP]
    held = {n: Q[pick[n]][n] for n in TP}; g_all = max((g for g in Q if g > 0), key=lambda g: pooled_r2(Q[g], TP))
    res.update({'before': round(pooled_r2(Q[0], TP), 4), 'after': round(pooled_r2(held, TP), 4), 't': round(tstat(d), 2),
                'k_n': f'{sum(x > 0 for x in d)}/9', 'picks': sorted({str(v) for v in pick.values()}),
                'guard_playerR': [res['grid']['0']['playerR'], res['grid'][str(g_all)]['playerR']]})
    res['pass'] = bool(res['t'] >= 2 and sum(x > 0 for x in d) >= 6 and res['guard_playerR'][1] >= res['guard_playerR'][0] - .005)
    return res


# ---- T4: pARKPM interval by sample
def t4():
    V = {n: pxpm(n) for n in PAIRS}; D = {}
    for n in PAIRS:
        rows = []
        for pid, q in R.S[n + 1]['p'].items():
            if q['mp'] < 250 or pid not in V[n]: continue
            W = R.S[n]['p'][pid]['mp'] + sum(w * R.S[n - j]['p'][pid]['mp'] for j, w in ((1, .35), (2, .1)) if n - j in R.S and pid in R.S[n - j]['p'])
            rows.append((q['xpm'] - V[n][pid], W))
        D[n] = np.array(rows)
    def fit(tr):
        e, W = tr[:, 0], tr[:, 1]; best = None
        for K in (200, 500, 1000, 2000):
            x = K / (K + W)
            # variance = c0 + c1 x: least squares on squared errors as a start, then two Newton-free passes of weighted LS
            c = np.linalg.lstsq(np.c_[np.ones_like(x), x], e ** 2, rcond=None)[0]
            for _ in range(8):
                v = np.clip(c[0] + c[1] * x, .05, None)
                c = np.linalg.lstsq(np.c_[np.ones_like(x), x] / v[:, None], e ** 2 / v, rcond=None)[0]
            c = np.array([max(c[0], .05), max(c[1], 0.0)]); v = c[0] + c[1] * x
            ll = float(np.mean(.5 * np.log(2 * np.pi * v) + e ** 2 / (2 * v)))
            if best is None or ll < best[0]: best = (ll, K, c)
        return best[1], best[2]
    nll = lambda e, v: .5 * np.log(2 * np.pi * v) + e ** 2 / (2 * v)
    Z = 1.2816; b, c, cov, sds, picks = {}, {}, [], [], []
    for h in PAIRS:
        tr = np.vstack([D[n] for n in PAIRS if n != h]); K, co = fit(tr); picks.append(K)
        e, W = D[h][:, 0], D[h][:, 1]; v = co[0] + co[1] * K / (K + W); v0 = float(np.mean(tr[:, 0] ** 2))
        b[h] = float(nll(e, v0).mean()); c[h] = float(nll(e, v).mean())
        cov.append(np.c_[W, np.abs(e) <= Z * np.sqrt(v), np.abs(e) <= Z * math.sqrt(v0), np.sqrt(v), np.abs(e)])
    C = np.vstack(cov); d = [c[n] - b[n] for n in PAIRS]
    bands = {'under 800': C[:, 0] < 800, '800 to 2000': (C[:, 0] >= 800) & (C[:, 0] <= 2000), 'over 2000': C[:, 0] > 2000}
    K, co = fit(np.vstack([D[n] for n in PAIRS]))
    res = {'before': round(float(np.mean(list(b.values()))), 4), 'after': round(float(np.mean(list(c.values()))), 4), 't': round(tstat(d), 2),
           'k_n': f'{sum(x < 0 for x in d)}/{len(d)}', 'picksK': sorted(set(picks)),
           'cover80': {k: {'n': int(m.sum()), 'by_sample': round(float(C[m, 1].mean()), 3), 'one_sd': round(float(C[m, 2].mean()), 3),
                           'sd': round(float(C[m, 3].mean()), 2), 'rmse': round(float((C[m, 4] ** 2).mean() ** .5), 2)} for k, m in bands.items()},
           'r_sd_abs_err': round(float(np.corrcoef(C[:, 3], C[:, 4])[0, 1]), 3),
           'fit_all': {'K': K, 'c0': round(float(co[0]), 4), 'c1': round(float(co[1]), 4), 'pairs': [PAIRS[0], PAIRS[-1]], 'n': int(sum(len(D[n]) for n in PAIRS))}}
    res['pass'] = bool(res['t'] <= -2 and sum(x < 0 for x in d) > len(d) / 2 and all(.75 <= v['by_sample'] <= .85 for v in res['cover80'].values()))
    return res


def main():
    out = {}
    base = {n: pxpm(n) for n in PAIRS}; live = {n: R.field(n, 'sxpm') for n in PAIRS}
    out['harness'] = {'pxpm_rebuilt': {'rmse': round(pooled_rmse(base, PAIRS), 4), 'team': round(pooled_r2({n: R.team_rows(base[n], n) for n in TP}, TP), 4)},
                      'pxpm_file': {'rmse': round(pooled_rmse(live, PAIRS), 4), 'team': round(pooled_r2({n: R.team_rows(live[n], n) for n in TP}, TP), 4)},
                      'rxpm_file': {'rmse': round(pooled_rmse({n: R.field(n, 'txpm') for n in PAIRS}, PAIRS), 4),
                                    'team': round(pooled_r2({n: R.team_rows(R.field(n, 'txpm'), n) for n in TP}, TP), 4)},
                      'pairs': {'player': [PAIRS[0], PAIRS[-1]], 'team': TP}}
    print('harness', out['harness'], flush=True)
    only = [a for a in sys.argv[2:] if a != 'posthoc']
    for k, f in (('T1', t1), ('T2', t2), ('T3', t3), ('T4', t4)):
        if only and k not in only: continue
        out[k] = f(); print(k, {a: b for a, b in out[k].items() if a not in ('grid', 'share')}, flush=True)
    fn = os.path.join(HERE, 't1_t4.json')
    old = json.load(open(fn)) if os.path.exists(fn) and only else {}
    old.update(out); json.dump(old, open(fn, 'w'), indent=1)




def post_hoc():
    """Not tests (run after T1-T4 were scored, so nothing here can ship): T1 past its grid edge, how many board values
    T1 moves, and T2's guard number (player RMSE) read by pair, which is what a retest would register as its primary."""
    out = {}
    AB = {y: prior_fit([s for s in YEARS if s <= y]) for y in YEARS}
    base = {n: pxpm(n) for n in PAIRS}; b = {n: wrmse(R.pl_rows(base[n], n)) for n in PAIRS}
    for lam, k in ((.25, 600), (.5, 600), (.5, 1200), (.5, 2400)):
        L = {y: luck(y, k, AB[y]) for y in YEARS}
        V = {n: pxpm(n, fo=lambda y, pid, p, L=L, lam=lam: p['oxpm'] - lam * L[y].get(pid, 0.0)) for n in PAIRS}
        d = [wrmse(R.pl_rows(V[n], n)) - b[n] for n in PAIRS]
        mv = [abs(round(V[2025][p], 1) - round(base[2025][p], 1)) for p in base[2025] if R.S[2025]['p'][p]['mp'] >= 500]
        out[f'T1 lam {lam} k {k}'] = {'rmse': round(pooled_rmse(V, PAIRS), 4), 't': round(tstat(d), 2), 'k_n': f'{sum(x < 0 for x in d)}/15',
                                      'moved_tenth_2025': int(sum(x >= .1 for x in mv)), 'of': len(mv), 'max_move': round(float(max(mv)), 1)}
    O3 = {y: opp3(y) for y in YEARS}; LP = {}
    for y in YEARS:
        for pid, g in ST[ST.year == y].groupby('pid'):
            w = [(O3[y].get(t), m) for t, m in zip(g.tm, g.mp) if O3[y].get(t) is not None and m]
            if w: LP[(y, pid)] = sum(l * m for l, m in w) / sum(m for l, m in w) / 5
    G = {lam: {n: pxpm(n, fd=lambda y, pid, p, lam=lam: X.dboard(p) + lam * LP.get((y, pid), 0.0)) for n in PAIRS} for lam in (.25, .5, .75, 1)}
    pick = {h: min(G, key=lambda l: pooled_rmse(G[l], [n for n in PAIRS if n != h])) for h in PAIRS}
    d = [wrmse(R.pl_rows(G[pick[n]][n], n)) - b[n] for n in PAIRS]; held = {n: G[pick[n]][n] for n in PAIRS}
    tb = [R.r2(R.team_rows(base[n], n)) for n in TP]; tc = [R.r2(R.team_rows(held[n], n)) for n in TP]
    out['T2 player RMSE, lam picked leaving a pair out'] = {
        'before': round(pooled_rmse(base, PAIRS), 4), 'after': round(pooled_rmse(held, PAIRS), 4), 't': round(tstat(d), 2),
        'k_n': f'{sum(x < 0 for x in d)}/15', 'picks': sorted({str(v) for v in pick.values()}),
        'team_net': [round(pooled_r2({n: R.team_rows(base[n], n) for n in TP}, TP), 4), round(pooled_r2({n: R.team_rows(held[n], n) for n in TP}, TP), 4)],
        'team_net_t': round(tstat([x - y for x, y in zip(tc, tb)]), 2), 'team_net_k_n': f'{sum(x > y for x, y in zip(tc, tb))}/9'}
    for k, v in out.items(): print('post hoc', k, v, flush=True)
    fn = os.path.join(HERE, 't1_t4.json'); o = json.load(open(fn)); o['post_hoc'] = out; json.dump(o, open(fn, 'w'), indent=1)


if __name__ == '__main__':
    post_hoc() if 'posthoc' in sys.argv else main()
