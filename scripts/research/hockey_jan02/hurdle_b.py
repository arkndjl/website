# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""S2b of prereg.md: the stay chance and 3Y on the games a player has really played by each point of the season.
    python3 scripts/research/hockey_jan02/hurdle_b.py [skaters|goalies]     # the passed arm's grid goes to /tmp/hurdle_grid_<group>.json
Needs the MoneyPuck summaries in scripts/.cache/nhl/mp (nhl_players.mp_file pulls them)."""
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import harness as H                                     # noqa: E402
import nhl_games as G                                   # noqa: E402
import nhl_players as P                                 # noqa: E402
import nhl_proj_research as R                           # noqa: E402

OUT = os.path.join(HERE, 'results.json')
FS = R.FS
TUNE_TO, FIRST, LAST = 2017, 2012, 2023
ONLY = next((a for a in sys.argv[1:] if a in ('skaters', 'goalies')), None)      # the two groups run side by side


def played(S, hist):
    """{share: {key: (games played by then, his club's games by then)}}; key as in h1_tables ('g' + id for a goalie)"""
    seq = defaultdict(list)
    for g in hist:
        if g['S'] != S or g['po']:
            continue
        by = G._lineups(S).get(str(g['id']), {})
        for t, s in ((g['h'], 'h'), (g['a'], 'a')):
            ids = [x[:-1] for x in by.get(t) or []] + ['g' + str(q[0]) for q in (g.get('gl') or {}).get(s) or [] if q[3]]
            seq[t].append((g['day'], ids))
    out = {}
    for f in FS:
        gp, tg = defaultdict(int), {}
        for v in seq.values():
            v.sort(key=lambda x: x[0])
            k = round(f * len(v))
            for _, ids in v[:k]:
                for i in ids:
                    gp[i] += 1; tg[i] = max(tg.get(i, 0), k)
        out[f] = {i: (n, tg[i]) for i, n in gp.items()}
    return out


def build(rs, grps, fitd, HT, PL, f, rng, files):
    gl = grps == ['G']
    wts, K, gpw = fitd['wts'], fitd['KG'] if gl else fitd['K'], fitd['goalsPerWin']
    ns = R.noise(rs, HT)
    C1 = np.array([[ns['hh'], ns['hw']], [ns['hw'], ns['ww']]])
    n = 1 if f == 1 else R.DRAWS
    A = defaultdict(list)
    for r in rs:
        cur, got = HT[r['S']].get(r['key']), PL[r['S']][f].get(r['key'])
        q0 = files[r['S']]['_ix'][r['id']]
        if not cur or not got or not q0['gp']:
            continue
        fr = min(1.0, got[0] / q0['gp'])
        tf = cur[1] * fr
        if tf / 60 < 100 * f:
            continue
        past = [files.get(r['S'] - j, {}).get('_ix', {}).get(r['id']) for j in (1, 2)]
        h2 = sum(q['toi'] * 82 / R.games(r['S'] - j) for j, q in zip((1, 2), past) if q)
        hist = [HT.get(r['S'] - j, {}).get(r['key']) for j in range(len(wts))]
        den0 = sum(w * h[1] for w, h in zip(wts, hist) if h)
        num0 = sum(w * h[1] * h[0] for w, h in zip(wts, hist) if h)
        pl = fitd['w'].get('gpl' if gl else 'pl', 0) + (fitd['w'].get('pD', 0) if r['grp'] == 'D' else 0)
        h, raw0 = cur[1] / 3600, (num0 + pl * K) / (den0 + K)
        E = rng.multivariate_normal([0, 0], C1 * max(1 / (h * fr) - 1 / h, 0), n) if fr < 1 else np.zeros((n, 2))
        for eh, ew in E:
            hpm = r['hpm'] + (num0 - cur[1] * cur[0] + tf * (cur[0] + eh) + pl * K) / (den0 - (1 - fr) * cur[1] + K) - raw0
            toi82 = tf / 60 * 82 / got[1]
            A['S'].append(r['S']); A['age'].append(r['age']); A['grp'].append(r['grp']); A['key'].append(r['key'])
            A['pw'].append((hpm - r['repl']) * toi82 / 60 / gpw)
            A['pm'].append((r['pmnum'] - r['war'] + (r['wh'] + ew) * tf / 3600 + R.KP * R.MU[r['grp']]) / (r['pmden'] - r['toi'] + tf / 60 + R.KP) * toi82)
            A['r'].append(hpm - r['repl']); A['lt'].append(math.log1p(toi82 / 100)); A['share'].append(min(1.0, got[0] / got[1]))
            A['ph'].append(A['pm'][-1] / toi82 * h2 / 2); A['h2'].append(math.log1p(h2 / 200)); A['h0'].append(float(h2 == 0)); A['prev'].append(past[0]['toi'] if past[0] else 0)
            A['stay'].append(r['stay']); A['il'].append(r['stay3']); A['y'].append(r['y3'])
    return {k: np.array(v) if k in ('grp', 'key') else np.array(v, float) for k, v in A.items()}, n


def hz(A, h):
    a = A['age'] - R.A0
    return np.column_stack([np.ones(len(a)), A['pw'], a, a * a, A['lt'], A['share']] + ([A['h2'], A['h0']] if h else []))


def line(A, grps, h):
    X = R.X('bfull', A, grps)
    return np.column_stack([X, A['h2'], A['h0']] + ([A['ph']] if h == 2 else [])) if h else X


def lfit(X, y):
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1; mu[0], sd[0] = 0, 1
    return {'mu': mu, 'sd': sd, 'b': G.logit_fit((X - mu) / sd, y)}


lp = lambda m, X: G.sig((X - np.array(m['mu'])) / np.array(m['sd']) @ np.array(m['b']))  # noqa: E731
rnd = lambda m: {k: [round(float(x), 5) for x in v] for k, v in m.items()}  # noqa: E731


def worst(p, y):
    return max(abs(p[b].mean() - y[b].mean()) for b in np.array_split(np.argsort(p, kind='stable'), 10))


def main():
    files, hist = R.load(), G.load_hist()
    allr = [r for r in R.rows(files, 2025) if r['n3'] and FIRST <= r['S'] <= LAST]
    ix = lambda S, pid: files.get(S, {}).get('_ix', {}).get(pid)
    for r in allr:
        r['stay'] = float(any(ix(r['S'] + k, r['id']) for k in (1, 2, 3))); r['stay3'] = float(bool(ix(r['S'] + 3, r['id'])))
    fitd = json.load(open(os.path.join(ROOT, 'data', 'nhl_war_fit.json')))
    HT, PL = R.h1_tables(fitd), {S: played(S, hist) for S in range(FIRST, LAST + 1)}
    ef = json.load(open(P.EXITF)) if '--live' not in sys.argv else json.load(open(sys.argv[sys.argv.index('--live') + 1]))
    rng = np.random.default_rng(20270102)
    res, new = {}, {}
    for part, grps in (('skaters', ['F', 'D']), ('goalies', ['G'])):
        if ONLY and part != ONLY:
            continue
        rs = [r for r in allr if (r['grp'] == 'G') == (part == 'goalies')]
        L = {k: defaultdict(list) for k in ('il', 'stay', 'y3')}
        meta, hurt, cal, grid = defaultdict(list), defaultdict(list), {}, {'refit': [], 'hist': [], 'rate': []}
        for f in FS:
            A, n = build(rs, grps, fitd, HT, PL, f, rng, files)
            S = A['S']
            ex = P.exit_at(ef, part, f)
            pr = {'live': (lp(ex['stay'], hz(A, 0)), lp(ex['il'], hz(A, 0)), line(A, grps, 0) @ np.array(ex['cc']))}
            for arm, h in (('refit', 0), ('hist', 1), ('rate', 2)):
                Z, X, o = hz(A, h), line(A, grps, h), [np.zeros(len(S)) for _ in range(3)]
                for s in sorted(set(S)):
                    tr, te = S != s, S == s
                    st = tr & (A['stay'] > 0)
                    o[0][te], o[1][te] = lp(lfit(Z[tr], A['stay'][tr]), Z[te]), lp(lfit(Z[tr], A['il'][tr]), Z[te])
                    o[2][te] = X[te] @ np.linalg.lstsq(X[st], A['y'][st], rcond=None)[0]
                pr[arm] = o
                st = A['stay'] > 0
                grid[arm].append({'f': f, 'cc': [round(float(v), 5) for v in np.linalg.lstsq(X[st], A['y'][st], rcond=None)[0]],
                                  'stay': rnd(lfit(Z, A['stay'])), 'il': rnd(lfit(Z, A['il']))})
            m = lambda v: v.reshape(-1, n).mean(1)
            for a, (ps, pi, c) in pr.items():
                L['stay'][a].append(m(H.logloss(ps, A['stay']))); L['il'][a].append(m(H.logloss(pi, A['il'])))
                L['y3'][a].append(m((ps * c - A['y']) ** 2))
                cal.setdefault(str(f), {})[a] = round(float(worst(pi, A['il'])), 3)
                w = (A['share'] < .5) & (A['prev'] >= (1000 if part == 'skaters' else 2000))
                if f < 1:
                    hurt[a].append(np.stack([pi[w], ps[w] * c[w]]))
            if f < 1:
                hurt['real'].append(np.stack([A['il'][w], A['y'][w]]))
            meta['S'].append(m(S)); meta['key'].append(A['key'][::n]); meta['f'].append(np.full(len(S) // n, f))
        M = {k: np.concatenate(v) for k, v in meta.items()}
        o = res[part] = {'n': int((M['f'] < 1).sum()), 'worstTenth': cal,
                         'hurt': {a: [round(float(x), 2) for x in np.concatenate(v, 1).mean(1)] for a, v in hurt.items()}}
        for k, v in L.items():
            v = {a: np.concatenate(x) for a, x in v.items()}
            for lab, mk in (('tune', (M['S'] <= TUNE_TO) & (M['f'] < 1)), ('held', (M['S'] > TUNE_TO) & (M['f'] < 1)),
                            ('held f=1', (M['S'] > TUNE_TO) & (M['f'] == 1))):
                o.setdefault(k, {})[lab] = {**{a: round(float(x[mk].mean()), 4) for a, x in v.items()},
                                            **{f't {a} v {b}': round(float(H.paired(v[a][mk], v[b][mk], M['key'][mk])['t']), 2)
                                               for a, b in (('refit', 'live'), ('hist', 'live'), ('hist', 'refit'), ('rate', 'live'), ('rate', 'refit'), ('rate', 'hist'))}}
        new[part] = grid
    allres = json.load(open(OUT)); allres.setdefault('S2b', {}).update(res)
    json.dump(allres, open(OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))
    json.dump(new, open(f'/tmp/hurdle_grid_{ONLY}.json', 'w'))


if __name__ == '__main__':
    main()
