"""Class score on the index headline against the year-1 xFV sum (prereg.txt). The value-basis test of
scripts/research/class_score_nov26/round4.py, unchanged: history points for each commit are the live points mapped
from his composite rating and program level, once from xFV - 20 (the shipped base) and once from the index - 20.
Run scripts/research/class_score_nov26/cfb_build.py first (needs the cfbfastR schedule csvs 2005-26 in
scripts/.cache/classscore/sched). python3 class_score.py -> class_score.json"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'research', 'class_score_nov26'))
import tests as T, stock as K  # noqa: E402


def binmap(x, y, nb=24):
    x, y = np.asarray(x, float), np.asarray(y, float)
    edges = np.unique(np.concatenate([np.quantile(x, np.linspace(0, .9, nb)), np.quantile(x, [.93, .96, .98, .99, 1.0])]))
    xs, ys = [], []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (x >= a) & (x <= b)
        if m.sum() >= 5: xs.append(float(x[m].mean())); ys.append(float(y[m].mean()))
    return lambda v: float(np.interp(v, xs, ys))


def run(rows, forms, base):
    res = T.compare(rows, {k: ([f], ['-']) for k, f in forms.items()}, base=base)
    return {'n': res['n'], 'folds': res['classes'], 'base_rmse': res['base_rmse'], 'forms': {k: {'t': v['t'], 'p': v['p'], 'up': v['classes_up'], 'rmse': v['rmse'], 'd': v.get('d')} for k, v in res['forms'].items()}}


def coef(rows, form):
    y = np.array([r['y'] for r in rows]); X = T.X_of(rows, form); b = T.ols(X, y); e = y - X @ b
    XtXi = np.linalg.inv(X.T @ X); u = {}
    for x, ei, r in zip(X, e, rows): u[r['t']] = u.get(r['t'], 0) + x * ei
    se = np.sqrt(np.diag(XtXi @ sum(np.outer(v, v) for v in u.values()) @ XtXi))
    return [round(float(b[-1]), 5), round(float(se[-1]), 5)]


P, S, C = T.load('cfb')
d = json.load(open(os.path.join(ROOT, 'static', 'data', 'cfb-recruits.json'))); fl = d['floor']
live = [x for x in d['class'] + [y for f in d['future'] for y in f['list']] if x.get('comp') and x.get('tid') and x.get('level') in ('P4', 'G5') and x.get('fv') is not None]
G = {'index': lambda x: x['fv'], 'xFV (remapped today)': lambda x: x['xfv'], 'FV if on the board': lambda x: x['fvOn']}
maps = {nm: {lv: binmap([x['comp'] for x in live if x['level'] == lv], [g(x) - fl for x in live if x['level'] == lv], 24 if lv == 'P4' else 8) for lv in ('P4', 'G5')} for nm, g in G.items()}
lvl = lambda t, c: 'P4' if (S[min(max(S), c)].get(t) or {}).get('p4') else 'G5'
alt = {nm: {c: {t: sorted((m[lvl(t, c)](p[1]) for p in ps), reverse=True) for t, ps in cl.items()} for c, cl in C.items()} for nm, m in maps.items()}
rows_c = T.rows_of('cfb', S, C, r2=True); rows_s = K.rows_of('cfb', S, C)
a_c = lambda nm: (lambda r: [sum(alt[nm].get(r['c'], {}).get(r['t'], []))])
a_s = lambda nm: (lambda r: [sum(sum(alt[nm].get(r['c'] + k, {}).get(r['t'], [])) for k in K.CFG['cfb']['cls'])])
plain_s = K.lift(T.f_plain)
fc = {nm: a_c(nm) for nm in alt}; fc['blend xFV + index'] = lambda r: T.f_plain(r) + a_c('index')(r)
fs = {nm: a_s(nm) for nm in alt}; fs['blend xFV + index'] = lambda r: plain_s(r) + a_s('index')(r)
out = {'live_rows': len(live), 'map_points_at_composite': {nm: {lv: {str(c): round(m[lv](c), 2) for c in (.80, .85, .88, .90, .93, .96, .98, .995)} for lv in ('P4', 'G5')} for nm, m in maps.items()},
       'roster': run(rows_s, fs, plain_s), 'class': run(rows_c, fc, T.f_plain)}
out['roster']['coef'] = {'xFV sum (base)': coef(rows_s, plain_s), 'index sum': coef(rows_s, a_s('index'))}
out['class']['coef'] = {'xFV sum (base)': coef(rows_c, T.f_plain), 'index sum': coef(rows_c, a_c('index'))}
# how alike the two class sums are across program-classes, and the rank order inside a class
xs = np.array([sum(r['pts']) for r in rows_c]); ix = np.array([a_c('index')(r)[0] for r in rows_c])
out['class']['r_between_sums'] = round(float(np.corrcoef(xs, ix)[0, 1]), 4)
# not registered, reported: the same comparison with the base drawn through the same bin map as the index (the panel's
# stored points use a coarser G5 map, which is all the "xFV (remapped today)" row above measures)
out['roster']['same_map'] = run(rows_s, {'index': a_s('index')}, a_s('xFV (remapped today)'))
out['class']['same_map'] = run(rows_c, {'index': a_c('index')}, a_c('xFV (remapped today)'))
# secondary (prereg.txt): the audit's held-out 2011-19 signee rows, idx and x1 both refit leaving the class out
import gzip
AR = '/tmp/fv_audit_recruits_rows.json.gz'
if os.path.exists(AR):
    A = json.load(gzip.open(AR, 'rt')); by = {}
    for r in A: by.setdefault((r['year'], str(r['tid'])), []).append(r)
    # (a) class sums against the class's summed realized FV over the floor, per class across programs
    cor = {}
    for y in sorted({k[0] for k in by}):
        ks = [k for k in by if k[0] == y and len(by[k]) >= 10]
        tr = [sum(r['rfv'] - 20 for r in by[k]) for k in ks]
        cor[y] = {'programs': len(ks), 'r_index': round(float(np.corrcoef([sum(r['idx'] - 20 for r in by[k]) for k in ks], tr)[0, 1]), 4),
                  'r_xfv': round(float(np.corrcoef([sum(r['x1'] - 20 for r in by[k]) for k in ks], tr)[0, 1]), 4)}
    dd = [v['r_index'] - v['r_xfv'] for v in cor.values()]
    out['secondary_realized'] = {'by_class': cor, 'mean_r_index': round(float(np.mean([v['r_index'] for v in cor.values()])), 4), 'mean_r_xfv': round(float(np.mean([v['r_xfv'] for v in cor.values()])), 4),
                                 't_diff': round(float(np.mean(dd) / (np.std(dd, ddof=1) / np.sqrt(len(dd)))), 2), 'index_higher': f"{sum(x > 0 for x in dd)}/{len(dd)}"}
    # (b) the class design on winning with each signee's own held-out numbers, classes 2012-19 (prior classes from the panel)
    rr = []
    for r in rows_c:
        v = by.get((r['c'], r['t']))
        if not v or not (2012 <= r['c'] <= 2019): continue
        q = dict(r); q['pts'] = sorted((x['x1'] - 20 for x in v), reverse=True); q['ix'] = sum(x['idx'] - 20 for x in v); rr.append(q)
    out['secondary_winning'] = run(rr, {'index': lambda r: [r['ix']], 'blend xFV + index': lambda r: [sum(r['pts']), r['ix']]}, T.f_plain)
    out['secondary_winning']['coef'] = {'xFV sum (base)': coef(rr, T.f_plain), 'index sum': coef(rr, lambda r: [r['ix']])}
t_r = out['roster']['forms']['index']['t']; t_c = out['class']['forms']['index']['t']
out['rule'] = {'roster_t': t_r, 'class_t': t_c, 'switch': bool(t_r > -2 and t_c > -2)}
json.dump(out, open(os.path.join(HERE, 'class_score.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
