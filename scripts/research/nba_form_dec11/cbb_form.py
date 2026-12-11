"""CBB short-window form term and healthy / injured ranking test (prereg.md, the CBB arm).
python3 scripts/research/nba_form_dec11/cbb_form.py

On cbb_games.py's own walk (shipped params and inputs from data/cbb_games_fit.json), its walk_pred (each season fit on
the seasons before it, D-I games in training) and its split (tune 2016-20, held 2021-26; 2026-27 is not in the history).
cbb_games.py is not edited: Ratings is swapped for a subclass that carries two short-window copies of the efficiency
solve, and season_walk's collect callback adds the extra columns.

  f5 / f10  the same opponent-adjusted efficiency solve (same prior, same luck and free-throw corrections) on a 5 and
            10 game half-life (days = games x the mean days between a D-I team's games), short net gap minus the
            shipped net gap, home minus away, times the game's expected possessions / 100 (the footing of eff)
  c5        each team's decayed (5-game half-life) mean of margin minus closing line (shrunk by 2 games), home minus away
  s<k>      the absence term (inj + pinj values, points per 100) from each team's game k games back, away minus home
            (the sign of inj), times tonight's possessions / 100; base = shipped inputs without inj and pinj.
            s0 = tonight's term, the reference
"""
import json, os, sys, time
from collections import defaultdict
from datetime import datetime
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cbb_games as C

KS = (1, 2, 3, 5, 10)
HLG = (5, 10)
BaseR = C.Ratings
DPG = [None]          # mean days between a D-I team's games (set in main)


class FR(BaseR):
    def __init__(self, teams, prior, P, conf=None):
        super().__init__(teams, prior, P, conf)
        self.sub = {}
        for hl in HLG:
            Q = dict(P, hl=hl * DPG[0], thl=0.0, aplmix=0.0)    # tempo copies off: only O / D are read
            self.sub[hl] = BaseR(teams, prior, Q, conf)

    def add(self, g, day, *a, **k):
        super().add(g, day, *a, **k)
        for r in self.sub.values():
            r.add(g, day, *a, **k)

    def solve(self, day):
        super().solve(day)
        for r in self.sub.values():
            r.solve(day)


C.Ratings = FR


def days_per_game(games, d1s):
    gaps = []
    last = {}
    for g in sorted(games, key=lambda g: g['date']):
        d = datetime.strptime(C.et_date(g['date']), '%Y-%m-%d').toordinal()
        for t in (g['home'], g['away']):
            if t not in d1s[g['season']]:
                continue
            k = (g['season'], t)
            if k in last and 0 < d - last[k] < 30:
                gaps.append(d - last[k])
            last[k] = d
    return float(np.mean(gaps))


def main():
    t0 = time.time()
    fit = json.load(open(C.FIT))
    P = fit['params']
    feats = list(fit['feats'])
    games, btname, d1s, tprior, avs = C.load_all()
    C._BPI_COVER = C.bpi_cover(games)
    print('loaded', len(games), 'bpi cover', round(C._BPI_COVER, 3), 'avail seasons', sorted(avs), f'{time.time() - t0:.0f}s', flush=True)
    if C._BPI_COVER < C.BPI_MIN_COVER:
        sys.exit('no forecast cache')
    nav = {s: len(v) for s, v in avs.items()}
    if min(nav.get(s, 0) for s in range(C.FIRST, C.LAST + 1)) < 1000:
        sys.exit(f'availability thin: {nav}')
    DPG[0] = days_per_game(games, d1s)
    print('days a game', round(DPG[0], 2), flush=True)

    rows = []
    st = {'s': None, 'pend': [], 'pd': None}
    cv = defaultdict(lambda: [0.0, 0.0]); ca = 0.5 ** (1 / 5)
    hist = defaultdict(list)

    def flush():
        for g in st['pend']:
            if g.get('hs') is not None and g.get('spread') is not None:
                e = (g['hs'] - g['as']) + g['spread']          # margin minus the close's margin (-spread)
                for t, v in ((g['home'], e), (g['away'], -e)):
                    c = cv[t]; c[0] = c[0] * ca + v; c[1] = c[1] * ca + 1
        st['pend'] = []

    def collect(g, x, tx, R):
        s, d = g['season'], C.et_date(g['date'])
        if s != st['s']:
            st['s'] = s; st['pend'] = []; cv.clear(); hist.clear()
        if st['pd'] is not None and d > st['pd']:
            flush()
        st['pd'] = d
        st['pend'].append(g)
        h, a = g['home'], g['away']
        pp = R.poss(h, a) / 100
        gap = lambda r: (r.net(h) - r.net(a))
        for hl, r in R.sub.items():
            x[f'f{hl}'] = (gap(r) - gap(R)) * pp
        cr = lambda t: cv[t][0] / (cv[t][1] + 2.0)
        x['c5'] = cr(h) - cr(a)
        av = avs.get(s) or {}
        fin = g.get('hs') is not None
        def val(t):
            b = btname.get(t)
            v = av.get((b, d), av.get((b, 'next'), 0.0) if not fin else 0.0)
            p = C.PINJ.get((b, d), C.PINJ.get((b, 'next'), 0.0) if not fin else 0.0)
            return v + p
        vh, va = val(h), val(a)
        x['s0'] = (va - vh) * pp
        for k in KS:
            gh = hist[h][-k] if len(hist[h]) >= k else 0.0
            ga = hist[a][-k] if len(hist[a]) >= k else 0.0
            x[f's{k}'] = (ga - gh) * pp
        hist[h].append(vh); hist[a].append(va)
        if fin:
            rows.append((g, x, tx))

    W = C.Walk(P, tprior, btname)
    by_s = defaultdict(list)
    for g in games:
        by_s[g['season']].append(g)
    for s in sorted(by_s):
        gs = sorted(by_s[s], key=lambda g: (g['date'], g['id']))
        C.season_walk(W, s, gs, d1s[s], avs.get(s), collect)
        print('walked', s, f'{time.time() - t0:.0f}s', flush=True)
    walk_secs = time.time() - t0

    out = {'date': '2026-12-11', 'feats': feats, 'params': P, 'daysPerGame': round(DPG[0], 3),
           'hlDays': {f'f{h}': round(h * DPG[0], 2) for h in HLG}, 'bpiCover': round(C._BPI_COVER, 3),
           'availRows': {str(k): v for k, v in nav.items()}}

    def arm(fs):
        D, Xm, y, TX, ty, S, line, tline, d1 = C.matrices(rows, fs)
        p = C.walk_pred(Xm, y, S, d1)
        tr = (S < C.TUNE_END + 1) & d1
        coef = np.linalg.lstsq(Xm[tr], y[tr], rcond=None)[0]
        return p, y, S, line, d1, dict(zip(fs, coef))

    def cmp(bf, add, B=None):
        b = B or arm(bf)
        p, y, S, line, d1, coef = arm(bf + [add])
        pb = b[0]
        r = {}
        tune = (S >= C.SCORE0) & (S <= C.TUNE_END) & d1 & ~np.isnan(pb)
        held = (S > C.TUNE_END) & (S <= C.LAST) & d1 & ~np.isnan(pb)
        ln = ~np.isnan(line)
        for nm, k in (('tune', tune), ('hold', held), ('tuneLined', tune & ln), ('holdLined', held & ln)):
            eb, ep = np.abs(pb[k] - y[k]), np.abs(p[k] - y[k])
            r[nm] = {'n': int(k.sum()), 'mae': round(float(eb.mean()), 4), 'with': round(float(ep.mean()), 4),
                     't': round(C.paired_t(ep, eb), 2)}
        r['coef'] = round(float(coef[add]), 4)
        return r

    B = arm(feats)
    out['form'] = {c: cmp(feats, c, B) for c in ('f5', 'f10', 'c5')}
    for c, r in out['form'].items():
        print(c, r, flush=True)
    pick = min(out['form'], key=lambda c: out['form'][c]['tune']['t'])
    r = out['form'][pick]
    out['formPick'] = pick
    out['formPass'] = bool(r['tune']['t'] <= -1.5 and r['hold']['with'] < r['hold']['mae'] and r['hold']['t'] <= -1.5)
    b0 = [f for f in feats if f not in ('inj', 'pinj')]
    B0 = arm(b0)
    out['healthBase'] = b0
    out['health'] = {f's{k}': cmp(b0, f's{k}', B0) for k in KS}
    out['health']['tonight'] = cmp(b0, 's0', B0)
    for c, r in out['health'].items():
        print(c, r, flush=True)
    h1 = out['health']['s1']
    out['healthPass'] = bool(h1['tune']['t'] <= -1.5 and h1['hold']['with'] < h1['hold']['mae'] and h1['hold']['t'] <= -1.5)
    out['horizonPass'] = [k for k in KS if (lambda q: q['tune']['t'] <= -1.5 and q['hold']['with'] < q['hold']['mae'] and q['hold']['t'] <= -1.5)(out['health'][f's{k}'])]
    out['runtime'] = {'walk': round(walk_secs), 'total': round(time.time() - t0)}
    json.dump(out, open(os.path.join(ROOT, 'data', 'cbb_form_research.json'), 'w'), indent=1)
    print(json.dumps({k: out[k] for k in ('formPick', 'formPass', 'healthPass', 'horizonPass', 'runtime')}), flush=True)


if __name__ == '__main__':
    main()
