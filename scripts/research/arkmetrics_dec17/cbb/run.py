#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKMETRICS audit, CBB (Dec 17 2026): the four pre-registered tests (prereg.md) and the inventory numbers with no
committed home. Reads Barttorvik game logs and team results from scripts/.cache (2017-2026, nothing from 2026-27) and
the committed history files. -> results.json        python3 scripts/research/arkmetrics_dec17/cbb/run.py"""
import gzip, json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..', '..', '..')
CACHE = os.path.join(ROOT, 'scripts', '.cache')
YEARS = list(range(2017, 2027))
GCOLS = ['date', 'dtext', 'opstyle', 'quality', 'win1', 'opp', 'muid', 'win2', 'min', 'ortg', 'usg', 'efg', 'ts', 'orb', 'drb', 'ast',
         'to', 'dunkm', 'dunka', 'rimm', 'rima', 'midm', 'mida', 'twopm', 'twopa', 'tpm', 'tpa', 'ftm', 'fta', 'bpm_rd', 'obpm', 'dbpm',
         'bpm_net', 'pts', 'orb_n', 'drb_n', 'ast_n', 'tov', 'stl_n', 'blk_n', 'stl', 'blk', 'pf', 'poss', 'gbpm', 'sbpm', 'loc', 'team',
         'name', 'inches', 'cls', 'pid', 'year']
GC = {k: i for i, k in enumerate(GCOLS)}
REPL, PACE, WPP = -1.4, 0.68, 0.0187
KS = ('obpm', 'dbpm', 'ogbpm', 'dgbpm', 'o_usg', 'o_mpg', 'd_mpg', 'og_h', 'dg_h')


def f(x):
    try:
        v = float(x); return v if v == v else 0.0
    except (TypeError, ValueError): return 0.0


def game_score(g):
    fgm, fga = f(g[GC['twopm']]) + f(g[GC['tpm']]), f(g[GC['twopa']]) + f(g[GC['tpa']])
    return (f(g[GC['pts']]) + .4 * fgm - .7 * fga - .4 * (f(g[GC['fta']]) - f(g[GC['ftm']])) + .7 * f(g[GC['orb_n']]) + .3 * f(g[GC['drb_n']])
            + f(g[GC['stl_n']]) + .7 * f(g[GC['ast_n']]) + .7 * f(g[GC['blk_n']]) - .4 * f(g[GC['pf']]) - f(g[GC['tov']]))


def paired(d):
    d = np.array(d, float); n = len(d); s = d.std(ddof=1)
    return (round(float(d.mean() / (s / math.sqrt(n))), 2) if s > 0 else 0.0), int((d < 0).sum()), n


def logit1(x, y, it=30):
    """one-feature logit (intercept, slope) by Newton"""
    b = np.zeros(2); X = np.column_stack([np.ones(len(x)), x])
    for _ in range(it):
        p = 1 / (1 + np.exp(-(X @ b))); W = p * (1 - p)
        b += np.linalg.solve(X.T @ (X * W[:, None]) + 1e-9 * np.eye(2), X.T @ (y - p))
    return b


def load(y):
    g = json.load(gzip.open(os.path.join(CACHE, 'cbb', 'advgames', f'{y}_all_advgames.json.gz')))
    return [r for r in g if r[GC['year']] == y and f(r[GC['min']]) > 0]


def team_results(y):
    t = json.load(open(os.path.join(CACHE, 'team_adj', f'tr{y}.json')))
    o = {r[1]: (float(r[4]), float(r[6])) for r in t}
    mo = np.mean([v[0] for v in o.values()]); md = np.mean([v[1] for v in o.values()])
    return {k: (v[0] - mo, v[1] - md) for k, v in o.items()}     # (adjusted offense over the mean, adjusted defense over the mean: + = worse)


H = json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'cbb_xpm_hist.json.gz'))); HC = {k: i for i, k in enumerate(H['cols'])}
WHO = {(str(r['id']), r['y']): r['tm'] for r in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'alltime_src.json.gz')))['cbbS']}


def hist(pid, y, k):
    v = H['rows'].get(f'{pid}|{y}'); return v[HC[k]] if v else None


def build(y):
    """one season: team-games (sums for S1, who-sat-out rows for S2 / S3) and the player season table"""
    G = load(y); TR = team_results(y)
    tg = defaultdict(list)
    for r in G: tg[(r[GC['muid']], r[GC['team']])].append(r)
    by_m = defaultdict(list)
    for k in tg: by_m[k[0]].append(k[1])
    # player seasons from the logs
    P = {}
    for r in G:
        k = (str(r[GC['pid']]), r[GC['team']]); q = P.setdefault(k, {'e': 0.0, 'g': 0, 'og': 0.0, 'dg': 0.0, 'us': 0.0, 'gs': [], 'gv': [], 'gb': [], 'mn': []})
        m = f(r[GC['min']]); q['e'] += m; q['g'] += 1; q['og'] += m * f(r[GC['obpm']]); q['dg'] += m * f(r[GC['dbpm']]); q['us'] += m * f(r[GC['usg']])
        q['gs'].append(game_score(r)); q['gb'].append(f(r[GC['gbpm']])); q['gv'].append((f(r[GC['gbpm']]) - REPL) * m / 40 * PACE * WPP); q['mn'].append(m)
    order = defaultdict(set)
    for r in G: order[r[GC['team']]].add((r[GC['date']], r[GC['muid']]))
    odd = {(t, m): i % 2 == 0 for t, v in order.items() for i, (d, m) in enumerate(sorted(v))}      # the team's 1st, 3rd, 5th ... game
    for r in G:
        if odd[(r[GC['team']], r[GC['muid']])]:
            q = P[(str(r[GC['pid']]), r[GC['team']])]; m = f(r[GC['min']])
            q['e1'] = q.get('e1', 0.0) + m; q['og1'] = q.get('og1', 0.0) + m * f(r[GC['obpm']]); q['dg1'] = q.get('dg1', 0.0) + m * f(r[GC['dbpm']])
    tmin = defaultdict(float)
    for (pid, t), q in P.items(): tmin[t] += q['e']
    low_o, low_d = [], []
    for (pid, t), q in P.items():
        q['ogbpm'] = q['og'] / q['e']; q['dgbpm'] = q['dg'] / q['e']; q['usg'] = q['us'] / q['e']; q['mpg'] = q['e'] / q['g']; q['sh'] = q['e'] / tmin[t]
        q['obpm'] = hist(pid, y, 'obpm'); q['dbpm'] = hist(pid, y, 'dbpm')
        if q['obpm'] is not None and q['e'] < 200: low_o.append(q['obpm']); low_d.append(q['dbpm'])
    fo, fd = float(np.mean(low_o)), float(np.mean(low_d))
    lo1 = [q for q in P.values() if q.get('e1', 0) >= 20 and q['e'] < 200]
    go, gd = float(np.mean([q['og1'] / q['e1'] for q in lo1])), float(np.mean([q['dg1'] / q['e1'] for q in lo1]))
    for q in P.values():
        if q['obpm'] is None: q['obpm'], q['dbpm'] = fo, fd      # no season line on file: the low-minute mean
        q['og_h'], q['dg_h'] = (q['og1'] / q['e1'], q['dg1'] / q['e1']) if q.get('e1', 0) >= 20 else (go, gd)
    # team shifts and the candidate splits
    agg = defaultdict(lambda: defaultdict(float))
    for (pid, t), q in P.items():
        a = agg[t]; e = q['e']; a['e'] += e; a['so'] += e * (q['ogbpm'] - q['obpm']); a['sd'] += e * (q['dgbpm'] - q['dbpm']); a['us'] += e * q['usg']; a['mp'] += e * q['mpg']
    for (pid, t), q in P.items():
        a = agg[t]; so, sd = a['so'] / a['e'], a['sd'] / a['e']; ub, mb = a['us'] / a['e'], a['mp'] / a['e']
        q['o_flat'] = q['obpm'] + so; q['d_flat'] = q['dbpm'] + sd
        q['o_usg'] = q['obpm'] + so * (q['usg'] / ub if ub else 1.0)
        q['o_mpg'] = q['obpm'] + so * q['mpg'] / mb; q['d_mpg'] = q['dbpm'] + sd * q['mpg'] / mb
    # team-games
    S1, W = [], []
    seas = defaultdict(lambda: [0.0, 0.0, 0])
    rows = []
    for muid, ts in by_m.items():
        if len(ts) != 2: continue
        for t, o in (ts, ts[::-1]):
            if t not in TR or o not in TR: continue
            R, RO = tg[(muid, t)], tg[(muid, o)]
            pts, opts = sum(f(r[GC['pts']]) for r in R), sum(f(r[GC['pts']]) for r in RO)
            poss = np.mean([f(r[GC['poss']]) for r in R]); tm = sum(f(r[GC['min']]) for r in R)
            if poss < 40 or tm < 150 or pts == opts: continue
            S1.append((pts - opts, sum(game_score(r) for r in R), sum((f(r[GC['gbpm']]) - REPL) * f(r[GC['min']]) / 40 * PACE * WPP for r in R), pts, float(pts > opts)))
            loc = {'H': 1.0, 'A': -1.0}.get(R[0][GC['loc']], 0.0)
            yo = 100 * pts / poss - TR[o][1]; yd = -(100 * opts / poss - TR[o][0])
            x = defaultdict(float)
            for r in R:
                q = P[(str(r[GC['pid']]), t)]; d = f(r[GC['min']]) / tm
                for k in KS: x[k] += 5 * d * q[k]
            rows.append((t, yo, yd, loc, x, 0.0 if odd[(t, muid)] else 1.0)); s = seas[t]; s[0] += yo; s[1] += yd; s[2] += 1
    base = defaultdict(lambda: defaultdict(float))      # each team's season-share sum of every rating
    for (pid, t), q in P.items():
        for k in KS: base[t][k] += 5 * q['sh'] * q[k]
    for t, yo, yd, loc, x, ev in rows:
        s = seas[t]
        if s[2] < 10: continue
        W.append([yo - s[0] / s[2], yd - s[1] / s[2], loc] + [x[k] - base[t][k] for k in KS] + [ev])
    return {'S1': np.array(S1), 'W': np.array(W), 'P': P, 'TR': TR, 'tmin': tmin}


def loso(D, yk, xk, extra=()):
    """leave one season out: y on x (+ nuisance columns), held-out squared error by season"""
    out = {}
    for h in D:
        tr = [s for s in D if s != h]
        X = np.vstack([np.column_stack([D[s][:, c] for c in (xk,) + tuple(extra)]) for s in tr]); yv = np.concatenate([D[s][:, yk] for s in tr])
        if not extra: X = np.column_stack([np.ones(len(X)), X])
        b = np.linalg.lstsq(X, yv, rcond=None)[0]
        Xh = np.column_stack([D[h][:, c] for c in (xk,) + tuple(extra)])
        if not extra: Xh = np.column_stack([np.ones(len(Xh)), Xh])
        e = D[h][:, yk] - Xh @ b; yy = D[h][:, yk]
        out[h] = (float((e ** 2).sum()), float(((yy - (yy.mean() if not extra else 0.0)) ** 2).sum()), len(yy), float(b[1] if not extra else b[0]))
    return out


def r2of(L): return round(1 - sum(v[0] for v in L.values()) / sum(v[1] for v in L.values()), 4)


def main():
    B = {}
    for y in YEARS:
        B[y] = build(y); print(y, 'team-games', len(B[y]['S1']), 'who-sat-out rows', len(B[y]['W']), flush=True)
    res = {'seasons': [YEARS[0], YEARS[-1]], 'note': 'no 2026-27 outcome read; Barttorvik game logs and team results, committed pARKPM history'}

    # ---- S1: single-game value against Game Score
    D1 = {y: B[y]['S1'] for y in YEARS}; cols = {'Game Score': 1, 'gVORX': 2, 'points': 3}
    L = {m: loso(D1, 0, c) for m, c in cols.items()}
    ll = {}
    for m, c in cols.items():
        ll[m] = {}
        for h in YEARS:
            x = np.concatenate([D1[s][:, c] for s in YEARS if s != h]); yv = np.concatenate([D1[s][:, 4] for s in YEARS if s != h])
            mu, sd = x.mean(), x.std(); b = logit1((x - mu) / sd, yv); p = 1 / (1 + np.exp(-(b[0] + b[1] * (D1[h][:, c] - mu) / sd))); p = np.clip(p, 1e-6, 1 - 1e-6)
            ll[m][h] = float(-(D1[h][:, 4] * np.log(p) + (1 - D1[h][:, 4]) * np.log(1 - p)).mean())
    t, k, n = paired([L['gVORX'][y][0] / L['gVORX'][y][2] - L['Game Score'][y][0] / L['Game Score'][y][2] for y in YEARS])
    t2, k2, _ = paired([ll['gVORX'][y] - ll['Game Score'][y] for y in YEARS])
    # reliability: odd and even games, 15+ each half
    rel = {}
    for key, lab in (('gs', 'Game Score'), ('gv', 'gVORX'), ('gb', 'game BPM')):
        a, b = [], []
        for y in YEARS:
            for q in B[y]['P'].values():
                v = q[key]
                if len(v) >= 30: a.append(np.mean(v[0::2])); b.append(np.mean(v[1::2]))
        rel[lab] = {'r': round(float(np.corrcoef(a, b)[0, 1]), 4), 'n': len(a)}
    res['S1'] = {'what': 'team margin in the game from the sum of its players, slope fit on the other seasons',
                 'margin_r2': {m: r2of(L[m]) for m in cols}, 'win_logloss': {m: round(float(np.mean(list(ll[m].values()))), 4) for m in cols},
                 'bySeason': {str(y): {m: round(1 - L[m][y][0] / L[m][y][1], 4) for m in cols} for y in YEARS},
                 't_margin': t, 'seasons_better': f'{k}/{n}', 't_win': t2, 'seasons_better_win': f'{k2}/{n}',
                 'teamGames': int(sum(len(D1[y]) for y in YEARS)), 'reliability_odd_even': rel,
                 'pass': bool(t <= -2 and k > n - k and t2 < 0)}
    print('S1', json.dumps(res['S1'])[:900], flush=True)

    # ---- who sat out by side (inventory) and S2 / S3
    DW = {y: B[y]['W'] for y in YEARS}; C = {k: 3 + i for i, k in enumerate(KS)}; EV = 3 + len(KS)
    for y in YEARS:      # net columns: y net, x net for the flat (BPM) split, the game-BPM split and the minutes split
        w = DW[y]; DW[y] = np.column_stack([w, w[:, 0] + w[:, 1], w[:, 3] + w[:, 4], w[:, 5] + w[:, 6], w[:, 8] + w[:, 9]])
    NET = {'y': EV + 1, 'flat': EV + 2, 'gbpm': EV + 3, 'mpg': EV + 4}
    so = {m: loso(DW, 0, C[m], (2,)) for m in ('obpm', 'ogbpm', 'o_usg', 'o_mpg')}
    sd = {m: loso(DW, 1, C[m], (2,)) for m in ('dbpm', 'dgbpm', 'd_mpg')}
    sn = {m: loso(DW, NET['y'], NET[m], (2,)) for m in ('flat', 'gbpm', 'mpg')}
    def versus(A, Bm): return paired([A[y][0] / A[y][2] - Bm[y][0] / Bm[y][2] for y in YEARS])
    res['who_sat_out'] = {
        'what': 'game adjusted efficiency minus the team season mean, on 5 x the sum of (game minutes share - season share) x rating; R2 held out a season at a time',
        'rows': int(sum(len(DW[y]) for y in YEARS)),
        'offense': {'O-ARKPM (O-BPM split)': r2of(so['obpm']), 'O-GBPM': r2of(so['ogbpm']), 't_xpm_vs_gbpm': versus(so['obpm'], so['ogbpm'])[0], 'seasons_better': '%d/%d' % versus(so['obpm'], so['ogbpm'])[1:]},
        'defense': {'D-ARKPM (D-BPM split)': r2of(sd['dbpm']), 'D-GBPM': r2of(sd['dgbpm']), 't_xpm_vs_gbpm': versus(sd['dbpm'], sd['dgbpm'])[0], 'seasons_better': '%d/%d' % versus(sd['dbpm'], sd['dgbpm'])[1:]},
        'net': {'ARKPM (BPM split)': r2of(sn['flat']), 'GBPM': r2of(sn['gbpm']), 't_xpm_vs_gbpm': versus(sn['flat'], sn['gbpm'])[0], 'seasons_better': '%d/%d' % versus(sn['flat'], sn['gbpm'])[1:]}}
    # the same on each team's even games with the game-BPM halves rated on its odd games only (not pre-registered): a
    # season game BPM holds the team's result in the games he played, so on the full season it has seen the game it is scored on
    DE = {y: DW[y][DW[y][:, EV] > 0] for y in YEARS}
    eo = {m: loso(DE, 0, C[m], (2,)) for m in ('obpm', 'og_h')}; ed = {m: loso(DE, 1, C[m], (2,)) for m in ('dbpm', 'dg_h')}
    res['who_sat_out']['even_games_odd_ratings'] = {
        'note': 'not pre-registered; game-BPM halves from the odd games, scored on the even games',
        'offense': {'O-ARKPM (O-BPM split)': r2of(eo['obpm']), 'O-GBPM odd games': r2of(eo['og_h']), 't_xpm_vs_gbpm': versus(eo['obpm'], eo['og_h'])[0], 'seasons_better': '%d/%d' % versus(eo['obpm'], eo['og_h'])[1:]},
        'defense': {'D-ARKPM (D-BPM split)': r2of(ed['dbpm']), 'D-GBPM odd games': r2of(ed['dg_h']), 't_xpm_vs_gbpm': versus(ed['dbpm'], ed['dg_h'])[0], 'seasons_better': '%d/%d' % versus(ed['dbpm'], ed['dg_h'])[1:]}}
    print('who sat out', json.dumps(res['who_sat_out']), flush=True)

    # guard: next-season team side from this season's value x next season's minutes share
    def nextseason(key_o, key_d):
        out = {}
        for n in YEARS[:-1]:
            P, Pn, TRn = B[n]['P'], B[n + 1]['P'], B[n + 1]['TR']
            val = {}
            for (pid, t), q in P.items():
                if pid not in val or q['e'] > val[pid][2]: val[pid] = (q[key_o], q[key_d], q['e'])
            lo = [v for v in val.values() if v[2] < 200]; fo, fd = float(np.mean([v[0] for v in lo])), float(np.mean([v[1] for v in lo]))
            qo, qd = defaultdict(float), defaultdict(float)
            for (pid, t), q in Pn.items():
                v = val.get(pid, (fo, fd)); qo[t] += 5 * q['sh'] * v[0]; qd[t] += 5 * q['sh'] * v[1]
            ts = [t for t in qo if t in TRn]
            out[n] = (np.array([qo[t] for t in ts]), np.array([qd[t] for t in ts]), np.array([TRn[t][0] for t in ts]), np.array([-TRn[t][1] for t in ts]))
        return out
    def r2n(Q, side):
        if side == 'o': x = np.concatenate([v[0] for v in Q.values()]); yv = np.concatenate([v[2] for v in Q.values()])
        elif side == 'd': x = np.concatenate([v[1] for v in Q.values()]); yv = np.concatenate([v[3] for v in Q.values()])
        else: x = np.concatenate([v[0] + v[1] for v in Q.values()]); yv = np.concatenate([v[2] + v[3] for v in Q.values()])
        return round(float(np.corrcoef(x, yv)[0, 1] ** 2), 4)
    def r2n_by(Q, side):
        o = []
        for v in Q.values():
            x, yv = (v[0], v[2]) if side == 'o' else (v[1], v[3]) if side == 'd' else (v[0] + v[1], v[2] + v[3]); o.append(float(np.corrcoef(x, yv)[0, 1] ** 2))
        return o
    Qf, Qu, Qm = nextseason('o_flat', 'd_flat'), nextseason('o_usg', 'd_flat'), nextseason('o_mpg', 'd_mpg')

    t, k, n = versus(so['o_usg'], so['obpm']); gt = paired([a - b for a, b in zip(r2n_by(Qf, 'o'), r2n_by(Qu, 'o'))])
    res['S2'] = {'what': 'offensive team shift by usage against the flat shift, who sat out on offense', 'before': r2of(so['obpm']), 'after': r2of(so['o_usg']), 't': t, 'seasons_better': f'{k}/{n}',
                 'guard_next_season_offense_r2': {'flat': r2n(Qf, 'o'), 'usage': r2n(Qu, 'o'), 't': gt[0]}, 'pass': bool(t <= -2 and k > n - k)}
    t, k, n = versus(sn['mpg'], sn['flat']); gt = paired([a - b for a, b in zip(r2n_by(Qf, 'n'), r2n_by(Qm, 'n'))])
    res['S3'] = {'what': 'team shift by minutes a game, both sides, against the flat shift, who sat out on the net', 'before': r2of(sn['flat']), 'after': r2of(sn['mpg']), 't': t, 'seasons_better': f'{k}/{n}',
                 'sides': {'offense': [r2of(so['obpm']), r2of(so['o_mpg'])], 'defense': [r2of(sd['dbpm']), r2of(sd['d_mpg'])]},
                 'guard_next_season_net_r2': {'flat': r2n(Qf, 'n'), 'minutes': r2n(Qm, 'n'), 't': gt[0]}, 'pass': bool(t <= -2 and k > n - k)}
    print('S2', json.dumps(res['S2'])); print('S3', json.dumps(res['S3']), flush=True)

    # ---- P1: a top-end term on pARKPM (board form), walking forward on the committed history
    rows = defaultdict(list)
    for key, v in H['rows'].items():
        pid, y = key.split('|'); y = int(y); nx = H['rows'].get(f'{pid}|{y + 1}')
        if not nx or v[HC['px2']] is None or nx[HC['xpm']] is None or (v[HC['e']] or 0) < 200 or (nx[HC['e']] or 0) < 200: continue
        rows[y].append((v[HC['px2']], nx[HC['xpm']], nx[HC['e']], pid))
    sse = {'base': {}, 'top': {}}; bs = []; team = {'base': [], 'top': []}
    for n in range(2012, 2026):
        tr = np.array([r[:3] for s in rows if s < n for r in rows[s]], float); te = np.array([r[:3] for r in rows[n]], float)
        def fit(top):
            X = np.column_stack([np.ones(len(tr)), tr[:, 0]] + ([tr[:, 0] * np.abs(tr[:, 0])] if top else [])); w = np.sqrt(tr[:, 2])
            return np.linalg.lstsq(X * w[:, None], tr[:, 1] * w, rcond=None)[0]
        for nm, top in (('base', 0), ('top', 1)):
            b = fit(top); Xh = np.column_stack([np.ones(len(te)), te[:, 0]] + ([te[:, 0] * np.abs(te[:, 0])] if top else [])); p = Xh @ b
            sse[nm][n] = float((te[:, 2] * (te[:, 1] - p) ** 2).sum() / te[:, 2].sum())
            if top: bs.append(float(b[2]))
            num, den = defaultdict(float), defaultdict(float)      # guard: the team's returners, minutes weighted, against their rARKPM next season
            for (px, yv, e, pid), ph in zip(rows[n], p):
                t = WHO.get((pid, n + 1))
                if t: num[t] += e * ph; den[t] += e; num[('y', t)] += e * yv
            ts = [t for t in den if den[t] >= 1000]
            team[nm].append(float(np.corrcoef([num[t] / den[t] for t in ts], [num[('y', t)] / den[t] for t in ts])[0, 1] ** 2))
    d = [sse['top'][n] - sse['base'][n] for n in sse['base']]; t, k, n_ = paired(d); gt = paired([a - b for a, b in zip(team['base'], team['top'])])
    res['P1'] = {'what': 'pARKPM board form + b x P x |P| against pARKPM recalibrated the same way, next-season rARKPM of 200+ minute returners, origins 2012-2025',
                 'before_rmse': round(math.sqrt(np.mean(list(sse['base'].values()))), 4), 'after_rmse': round(math.sqrt(np.mean(list(sse['top'].values()))), 4),
                 't': t, 'seasons_better': f'{k}/{n_}', 'b_mean': round(float(np.mean(bs)), 4), 'pairs': int(sum(len(rows[n]) for n in range(2012, 2026))),
                 'guard_team_returners_r2': {'base': round(float(np.mean(team['base'])), 4), 'top': round(float(np.mean(team['top'])), 4), 't': gt[0]},
                 'pass': bool(t <= -2 and k > n_ - k)}
    print('P1', json.dumps(res['P1']), flush=True)

    # Holm over the four (one-sided p from t on seasons - 1 degrees of freedom)
    from scipy import stats
    ps = {'S1': stats.t.cdf(res['S1']['t_margin'], len(YEARS) - 1), 'S2': stats.t.cdf(res['S2']['t'], len(YEARS) - 1), 'S3': stats.t.cdf(res['S3']['t'], len(YEARS) - 1), 'P1': stats.t.cdf(res['P1']['t'], 13)}
    order = sorted(ps, key=ps.get); adj = {}; run_max = 0.0
    for i, kx in enumerate(order): run_max = max(run_max, min(1.0, (len(order) - i) * ps[kx])); adj[kx] = round(run_max, 5)
    res['holm'] = {k: {'p': round(float(ps[k]), 5), 'p_holm': adj[k]} for k in ps}
    # team resume: carried from the committee fit
    tf = json.load(open(os.path.join(ROOT, 'data', 'cbb_tourney_fit.json')))['selection']['tests']
    res['team_resume'] = {'what': 'held-out at-large log loss of the committee model, a season at a time (data/cbb_tourney_fit.json selection.tests)',
                          'WAB only': tf['WAB only']['llTopk'], 'rating only': tf['rating only']['llTopk'], 't': tf['WAB only']['tVsRating'], 'seasons_better': '%d/11' % tf['WAB only']['seasonsWon']}
    json.dump(res, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
    print(json.dumps(res['holm'])); print(json.dumps(res['team_resume']))


if __name__ == '__main__':
    main()
