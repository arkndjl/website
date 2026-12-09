#!/usr/bin/env python3
"""Dec 9 2026: the ARK Ranking's stand-in for ESPN's forecast, on the inputs with home (prereg.md, second part).
    python3 scripts/research/cbb_bpi_refit_dec09/rank.py   -> data/cbb_bpi_refit_research.json 'rank'
"""
import json, os, sys
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(HERE, '..', 'cbb_rank_bpi_dec09'))
import cbb_games as C
C.bt_logs = lambda season: {}
import test as T9                       # team_bpi()
OUT = os.path.join(ROOT, 'data', 'cbb_bpi_refit_research.json')
REAL = ['eff', 'elo', 'home', 'gc', 'confh', 'hatt', 'bpi', 'mdis']


def main():
    games, btname, d1s, tprior, avs = C.load_all()
    P = json.load(open(C.FIT))['params']
    W, rows = C.run_walk(P, games, tprior, btname, d1s, avs)
    tb = T9.team_bpi(games)
    D, X, y, TX, ty, S, line, tline, d1 = C.matrices(rows, REAL)
    j = REAL.index('bpi')
    fb = X[:, REAL.index('eff')] + C.BPI_HOME * X[:, REAL.index('home')]
    tm = np.array([tb.get(str(g['id']), fb[i]) for i, (g, _, _) in enumerate(D)])
    cov = np.array([str(g['id']) in tb for g, _, _ in D])
    p = {k: np.full(len(y), np.nan) for k in ('game', 'fall', 'team')}
    for s in range(C.SCORE0, C.LAST + 1):
        tr, te = (S < s) & d1, S == s
        b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
        for k, col in (('game', X[:, j]), ('fall', fb), ('team', tm)):
            Xs = X[te].copy(); Xs[:, j] = col[te]
            p[k][te] = Xs @ b
    e = {k: np.abs(v - y) for k, v in p.items()}
    ok = d1 & ~np.isnan(p['fall']); lined = ~np.isnan(line)
    B = {'tune': ok & (S <= C.TUNE_END), 'held': ok & (S > C.TUNE_END), 'heldLined': ok & (S > C.TUNE_END) & lined,
         'tuneCovered': ok & (S <= C.TUNE_END) & cov, 'heldCovered': ok & (S > C.TUNE_END) & cov}
    res = {k: {'n': int(m.sum()), **{f'mae_{a}': round(float(e[a][m].mean()), 4) for a in e},
               't_team_vs_fall': round(C.paired_t(e['team'][m], e['fall'][m]), 2), 't_game_vs_fall': round(C.paired_t(e['game'][m], e['fall'][m]), 2)}
           for k, m in B.items()}
    res['heldSeasonsTeamWorse'] = int(sum(float((e['team'][ok & (S == s)] - e['fall'][ok & (S == s)]).mean()) > 0 for s in range(C.TUNE_END + 1, C.LAST + 1)))
    res['coverage'] = round(float(cov[ok].mean()), 3)
    R = json.load(open(OUT)); R['rank'] = res
    json.dump(R, open(OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
