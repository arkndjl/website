#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md here: a within-team test for ARKPM (next-season stints, each team-game's level out) and four candidates through it
(the Dec 18 RAPM, its within layer, Box Adj, a box prior fit to RAPM), read beside the player and team tests.
-> data/arkpm_within_research.json

    python3 scripts/nba_lineups.py --pull 2013 2026      # the stint cache (not in the repo)
    pip install lightgbm
    python3 scripts/research/arkpm_within_dec21/test.py"""
import datetime as dt, importlib.util, json, math, os, pickle, sys, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
spec = importlib.util.spec_from_file_location('rapm18', os.path.join(ROOT, 'scripts', 'research', 'arkpm_rapm_dec18', 'test.py'))
Q = importlib.util.module_from_spec(spec); spec.loader.exec_module(Q)
R, E, L = Q.R, Q.E, Q.L
NOX = Q.NOX; PAIRS = Q.PAIRS; GS = (.5, 1, 1.5, 2, 3)
TMP = os.path.join(ROOT, 'scripts', '.cache', 'nba', 'arkpm_within_rows.pkl')
OUT = os.path.join(ROOT, 'data', 'arkpm_within_research.json')


def load(S):
    """season S: rows (offense five, defense five as ARKPM ids or None, points, possessions, group, offense team), and
    per ARKPM id possessions by team"""
    gs = [g for g in E.games(S) if g['type'] == 2 and g['final']]
    off, de, num, tm, nm = [], [], [], [], {}
    gi = 0
    for g in gs:
        fn = os.path.join(L.CACHE, f"{g['id']}.json")
        if not os.path.exists(fn): continue
        r = json.load(open(fn))
        if not r or not r.get('st'): continue
        nm.update(r.get('nm') or {}); hs = as_ = 0
        for h5, a5, sec, hp, ap, ph, pa, gt in r['st']:
            if not gt and len(h5) == 5 and len(a5) == 5:
                if ph > 0: off.append(h5); de.append(a5); num.append((hp, ph, 2 * gi, hs - as_)); tm.append((r['h'], r['a']))
                if pa > 0: off.append(a5); de.append(h5); num.append((ap, pa, 2 * gi + 1, as_ - hs)); tm.append((r['a'], r['h']))
            hs += hp; as_ += ap
        gi += 1
    mp = Q.name_map(S, nm)
    f = lambda five: [mp.get(e) for e in five]
    return {'off': [f(x) for x in off], 'de': [f(x) for x in de], 'num': np.array(num, float), 'tm': tm}


def build_rows():
    if os.path.exists(TMP): return pickle.load(open(TMP, 'rb'))
    SR = {S: load(S) for S in range(Q.FIRST, 2027)}
    pickle.dump(SR, open(TMP, 'wb')); return SR


class WT:
    """season S's stints in index form, for fast scoring"""
    def __init__(self, s):
        ids = sorted({p for k in ('off', 'de') for five in s[k] for p in five if p})
        self.ix = {p: i + 1 for i, p in enumerate(ids)}; self.n = len(ids) + 1     # 0 = no value
        self.O = np.array([[self.ix.get(p, 0) for p in five] for five in s['off']])
        self.D = np.array([[self.ix.get(p, 0) for p in five] for five in s['de']])
        a = s['num']; self.y = 100 * a[:, 0] / a[:, 1]; self.w = a[:, 1]; self.g = a[:, 2].astype(int)
        self.sw = np.bincount(self.g, weights=self.w)
        self.ydm = self.dm(self.y)

    def dm(self, v):
        return v - (np.bincount(self.g, weights=self.w * v, minlength=len(self.sw)) / np.maximum(self.sw, 1e-9))[self.g]

    def pred(self, vals):
        o = np.full(self.n, NOX[0]); d = np.full(self.n, NOX[1])
        for p, i in self.ix.items():
            if p in vals: o[i], d[i] = vals[p]
        return o[self.O].sum(1) - d[self.D].sum(1)

    def mse(self, vals):
        e = self.ydm - self.dm(self.pred(vals)); return float(np.average(e ** 2, weights=self.w))

    def cols(self, feats):
        """stint sums of per-player feature vectors (offense features on the offense five, minus defense features on the
        defense five), demeaned"""
        k = len(next(iter(feats.values()))[0]) if feats else 0
        Fo = np.zeros((self.n, k)); Fd = np.zeros((self.n, k))
        for p, i in self.ix.items():
            if p in feats: Fo[i], Fd[i] = feats[p]
        X = np.c_[Fo[self.O].sum(1), -Fd[self.D].sum(1)]
        return np.column_stack([self.dm(X[:, j]) for j in range(X.shape[1])])


def centre(n, adj):
    """minutes-weighted, inside each season-n team: credit moved between teammates only"""
    pl = R.S[n]['p']; by = {}
    for p in adj: by.setdefault(pl[p].get('tm'), []).append(p)
    out = {}
    for t, ids in by.items():
        w = np.array([max(pl[p]['mp'], 1) for p in ids], float); X = np.array([adj[p] for p in ids])
        mu = (X * w[:, None]).sum(0) / w.sum()
        for p, x in zip(ids, X): out[p] = x - mu
    return out


def onfeats(n, s):
    """Box Adj's five features a side for season n's players, from season n's stints"""
    lv = Q.live(n); tot = {p: a + b for p, (a, b) in lv.items()}; pl = R.S[n]['p']
    acc = {}; team = {}
    for o5, d5, (pts, pos, g, lead), (to, td) in zip(s['off'], s['de'], s['num'], s['tm']):
        tq = [tot.get(p, NOX[0] + NOX[1]) for p in o5]; oq = [tot.get(p, NOX[0] + NOX[1]) for p in d5]
        team.setdefault(to, [0, 0, 0, 0]); team[to][0] += pts; team[to][1] += pos
        team.setdefault(td, [0, 0, 0, 0]); team[td][2] += pts; team[td][3] += pos
        for side, five, q_own, q_opp, t in ((0, o5, tq, oq, to), (1, d5, oq, tq, td)):
            for j, p in enumerate(five):
                if not p: continue
                a = acc.setdefault((p, t), np.zeros(8))
                mates = (sum(q_own) - q_own[j]) / 4
                a[0] += pos; a[1] += pos * mates; a[2] += pos * sum(q_opp) / 5
                if side == 0: a[3] += pts; a[4] += pos
                else: a[5] += pts; a[6] += pos
    best = {}
    for (p, t), a in acc.items():
        if p not in best or a[0] > best[p][1][0]: best[p] = (t, a)
    tmean = {}
    for p, (t, a) in best.items():
        if p in tot: tmean.setdefault(t, []).append((tot[p], max(pl[p]['mp'], 1)))
    tmean = {t: sum(x * w for x, w in v) / sum(w for _, w in v) for t, v in tmean.items()}
    F = {}
    for p, (t, a) in best.items():
        if p not in lv or a[4] < 200 or a[6] < 200: continue
        T = team[t]; onn = 100 * (a[3] / a[4] - a[5] / a[6])
        offo, offd = T[1] - a[4], T[3] - a[6]
        offn = 100 * ((T[0] - a[3]) / offo - (T[2] - a[5]) / offd) if offo > 200 and offd > 200 else onn
        base = [a[1] / a[0] - 4 * tmean.get(t, 0) / 5, a[2] / a[0], (a[4] + a[6]) / (T[1] + T[3]), onn - offn]
        F[p] = (np.array([lv[p][0]] + base), np.array([lv[p][1]] + base))
    return F


def label_fit(s, SR):
    """plain ridge RAPM over the three seasons ending s, role-mean prior, penalty 40,000: ARKPM id -> (o, d, possessions)"""
    ss = [x for x in (s - 2, s - 1, s) if x in SR]
    ids = sorted({p for x in ss for k in ('off', 'de') for five in SR[x][k] for p in five if p}); ix = {p: i for i, p in enumerate(ids)}; P = len(ids)
    Qn = 2 * P + 2; A = np.zeros(Qn * Qn); b = np.zeros(Qn); poss = np.zeros(P)
    for x in ss:
        r = SR[x]; a = r['num']; mu = 100 * a[:, 0].sum() / a[:, 1].sum()
        keep = [k for k in range(len(a)) if all(r['off'][k]) and all(r['de'][k])]
        a = a[keep]; m = len(a)
        io = np.array([[ix[p] for p in r['off'][k]] for k in keep]); idf = np.array([[P + ix[p] for p in r['de'][k]] for k in keep])
        I = np.c_[io, idf, np.full(m, 2 * P), np.full(m, 2 * P + 1)]
        V = np.c_[np.ones((m, 10)), (a[:, 2] % 2 == 0).astype(float), np.clip(a[:, 3], -25, 25) / 10]
        y = 100 * a[:, 0] / a[:, 1] - mu - (NOX[0] * 5 - NOX[1] * 5); w = a[:, 1]
        np.add.at(poss, io.ravel(), np.repeat(w, 5)); np.add.at(poss, idf.ravel() - P, np.repeat(w, 5))
        for c in range(0, m, 40000):
            sl = slice(c, c + 40000); i_, v_, w_ = I[sl], V[sl], w[sl]
            A += np.bincount((i_[:, :, None] * Qn + i_[:, None, :]).ravel(), weights=(v_[:, :, None] * v_[:, None, :] * w_[:, None, None]).ravel(), minlength=Qn * Qn)
            b += np.bincount(i_.ravel(), weights=(v_ * (w_ * y[sl])[:, None]).ravel(), minlength=Qn)
    reg = np.full(Qn, 40000.); reg[-2:] = 1e-6
    d = np.linalg.solve(A.reshape(Qn, Qn) + np.diag(reg), b)
    return {p: (NOX[0] + d[i], NOX[1] - d[P + i], poss[i] / 2) for p, i in ix.items()}


POS = ('PG', 'SG', 'SF', 'PF', 'C')


def boxrow(s, p):
    q = R.S.get(s, {}).get('p', {}).get(p) if s in R.S else None
    if not q: return [np.nan] * 9
    g = lambda k: np.nan if q.get(k) is None else float(q[k])
    return [g('oxpm'), g('dxpm'), g('obpm'), g('dbpm'), g('odpm'), g('ddpm'), g('mp'), g('g'), g('age')]


def feat(s, p):
    q = R.S[s]['p'][p]; pos = [float((q.get('pos') or '')[:2].strip('-') == k) for k in POS]
    return boxrow(s, p) + boxrow(s - 1, p) + pos


def box_prior(LAB):
    """season n -> ARKPM id -> (o, d): LightGBM a side on labels of windows ending at or before n, five folds by player"""
    import lightgbm as lgb
    rows = [(s, p, feat(s, p), lab) for s, lb in LAB.items() for p, lab in lb.items() if p in R.S[s]['p'] and lab[2] >= 500]
    prm = dict(objective='regression', learning_rate=.03, num_leaves=15, min_data_in_leaf=40, feature_fraction=.8,
               bagging_fraction=.8, bagging_freq=1, lambda_l2=5, verbose=-1, seed=0)
    fold = lambda p: zlib.crc32(p.encode()) % 5
    out = {}
    for n in PAIRS:
        tr = [r for r in rows if r[0] <= n]; tgt = [p for p in Q.live(n)]
        res = {}
        for k in range(5):
            T = [r for r in tr if fold(r[1]) != k]
            X = np.array([r[2] for r in T]); w = np.array([min(r[3][2], 15000) for r in T])
            mods = [lgb.train(prm, lgb.Dataset(X, np.array([r[3][j] for r in T]), weight=w), 400) for j in (0, 1)]
            ps = [p for p in tgt if fold(p) == k]
            if not ps: continue
            Xp = np.array([feat(n, p) for p in ps]); po, pd = mods[0].predict(Xp), mods[1].predict(Xp)
            for p, a, b in zip(ps, po, pd): res[p] = (float(a), float(b))
        out[n] = res; print('box prior', n, len(res), flush=True)
    return out


def lin_fit(WTS, F, hold, pairs):
    """least squares of live's demeaned miss on the demeaned stint sums of the features, every pair but hold"""
    X = np.vstack([WTS[n + 1].cols(F[n]) for n in pairs if n != hold])
    r = np.concatenate([WTS[n + 1].ydm - WTS[n + 1].dm(WTS[n + 1].pred(Q.live(n))) for n in pairs if n != hold])
    w = np.concatenate([WTS[n + 1].w for n in pairs if n != hold]); sw = np.sqrt(w)
    return np.linalg.lstsq(X * sw[:, None], r * sw, rcond=None)[0]


def apply(n, F, beta, k, centred):
    adj = {p: np.array([fo @ beta[:k], fd @ beta[k:]]) for p, (fo, fd) in F[n].items()}
    if centred: adj = centre(n, adj)
    return {p: (a + adj[p][0], b + adj[p][1]) if p in adj else (a, b) for p, (a, b) in Q.live(n).items()}


def main():
    Q.DEV, Q.CTL, _, _ = Q.build()
    SR = build_rows(); WTS = {S: WT(SR[S]) for S in range(PAIRS[0] + 1, PAIRS[-1] + 2)}
    TP = [n for n in R.TEAMPAIRS if n in PAIRS]
    rng = np.random.default_rng(0); bk = [rng.choice(TP, len(TP)) for _ in range(2000)]
    boot = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in bk])
    base = {n: Q.live(n) for n in PAIRS}
    bp = {n: R.pl_rows(Q.tot(base[n]), n) for n in PAIRS}; bt = {n: R.team_rows(Q.tot(base[n]), n) for n in TP}; bb = boot(bt)
    bw = {n: WTS[n + 1].mse(base[n]) for n in PAIRS}

    def score(V, extra=None):
        w = {n: WTS[n + 1].mse(V[n]) for n in PAIRS}; d = np.array([w[n] - bw[n] for n in PAIRS])
        pv = {n: R.pl_rows(Q.tot(V[n]), n) for n in PAIRS}; tv = {n: R.team_rows(Q.tot(V[n]), n) for n in TP}
        dp = np.array([R.rmse(pv[n]) - R.rmse(bp[n]) for n in PAIRS])
        t = lambda x: float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if x.std() > 0 else 0.0
        o = {'wt': round(float(np.mean(list(w.values()))), 3), 'wtGain': round(float(d.mean()), 4), 'wtT': round(t(d), 2),
             'wtBetter': int((d < 0).sum()), 'player': round(R.rmse(sum(pv.values(), [])), 4), 'playerT': round(t(dp), 2),
             'team': round(R.r2(sum(tv.values(), [])), 4), 'teamP': round(float((boot(tv) > bb).mean()), 3),
             'wtBySeason': {str(n + 1): round(w[n] - bw[n], 4) for n in PAIRS}}
        o.update(extra or {}); print({k: v for k, v in o.items() if k != 'wtBySeason'}, flush=True); return o

    res = {'base': {'wt': round(float(np.mean(list(bw.values()))), 3), 'player': round(R.rmse(sum(bp.values(), [])), 4),
                    'team': round(R.r2(sum(bt.values(), [])), 4), 'wtBySeason': {str(n + 1): round(bw[n], 3) for n in PAIRS}},
           'cand': {}}
    print('live', res['base'], flush=True)
    rapm = lambda n, g: {p: (a + Q.DEV[n][g][p][0], b + Q.DEV[n][g][p][1]) if p in Q.DEV[n][g] else (a, b) for p, (a, b) in base[n].items()}
    for g in ((180, 15000), (180, 50000)):
        res['cand'][f'rapm {g[0]}/{g[1]}'] = score({n: rapm(n, g) for n in PAIRS})
    # RAPM within layer, g picked on the other seasons' WT
    dev = {n: centre(n, {p: np.array(v) for p, v in Q.DEV[n][(180, 15000)].items() if p in base[n]}) for n in PAIRS}
    within = lambda n, k: {p: (a + k * dev[n][p][0], b + k * dev[n][p][1]) if p in dev[n] else (a, b) for p, (a, b) in base[n].items()}
    W = {k: {n: WTS[n + 1].mse(within(n, k)) for n in PAIRS} for k in GS}
    pick = {h: min(GS, key=lambda k: sum(W[k][n] for n in PAIRS if n != h)) for h in PAIRS}
    res['cand']['rapm within'] = score({n: within(n, pick[n]) for n in PAIRS}, {'g': {str(n): pick[n] for n in PAIRS},
                                       'grid': {str(k): round(float(np.mean(list(W[k].values()))), 4) for k in GS}})
    # Box Adj
    F = {n: onfeats(n, SR[n]) for n in PAIRS}
    betas = {h: lin_fit(WTS, F, h, PAIRS) for h in PAIRS}
    res['cand']['box adj'] = score({n: apply(n, F, betas[n], 5, True) for n in PAIRS},
                                   {'beta': [round(float(x), 4) for x in np.median(np.array(list(betas.values())), 0)],
                                    'features': ['own side', 'teammates on court less team', 'opponents on court', 'possession share', 'on-off net']})
    # box prior fit to RAPM
    LAB = {s: label_fit(s, SR) for s in range(Q.FIRST, PAIRS[-1] + 1)}
    BP = box_prior(LAB)
    G = {n: {p: (np.array([BP[n][p][0] - a]), np.array([BP[n][p][1] - b])) for p, (a, b) in base[n].items() if p in BP[n]} for n in PAIRS}
    bet2 = {h: lin_fit(WTS, G, h, PAIRS) for h in PAIRS}
    res['cand']['rapm box prior'] = score({n: apply(n, G, bet2[n], 1, False) for n in PAIRS},
                                          {'w': [round(float(x), 3) for x in np.median(np.array(list(bet2.values())), 0)]})
    res['cand']['rapm box prior alone'] = score({n: {p: BP[n].get(p, v) for p, v in base[n].items()} for n in PAIRS})
    for k, o in res['cand'].items():
        o['wtPass'] = bool(o['wtT'] <= -2); o['call'] = bool(o['wtPass'] and o['playerT'] < 2 and o['teamP'] >= .1)
        o['housePass'] = bool(o['playerT'] <= -2 and o['teamP'] >= .9)
    json.dump(res, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
