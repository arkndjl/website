#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""How the CFB board reads the big boards: rank by date, weight, fit as served, unlisted, odds by tier, OL / CB / S (prereg.md).

    python3 scripts/draft_backtest.py; python3 scripts/cfb_draft_pct_backtest.py     # DraftTek, PFF's dated boards, picks
    node scripts/cfb_fv_refit.mjs --dist2 --dist=scripts/.cache/fvdist/cfb_rows2.json
    python3 scripts/research/fv_boards_dec23/test.py                                # -> results.json
"""
import collections, csv, datetime, json, math, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for p in ('scripts', 'scripts/research/mocks_nov23'): sys.path.insert(0, os.path.join(ROOT, p))
import fv_dist_fit as D, names as N, nfl_data as ND, cfb_horizon as HZ
CLS = [2019, 2020, 2021, 2022, 2023]; WT = 0.5
FAM = {'QB': 'QB', 'RB': 'SK', 'WR': 'SK', 'TE': 'SK', 'EDGE': 'F7', 'DL': 'F7', 'LB': 'F7', 'OL': 'OL', 'CB': 'DB', 'S': 'DB'}


def cons_fv(r):
    r = np.maximum(1, np.asarray(r, float))
    return np.clip(np.where(r >= 27, 80 - 8.7 * np.log(r / 2.7), 60 - np.log(r / 27) / 0.173), 30, 80)


# ---- boards
def winter():
    """{draft: (date, {(key, family): rank}, rows)}: PFF's dated board nearest Dec 23, October to February"""
    V, out = ND.pff_versions(), {}
    for y in range(2020, 2025):
        day = datetime.date(y - 1, 12, 23)
        c = [v for v in V[y] if f'{y - 1}-10-01' <= v[0] <= f'{y}-02-29']
        d, P = min(c, key=lambda v: abs((datetime.date.fromisoformat(v[0]) - day).days))
        rows = []
        for p in P:
            g = ND.NGRP.get(p.get('position'))
            if p.get('pff_rank') and g in FAM: rows.append({'name': f"{p.get('first_name', '')} {p.get('last_name', '')}".strip() or p['name'], 'g': g, 'rank': p['pff_rank'], 'team': p.get('college')})
        out[y] = (d, rows)
    return out


def final():
    out = collections.defaultdict(list)
    for r in json.load(open(os.path.join(ND.DR, 'boards.json'))):
        g = ND.NGRP.get(r['pos']) or {'OT': 'OL', 'OG': 'OL', 'OC': 'OL', 'DL1T': 'DL', 'DL3T': 'DL', 'DL5T': 'DL', 'NT': 'DL', 'WRS': 'WR', 'FS': 'S', 'SS': 'S', 'CBN': 'CB', 'LBS': 'LB', 'ILB': 'LB', 'OLB': 'EDGE', 'EDGE': 'EDGE'}.get(r['pos'])
        out[r['year']].append({'name': r['name'], 'g': g, 'rank': r['rank'], 'team': r['school']})
    return out


def look(rows):
    d = {}
    for r in rows: d.setdefault((N.key(r['name']), FAM.get(r['g'])), r['rank'])
    n = collections.Counter(N.key(r['name']) for r in rows)
    for r in rows:
        if n[N.key(r['name'])] == 1: d.setdefault(N.key(r['name']), r['rank'])
    return d


get = lambda d, name, g: d.get((N.key(name), FAM[g])) or d.get(N.key(name))


# ---- the outcome odds (scripts/fv_dist_fit.py's model with the shipped spread terms)
def terms():
    base, extra = D.cfb_terms(); return [t for t in base + extra if t[0] in ('under', 'early', 'walkon', 'cons')]


TT = terms()


def fit(rows, x):
    y = np.array([r['y'] for r in rows]); m = D.Model(1 + len(D.HINGES), len(TT)).fit(D.loc_x(x), D.scale_z(rows, TT), np.array([D.bin_of(v) for v in y]))
    return m, np.array(D.bin_stats(y)[0])


def odds(M, rows, x): return M[0].predict(D.loc_x(x), D.scale_z(rows, TT))


def mean(M, rows, x): return np.clip(odds(M, rows, x) @ M[1], 20, 80)


def paired(rows, a, b, grade, top_all=None):
    """a: the board today, b: the arm (headlines). Squared error, clustered by player; by class; the 45+ rows and the top 32 a class"""
    y = np.array([r['y'] for r in rows]); d = (a - y) ** 2 - (b - y) ** 2; c = np.array([r['cls'] for r in rows])
    k = [r['name'] + r['g'] for r in rows]; s = collections.defaultdict(float); mu = d.mean()
    for i, v in zip(k, d): s[i] += v - mu
    se = math.sqrt(sum(v * v for v in s.values())) / len(d); by = {int(q): round(float(d[c == q].mean()), 2) for q in sorted(set(c))}
    hi = grade >= 45; top = np.zeros(len(d), bool)
    for q in set(c): i = np.where(c == q)[0]; top[i[np.argsort(-grade[i])[:32]]] = True
    f = lambda m: {'n': int(m.sum()), 'given': round(float(a[m].mean()), 1), 'arm': round(float(b[m].mean()), 1), 'became': round(float(y[m].mean()), 1), 'gain': round(float(d[m].mean()), 2)}
    dc = np.array(list(by.values()))
    return {'n': len(d), 'mse': [round(float(((a - y) ** 2).mean()), 2), round(float(((b - y) ** 2).mean()), 2)], 't': round(float(mu / se), 2) if se else 0.0,
            'tClass': round(float(dc.mean() / (dc.std(ddof=1) / math.sqrt(len(dc)))), 2) if dc.std() else 0.0, 'by': by, 'better': f"{int((dc > 0).sum())}/{len(dc)}", 'all': f(np.ones(len(d), bool)), '45+': f(hi), 'top32': f(top)}


def main():
    W, F = winter(), final(); wl = {y: look(W[y][1]) for y in W}; fl = {y: look(F[y]) for y in F}
    R = []
    for r in json.load(open(os.path.join(D.CACHE, 'cfb_rows2.json'))):
        if r['last'] > 2023: continue          # drafts past 2024 have one NFL season
        dr = r['s'] + 1
        r['w'] = get(wl[dr], r['name'], r['g']); r['f'] = r['dt'] if r['final'] else get(fl[dr], r['name'], r['g'])
        r['y'] = D.fv_of_av(r['av']); r['cls'] = r['last']; r['x'] = r['fc'] if r['dt'] else r['fm']; R.append(r)
    x = np.array([r['x'] for r in R]); c = np.array([r['cls'] for r in R]); fm = np.array([r['fm'] for r in R]); out = {}
    out['boards'] = {y: [W[y][0], len(W[y][1])] for y in W}
    base = {q: fit([r for r in R if r['cls'] != q], x[c != q]) for q in CLS}

    # rows on the winter board
    wi = [i for i, r in enumerate(R) if r['w']]; WR = [{**R[i], 'dt': 1} for i in wi]; wc = c[wi]; wfm = fm[wi]; wr = np.array([r['w'] for r in WR], float)
    blend = lambda rank, w=WT: wfm + (cons_fv(rank) - wfm) * w
    x0 = blend(wr); oof = lambda xx, M=base: np.array([mean(M[q], [r], [v])[0] for q, r, v in zip(wc, WR, xx)])
    a = oof(x0)
    # R
    xr = np.zeros(len(WR)); ab = {}
    pr = {y: [(math.log(p['rank']), math.log(min(600, get(fl[y], p['name'], p['g']) or 600))) for p in W[y][1]] for y in W}
    for q in CLS:
        P = np.array([z for y in W if y != q + 1 for z in pr[y]]); b1, b0 = np.polyfit(P[:, 0], P[:, 1], 1); ab[q + 1] = [round(float(b0), 3), round(float(b1), 3)]
        xr[wc == q] = blend(np.exp(b0 + b1 * np.log(wr)))[wc == q]
    out['R'] = {**paired(WR, a, oof(xr), x0), 'line': ab}
    # W
    G = [.2, .3, .4, .5, .6, .7, .85, 1.0]; y = np.array([r['y'] for r in WR]); E = {w: oof(blend(wr, w)) for w in G}; b = np.zeros(len(WR)); pick = {}
    for q in CLS:
        w = min(G, key=lambda w: ((E[w] - y)[wc != q] ** 2).mean()); pick[q] = w; b[wc == q] = E[w][wc == q]
    out['W'] = {**paired(WR, a, b, x0), 'pick': pick, 'grid': {w: round(float(((E[w] - y) ** 2).mean()), 2) for w in G}}
    # S: every row on its winter footing (off the winter board = the model grade)
    xs = np.array([r['fm'] + (float(cons_fv(r['w'])) - r['fm']) * WT if r['w'] else r['fm'] for r in R]); RS = [{**r, 'dt': 1 if r['w'] else None} for r in R]
    S = {q: fit([r for r in RS if r['cls'] != q], xs[c != q]) for q in CLS}
    out['S'] = paired(WR, a, oof(x0, S), x0)
    # U
    un = np.array([r['years'] >= 2.5 and not r['w'] and not (r['f'] and r['f'] <= 400) for r in R]); Y = np.array([r['y'] for r in R])
    P0 = np.zeros(len(R))
    for q in CLS: m = c == q; P0[m] = mean(base[q], [r for r in R if r['cls'] == q], x[m])
    pull = lambda k, f: np.where(un & (x > f), x - k * (x - f), x); arms = [(k, f) for f in (30, 40) for k in (.25, .5, .75, 1.0)]
    b = np.zeros(len(R)); pick = {}
    for q in CLS:
        best = (None, None); tr = [p for p in CLS if p != q]
        for A in [(0, 30)] + arms:
            xx = pull(*A); e = 0
            for p in tr:
                M = fit([r for r in R if r['cls'] not in (q, p)], xx[(c != q) & (c != p)]); m = (c == p) & un & (x >= 30); e += ((mean(M, [R[i] for i in np.where(m)[0]], xx[m]) - Y[m]) ** 2).sum()
            if best[0] is None or e < best[0]: best = (e, A)
        pick[q] = best[1]; xx = pull(*best[1]); M = fit([r for r in R if r['cls'] != q], xx[c != q]); m = c == q; b[m] = mean(M, [r for r in R if r['cls'] == q], xx[m])
    m = un & (x >= 30); sub = lambda m: [R[i] for i in np.where(m)[0]]
    out['U'] = {**paired(sub(m), P0[m], b[m], x[m]), 'pick': {q: list(v) for q, v in pick.items()}, 'allRows': paired(R, P0, b, x)}
    e = np.array([r['years'] >= 2.5 for r in R])
    out['U']['bands'] = {('listed' if l else 'unlisted') + f' {lo}-{hi}': [int(mm.sum()), round(float(P0[mm].mean()), 1), round(float(Y[mm].mean()), 1)]
                         for l in (0, 1) for lo, hi in ((30, 35), (35, 40), (40, 45), (45, 50), (50, 81)) for mm in [e & (un != bool(l)) & (x >= lo) & (x < hi)] if mm.sum() > 4}
    # O
    T = D.TIERS; lg = lambda p: np.log(np.clip(p, 1e-5, 1 - 1e-5) / (1 - np.clip(p, 1e-5, 1 - 1e-5)))
    def tail(M, rows, xx): Q = odds(M, rows, xx); ed = [20] + D.EDGES; return np.stack([Q[:, [j for j, v in enumerate(ed) if v >= t]].sum(1) for t in T], 1)
    hit = np.stack([Y >= t for t in T], 1).astype(float); la = np.zeros((len(R), 4)); lb = la.copy(); co = {}
    LL = lambda p, h: -(h * np.log(np.clip(p, 1e-5, 1)) + (1 - h) * np.log(np.clip(1 - p, 1e-5, 1)))
    def logit(z, h):
        t = np.array([0., 1.]); X = np.stack([np.ones(len(z)), z], 1)
        for _ in range(30): p = 1 / (1 + np.exp(-X @ t)); H = (X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(2); t = t + np.linalg.solve(H, X.T @ (h - p))
        return t
    for q in CLS:
        Z = np.zeros((len(R), 4))
        for p in CLS:
            if p == q: continue
            m = c == p; Z[m] = tail(fit([r for r in R if r['cls'] not in (q, p)], x[(c != q) & (c != p)]), sub(m), x[m])
        m = c == q; pt = tail(base[q], sub(m), x[m]); la[m] = LL(pt, hit[m]); co[q] = []
        for j in range(4):
            t = logit(lg(Z[c != q, j]), hit[c != q, j]); co[q].append([round(float(v), 2) for v in t]); lb[m, j] = LL(1 / (1 + np.exp(-(t[0] + t[1] * lg(pt[:, j])))), hit[m, j])
    d = (la - lb).mean(1); cl = np.array([d[c == q].mean() for q in CLS]); s = collections.defaultdict(float)
    for r, v in zip(R, d): s[r['name'] + r['g']] += v - d.mean()
    hi = x >= 55
    out['O'] = {'ll': [round(float(la.mean()), 5), round(float(lb.mean()), 5)], 't': round(float(d.mean() * len(d) / math.sqrt(sum(v * v for v in s.values()))), 2), 'tClass': round(float(cl.mean() / (cl.std(ddof=1) / 5 ** .5)), 2),
                'better': f'{int((cl > 0).sum())}/5', '55+': [int(hi.sum()), round(float(d[hi].mean()), 4)], 'coef': co}
    # P
    PK = [r for r in csv.DictReader(open(os.path.join(ND.DR, 'draft_picks.csv')))]; h = HZ.horizon(PK, 2025)
    B = []
    for yr in range(2020, 2025):
        pk = [{'name': r['pfr_player_name'], 'team': r['college'], 'av': (float(r['w_av'] or 0) / (2025 - yr + 1)) / h(yr)} for r in PK if int(r['season']) == yr]
        M = N.Matcher(pk, name='name', team='team', pos=None)
        for p in F[yr]:
            if p['rank'] > 300 or p['g'] not in FAM: continue
            k = M.find(p['name'], p['team'])[0]; B.append({'name': p['name'], 'g': p['g'], 'cls': yr - 1, 'rank': p['rank'], 'y': D.fv_of_av(k['av'] if k else 0.0), 'hit': bool(k)})
    by = np.array([r['y'] for r in B]); bc = np.array([r['cls'] for r in B]); L = np.log([r['rank'] for r in B]); X0 = np.stack([np.ones(len(B)), L, L * L], 1); X1 = np.column_stack([X0] + [[float(r['g'] == g) for r in B] for g in ('OL', 'CB', 'S')])
    pa, pb = np.zeros(len(B)), np.zeros(len(B))
    for q in CLS:
        tr = bc != q
        for X, o in ((X0, pa), (X1, pb)): o[~tr] = X[~tr] @ np.linalg.lstsq(X[tr], by[tr], rcond=None)[0]
    pos = {g: [int(mm.sum()), round(float(pa[mm].mean()), 1), round(float(by[mm].mean()), 1), round(float(by[mm & (np.array([r['rank'] for r in B]) <= 64)].mean() - pa[mm & (np.array([r['rank'] for r in B]) <= 64)].mean()), 1)] for g in FAM for mm in [np.array([r['g'] == g for r in B])]}
    out['P'] = {**paired(B, pa, pb, pa), 'coef': [round(float(v), 2) for v in np.linalg.lstsq(X1, by, rcond=None)[0]], 'matched': round(float(np.mean([r['hit'] for r in B if r['rank'] <= 100])), 3), 'pos': pos}
    # Holm over the six, one-sided normal p on t
    p = {k: 0.5 * math.erfc(out[k]['t'] / math.sqrt(2)) for k in 'RWSUOP'}; run = 0
    for i, k in enumerate(sorted(p, key=p.get)): run = max(run, min(1, p[k] * (6 - i))); out[k]['holm'] = round(run, 4)
    json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
    for k in out: print(k, json.dumps(out[k]))


if __name__ == '__main__': main()
