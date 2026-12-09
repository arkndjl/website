#!/usr/bin/env python3
"""Dec 9 2026: the CBB preseason prior's roster FV term (fvtop) against the values it was fit on. prereg.md first.
    python3 scripts/research/cbb_prior_fv_dec09/test.py [arm ...]   -> data/cbb_prior_fv_research.json
Needs /mnt/project-files/cbb/backtest/research_seasons.csv and the Oct 30 models (scripts/data/cbb_prior_fvfit.json).
"""
import copy, json, math, os, sys
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')        # before numpy: four walks side by side, one thread each
from collections import defaultdict
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cbb_games as C
C.bt_logs = lambda season: {}                 # no Barttorvik pulls from here
OUT = os.path.join(ROOT, 'data', 'cbb_prior_fv_research.json')
PRED = os.path.join(HERE, 'pred_{}.json')
ARMS = ['pin', 'skew', 'full', 'drop']
CUR = json.load(open(os.path.join(ROOT, 'data', 'cbb_fit.json')))['models']


def fvtop_hist(mode):
    """{season str: {team: fvtop}} from the research seasons under the current models; mode 'skew' feeds the drivers
    the prior code feeds, 'full' every driver the returner model keeps"""
    import cbb_xpm_hist as XH
    by = C.research_seasons()
    C._FVFIT = CUR
    out, cov = {}, [0, 0]
    for y in range(C.FIRST, C.LAST + 1):
        T = defaultdict(list)
        for pid, r in by[y].items():
            p = by[y - 1].get(pid)
            if p and p['min_per']:
                x = C.research_feats(p, r['team'], full=(mode == 'full'))
                if mode == 'full':
                    x['pxpm'] = XH.get(pid, y - 1, 'px'); cov[0] += x['pxpm'] is not None; cov[1] += 1
                T[r['team']].append(C.player_fv(x, 'returner'))
            elif r['yr'] == 'Fr':
                lr = [-math.log(min(float(v), 500)) for v in (r.get('on3rk'), r.get('rk247')) if v not in (None, '', 'nan') and float(v) > 0]
                l = sum(lr) / len(lr) if lr else -math.log(600)
                T[r['team']].append(C.player_fv({'rg_lrk': l, 'top': max(0.0, l + math.log(25)), 'top5': max(0.0, l + math.log(5)), 'yr': 1.0}, 'newcomer'))
        out[str(y)] = {t: round(sum(sorted(es, reverse=True)[:5]) / len(sorted(es, reverse=True)[:5]) - 20, 3) for t, es in T.items()}
    return out, (cov[0] / cov[1] if cov[1] else None)


def run(arm):
    games, btname, d1s, tprior, avs = C.load_all()
    F = json.load(open(C.FIT)); P = F['params']
    FEATS = [f for f in F['feats'] if f not in ('inj', 'pinj')]      # both 0 on every row without the Barttorvik game logs
    info = {}
    serve = None
    if arm in ('skew', 'full'):
        fv, cov = fvtop_hist(arm)
        alt = copy.deepcopy(tprior)
        for s, d in fv.items():
            for t, v in d.items():
                if t in alt.get(s, {}):
                    alt[s][t]['fvtop'] = v
        info['pxpmCoverage'] = cov
        v26 = np.array(list(fv['2026'].values())); info['fvtop2026'] = [round(float(v26.mean()), 3), round(float(v26.std()), 3)]
        if arm == 'full':
            tprior = alt
        else:
            serve = alt
    if arm == 'drop':
        C.PRIOR_F = [k for k in C.PRIOR_F if k != 'fvtop']
    if serve is not None:
        orig = C.Walk.season_prior
        def season_prior(self, s, teams):
            keep = self.tprior
            self.tprior = serve; out, _ = orig(self, s, teams)
            self.tprior = keep; _, feats = orig(self, s, teams)
            return out, feats
        C.Walk.season_prior = season_prior
    W, rows = C.run_walk(P, games, tprior, btname, d1s, avs)
    D, Xm, y, TX, ty, S, line, tline, d1 = C.matrices(rows, FEATS)
    p = C.walk_pred(Xm, y, S, d1)
    json.dump({'id': [g['id'] for g, _, _ in D], 'p': [None if np.isnan(v) else round(float(v), 4) for v in p], 'y': y.tolist(), 'S': S.tolist(),
               'line': [None if np.isnan(v) else float(v) for v in line], 'd1': d1.tolist(), 'date': [g['date'][:10] for g, _, _ in D],
               'priorCoef': W.prior_coef(C.LAST + 1), 'info': info}, open(PRED.format(arm), 'w'))
    return arm


def score():
    R = {a: json.load(open(PRED.format(a))) for a in ARMS if os.path.exists(PRED.format(a))}
    b = R['pin']; y = np.array(b['y']); S = np.array(b['S']); d1 = np.array(b['d1'])
    line = np.array([np.nan if v is None else v for v in b['line']])
    e = {a: np.abs(np.array([np.nan if v is None else v for v in r['p']]) - y) for a, r in R.items()}
    ok = d1 & ~np.isnan(e['pin'])
    mon = np.array([int(d[5:7]) for d in b['date']])
    blocks = {'tune': ok & (S >= C.SCORE0) & (S <= C.TUNE_END), 'held': ok & (S > C.TUNE_END),
              'heldLined': ok & (S > C.TUNE_END) & ~np.isnan(line),
              'heldNovDec': ok & (S > C.TUNE_END) & ((mon == 11) | (mon == 12)),
              'heldNovDecLined': ok & (S > C.TUNE_END) & ((mon == 11) | (mon == 12)) & ~np.isnan(line),
              'heldBigLine': ok & (S > C.TUNE_END) & (np.abs(np.nan_to_num(line)) >= 15)}
    res = {'arms': {}, 'n': {k: int(m.sum()) for k, m in blocks.items()}}
    for a in R:
        res['arms'][a] = {'info': R[a]['info'], 'priorCoefNext': {k: round(v, 4) for k, v in R[a]['priorCoef'].items()} if isinstance(R[a]['priorCoef'], dict) else R[a]['priorCoef']}
        for k, m in blocks.items():
            res['arms'][a][k] = {'mae': round(float(e[a][m].mean()), 4), 'dMae': round(float((e[a][m] - e['pin'][m]).mean()), 4),
                                 't': round(C.paired_t(e[a][m], e['pin'][m]), 2) if a != 'pin' else 0.0}
        res['arms'][a]['heldSeasonsWorse'] = int(sum(float((e[a][ok & (S == s)] - e['pin'][ok & (S == s)]).mean()) > 0 for s in range(C.TUNE_END + 1, C.LAST + 1)))
    lm = blocks['heldLined']; res['heldLineMae'] = round(float(np.abs(line[lm] - y[lm]).mean()), 4)
    json.dump(res, open(OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    arms = [a for a in sys.argv[1:] if a in ARMS] or ARMS
    if 'score' not in sys.argv:
        with Pool(min(4, len(arms)), maxtasksperchild=1) as pool:
            for a in pool.imap_unordered(run, arms):
                print('done', a, flush=True)
    score()
