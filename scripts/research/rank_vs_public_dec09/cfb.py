#!/usr/bin/env python3
"""CFB: the ARK Ranking against SP+, FPI, Sagarin, Massey, FEI and the polls (prereg.md).
    node scripts/research/rank_vs_public_dec09/cfb.mjs && python3 scripts/research/rank_vs_public_dec09/cfb.py
Massey's weekly ordinals (Kaggle, masseyratings/rankings, 2015-2021; never committed) in scripts/.cache/cfb/vs_public/massey/;
ESPN's polls by week (core API rankings) and FPI runs from 2023 (scripts/data/public_ratings/cfb_fpi.json.gz; ESPN's own
archive before 2023 was rewritten after the fact, Massey's copy of FPI's ranks was collected each week)."""
import csv, gzip, json, os, re, sys
from collections import defaultdict
from datetime import datetime, timedelta
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import core as K
C = os.path.join(K.CA, 'cfb'); MD = os.path.join(K.ROOT, 'scripts', '.cache', 'cfb', 'vs_public', 'massey')
LAST = 2025; FIRST = 2017
MAS = {'S&P': ('sp', 'SP+'), 'FPI': ('fpiM', 'ESPN FPI'), 'SAG': ('sagarin', 'Sagarin'), 'MAS': ('massey', 'Massey'), 'FEI': ('fei', 'FEI'),
       'BIL': ('billingsley', 'Billingsley'), 'COL': ('colley', 'Colley'), 'CMP': ('composite', 'Massey composite')}
ALIAS = {'miami fl': 'miami', 'miami oh': 'miami oh', 'southern cal': 'usc', 'mississippi': 'ole miss', 'n illinois': 'northern illinois', 'w michigan': 'western michigan',
         'c michigan': 'central michigan', 'e michigan': 'eastern michigan', 'w kentucky': 'western kentucky', 'ga southern': 'georgia southern', 'ucf': 'ucf',
         'central florida': 'ucf', 'fl atlantic': 'florida atlantic', 'florida intl': 'florida international', 'fiu': 'florida international', 'ull': 'louisiana',
         'ulm': 'ul monroe', 'la monroe': 'ul monroe', 'la lafayette': 'louisiana', 'louisiana lafayette': 'louisiana', 'louisiana monroe': 'ul monroe', 'mtsu': 'middle tennessee',
         'middle tenn st': 'middle tennessee', 'utsa': 'utsa', 'tx san antonio': 'utsa', 'utep': 'utep', 'nc state': 'nc state', 'north carolina st': 'nc state',
         'southern miss': 'southern miss', 'southern mississippi': 'southern miss', 'san jose st': 'san jose state', 'massachusetts': 'massachusetts',
         'umass': 'massachusetts', 'connecticut': 'uconn', 'byu': 'byu', 'brigham young': 'byu', 'smu': 'smu', 'tcu': 'tcu', 'lsu': 'lsu', 'unlv': 'unlv', 'uab': 'uab',
         'app state': 'app state', 'appalachian st': 'app state', 'coastal car': 'coastal carolina', 'ohio': 'ohio', 'pittsburgh': 'pitt', 'army': 'army', 'army west point': 'army',
         'sam houston st': 'sam houston', 'kennesaw': 'kennesaw state', 'jacksonville st': 'jacksonville state', 'james madison': 'james madison', 'south florida': 'south florida',
         'bowling green': 'bowling green', 'texas st': 'texas state', 'kent': 'kent state', 'kent st': 'kent state', 'miami-oh': 'miami oh', 'tx-san antonio': 'utsa', 'ut san antonio': 'utsa', 'wku': 'western kentucky',
         'coastal car': 'coastal carolina', 'san jose st': 'san jose state', 'ul lafayette': 'louisiana', 'ul monroe': 'ul monroe', 'kennesaw st': 'kennesaw state'}


def nk(n):
    import unicodedata
    n = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode()
    n = re.sub(r'[.\'()]', '', n.strip().lower()); n = re.sub(r'\s+', ' ', n)
    n = re.sub(r' (vandals|fighting camels|bears|lumberjacks)$', '', n)
    n = ALIAS.get(n, n)
    return re.sub(r' st$', ' state', n)


def main():
    W = json.load(gzip.open(os.path.join(C, 'walk.json.gz'), 'rt')); feats = W['feats']
    G = []
    for g in W['games']:
        if g['y'] is None or g['fcs']:
            continue
        d = (datetime.strptime(g['date'][:16], '%Y-%m-%dT%H:%M') - timedelta(hours=5))
        G.append({'id': g['id'], 'S': g['S'], 'day': d.strftime('%Y-%m-%d'), 'ts': g['date'][:16], 'wk': g['w'], 'h': g['h'], 'a': g['a'], 'y': g['y'],
                  'home': 0.0 if g['n'] else 1.0, 'line': g['line'], 'm': g['m'], 'm0': g['m0'], 'hn': g['hn'], 'an': g['an']})
    G.sort(key=lambda g: g['ts'])
    fbs = {int(S): set(next(iter(w.values()))) for S, w in W['snaps'].items()}
    names = {}
    for g in G:
        names[g['h']] = g['hn']; names[g['a']] = g['an']
    # ours: every FBS team's parts each week at that season's walk-forward weights (the published rating: rateAll)
    ark = K.System('ARKRANK', clock='wk', pub=False); elo = K.System('ARK Elo part', clock='wk', pub=False)
    for S, wk in W['snaps'].items():
        b = W['betas'].get(S)
        if not b:
            continue
        for w, T in wk.items():
            ark.add(int(S), int(w), vals={t: sum(b[i + 1] * x[i] for i in range(len(x))) for t, x in T.items()})
    # Massey's file: a ranking counts for games on the days after its date
    key2id = defaultdict(dict)
    for S in fbs:
        for t in fbs[S]:
            if t in names:
                key2id[S][nk(names[t])] = t
    systems = {'ark': ark}; ms = {v[0]: K.System(v[1]) for v in MAS.values()}; miss = defaultdict(int); got = defaultdict(set)
    for y in range(2015, 2022):
        f = os.path.join(MD, f'cf{y}.csv')
        if not os.path.exists(f) or y not in fbs:
            continue
        cur = defaultdict(dict)
        for r in csv.reader(open(f, encoding='latin-1')):
            code = r[3].strip()
            if code not in MAS:
                continue
            t = key2id[y].get(nk(r[2]))
            if not t:
                miss[(y, r[2].strip())] += 1; continue
            cur[(code, r[5].strip())][t] = int(r[6]); got[y].add(t)
        for (code, d), rk in cur.items():
            if len(rk) >= 100:
                dd = (datetime.strptime(d, '%Y%m%d') + timedelta(days=1)).strftime('%Y-%m-%d')
                ms[MAS[code][0]].add(y, dd, vals={t: -v for t, v in rk.items()})
    for S in sorted(got):
        print(S, 'massey teams matched', len(got[S]), 'of', len(fbs[S]), 'missing', sorted(names[t] for t in fbs[S] - got[S] if t in names)[:12])
    print('unmatched massey names', sorted({k[1] for k in miss})[:40])
    systems.update(ms)
    # polls from ESPN: the 25, then the teams receiving votes by points, everyone else level behind them
    P = {'ap': K.System('AP Poll'), 'usa': K.System('Coaches Poll'), 'cfp': K.System('CFP ranking')}
    for p in json.load(open(os.path.join(C, 'polls.json'))):
        S = p['S']
        if p['type'] not in P or S not in fbs or not p['date'] or not p['ranks']:
            continue
        d = datetime.strptime(p['date'][:10], '%Y-%m-%d')
        if not (datetime(S, 7, 1) <= d <= datetime(S + 1, 1, 31)):
            continue
        top = {t: r for t, r, _ in p['ranks'] if t in fbs[S]}; k = len(top)
        for j, (t, _) in enumerate(sorted(p['others'], key=lambda x: -(x[1] or 0))):
            if t in fbs[S] and t not in top:
                top[t] = k + j + 1
        full = K.fill_poll(top, fbs[S])
        P[p['type']].add(S, (d + timedelta(days=1)).strftime('%Y-%m-%d'), vals={t: -v for t, v in full.items()})
    systems.update({'ap': P['ap'], 'coaches': P['usa'], 'cfp': P['cfp']})
    # ESPN's own FPI runs, point in time from 2023: a run counts six hours after it was written, as the game model reads it
    fp = K.System('ESPN FPI', clock='ts')
    for S, runs in json.load(gzip.open(os.path.join(K.ROOT, 'scripts', 'data', 'public_ratings', 'cfb_fpi.json.gz'), 'rt')).items():
        if 2023 <= int(S) <= LAST:
            for lu, v in runs:
                k = (datetime.strptime(lu[:16], '%Y-%m-%dT%H:%M') + timedelta(hours=6)).strftime('%Y-%m-%dT%H:%M')
                fp.add(int(S), k, vals={t: x for t, x in v.items() if t in fbs[int(S)]})
    systems['fpi'] = fp
    base = K.baselines(G); systems.update(base)
    wk = np.array([g['wk'] for g in G]); early = wk <= 5
    # ---- the ranking with ESPN's FPI stacked in, as the game model stacks it (prereg.md, the FPI arm) ----
    # FPI as a rank on the shared curve in both eras (Massey's weekly copy 2017-21, ESPN's own runs 2023-25), so one form
    # is fit across them. For season s the weights come from the seasons before it: margin = a x our rating gap +
    # c x FPI curve gap + b x home.
    S, y, day, home, line = K.arrays(G); N_ = len(G)
    gap = np.full(N_, np.nan)
    for i, g in enumerate(G):
        b = W['betas'].get(str(g['S'])); T = W['snaps'][str(g['S'])].get(str(g['wk']))
        if b and T and g['h'] in T and g['a'] in T:
            gap[i] = sum(b[j + 1] * (T[g['h']][j] - T[g['a']][j]) for j in range(len(feats)))
    zf = np.where(np.isnan(ms['fpiM'].read(G)), fp.read(G), ms['fpiM'].read(G))
    ok = ~np.isnan(gap) & ~np.isnan(zf) & ~np.isnan(line)
    pb, ps = np.full(N_, np.nan), np.full(N_, np.nan); cs = {}
    for s in sorted(set(S[ok])):
        tr = ok & (S < s); te = ok & (S == s)
        if tr.sum() < 400:
            continue
        Xb = np.column_stack([gap, home]); Xs = np.column_stack([gap, zf, home])
        pb[te] = Xb[te] @ np.linalg.lstsq(Xb[tr], y[tr], rcond=None)[0]
        c = np.linalg.lstsq(Xs[tr], y[tr], rcond=None)[0]; ps[te] = Xs[te] @ c; cs[int(s)] = [round(float(v), 3) for v in c]
    def blk(m):
        m = m & ~np.isnan(ps); d = np.abs(ps - y) - np.abs(pb - y)
        return {'n': int(m.sum()), 'rank': round(float(np.abs(pb - y)[m].mean()), 4), 'withFpi': round(float(np.abs(ps - y)[m].mean()), 4),
                'fpiAlone': None, 't': round(K.ct(d[m], day[m]), 2)}
    stack = {'coef': cs, 'tune2018_21': blk((S >= 2018) & (S <= 2021)), 'held2023_25': blk(S >= 2023),
             'bySeason': {int(s): blk(S == s) for s in sorted(set(S[~np.isnan(ps)]))}}
    print('fpi stack', json.dumps(stack))
    # the stacked rating as a ranking of its own: each week's rating + (c / a) x the FPI curve value of the latest run
    ark2 = K.System('ARKRANK with FPI', clock='wk', pub=False)
    fsn = {}
    for sy in (ms['fpiM'], fp):
        for S_, L in sy.snaps.items():
            fsn.setdefault(S_, []).extend((k if sy.clock == 'day' else k[:10], r) for k, r in L)
    first_day = {}
    for g in G:
        k = (g['S'], g['wk']); first_day[k] = min(first_day.get(k, '9999'), g['day'])
    for S_, wk_ in W['snaps'].items():
        b = W['betas'].get(S_); c = cs.get(int(S_)); L = sorted(fsn.get(int(S_), []), key=lambda x: x[0])
        if not b or not c or not L:
            continue
        for w, T in wk_.items():
            d0 = first_day.get((int(S_), int(w)))
            prev = [r for k, r in L if d0 and k <= d0]
            if not prev:
                continue
            rk = prev[-1]; n = len(rk)
            ark2.add(int(S_), int(w), vals={t: c[0] * sum(b[i + 1] * x[i] for i in range(len(x))) + c[1] * K.ND.inv_cdf(1 - (rk[t] - .5) / n) for t, x in T.items() if t in rk})
    systems['arkFpi'] = ark2
    fpall = K.System('ESPN FPI')          # one FPI series for the cards: Massey's weekly copy through 2021, ESPN's runs from 2023
    for S_, L in ms['fpiM'].snaps.items():
        fpall.snaps[S_] = list(L)
    for S_, L in fp.snaps.items():
        fpall.snaps[S_] = [((datetime.strptime(k, '%Y-%m-%dT%H:%M') - timedelta(hours=5)).strftime('%Y-%m-%d'), r) for k, r in L]
    systems['fpiAll'] = fpall
    res = K.run('cfb', G, systems, FIRST, LAST, forecasts={'model': [g['m'] for g in G], 'modelNoFpi': [g['m0'] for g in G]}, early=early,
          tables={'sp': (['ark', 'sp', 'fpiM', 'sagarin', 'massey', 'fei', 'composite', 'ap', 'coaches', 'srs', 'close'], FIRST),
                  'to2021': (['ark', 'fpiM', 'sagarin', 'massey', 'composite', 'billingsley', 'ap', 'coaches', 'srs', 'pointDiff', 'standings', 'close'], FIRST),
                  'from2023': (['ark', 'arkFpi', 'fpi', 'ap', 'coaches', 'srs', 'pointDiff', 'standings', 'model', 'close'], 2023),
                  'fpiYears': (['ark', 'fpiAll', 'ap', 'coaches', 'srs', 'pointDiff', 'standings', 'close'], FIRST),
                  'polls': (['ark', 'ap', 'coaches', 'srs', 'pointDiff', 'standings', 'close'], FIRST),
                  'cfp': (['ark', 'cfp', 'ap', 'coaches', 'srs', 'close'], FIRST),
                  'stack': (['ark', 'arkFpi', 'fpiAll', 'close'], 2018)},
          note={'teamParts': [f for f in feats if f in ('elo', 'net', 'st', 'p4', 'aggr', 'ret', 'gc')], 'market': False,
                'weights': dict(zip(feats, [round(x, 4) for x in W['betas'][str(LAST)][1:]])),
                'fpiInModel': 'the game model stacks ESPN FPI from 2023 (modelNoFpi is the margin before the stack); the ARK row is the ranking on its own inputs; arkFpi and fpiStack are the ranking with FPI in, as the live ranking has read it since Dec 9 2026'})
    stack['shipped'] = value_form(W, G, feats)
    print('shipped form', json.dumps(stack['shipped']))
    R = json.load(open(K.OUT)); R['cfb']['fpiStack'] = stack; json.dump(R, open(K.OUT, 'w'), indent=1)

def value_form(W, G, feats):
    """The form that shipped: rating = a x own rating + b x FPI's value, a and b the game model's own stack weights (its
    walk-forward margin and the FPI gap of the last run six hours before kickoff, fit on the seasons from 2023 before
    this one), scored as the ranking's margin (scale and home court from the same earlier seasons) on lined games."""
    F = json.load(gzip.open(os.path.join(K.ROOT, 'scripts', 'data', 'public_ratings', 'cfb_fpi.json.gz'), 'rt'))
    runs = {int(S): sorted((datetime.strptime(lu[:16], '%Y-%m-%dT%H:%M'), v) for lu, v in L) for S, L in F.items()}
    by = {g['id']: g for g in W['games']}; G = [g for g in G if g['S'] >= 2023]
    def fgap(g):
        k = datetime.strptime(by[g['id']]['date'][:16], '%Y-%m-%dT%H:%M') - timedelta(hours=6); b = None
        for t, v in runs.get(g['S'], []):
            if t <= k:
                b = v
        return b[g['h']] - b[g['a']] if b and g['h'] in b and g['a'] in b else np.nan
    def rgap(g):
        b = W['betas'][str(g['S'])]; T = W['snaps'][str(g['S'])][str(g['wk'])]
        return sum(b[j + 1] * (T[g['h']][j] - T[g['a']][j]) for j in range(len(feats)))
    S, y, day, home, line = K.arrays(G); m0 = np.array([by[g['id']]['m0'] for g in G]); fg = np.array([fgap(g) for g in G]); rg = np.array([rgap(g) for g in G])
    ok = ~np.isnan(fg); out = {}; E = [[], [], [], []]
    for s in (2024, 2025):
        tr = ok & (S < s); te = ok & (S == s) & ~np.isnan(line)
        a, b, c = np.linalg.lstsq(np.column_stack([m0, fg, home])[tr], np.clip(y[tr], -45, 45), rcond=None)[0]
        e = []
        for x in (rg, a * rg + b * fg, fg):
            X = np.column_stack([x, home]); e.append(np.abs(X[te] @ np.linalg.lstsq(X[tr], y[tr], rcond=None)[0] - y[te]))
        out[s] = {'n': int(te.sum()), 'a': round(float(a), 3), 'b': round(float(b), 3), 'rank': round(float(e[0].mean()), 4), 'withFpi': round(float(e[1].mean()), 4),
                  'fpiAlone': round(float(e[2].mean()), 4), 'close': round(float(np.abs(line[te] - y[te]).mean()), 4), 't': round(K.ct(e[1] - e[0], day[te]), 2)}
        for i in range(3):
            E[i] += list(e[i])
        E[3] += list(day[te])
    e0, e1, e2, d = map(np.array, E)
    out['held2024_25'] = {'n': len(e0), 'rank': round(float(e0.mean()), 4), 'withFpi': round(float(e1.mean()), 4), 'fpiAlone': round(float(e2.mean()), 4),
                          't': round(K.ct(e1 - e0, d), 2), 'tVsFpi': round(K.ct(e1 - e2, d), 2)}
    return out


if __name__ == '__main__':
    main()
