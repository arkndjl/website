#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""prereg.md here: OpenRAPM's layered shrink (prior part and games' part, each split into team mean and within-team
deviation, a multiplier each) on pARKPM and the Dec 18 ridge's deviation. -> data/arkpm_openrapm_research.json

    python3 scripts/nba_lineups.py --pull 2013 2026      # the stint cache (not in the repo)
    python3 scripts/research/arkpm_openrapm_dec21/test.py"""
import importlib.util, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
spec = importlib.util.spec_from_file_location('rapm18', os.path.join(ROOT, 'scripts', 'research', 'arkpm_rapm_dec18', 'test.py'))
Q = importlib.util.module_from_spec(spec); spec.loader.exec_module(Q)
R = Q.R
MAIN, ALT = (180, 15000), (180, 50000)
NAMES = ['o_prior_team', 'o_prior_within', 'o_games_team', 'o_games_within',
         'd_prior_team', 'd_prior_within', 'd_games_team', 'd_games_within']


def pieces(n, g):
    """season n: ARKPM id -> the eight pieces (offense then defense: prior team, prior within, games team, games within)"""
    pl = R.S[n]['p']; lv = Q.live(n); dev = Q.DEV[n][g] if g else {}
    raw = {pid: (o, dev.get(pid, (0, 0))[0], d, dev.get(pid, (0, 0))[1]) for pid, (o, d) in lv.items()}
    tm = {}
    for pid in raw: tm.setdefault(pl[pid].get('tm'), []).append(pid)
    out = {}
    for t, ids in tm.items():
        w = np.array([max(pl[p]['mp'], 1) for p in ids], float); X = np.array([raw[p] for p in ids])
        mu = (X * w[:, None]).sum(0) / w.sum()
        for p, x in zip(ids, X):
            out[p] = np.array([mu[0], x[0] - mu[0], mu[1], x[1] - mu[1], mu[2], x[2] - mu[2], mu[3], x[3] - mu[3]])
    return out


def cols(keep):
    return [i for i in range(8) if keep or 'games' not in NAMES[i]]


def player_design(n, pc, ix):
    nx = R.S[n + 1]['p']
    rows = [(pc[p][ix], q['xpm'], q['mp']) for p, q in nx.items() if q['mp'] >= 250 and p in pc]
    return np.array([r[0] for r in rows]), np.array([r[1] for r in rows]), np.array([r[2] for r in rows])


def team_design(n, pc, ix):
    per = [R.team_rows({p: v[i] for p, v in pc.items()}, n) for i in ix]
    X = np.array([[r[0] for r in col] for col in per]).T; y = np.array([r[1] for r in per[0]])
    return X, y


def wls(X, y, w, icpt=False):
    if icpt: X = np.c_[np.ones(len(X)), X]
    sw = np.sqrt(w); return np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0]


def run(g, keep, how, PAIRS, TP, PC):
    ix = cols(keep); out = {'mult': {}}
    pv, tv = {}, {}
    for h in PAIRS:
        if how == 'player':
            D = [player_design(n, PC[n], ix) for n in PAIRS if n != h]
            b = wls(np.vstack([d[0] for d in D]), np.concatenate([d[1] for d in D]), np.concatenate([d[2] for d in D])); a = 0.0
        else:
            D = [team_design(n, PC[n], ix) for n in TP if n != h]
            c = wls(np.vstack([d[0] for d in D]), np.concatenate([d[1] for d in D]), np.ones(sum(len(d[1]) for d in D)), True); a, b = c[0], c[1:]
        out['mult'][str(h)] = [round(float(x), 3) for x in b]
        vals = {p: float(v[ix] @ b) for p, v in PC[h].items()}
        pv[h] = R.pl_rows(vals, h)
        if h in TP: tv[h] = R.team_rows(vals, h)
    return pv, tv, out


def score(pv, tv, base_p, base_t, PAIRS, TP, boot, bb):
    a = {n: R.rmse(pv[n]) for n in PAIRS}; b = {n: R.rmse(base_p[n]) for n in PAIRS}
    d = np.array([a[n] - b[n] for n in PAIRS]); t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))
    return {'player': round(R.rmse(sum(pv.values(), [])), 4), 'playerT': round(t, 2), 'playerBetter': int((d < 0).sum()), 'of': len(d),
            'team': round(R.r2(sum(tv.values(), [])), 4), 'teamP': round(float((boot(tv) > bb).mean()), 3),
            'teamPairsBetter': int(sum(R.r2(tv[n]) > R.r2(base_t[n]) for n in TP))}


def main():
    Q.DEV, Q.CTL, INFO, cov = Q.build()
    PAIRS = Q.PAIRS; TP = [n for n in R.TEAMPAIRS if n in PAIRS]
    base_p = {n: R.pl_rows(Q.tot(Q.live(n)), n) for n in PAIRS}; base_t = {n: R.team_rows(Q.tot(Q.live(n)), n) for n in TP}
    rng = np.random.default_rng(0); bk = [rng.choice(TP, len(TP)) for _ in range(2000)]
    boot = lambda q: np.array([R.r2(sum((q[n] for n in p), [])) for p in bk]); bb = boot(base_t)
    res = {'pieces': NAMES, 'pairs': {'player': PAIRS, 'team': TP},
           'base': {'player': round(R.rmse(sum(base_p.values(), [])), 4), 'team': round(R.r2(sum(base_t.values(), [])), 4)}, 'arms': {}}
    print('live', res['base'], flush=True)
    for gname, g in (('main', MAIN), ('alt', ALT)):
        PC = {n: pieces(n, g) for n in PAIRS}
        for arm, keep, how in (('A', True, 'player'), ('B', True, 'team'), ('C', False, 'player')):
            if gname == 'alt' and arm == 'C': continue
            pv, tv, o = run(g, keep, how, PAIRS, TP, PC); o.update(score(pv, tv, base_p, base_t, PAIRS, TP, boot, bb))
            o['pooledMult'] = [round(float(np.median([v[i] for v in o['mult'].values()])), 3) for i in range(len(cols(keep)))]
            if arm == 'B': o['pass'] = bool(o['teamP'] >= .9 and o['playerT'] < 2)
            else: o['pass'] = bool(o['playerT'] <= -2 and o['teamP'] >= .9)
            res['arms'][f'{arm}' + ('' if gname == 'main' else '_50k')] = o
            print(arm, gname, {k: v for k, v in o.items() if k != 'mult'}, flush=True)
    json.dump(res, open(os.path.join(ROOT, 'data', 'arkpm_openrapm_research.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
