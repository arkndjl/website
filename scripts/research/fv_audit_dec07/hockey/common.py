"""Shared loader for the hockey FV audit (Dec 7 2026): the frozen rows, the outcome scale and the class-out draft and
stage grades, rebuilt in memory with the live code's own functions. Writes nothing outside this folder."""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import hockey_prospects as H
import nhl_data as D

FITD = json.load(open(H.FIT))


def load(value=None):
    """rows, scale, train rows, outcome y, classes; value overrides the outcome column ('pwar' shown, 'war', None = pw0)"""
    W = H.war_tables()
    if value:
        for S in W:
            for p in W[S].values():
                p['pw0'] = p.get(value) or 0.0
    rows = H.read_rows(W)
    H.nhl_so_far(rows, W)
    sc = H.outcome_scale(rows)
    tr = [r for r in rows if H.FIRST <= r['year'] <= H.LAST_FIT]
    y = np.array([H.fv_of(r, sc) for r in tr]); cls = np.array([r['year'] for r in tr])
    return W, rows, sc, tr, y, cls


def draft_oof(tr, y, cls, kept=None):
    kept = kept or FITD['kept']
    F = [H.feats(r) for r in tr]
    babs = H.ols(np.array([[f[c] for c in H.ABS] for f in F]), y)
    S = H.class_strength(F, cls, babs); H.set_cs(F, cls, S, float(np.mean(list(S.values()))))
    _, p0 = H.score(F, y, cls, kept)
    return F, p0


def stage_oof(tr, y_all, cls, p0, sc, k, kept=None):
    """class-out stage grade with the live kept columns (no reselection)"""
    oof = {id(r): float(p) for r, p in zip(tr, p0)}
    sub = [r for r in tr if r['year'] + k < D.current_season() and H.onboard(r, k)]
    Fk = [H.stage_feats(r, k, oof[id(r)]) for r in sub]
    yk = np.array([H.fv_of(r, sc) for r in sub]); ck = np.array([r['year'] for r in sub])
    kk = list(kept or FITD['stages'][str(k)]['kept'])
    if 'comp' in kk:
        base = [c for c in kk[:kk.index('comp')]]
        pool = H.comp_pool(Fk, yk - np.clip(H.loco(Fk, yk, ck, base), 20, 80), [H.comp_grp(r) for r in sub], ck, [r['name'] for r in sub], yk)
        for f, r, c in zip(Fk, sub, ck):
            f['comp'] = H.comp_of(pool, f, H.comp_grp(r), own=c)
    s, pk = H.score(Fk, yk, ck, kk)
    return sub, Fk, yk, ck, pk


def ct(res, cls):
    """mean residual and its t clustered by class (mean of class means over their se)"""
    cs = sorted(set(cls)); m = np.array([res[cls == c].mean() for c in cs if (cls == c).sum()])
    if len(m) < 3 or m.std(ddof=1) == 0: return float(res.mean()), float('nan')
    return float(res.mean()), float(m.mean() / (m.std(ddof=1) / math.sqrt(len(m))))


def table(name, keys, p, y, cls, out, order=None, minn=8):
    """given vs reached by group"""
    rows_ = []
    ks = order or sorted(set(keys))
    keys = np.array(keys, dtype=object)
    for g in ks:
        m = np.array([k == g for k in keys])
        if m.sum() < minn: continue
        d, t = ct((y - p)[m], cls[m])
        rows_.append({'g': str(g), 'n': int(m.sum()), 'given': round(float(p[m].mean()), 2), 'reached': round(float(y[m].mean()), 2),
                      'diff': round(d, 2), 't': round(t, 2), 'p40': round(float((y[m] >= 40).mean()), 3), 'p50': round(float((y[m] >= 50).mean()), 3),
                      'p60': round(float((y[m] >= 60).mean()), 3)})
    out[name] = rows_
    print('\n' + name); print(f"{'group':<16}{'n':>6}{'given':>8}{'reached':>9}{'diff':>7}{'t':>7}{'40+':>7}{'50+':>7}{'60+':>7}")
    for r in rows_:
        print(f"{r['g']:<16}{r['n']:>6}{r['given']:>8.1f}{r['reached']:>9.1f}{r['diff']:>7.2f}{r['t']:>7.2f}{r['p40']:>7.3f}{r['p50']:>7.3f}{r['p60']:>7.3f}")
