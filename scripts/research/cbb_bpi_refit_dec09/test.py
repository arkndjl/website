#!/usr/bin/env python3
"""Dec 9 2026: the CBB game weights against the forecasts they are served with. prereg.md first.
    python3 scripts/research/cbb_bpi_refit_dec09/test.py   -> data/cbb_bpi_refit_research.json
"""
import json, os, sys
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cbb_games as C
C.bt_logs = lambda season: {}
OUT = os.path.join(ROOT, 'data', 'cbb_bpi_refit_research.json')
FALL = ['eff', 'elo', 'gc', 'confh', 'hatt', 'bpi', 'mdis']
REAL = ['eff', 'elo', 'home', 'gc', 'confh', 'hatt', 'bpi', 'mdis']
REGIME = 2025


def main():
    games, btname, d1s, tprior, avs = C.load_all()
    F = json.load(open(C.FIT)); P = F['params']
    W, rows = C.run_walk(P, games, tprior, btname, d1s, avs)
    real = {g['id']: x['bpi'] for g, x, _ in rows}
    cover = {}
    for g, x, _ in rows:
        c = cover.setdefault(g['season'], [0, 0]); c[1] += 1; c[0] += abs(x['bpi'] - x['eff'] - C.BPI_HOME * x['home']) > 1e-9
    # real
    D, Xr, y, TX, ty, S, line, tline, d1 = C.matrices(rows, REAL)
    pr = C.walk_pred(Xr, y, S, d1)
    # real25: regime columns ahead of mdis (mdis stays last; taken from the real design)
    I = (S >= REGIME).astype(float)
    j = {f: i for i, f in enumerate(REAL)}
    X25 = np.column_stack([Xr[:, :-1], Xr[:, j['eff']] * I, Xr[:, j['bpi']] * I, Xr[:, j['home']] * I, Xr[:, -1]])
    p25 = pr.copy()
    for s in range(REGIME + 1, C.LAST + 1):
        tr, te = (S < s) & d1, S == s
        p25[te] = X25[te] @ np.linalg.lstsq(X25[tr], y[tr], rcond=None)[0]
    # fall: the stand-in on every row
    for g, x, _ in rows:
        x['bpi'] = x['eff'] + C.BPI_HOME * x['home']
    D, Xf, y, TX, ty, S, line, tline, d1 = C.matrices(rows, FALL)
    pf = C.walk_pred(Xf, y, S, d1)
    # skew: fall's weights, the scored season served the real forecast (mdis as fall built it)
    Xs = Xf.copy(); Xs[:, FALL.index('bpi')] = np.array([real[g['id']] for g, _, _ in D])
    ps = np.full(len(y), np.nan)
    for s in range(C.SCORE0, C.LAST + 1):
        tr, te = (S < s) & d1, S == s
        ps[te] = Xs[te] @ np.linalg.lstsq(Xf[tr], y[tr], rcond=None)[0]
    e = {k: np.abs(p - y) for k, p in (('fall', pf), ('skew', ps), ('real', pr), ('real25', p25))}
    ok = d1 & ~np.isnan(pf) & ~np.isnan(pr)
    lined = ~np.isnan(line)
    mon = np.array([int(g['date'][5:7]) for g, _, _ in D])
    B = {'tune': ok & (S >= C.SCORE0) & (S <= C.TUNE_END), 'held': ok & (S > C.TUNE_END), 'heldLined': ok & (S > C.TUNE_END) & lined,
         'heldNovDecLined': ok & (S > C.TUNE_END) & lined & ((mon == 11) | (mon == 12)),
         's2025_26': ok & (S >= 2025), 's2025_26Lined': ok & (S >= 2025) & lined, 's2026': ok & (S == 2026), 's2026Lined': ok & (S == 2026) & lined}
    res = {'n': {k: int(m.sum()) for k, m in B.items()}, 'arms': {}, 'vs': {},
           'coverage': {int(s): round(c[0] / c[1], 3) for s, c in sorted(cover.items())},
           'lineMae': {k: round(float(np.abs(line[m & lined] - y[m & lined]).mean()), 4) for k, m in B.items()}}
    for a in e:
        res['arms'][a] = {k: {'mae': round(float(e[a][m].mean()), 4), 'dMae': round(float((e[a][m] - e['fall'][m]).mean()), 4),
                              't': round(C.paired_t(e[a][m], e['fall'][m]), 2) if a != 'fall' else 0.0} for k, m in B.items()}
        res['arms'][a]['heldSeasonsWorse'] = int(sum(float((e[a][ok & (S == s)] - e['fall'][ok & (S == s)]).mean()) > 0 for s in range(C.TUNE_END + 1, C.LAST + 1)))
    res['vs']['real25_real'] = {k: {'dMae': round(float((e['real25'][m] - e['real'][m]).mean()), 4), 't': round(C.paired_t(e['real25'][m], e['real'][m]), 2)}
                                for k, m in B.items() if k.startswith('s20')}
    res['vs']['real25_fall'] = {k: {'dMae': round(float((e['real25'][m] - e['fall'][m]).mean()), 4), 't': round(C.paired_t(e['real25'][m], e['fall'][m]), 2)}
                                for k, m in B.items() if k.startswith('s20')}
    # every D-I season's weights, as the fit writes them
    tr = ok | ((S < C.SCORE0) & d1 & (S > C.FIRST))
    res['weights'] = {'real': dict(zip(REAL, np.round(np.linalg.lstsq(Xr[tr], y[tr], rcond=None)[0], 4).tolist())),
                      'real0': dict(zip(REAL[:-1], np.round(np.linalg.lstsq(Xr[tr][:, :-1], y[tr], rcond=None)[0], 4).tolist())),
                      'fall': dict(zip(FALL, np.round(np.linalg.lstsq(Xf[tr], y[tr], rcond=None)[0], 4).tolist())),
                      'fall0': dict(zip(FALL[:-1], np.round(np.linalg.lstsq(Xf[tr][:, :-1], y[tr], rcond=None)[0], 4).tolist())),
                      'real25': dict(zip(REAL[:-1] + ['eff25', 'bpi25', 'home25', 'mdis'], np.round(np.linalg.lstsq(X25[tr], y[tr], rcond=None)[0], 4).tolist()))}
    b = np.linalg.lstsq(Xr[tr], y[tr], rcond=None)[0]; r = y[tr] - Xr[tr] @ b
    cov = (r @ r / (tr.sum() - len(b))) * np.linalg.inv(Xr[tr].T @ Xr[tr])
    res['weights']['realT'] = {f: round(float(v / np.sqrt(cov[i, i])), 1) for i, (f, v) in enumerate(zip(REAL, b))}
    res['weights']['realSd'] = round(float(np.std((pr - y)[ok])), 2)
    res['shipped'] = json.load(open(C.FIT)).get('bpiRefit', {}).get('before') or {'feats': F['feats'], 'coef': F['coef']}
    json.dump(res, open(OUT, 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
