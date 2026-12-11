"""NBA short-window form term and healthy / injured ranking test (prereg.md). python3 scripts/research/nba_form_dec11/nba_form.py"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nba_games as N
import nba_games_fit as F

KS = (1, 2, 3, 5, 10)


class M(N.Model):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fs = {}
        for hl in (5, 10):
            d = tuple(defaultdict(lambda: [0.0, 0.0]) for _ in range(3))
            self.fs[hl] = d
            self.sets.append((*d, 0.5 ** (1 / hl)))
        self.cv = defaultdict(lambda: [0.0, 0.0]); self.ca = 0.5 ** (1 / 5)
        self.sh = defaultdict(list)                  # team -> status parts of its past games this season

    def new_season(self, S):
        super().new_season(S)
        for d in self.fs.values():
            for x in d:
                x.clear()
        self.cv.clear(); self.sh.clear()

    def feats(self, g):
        x, tx = super().feats(g)
        h, a = g['h'], g['a']
        Vh, Va, pace = self._ctx
        P = self.lgp[0] / self.lgp[1]
        pc = P + self.rate(self.pace, h) + self.rate(self.pace, a)
        net = lambda d, t: self.rate(d[0], t) - self.rate(d[1], t)
        nl = lambda t: self.rate(self.off, t) - self.rate(self.dfn, t)
        for hl, d in self.fs.items():
            x[f'f{hl}'] = ((net(d, h) - nl(h)) - (net(d, a) - nl(a))) * pc / 100
        cr = lambda t: self.cv[t][0] / (self.cv[t][1] + 2.0)
        x['c5'] = cr(h) - cr(a)
        # status part of each side's lineup tonight (the same quantity linst sums)
        sth = Vh - self.lineup(h, None, False)
        sta = Va - self.lineup(a, None, False)
        x['lin0'] = x['lin'] - self.rs * x['linst'] - x['linst']   # lin with tonight's report taken out
        for k in KS:
            gh = self.sh[h][-k] if len(self.sh[h]) >= k else 0.0
            ga = self.sh[a][-k] if len(self.sh[a]) >= k else 0.0
            x[f's{k}'] = gh - ga
        self._st = (sth, sta)
        return x, tx

    def update(self, g):
        st = getattr(self, '_st', None)
        super().update(g)
        if st:
            self.sh[g['h']].append(st[0]); self.sh[g['a']].append(st[1]); self._st = None
        if g.get('fin') and g.get('L') is not None:
            e = (g['hs'] - g['as']) - g['L']
            for t, s in ((g['h'], e), (g['a'], -e)):
                c = self.cv[t]; c[0] = c[0] * self.ca + s; c[1] = c[1] * self.ca + 1


def main():
    fit = json.load(open(N.FIT))
    params = {k: v for k, v in fit['params'].items()}
    games, names = N.load_hist()
    inj = N.load_inj()
    print('games', len(games), 'inj', len(inj), flush=True)
    _, _, PT = F.measure_P(games, names, inj, params)
    m = M(names, PT, inj=inj, **params)
    rows = []
    for g in games:
        x, tx = m.feats(g)
        if g.get('fin') and g['S'] >= N.FIRST + 1:
            rows.append((g, x))
        m.update(g)
    y = np.array([g['hs'] - g['as'] for g, _ in rows], float)
    S = np.array([g['S'] for g, _ in rows])
    S = np.where(S >= 2027, -1, S)                    # lockbox
    X = lambda fs: np.column_stack([[x[f] for _, x in rows] for f in fs])
    k1 = (S >= N.SCORE_FROM) & (S < N.HOLD_FROM); k2 = S >= N.HOLD_FROM
    base = list(fit['feats'])
    out = {}

    def cmp(bf, add):
        b = F.wf(X(bf), y, S); p = F.wf(X(bf + [add]), y, S)
        r = {}
        for nm, k in (('tune', k1), ('hold', k2)):
            eb, ep = np.abs(b[k] - y[k]), np.abs(p[k] - y[k])
            r[nm] = {'n': int(k.sum()), 'mae': round(float(eb.mean()), 4), 'with': round(float(ep.mean()), 4),
                     't': round(F.paired_t(ep, eb), 2)}
        coef = np.linalg.lstsq(X(bf + [add])[S < N.HOLD_FROM], y[S < N.HOLD_FROM], rcond=None)[0][-1]
        r['coef'] = round(float(coef), 3)
        return r
    out['form'] = {c: cmp(base, c) for c in ('f5', 'f10', 'c5')}
    pick = min(out['form'], key=lambda c: out['form'][c]['tune']['t'])
    r = out['form'][pick]
    out['formPick'] = pick
    out['formPass'] = r['tune']['t'] <= -1.5 and r['hold']['with'] < r['hold']['mae'] and r['hold']['t'] <= -1.5
    b0 = [('lin0' if f == 'lin' else f) for f in base]
    out['health'] = {f's{k}': cmp(b0, f's{k}') for k in KS}
    out['health']['tonight'] = cmp(b0, 'linst')
    json.dump(out, open(os.path.join(ROOT, 'data', 'nba_form_research.json'), 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
