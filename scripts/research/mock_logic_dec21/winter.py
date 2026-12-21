# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family W (prereg.md): ln pick beyond the board rank on PFF's winter boards, leave one draft out.

    python3 scripts/draft_backtest.py; python3 scripts/cfb_draft_pct_backtest.py; python3 scripts/research/mock_logic_dec21/winter.py   -> winter.json
"""
import bisect, collections, csv, gzip, json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for p in ('scripts', 'scripts/research/mocks_dec07', 'scripts/research/mocks_nov23'): sys.path.insert(0, os.path.join(ROOT, p))
import importlib.util
spec = importlib.util.spec_from_file_location('k7', os.path.join(ROOT, 'scripts/research/mocks_dec07/common.py')); K = importlib.util.module_from_spec(spec); spec.loader.exec_module(K)
import names as N, nfl_data as ND
CUR = (0.375, 0.880, 0.0132); UND = 290.0
GS = ['QB', 'RB', 'WR', 'TE', 'OL', 'EDGE', 'DL', 'LB', 'CB', 'S']
inch = lambda h: (lambda m: int(m[1]) * 12 + int(m[2]) if m else None)(re.match(r"(\d)\D+(\d+)", h or ''))


def rows(lo='12-10', hi='02-28'):
    vers = ND.pff_versions(); P = ND.picks(); B = json.load(open(os.path.join(ND.DR, 'boards.json')))
    sz = collections.defaultdict(list)
    for r in csv.DictReader(open(os.path.join(ND.DR, 'combine.csv'))):
        g = ND.NGRP.get(r['pos'])
        if g and r['wt'] and inch(r['ht']): sz[g].append((inch(r['ht']), float(r['wt'])))
    ms = {g: (np.mean(v, 0), np.std(v, 0)) for g, v in sz.items()}
    H = json.load(gzip.open(os.path.join(ROOT, 'scripts/data/arkstars_hist_cfb.json.gz'))); hc = H['cols']
    out = []
    for y in range(2020, 2027):
        b = ND.pick_board(vers, y, f'{y - 1}-{lo}', f'{y}-{hi}')
        if not b: continue
        hs = [dict(zip(hc, r), y=k) for k, L in H['classes'].items() if y - 7 <= int(k) <= y - 3 for r in L]
        hk = collections.defaultdict(list)
        for r in hs: hk[N.key(r['name'])].append(r)
        pm = N.Matcher(P[y], name='pfr_player_name', team='college', pos=None)
        dm = N.Matcher([x for x in B if x['year'] == y], name='name', team='school', pos=None) if any(x['year'] == y for x in B) else None
        seen = collections.defaultdict(list)
        for p in sorted([p for p in b[1] if p.get('pff_rank')], key=lambda p: p['pff_rank']):
            g = ND.NGRP.get(p.get('position'), 'X'); rk = p['pff_rank']
            if g == 'K' or rk > 200: continue
            nm = f"{p.get('first_name', '')} {p.get('last_name', '')}".strip(); sch = p.get('college')
            pk = pm.find(nm, sch)[0]; onb = dm.find(nm, sch)[0] if dm else None
            if pk is None and onb is None: continue
            ahead = len(seen[g]); seen[g].append(rk)
            h = inch(p.get('height')); w = p.get('weight')
            c = [r for r in hk.get(N.key(nm), []) if r.get('grade') is not None or r.get('c247') is not None]
            ped = max((float(r['ind'] or 0) for r in c), default=None) if c else None
            out.append(dict(year=y, rank=rk, name=nm, g=g, pick=int(pk['pick']) if pk else None, y=math.log(min(int(pk['pick']), UND) if pk else UND),
                            hz=(h - ms[g][0][0]) / ms[g][1][0] if h and g in ms else 0.0, wz=(w - ms[g][0][1]) / ms[g][1][1] if w and g in ms else 0.0,
                            under=0.0 if p.get('class') in ('Sr.', 'RS Sr.', 'G') else 1.0, ahead=math.log(1 + ahead), ped=ped, date=b[0]))
    v = [r['ped'] for r in out if r['ped']]; m, s = np.mean(v), np.std(v)
    for r in out: r['ped'] = (r['ped'] - m) / s if r['ped'] else 0.0
    return out


F = {'curve': [], 'pos': ['pos'], 'size': ['hz', 'wz'], 'under': ['under'], 'depth': ['ahead'], 'ped': ['ped']}


def X(R, f):
    l = np.log([r['rank'] for r in R]); c = [np.ones(len(R)), l, l * l]; pen = [0, 0, 0]
    for k in F[f]:
        if k == 'pos':
            for g in GS: c.append(np.array([float(r['g'] == g) for r in R])); pen.append(1)
        else: c.append(np.array([r[k] for r in R])); pen.append(0.05)
    return np.stack(c, 1), np.array(pen, float)


def fit(R, f, lam):
    A, pen = X(R, f); y = np.array([r['y'] for r in R]); return np.linalg.solve(A.T @ A + np.diag(lam * pen + 1e-6), A.T @ y)


def pred(R, f, b): return np.minimum(X(R, f)[0] @ b, math.log(UND))


def held(R, f):
    ys = sorted({r['year'] for r in R}); L = np.zeros(len(R))
    for t in ys:
        tr = [r for r in R if r['year'] != t]; ti = [i for i, r in enumerate(R) if r['year'] == t]; te = [R[i] for i in ti]
        lam = 1.0
        if f == 'pos':
            def cv(lam):
                e = 0
                for u in ys:
                    if u == t: continue
                    b = fit([r for r in tr if r['year'] != u], f, lam); q = [r for r in tr if r['year'] == u]; e += ((pred(q, f, b) - [r['y'] for r in q]) ** 2).sum()
                return e
            lam = min((1, 5, 20, 80, 320), key=cv)
        L[ti] = (pred(te, f, fit(tr, f, lam)) - [r['y'] for r in te]) ** 2
    return L


def main():
    R = rows(); g = [r['year'] for r in R]
    cur = np.array([(min(CUR[0] + CUR[1] * math.log(r['rank']) + CUR[2] * math.log(r['rank']) ** 2, math.log(UND)) - r['y']) ** 2 for r in R])
    base = held(R, 'curve'); T = []
    print(len(R), collections.Counter(g), {r['year']: r['date'] for r in R}, 'ped', sum(r['ped'] != 0 for r in R), 'live', cur.mean().round(4), 'refit', base.mean().round(4))
    for f in F:
        d = K.paired(cur - base if f == 'curve' else base - held(R, f), g); d.update(test=f, coef=[round(float(x), 3) for x in fit(R, f, 20)[3 if f != 'curve' else 0:]], p=K.pnorm(d['tDraft'] or 0)); T.append(d)
    K.holm(T)
    for d in T: d['pass'] = bool(d['holm'] and d['tDraft'] >= 2 and d['won'] > d['of'] / 2); print({k: v for k, v in d.items() if k != 'perDraft'}, list(d['perDraft'].values()))
    json.dump({'_readme': 'prereg.md family W', 'n': len(R), 'tests': T}, open(os.path.join(HERE, 'winter.json'), 'w'), indent=1)


if __name__ == '__main__': main()
