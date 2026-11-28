"""Star% (P of a 60+ outcome, top 5 of a draft class) drivers, hockey prospects (Nov 28 2026).

The live Star% is a logistic on the class-out draft grade alone (rung p60 in hockey_prospects.py). Each candidate is
added to that logistic as a second input and judged leave-one-class-out on the 2008-19 picks (the logistic and the
grade both refit without the class): per-class log loss, gate t >= 2 and 2/3 of classes better (as the FV driver gate),
then a forward check (fit 2008-15, score 2016-19) and the top 64 picks. Draft-time inputs only (what the live board
has: age, size, position, NHLe, goal share, league group, CHL first round). Stage 1-2 (drafted prospects): the stage
grade's own rung against the draft rung, then post-draft inputs (NHLe growth, pro games, World Juniors, NHL games).
python3 scripts/research/hockey_star_nov28/test.py  ->  research/hockey_star.json
"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import hockey_prospects as H
import nhl_data as D

CUT = 60


def logit_fit(X, t, lam=1e-3):
    X1 = np.column_stack([np.ones(len(X)), X]); b = np.zeros(X1.shape[1])
    for _ in range(60):
        q = 1 / (1 + np.exp(-(X1 @ b))); w = q * (1 - q)
        g = X1.T @ (t - q) - lam * np.r_[0, b[1:]]
        Hm = (X1 * w[:, None]).T @ X1 + lam * np.diag(np.r_[0, np.ones(len(b) - 1)]) + 1e-9 * np.eye(len(b))
        step = np.linalg.solve(Hm, g); b = b + step
        if np.abs(step).max() < 1e-9: break
    return b


def prob(b, X):
    return 1 / (1 + np.exp(-(np.column_stack([np.ones(len(X)), X]) @ b)))


def ll(p, t):
    p = np.clip(p, 1e-6, 1 - 1e-6); return -(t * np.log(p) + (1 - t) * np.log(1 - p))


def loco_p(X, t, cls):
    out = np.zeros(len(t))
    for c in sorted(set(cls)):
        m = cls == c; out[m] = prob(logit_fit(X[~m], t[~m]), X[m])
    return out


def judge(Xb, Xc, t, cls, top):
    pb, pc = loco_p(Xb, t, cls), loco_p(Xc, t, cls)
    lb, lc = ll(pb, t), ll(pc, t)
    cs = sorted(set(cls)); d = np.array([lb[cls == c].sum() - lc[cls == c].sum() for c in cs])
    tt = d.mean() / (d.std(ddof=1) / math.sqrt(len(d))) if d.std() > 0 else 0.0
    fm = cls <= 2015; fb = logit_fit(Xb[fm], t[fm]); fc = logit_fit(Xc[fm], t[fm])
    fwd = float(ll(prob(fb, Xb[~fm]), t[~fm]).sum() - ll(prob(fc, Xc[~fm]), t[~fm]).sum())
    topd = float(lb[top].sum() - lc[top].sum())
    return {'ll': round(float(lb.sum()), 2), 'llNew': round(float(lc.sum()), 2), 'gain': round(float(d.sum()), 2), 't': round(float(tt), 2),
            'wins': int((d > 0).sum()), 'of': len(d), 'fwd': round(fwd, 2), 'top64': round(topd, 2),
            'brier': round(float(np.mean((pb - t) ** 2)), 5), 'brierNew': round(float(np.mean((pc - t) ** 2)), 5),
            'pass': bool(tt >= 2 and (d > 0).sum() >= math.ceil(len(d) * 2 / 3) and fwd > 0 and topd > 0)}


def main():
    W = H.war_tables(); rows = H.read_rows(W); H.nhl_so_far(rows, W)
    fitd = json.load(open(H.FIT)); sc = H.outcome_scale(rows)
    tr = [r for r in rows if H.FIRST <= r['year'] <= H.LAST_FIT]
    y = np.array([H.fv_of(r, sc) for r in tr]); cls = np.array([r['year'] for r in tr])
    F = [H.feats(r) for r in tr]; A = fitd['abs']
    S = H.class_strength(F, cls, A['coef']); H.set_cs(F, cls, S, A['mean'])
    _, p0 = H.score(F, y, cls, fitd['kept'])
    t = (y >= CUT).astype(float); top = np.array([r['pick'] <= 64 for r in tr])
    g = (p0 - 30)[:, None]
    print('picks', len(tr), 'stars', int(t.sum()), 'live rung', fitd.get('odds', {}).get('p60'))
    out = {'cut': CUT, 'picks': len(tr), 'stars': int(t.sum()), 'draft': {}, 'stage': {}}
    gr = lambda k: np.array([f[k] for f in F])
    young = -gr('age')
    cands = {'age': gr('age'), 'young x grade': young * (p0 - 30) / 10, 'nhle': gr('nhle'), 'nhle x grade': gr('nhle') * (p0 - 30) / 10,
             'nhle over slot': gr('nhle') - np.polyval(np.polyfit(gr('ls')[gr('nhle_na') == 0], gr('nhle')[gr('nhle_na') == 0], 1), gr('ls')) * (1 - gr('nhle_na')),
             'goal share': gr('gsh'), 'height': gr('ht'), 'weight': gr('wt'), 'defense': gr('D'), 'goalie': gr('G'),
             'CHL': gr('chl'), 'NCAA': gr('ncaa'), 'Europe pro': gr('epro'), 'US junior': gr('usjr'), 'CHL first round': gr('chl1'),
             'age x NHLe': gr('agenh'), 'grade squared': ((p0 - 30) / 10) ** 2, 'class strength': gr('cs'),
             'log slot': gr('ls'), 'NHLe growth (not on the live board)': gr('grow'), 'Central Scouting vs slot (not live)': gr('css')}
    for k, z in cands.items():
        e = judge(g, np.column_stack([g, z]), t, cls, top); out['draft'][k] = e
        print(f'draft  {k:16s} t {e["t"]:6.2f} wins {e["wins"]}/{e["of"]} gain {e["gain"]:6.2f} fwd {e["fwd"]:6.2f} top64 {e["top64"]:6.2f} {"PASS" if e["pass"] else ""}')
    # stages 1-2: the stage grade (class-out) and post-draft inputs
    oof = {id(r): float(p) for r, p in zip(tr, p0)}
    for k in (1, 2):
        st = fitd['stages'][str(k)]
        sub = [r for r in tr if r['year'] + k < D.current_season() and H.onboard(r, k)]
        Fk = [H.stage_feats(r, k, oof[id(r)]) for r in sub]
        yk = np.array([H.fv_of(r, sc) for r in sub]); ck = np.array([r['year'] for r in sub]); tk = (yk >= CUT).astype(float)
        pk = np.clip(H.loco(Fk, yk, ck, st['kept']), 20, 80); topk = np.array([r['pick'] <= 64 for r in sub])
        gk = (pk - 30)[:, None]
        res = {'rows': len(sub), 'stars': int(tk.sum())}
        gs = lambda c: np.array([f[c] for f in Fk])
        sc_ = {'age': gs('age'), 'young x grade': -gs('age') * (pk - 30) / 10, 'NHLe growth': gs('nhgrow'), 'pro games': gs('progp'),
               'World Juniors': gs('wjc'), 'NHL games': gs('gp'), 'pro league': gs('pro'), 'NHLe': gs('nh'), 'NHLe x grade': gs('nh') * (pk - 30) / 10,
               'defense': gs('D'), 'goalie': gs('G'), 'grade squared': ((pk - 30) / 10) ** 2}
        for c, z in sc_.items():
            e = judge(gk, np.column_stack([gk, z]), tk, ck, topk); res[c] = e
            print(f'stage{k} {c:16s} t {e["t"]:6.2f} wins {e["wins"]}/{e["of"]} gain {e["gain"]:6.2f} fwd {e["fwd"]:6.2f} top64 {e["top64"]:6.2f} {"PASS" if e["pass"] else ""}')
        out['stage'][k] = res
    json.dump(out, open(os.path.join(ROOT, 'research', 'hockey_star.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
