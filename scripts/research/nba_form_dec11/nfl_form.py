"""NFL short-window form term and healthy / injured ranking test (prereg.md, the NFL arm).

    python3 scripts/research/nba_form_dec11/nfl_form.py

On nfl_games.fit()'s own walk: shipped params (data/nfl_games_fit.json), shipped margin inputs (FEATS), each season
2015-25 scored by least squares on the seasons 2012..s-1, tuning 2015-20, held out 2021-25; 2026 is never loaded.
Downloads go to a scratch cache outside the repo (NFL_FORM_CACHE, default /tmp/nfl_form_cache).

Form inputs (point in time, reset to zero each new season):
  f3, f5  opponent-adjusted net EPA a play on a 3 / 5 game half-life minus the shipped 12-game one, home minus away,
          x 62 (the shipped epa input's footing). Opponents are adjusted by the shipped ratings.
  c3      cover form: decayed (3-game half-life) mean of result minus closing spread, prior weight 2, home minus away.
Health: inj (tonight's game status report cost, away minus home) taken out of the base; s<k> = the same team cost as
known at each side's game k games back this season (away minus home). Secondary: inj + ir together.
"""
import json, math, os, sys, time
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import nfl_games as N
import nfl_war as W

CACHE = os.environ.get('NFL_FORM_CACHE', '/tmp/nfl_form_cache')
os.makedirs(CACHE, exist_ok=True)
N.CACHE = CACHE; W.CACHE = CACHE
KS = (1, 2, 3, 5)
TUNE, HOLD, LAST = (2015, 2020), (2021, 2025), 2025


class M(N.Model):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.sh = {hl: (defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0]), 0.5 ** (1 / hl)) for hl in (3, 5)}
        self.cv = defaultdict(lambda: [0.0, 0.0]); self.ca = 0.5 ** (1 / 3)

    def new_season(self, s):
        super().new_season(s)
        for o, d, _ in self.sh.values():
            o.clear(); d.clear()
        self.cv.clear()

    def feats(self, g):
        x, tx = super().feats(g)
        h, a = N.team(g['home_team']), N.team(g['away_team'])
        L = self.lgepa()
        net0 = lambda t: self.rate(self.off, t, L) - self.rate(self.dfn, t, L)
        for hl, (o, d, _) in self.sh.items():
            net = lambda t: self.rate(o, t, L) - self.rate(d, t, L)
            x[f'f{hl}'] = ((net(h) - net0(h)) - (net(a) - net0(a))) * 62
        cr = lambda t: self.cv[t][0] / (self.cv[t][1] + 2.0)
        x['c3'] = cr(h) - cr(a)
        return x, tx

    def update(self, g, box, qbs):
        if g['home_score'] not in ('', 'NA'):
            h, a = N.team(g['home_team']), N.team(g['away_team'])
            L = self.lgepa()
            # pre-game shipped ratings for the opponent adjustment (the shipped update moves them inside its loop)
            ro = {t: self.rate(self.off, t, L) for t in (h, a)}; rd = {t: self.rate(self.dfn, t, L) for t in (h, a)}
            for t, op in ((h, a), (a, h)):
                b = box.get((g['game_id'], t)); bo = box.get((g['game_id'], op))
                for o, d, al in self.sh.values():
                    if b and b['plays'] > 20:
                        v = b['epa'] / b['plays'] - (rd[op] - L)
                        o[t][0] = o[t][0] * al + v; o[t][1] = o[t][1] * al + 1
                    if bo and bo['plays'] > 20:
                        v = bo['epa'] / bo['plays'] - (ro[op] - L)
                        d[t][0] = d[t][0] * al + v; d[t][1] = d[t][1] * al + 1
            line = N.num(g['spread_line'], None)
            if line is not None:
                e = (N.num(g['home_score']) - N.num(g['away_score'])) - line
                for t, s in ((h, e), (a, -e)):
                    c = self.cv[t]; c[0] = c[0] * self.ca + s; c[1] = c[1] * self.ca + 1
        super().update(g, box, qbs)


def paired_t(a, b):
    d = a - b
    return float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d))))


def main():
    t0 = time.time()
    fitf = json.load(open(N.FIT))
    params = fitf['params']
    games, box, qbs = N.load(LAST)
    assert max(int(g['season']) for g in games) <= LAST          # lockbox: 2026 never loaded
    N.index_qbs(qbs, games); N.load_qb_teams(LAST)
    inj = N.injury_history(games, range(N.INJ_FIRST, LAST + 1))
    print('games', len(games), 'inj', len(inj), round(time.time() - t0), 's', flush=True)
    m = M(**params)
    hist = defaultdict(list)          # (season, team) -> [(inj cost, inj + ir cost)] of its earlier games
    rows = []
    for g in games:
        x, tx = m.feats(g)
        s = int(g['season']); h, a = N.team(g['home_team']), N.team(g['away_team'])
        r = inj.get(g['game_id'])
        if r:
            x['inj'] = (r[2] + r[3]) - (r[0] + r[1]); x['ir'] = r[5] - r[4]
        ch = (r[0] + r[1], r[0] + r[1] + r[4]) if r else (0.0, 0.0)
        ca = (r[2] + r[3], r[2] + r[3] + r[5]) if r else (0.0, 0.0)
        x['injir'] = ca[1] - ch[1]
        for k in KS:
            hh, aa = hist[(s, h)], hist[(s, a)]
            gh = hh[-k] if len(hh) >= k else (0.0, 0.0)
            ga = aa[-k] if len(aa) >= k else (0.0, 0.0)
            x[f's{k}'] = ga[0] - gh[0]; x[f'sir{k}'] = ga[1] - gh[1]
        if g['home_score'] not in ('', 'NA') and s >= 2012:
            rows.append((g, x))
        if g['home_score'] not in ('', 'NA'):
            hist[(s, h)].append(ch); hist[(s, a)].append(ca)
        m.update(g, box, qbs)
    print('walk done', len(rows), round(time.time() - t0), 's', flush=True)
    y = np.array([N.num(g['result']) for g, _ in rows], float)
    S = np.array([int(g['season']) for g, _ in rows])
    X = lambda fs: np.column_stack([[x[f] for _, x in rows] for f in fs])
    k1 = (S >= TUNE[0]) & (S <= TUNE[1]); k2 = (S >= HOLD[0]) & (S <= HOLD[1])

    def wf(A):
        p = np.full(len(y), np.nan)
        for s in range(TUNE[0], LAST + 1):
            tr, te = S < s, S == s
            p[te] = A[te] @ np.linalg.lstsq(A[tr], y[tr], rcond=None)[0]
        return p

    base = list(N.FEATS)
    out = {'params': params, 'base': base, 'split': {'tune': TUNE, 'hold': HOLD}, 'lockbox': '2026 not loaded'}
    pb = wf(X(base))
    out['shippedMae'] = {'tune': round(float(np.abs(pb[k1] - y[k1]).mean()), 4),
                         'hold': round(float(np.abs(pb[k2] - y[k2]).mean()), 4)}

    def cmp(bf, add):
        b = wf(X(bf)); p = wf(X(bf + add))
        r = {}
        for nm, k in (('tune', k1), ('hold', k2)):
            eb, ep = np.abs(b[k] - y[k]), np.abs(p[k] - y[k])
            r[nm] = {'n': int(k.sum()), 'mae': round(float(eb.mean()), 4), 'with': round(float(ep.mean()), 4),
                     't': round(paired_t(ep, eb), 2)}
        tr = S < HOLD[0]
        coef = np.linalg.lstsq(X(bf + add)[tr], y[tr], rcond=None)[0][len(bf):]
        r['coef'] = [round(float(c), 3) for c in coef]
        return r

    def gate(r):
        return bool(r['tune']['t'] <= -1.5 and r['hold']['with'] < r['hold']['mae'] and r['hold']['t'] <= -1.5)

    out['form'] = {c: cmp(base, [c]) for c in ('f3', 'f5', 'c3')}
    pick = min(out['form'], key=lambda c: out['form'][c]['tune']['t'])
    out['formPick'] = pick; out['formPass'] = gate(out['form'][pick])
    b0 = [f for f in base if f != 'inj']
    out['health'] = {f's{k}': cmp(b0, [f's{k}']) for k in KS}
    out['health']['tonight'] = cmp(b0, ['inj'])
    out['healthPass'] = {f's{k}': gate(out['health'][f's{k}']) for k in KS}
    b1 = [f for f in base if f not in ('inj', 'ir')]
    out['healthIr'] = {f'sir{k}': cmp(b1, [f'sir{k}']) for k in KS}
    out['healthIr']['tonight'] = cmp(b1, ['injir'])
    out['healthIr']['tonightShipped'] = cmp(b1, ['inj', 'ir'])
    out['healthIrPass'] = {f'sir{k}': gate(out['healthIr'][f'sir{k}']) for k in KS}
    out['runtimeS'] = round(time.time() - t0)
    json.dump(out, open(os.path.join(ROOT, 'data', 'nfl_form_research.json'), 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
