#!/usr/bin/env python3
"""Test B (prereg.md): the June rank a listed player's rank today predicts, with the model's in-season score, age and
class added. Rows: D-I players on every dated No Ceilings board 2022-26 (the stage's map is fit on the same boards),
target the June consensus (-ln rank, off both final boards = -ln 150). Leave one draft out, Gaussian log score.

    python3 scripts/research/cbb_fvdist_dec02/test_b.py   # -> test_b.json
"""
import datetime, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as K
import cbb_boards as CB
F = K.F; D = K.D
CUT = 120


def rows(A):
    jr = CB.june_ranks(); fill = -math.log(150); out = []
    ai = K.A_EXTRA = {k: i for i, k in enumerate(A['extra'])}
    for Y, vs in CB.nc_versions().items():
        ix = np.where(A['y'] == Y)[0]
        cnt = {}
        for nm in A['name'][ix]: cnt[D.norm(nm)] = cnt.get(D.norm(nm), 0) + 1
        at = {D.norm(nm): i for i, nm in zip(ix, A['name'][ix]) if cnt[D.norm(nm)] == 1}
        cuts = [f'{Y - 1 if m >= 11 else Y}{m:02d}{dd:02d}' for m, dd in K.CHECK]
        for date, b in vs.items():
            if date >= CB.DRAFT[Y]: continue
            ymd = date.replace('-', ''); js = [j for j, c in enumerate(cuts) if c <= ymd]
            for k, rk in b.items():
                i = at.get(k)
                if i is None: continue           # internationals, G League, a shared name
                if js and not np.isnan(A['e_now'][i, js[-1]]):
                    j = js[-1]; w = float(K.blend_w(A['mins'][i, j], A['new'][i])); e = (1 - w) * A['e_pre'][i] + w * A['e_now'][i, j]
                    age = A['ex_now'][i, j, ai['age']]
                else: w = 0.0; e = A['e_pre'][i]; age = A['ex_pre'][i, ai['age']]
                out.append({'y': Y, 'date': date, 'days': CB.days_to_draft(date, Y), 'x': -math.log(rk), 'yj': jr.get((Y, k), fill), 'e': float(e), 'e_pre': float(A['e_pre'][i]),
                            'w': w, 'age': float(age) if age == age else np.nan, 'fr': float(A['yr'][i] == 'Fr'), 'sr': float(A['yr'][i] in ('Sr', 'Gr')), 'i': int(i)})
    return out


def design(R, cols):
    X = np.column_stack([np.ones(len(R))] + [np.array([r[c] for r in R], float) for c in cols])
    return np.nan_to_num(X, nan=0.0)


def lodo(R, cols, base=('x',)):
    """leave one draft out: log score a row of base + cols against base, both ordinary least squares with one spread"""
    ys = sorted({r['y'] for r in R}); g = []; per = []; beta = None
    for t in ys:
        tr = [r for r in R if r['y'] != t]; te = [r for r in R if r['y'] == t]
        if not te: continue
        sc = []
        for cs in (list(base), list(base) + list(cols)):
            Xtr, Xte = design(tr, cs), design(te, cs)
            mu = Xtr[:, 1:].mean(0); mu[0] = 0                       # centre the added columns (age) on the training rows
            b = np.linalg.lstsq(Xtr, np.array([r['yj'] for r in tr]), rcond=None)[0]
            sd = float(np.std(np.array([r['yj'] for r in tr]) - Xtr @ b, ddof=len(cs) + 1))
            res = np.array([r['yj'] for r in te]) - Xte @ b
            sc.append(-0.5 * np.log(2 * np.pi * sd ** 2) - 0.5 * (res / sd) ** 2)
        d = sc[1] - sc[0]; g.append(d); per.append(float(d.mean()))
    allr = design(R, list(base) + list(cols))
    beta = np.linalg.lstsq(allr, np.array([r['yj'] for r in R]), rcond=None)[0]
    d = np.concatenate(g)
    return {'rows': len(R), 'logGain': round(float(d.mean()), 4), 'tDraft': round(K.tstat(per), 2), 'drafts': int(sum(p > 0 for p in per)), 'of': len(per),
            'coef': {c: round(float(v), 4) for c, v in zip(['const'] + list(base) + list(cols), beta)}}


def main():
    A = K.load()
    R = rows(A)
    # the score against the score typical for his rank that day: residual of e on x, fit by window on all rows (a
    # description of the boards, not of the outcome)
    out = {}
    for lab, sel in (('Nov-Feb (120+ days out)', lambda r: r['days'] >= CUT), ('Mar-Jun (under 120 days)', lambda r: r['days'] < CUT), ('all dates', lambda r: True)):
        S = [r for r in R if sel(r)]
        res = {'B1 in-season score': lodo(S, ['e']), 'B1 preseason score': lodo(S, ['e_pre']), 'B2 age and class': lodo(S, ['age', 'fr', 'sr']),
               'B1 + B2': lodo(S, ['e', 'age', 'fr', 'sr']), 'B3 days to the draft': lodo(S, ['days'])}
        out[lab] = res
        print(lab, 'boards', len({(r['y'], r['date']) for r in S}))
        for k, v in res.items(): print(f'  {k:22s}', v)
    json.dump(out, open(os.path.join(HERE, 'test_b.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
