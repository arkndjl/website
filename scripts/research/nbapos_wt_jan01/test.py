#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Listed weight in the CBB NBA position line (Noah, Jan 1 2027: size in the position change projections).
Arms, each added to the live line (height, height squared, the ten skill rates; cbb_nbapos.design) and refit with the
draft class held out, scored on his pooled line as the board reads it: cross-entropy against where NBA teams played him.
  wt       listed weight (ESPN's last college listing)
  wt+bmi   weight and BMI
  wt/ht    weight over height (lb an inch)
Gate: held |t| >= bar.t in data/gate_bar_research.json on the per-player paired difference, and better in most classes.
Then the combine layer is refit on top of the new line, and testers are checked so the layer's gain is not lost.
    python3 scripts/research/nbapos_wt_jan01/pull.py; python3 scripts/research/nbapos_wt_jan01/test.py"""
import json, os, sys, gzip
from collections import defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); S = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(S)
sys.path.insert(0, S)
import cbb_nbapos as N, cbb_data as D
WT = json.load(open(os.path.join(S, 'data', 'cbb_nbapos_wt.json')))
BAR = json.load(open(os.path.join(ROOT, 'data', 'gate_bar_research.json')))['bar']['t']


def load():
    est = defaultdict(list)
    for r in json.load(gzip.open(N.EST, 'rt')): est[r['bref']].append(r)
    P = []
    for c in json.load(open(os.path.join(D.CACHE, 'careers.json'))):
        b = c['nba'].get('bref')
        if not b or b not in est: continue
        end = c['seasons'][-1]['year']
        ss = sorted((r for r in est[b] if r['year'] > end), key=lambda r: r['year'])[:N.NBA_SEASONS]
        mp = sum(r['mp'] for r in ss)
        if mp < N.MIN_NBA_MP: continue
        y = np.array([sum(r['mp'] * r['pct'][k] for r in ss) / mp for k in range(5)]); y /= y.sum()
        seas = [s for s in c['seasons'] if (s['mp'] or 0) * (s['gp'] or 0) >= N.MIN_COL_MPT and s['hti']]
        if not seas or c['pid'] not in WT: continue
        P.append({'pid': c['pid'], 'cls': end, 'y': y, 'rows': [N.season_feats(s) for s in seas], 'pool': N.pooled(seas),
                  'wt': float(WT[c['pid']][0]), 'eht': WT[c['pid']][1]})
    return P


def extra(arm, p, ht):
    w = p['wt']
    return {'base': [], 'wt': [w], 'wt+bmi': [w, 703 * w / ht ** 2], 'wt/ht': [w / ht]}[arm]


def X_of(arm, feats, p):
    return np.hstack([N.design(feats), np.array([extra(arm, p, f['ht']) for f in feats]).reshape(len(feats), -1)])


def cv(P, arm):
    ce = {}
    for k in sorted({p['cls'] for p in P}):
        tr = [p for p in P if p['cls'] != k]; te = [p for p in P if p['cls'] == k]
        X = np.vstack([X_of(arm, p['rows'], p) for p in tr])
        Y = np.vstack([np.tile(p['y'], (len(p['rows']), 1)) for p in tr])
        W = np.concatenate([np.full(len(p['rows']), 1 / len(p['rows'])) for p in tr])
        mu, sd = X.mean(0), X.std(0) + 1e-9
        B = N.fit_mnl((X - mu) / sd, Y, W, N.LAM)
        Xt = np.vstack([X_of(arm, [p['pool']], p) for p in te])
        Pr = N.softmax(np.hstack([np.ones((len(te), 1)), (Xt - mu) / sd]) @ B)
        for p, q in zip(te, Pr): ce[p['pid']] = float(-(p['y'] * np.log(np.clip(q, 1e-12, 1))).sum())
    return ce


def fitB(tr, arm):
    X = np.vstack([X_of(arm, p['rows'], p) for p in tr])
    Y = np.vstack([np.tile(p['y'], (len(p['rows']), 1)) for p in tr])
    W = np.concatenate([np.full(len(p['rows']), 1 / len(p['rows'])) for p in tr])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    return N.fit_mnl((X - mu) / sd, Y, W, N.LAM), mu, sd


def logit(arm, B, mu, sd, te):
    Xt = np.vstack([X_of(arm, [p['pool']], p) for p in te])
    return np.hstack([np.ones((len(te), 1)), (Xt - mu) / sd]) @ B


def ce_of(Z, te):
    Pr = N.softmax(Z)
    return np.array([float(-(p['y'] * np.log(np.clip(q, 1e-12, 1))).sum()) for p, q in zip(te, Pr)])


def forward(P, arm, cut=2019):
    tr = [p for p in P if p['cls'] <= cut]; te = [p for p in P if p['cls'] > cut]
    return ce_of(logit(arm, *fitB(tr, arm), te), te)


def combine(P, arm):
    """the frame layer refit on top of each line, class held out, on testers in their final college season"""
    import csv, math
    cm = {}
    for r in csv.DictReader(open(N.COMBINE, newline='', encoding='utf-8')):
        q = (r.get('pid') or '').split('.')[0]
        if q: cm[q] = r
    T = []
    for p in P:
        r = cm.get(str(p['pid']))
        if not r or r.get('linked') != 'True' or not r.get('career_last') or int(float(r['career_last'])) != int(r['YEAR']): continue
        try: h, w = float(r['HGT']), float(r['WGT'])
        except (TypeError, ValueError): continue
        p['cf'] = (h, w); T.append(p)
    out = {'line': [], 'layer': []}
    for k in sorted({p['cls'] for p in P}):
        te = [p for p in T if p['cls'] == k]
        if not te: continue
        tr = [p for p in P if p['cls'] != k]; B, mu, sd = fitB(tr, arm)
        trT = [p for p in T if p['cls'] != k]
        Of = logit(arm, B, mu, sd, trT); Xf = np.array([N.frame_x(*p['cf']) for p in trT]); fmu, fsd = Xf.mean(0), Xf.std(0) + 1e-9
        FB = N.fit_offset((Xf - fmu) / fsd, np.array([p['y'] for p in trT]), Of, N.FRAME_LAM)
        Zt = logit(arm, B, mu, sd, te); Xt = (np.array([N.frame_x(*p['cf']) for p in te]) - fmu) / fsd
        out['line'] += list(ce_of(Zt, te)); out['layer'] += list(ce_of(Zt + np.hstack([np.ones((len(te), 1)), Xt]) @ FB, te))
    return {k: np.array(v) for k, v in out.items()}


def tstat(d): return float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d))))


def main():
    P = load(); cls = {p['pid']: p['cls'] for p in P}
    eh = [(p['pool']['ht'], p['eht']) for p in P if p['eht']]
    print(len(P), 'players; ESPN height vs Barttorvik listing: mean gap', round(float(np.mean([b - a for a, b in eh])), 2),
          'r', round(float(np.corrcoef(*zip(*eh))[0, 1]), 3))
    base = cv(P, 'base'); res = {'n': len(P), 'bar': BAR, 'base': round(float(np.mean(list(base.values()))), 4), 'arms': {}}
    for arm in ('wt', 'wt+bmi', 'wt/ht'):
        a = cv(P, arm); d = np.array([a[k] - base[k] for k in base])
        t = float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d))))
        byc = defaultdict(list)
        for k in base: byc[cls[k]].append(a[k] - base[k])
        wins = sum(1 for v in byc.values() if np.mean(v) < 0)
        # walk forward: fit through 2019 classes, score 2020 on
        res['arms'][arm] = {'ce': round(float(np.mean(list(a.values()))), 4), 't': round(t, 2), 'wins': wins, 'classes': len(byc)}
        print(arm, res['arms'][arm])
    fb = forward(P, 'base')
    for arm in res['arms']:
        fa = forward(P, arm); res['arms'][arm]['fwd2020'] = {'n': len(fa), 'base': round(float(fb.mean()), 4), 'ce': round(float(fa.mean()), 4), 't': round(tstat(fa - fb), 2)}
        print(arm, 'fwd', res['arms'][arm]['fwd2020'])
    cb, cw = combine(P, 'base'), combine(P, 'wt')
    res['combine'] = {'n': len(cb['line']), 'baseLine': round(float(cb['line'].mean()), 4), 'baseLayer': round(float(cb['layer'].mean()), 4),
                      'wtLine': round(float(cw['line'].mean()), 4), 'wtLayer': round(float(cw['layer'].mean()), 4),
                      't_layer_wt_vs_base': round(tstat(cw['layer'] - cb['layer']), 2), 't_layer_on_wt': round(tstat(cw['layer'] - cw['line']), 2)}
    print('combine testers', res['combine'])
    json.dump(res, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)


if __name__ == '__main__': main()
