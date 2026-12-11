"""NHL short-window form term (prereg.md, the NHL arm). python3 scripts/research/nba_form_dec11/nhl_form.py

On nhl_games.py's own walk (shipped params and inputs from data/nhl_games_fit.json, hist_moves for rv), each candidate
added as one column beside the shipped inputs, walk-forward logit on win (the model's score) and OLS on margin:
- x10 / x20: the xG rating (OD, shipped hl 120 days) on a 10 / 20 day half-life, short minus shipped, home minus away
- g10 / g20: the goals rating (shipped ghl 30 days) the same way
- c5: cover form, decayed (5-game half-life) mean of win minus the closing no-vig chance, home minus away
All reset at each new season. Pick on 2017-23 (the fit's split for non-market inputs) by paired log-loss t; pass if
tuning t <= -1.5 and 2024-26 held out falls with t <= -1.5. 2026-27 (S 2027) is the lockbox and is never scored.
The healthy / injured arm has no NHL analogue: no injury-report term exists in the history walk (rv is the last
lineup dressed), so it is skipped.
"""
import json, os, sys, time
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nhl_games as N
import harness as H

SHORT = {'x10': ('xg', 10.0), 'x20': ('xg', 20.0), 'g10': ('g', 10.0), 'g20': ('g', 20.0)}
CANDS = list(SHORT) + ['c5']


class M(N.Model):
    def __init__(self, P):
        super().__init__(P)
        self.sh = {k: N.OD(hl, 0.0, P['pen']) for k, (_, hl) in SHORT.items()}
        self.cv = defaultdict(lambda: [0.0, 0.0]); self.ca = 0.5 ** (1 / 5)

    def advance(self, day, S):
        new = self.S is not None and S != self.S
        prev = self.day
        super().advance(day, S)
        if new:
            for e in self.sh.values():
                e.season()                       # carry 0: reset
            self.cv.clear()
        elif prev is not None and day > prev:
            n = N._days(prev, day)
            for e in self.sh.values():
                e.step(n)

    def feats(self, g, *a, **k):
        f = super().feats(g, *a, **k)
        h, aw = g['h'], g['a']
        for nm, (base, _) in SHORT.items():
            f[nm] = self.sh[nm].net(h, aw) - f[base]
        cr = lambda t: self.cv[t][0] / (self.cv[t][1] + 1.0)
        f['c5'] = cr(h) - cr(aw)
        return f

    def update(self, g):
        super().update(g)
        if g.get('hs') is None:
            return
        x = g.get('x')
        if x:
            xh, xa = x['h'], x['a']
            w = 1.0 - self.P.get('ppw', 1.0)
            for nm, (base, _) in SHORT.items():
                if base == 'xg':
                    self.sh[nm].add(g['h'], g['a'], xh[0] - w * xh[5], xa[0] - w * xa[5])
                else:
                    self.sh[nm].add(g['h'], g['a'], xh[2], xa[2])
        c = g.get('c') or {}
        if c.get('p') is not None:
            e = float(g['hs'] > g['as']) - c['p']
            for t, s in ((g['h'], e), (g['a'], -e)):
                v = self.cv[t]; v[0] = v[0] * self.ca + s; v[1] = v[1] * self.ca + 1


def main():
    t0 = time.time()
    fit = json.load(open(N.FIT))
    P, base = fit['params'], list(fit['feats'])
    hist = N.load_hist()
    hist = [g for g in hist if g['S'] < 2027]               # lockbox
    m = M(P); m.moves = N.hist_moves(hist)
    rows = []
    for g in hist:
        m.advance(g['day'], g['S'])
        if g['S'] >= N.SCORE_FROM and g.get('hs') is not None:
            rows.append((g, m.feats(g)))
        m.update(g)
    print('rows', len(rows), 'walk s', round(time.time() - t0), flush=True)
    S, y, mg, tot, pc, tc, day = N.arrays(rows)
    first = N.SCORE_FROM + 1
    tune = (S >= first) & (S <= N.TUNE[1]); tune2 = (S >= N.TUNE[0]) & (S <= N.TUNE[1]); held = S >= N.HOLD_FROM
    Xb = N.design(rows, base)
    pb = N.walk_logit(Xb, y, S, first); mb = N.walk_ols(Xb, mg, S, first)
    lb, ab = H.logloss(pb, y), np.abs(mb - mg)
    out = {'base': base, 'params': {k: P[k] for k in ('hl', 'ghl')}, 'split': {'tune': f'{first}-{N.TUNE[1]}',
           'tune2': f'{N.TUNE[0]}-{N.TUNE[1]}', 'held': f'{N.HOLD_FROM}-{int(S.max())}'},
           'cover': {nm: round(float(np.mean([f[nm] != 0 for _, f in rows][0:])), 3) for nm in CANDS},
           'c5Lined': {s: round(float(np.mean([f['c5'] != 0 for g, f in rows if g['S'] == s])), 3)
                       for s in map(int, sorted(set(S)))},
           'cands': {}}

    def blk(k, lp, la):
        rl = H.paired(lp[k], lb[k], day[k]); ra = H.paired(la[k], ab[k], day[k])
        return {'n': int(k.sum()), 'll': round(float(lb[k].mean()), 5), 'llWith': round(float(lp[k].mean()), 5),
                't': round(rl['t'], 2), 'mae': round(float(ab[k].mean()), 4), 'maeWith': round(float(la[k].mean()), 4),
                'tMae': round(ra['t'], 2)}
    for c in CANDS:
        X = N.design(rows, base + [c])
        p = N.walk_logit(X, y, S, first); mh = N.walk_ols(X, mg, S, first)
        lp, la = H.logloss(p, y), np.abs(mh - mg)
        tr = S < N.HOLD_FROM
        r = {'tune': blk(tune, lp, la), 'tune2123': blk(tune2, lp, la), 'hold': blk(held, lp, la),
             'coef': round(float(N.logit_fit(X[tr & (S >= first)], y[tr & (S >= first)])[-1]), 4),
             'mcoef': round(float(np.linalg.lstsq(X[tr & (S >= first)], mg[tr & (S >= first)], rcond=None)[0][-1]), 4),
             'sd': round(float(X[:, -1].std()), 4)}
        out['cands'][c] = r
        print(c, r, flush=True)
    pick = min(CANDS, key=lambda c: out['cands'][c]['tune']['t'])
    r = out['cands'][pick]
    out['pick'] = pick
    out['pass'] = bool(r['tune']['t'] <= -1.5 and r['hold']['llWith'] < r['hold']['ll'] and r['hold']['t'] <= -1.5)
    out['health'] = 'skipped: no injury-report or absence term in the NHL history walk (rv is the last lineup dressed)'
    out['runtimeS'] = round(time.time() - t0)
    json.dump(out, open(os.path.join(ROOT, 'data', 'nhl_form_research.json'), 'w'), indent=1)
    print('pick', pick, 'pass', out['pass'], 'runtime', out['runtimeS'])


if __name__ == '__main__':
    main()
