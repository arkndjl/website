"""Draft stock: do honors move where a player is picked past our served FV and the final board? (Jan 1 2027)
Rows: node scripts/cfb_fv_refit.mjs --honordump (last seasons of the PFN classes 2019-23, shipped grade). Outcome: draft
capital (0 undrafted). Control: served FV (fc), ln final DraftTek rank with a no-rank flag, position group. Each honor term
is added alone (missing = 0 with a flag); one class held out, gain = drop in held-out squared error, t over the five classes.
  python3 scripts/research/fv_honors_jan01/stock.py -> stock.json
"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, '..', '..', '.cache', 'fvrefit', 'honor_rows.json')))
G7 = ['QB', 'RB', 'WR', 'TE', 'EDGE', 'DL', 'LB']
KEYS = ['acf', 'acfB', 'acfY', 'aaB', 'potw', 'potwB', 'pre', 'preB', 'awd', 'aam', 'hon', 'honB', 'honY', 'heis', 'natl']


def X(rows, key, ctl):
    cols = []
    for p in rows:
        r = [1.0] + [float(p['g'] == g) for g in G7[1:]]
        if 'fv' in ctl:
            r.append(p['fc'])
        if 'board' in ctl:
            r += [math.log(p['dt']) if p['dt'] else math.log(780), float(not p['dt'])]
        if key:
            v = p.get(key)
            r += [v if v is not None else 0.0, float(v is None)]
        cols.append(r)
    return np.array(cols)


def run(key, ctl, y='cap', only=None):
    rows = [p for p in R if only is None or p['g'] == only]
    cls = sorted({p['s'] for p in rows})
    gains = []
    for c in cls:
        tr = [p for p in rows if p['s'] != c]
        te = [p for p in rows if p['s'] == c]
        yt, ye = np.array([p[y] for p in tr]), np.array([p[y] for p in te])
        e = []
        for k in (None, key):
            A = X(tr, k, ctl)
            b = np.linalg.lstsq(A.T @ A + 1e-6 * np.eye(A.shape[1]), A.T @ yt, rcond=None)[0]
            e.append(np.mean((X(te, k, ctl) @ b - ye) ** 2))
        gains.append((e[0] - e[1]) / e[0] * 100)
    g = np.array(gains)
    t = g.mean() / (g.std(ddof=1) / math.sqrt(len(g))) if g.std(ddof=1) > 0 else 0.0
    return {'gain_pct': round(float(g.mean()), 3), 't': round(float(t), 2), 'won': int((g > 0).sum()), 'folds': [round(float(x), 3) for x in g]}


out = {}
for ctl in (('board',), ('fv', 'board')):
    name = '+'.join(ctl)
    out[name] = {k: run(k, ctl) for k in KEYS}
    out[name + '|pos'] = {k + '|' + g: run(k, ctl, only=g) for k in ('acf', 'hon', 'aam', 'pre', 'potw') for g in G7}
    for k, v in out[name].items():
        print(name, k, v)
# raw: drafted rate and mean pick by honors this season
hon = [p for p in R if p.get('acf') is not None]
for lab, f in (('all-conference', lambda p: p['acf'] > 0), ('no honor', lambda p: p['acf'] == 0)):
    S = [p for p in hon if f(p)]
    out.setdefault('raw', {})[lab] = {'n': len(S), 'drafted': round(sum(1 for p in S if p['pick']) / len(S), 3), 'board_listed': round(sum(1 for p in S if p['dt']) / len(S), 3)}
print(out['raw'])
json.dump(out, open(os.path.join(HERE, 'stock.json'), 'w'), indent=1)
