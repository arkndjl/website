"""Hockey outcome ladder on the shown pWAR (Dec 8 2026): the old kept sets and the newly selected ones scored class-out
on the NEW outcome, calibration by band and position, goalie rungs, Star%, past-class movers and live board moves.
Reads before/ (the live files as they stood) and the live files after the refit. Writes results.json here."""
import copy, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import hockey_prospects as H
import nhl_data as D

OLD = json.load(open(os.path.join(HERE, 'before', 'hockey_fit.json')))
NEW = json.load(open(H.FIT))
out = {}


def load(old=False):
    W = H.war_tables()
    short, sg = dict(H.SHORT), H.season_games
    if old:   # the outcome as it stood: raw pWAR, SHORT 69.8 / 56, every other season 82
        for S in W:
            for p in W[S].values():
                p['pwar'] = p.get('pw0', p.get('pwar')) or 0.0
        H.SHORT.update({2020: 69.8, 2021: 56}); H.season_games = lambda S: H.SHORT.get(S, 82)
    rows = H.read_rows(W); H.nhl_so_far(rows, W)
    sc = H.outcome_scale(rows)
    H.SHORT.clear(); H.SHORT.update(short); H.season_games = sg
    tr = [r for r in rows if H.FIRST <= r['year'] <= H.LAST_FIT]
    return rows, sc, tr, np.array([H.fv_of(r, sc) for r in tr]), np.array([r['year'] for r in tr])


def per(p, y, cls, m=None):
    m = np.ones(len(y), bool) if m is None else m
    return np.array([np.mean((p[m & (cls == c)] - y[m & (cls == c)]) ** 2) for c in sorted(set(cls)) if (m & (cls == c)).sum()])


def tt(a, b):
    """per-class paired t of a - b (positive: b is better)"""
    d = a - b
    return {'gain': round(float(d.mean()), 3), 't': round(float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))), 2) if d.std() > 0 else 0.0,
            'wins': int((d > 0).sum()), 'of': len(d)}


def draft(tr, y, cls, kept):
    F = [H.feats(r) for r in tr]
    babs = H.ols(np.array([[f[c] for c in H.ABS] for f in F]), y)
    S = H.class_strength(F, cls, babs); H.set_cs(F, cls, S, float(np.mean(list(S.values()))))
    return H.score(F, y, cls, kept)[1]


def stage(tr, sc, p0, k, kept, pre=False):
    oof = {id(r): float(p) for r, p in zip(tr, p0)}
    sub = [r for r in tr if r['year'] + k < D.current_season() and H.onboard(r, k)]
    Fk = [H.stage_feats(r, k, oof[id(r)]) for r in sub]
    yk = np.array([H.fv_of(r, sc) for r in sub]); ck = np.array([r['year'] for r in sub])
    kk = list(kept)
    if 'comp' in kk:
        base = kk[:kk.index('comp')]
        pool = H.comp_pool(Fk, yk - np.clip(H.loco(Fk, yk, ck, base), 20, 80), [H.comp_grp(r) for r in sub], ck, [r['name'] for r in sub], yk)
        for f, r, c in zip(Fk, sub, ck):
            f['comp'] = H.comp_of(pool, f, H.comp_grp(r), own=c)
    if pre:
        H.pre_fill(Fk, sub, k)
    return sub, yk, ck, H.score(Fk, yk, ck, kk)[1]


rows, sc, tr, y, cls = load()
rows0, sc0, tr0, y0, cls0 = load(old=True)
assert [r['name'] for r in tr] == [r['name'] for r in tr0]
pick = np.array([r['pick'] for r in tr]); G = np.array([bool(r['G']) for r in tr]); Dm = np.array([bool(r['D']) for r in tr]); Fm = ~G & ~Dm
out['cuts'] = {'old': [[f, round(v, 2)] for f, v in sc0['cuts']], 'new': [[f, round(v, 2)] for f, v in sc['cuts']]}
print('cuts old', out['cuts']['old']); print('cuts new', out['cuts']['new'])

# -- draft model -------------------------------------------------------------------------------------------------
pa = draft(tr, y, cls, OLD['kept']); pb = draft(tr, y, cls, NEW['kept']); pc = draft(tr0, y0, cls0, OLD['kept'])
top, hi = pick <= 64, None
d = {'oldKept': OLD['kept'], 'newKept': NEW['kept'],
     'mse_old_model_old_outcome': round(float(per(pc, y0, cls).mean()), 2),
     'mse_old_grades_new_outcome': round(float(per(pc, y, cls).mean()), 2),
     'mse_old_kept_refit_new_outcome': round(float(per(pa, y, cls).mean()), 2),
     'mse_new_kept_new_outcome': round(float(per(pb, y, cls).mean()), 2),
     'new_vs_old_kept': tt(per(pa, y, cls), per(pb, y, cls)),
     'refit_vs_old_grades': tt(per(pc, y, cls), per(pb, y, cls)),
     'top64': {'old_grades': round(float(per(pc, y, cls, top).mean()), 2), 'old_kept': round(float(per(pa, y, cls, top).mean()), 2),
               'new_kept': round(float(per(pb, y, cls, top).mean()), 2), 'refit_vs_old_grades': tt(per(pc, y, cls, top), per(pb, y, cls, top))},
     'ev_new': {c: NEW['ev'][c] for c in ('nhle', 'bm', 'chl1', 'cs') if c in NEW['ev']}, 'ev_all_new': NEW['ev'],
     'coef_old': OLD['coef'], 'coef_new': NEW['coef']}
for nm, p in (('old_grades', pc), ('new', pb)):
    m = p >= 55
    d['band55+_' + nm] = {'n': int(m.sum()), 'given': round(float(p[m].mean()), 2), 'became': round(float(y[m].mean()), 2),
                          'mse': round(float(((p - y)[m] ** 2).mean()), 2)}
out['draft'] = d
print(json.dumps({k: v for k, v in d.items() if k != 'ev_all_new'}, indent=1))

# -- stages ------------------------------------------------------------------------------------------------------
out['stages'] = {}
for k in range(1, 5):
    so, sn = OLD['stages'][str(k)], NEW['stages'][str(k)]
    sub, yk, ck, qa = stage(tr, sc, pb, k, so['kept'])
    _, _, _, qb = stage(tr, sc, pb, k, sn['kept'])
    sub0, yk0, ck0, qc = stage(tr0, sc0, pc, k, so['kept'])           # the old stage grades as they stood
    yk_new_on_old_rows = np.array([H.fv_of(r, sc) for r in [tr[tr0.index(r0)] for r0 in sub0]]) if len(sub0) != len(sub) or True else yk
    tp = np.array([r['pick'] <= 64 for r in sub])
    e = {'n': len(sub), 'oldKept': so['kept'], 'newKept': sn['kept'],
         'mse_old_model_old_outcome': round(float(per(qc, yk0, ck0).mean()), 2),
         'mse_old_grades_new_outcome': round(float(per(qc, yk_new_on_old_rows, ck0).mean()), 2),
         'mse_old_kept_refit_new_outcome': round(float(per(qa, yk, ck).mean()), 2),
         'mse_new_kept_new_outcome': round(float(per(qb, yk, ck).mean()), 2),
         'new_vs_old_kept': tt(per(qa, yk, ck), per(qb, yk, ck)),
         'top64_old_kept': round(float(per(qa, yk, ck, tp).mean()), 2), 'top64_new_kept': round(float(per(qb, yk, ck, tp).mean()), 2),
         'ev_new': {c: sn['ev'][c] for c in ('low', 'bm', 'nhgrow', 'progp', 'comp', 'gsvc', 'D', 'gp', 'pro', 'dur', 'ahls') if c in sn['ev']}}
    for nm, q in (('old_kept', qa), ('new_kept', qb)):
        m = q >= 55
        e['band55+_' + nm] = {'n': int(m.sum()), 'given': round(float(q[m].mean()), 2), 'became': round(float(yk[m].mean()), 2),
                              'mse': round(float(((q - yk)[m] ** 2).mean()), 2)} if m.sum() else None
    if so.get('pre') and sn.get('pre'):
        _, _, _, ra = stage(tr, sc, pb, k, so['pre']['kept'], pre=True); _, _, _, rb = stage(tr, sc, pb, k, sn['pre']['kept'], pre=True)
        e['pre'] = {'mse_old_kept': round(float(per(ra, yk, ck).mean()), 2), 'mse_new_kept': round(float(per(rb, yk, ck).mean()), 2),
                    'new_vs_old_kept': tt(per(ra, yk, ck), per(rb, yk, ck)), 'ev_pnS': sn['pre']['ev'].get('pnS')}
    out['stages'][k] = e
    print('stage', k, json.dumps(e))

# -- calibration of the new class-out draft grade on the new outcome ----------------------------------------------
def cal(m, p=pb):
    t = []
    for lo in (20, 25, 30, 35, 40, 45, 50, 55, 60):
        b = m & (p >= lo) & (p < (lo + 5 if lo < 60 else 99))
        if b.sum() >= 5:
            cs_ = [c for c in sorted(set(cls)) if (b & (cls == c)).sum()]
            dm = np.array([(y - p)[b & (cls == c)].mean() for c in cs_])
            t.append({'band': f'{lo}-{lo + 4}' if lo < 60 else '60+', 'n': int(b.sum()), 'given': round(float(p[b].mean()), 1), 'became': round(float(y[b].mean()), 1),
                      'diff': round(float((y - p)[b].mean()), 2), 't': round(float(dm.mean() / (dm.std(ddof=1) / math.sqrt(len(dm)))), 2) if len(dm) > 2 and dm.std() > 0 else None,
                      'p40': round(float((y[b] >= 40).mean()), 3), 'p50': round(float((y[b] >= 50).mean()), 3), 'p60': round(float((y[b] >= 60).mean()), 3)})
    return t
out['calib'] = {'all': cal(np.ones(len(y), bool)), 'F': cal(Fm), 'D': cal(Dm), 'G': cal(G),
                'all_old_grades_old_outcome': None}
for g in ('all', 'F', 'D', 'G'):
    print('\ncalibration', g); [print(' ', r) for r in out['calib'][g]]
pos = {}
for nm, m in (('F', Fm), ('D', Dm), ('G', G)):
    for lab, mm in (('all', m), ('40+', m & (pb >= 40)), ('first 64', m & top)):
        cs_ = [c for c in sorted(set(cls)) if (mm & (cls == c)).sum()]
        dm = np.array([(y - pb)[mm & (cls == c)].mean() for c in cs_]); dm0 = np.array([(y0 - pc)[mm & (cls == c)].mean() for c in cs_])
        pos[f'{nm} {lab}'] = {'n': int(mm.sum()), 'given': round(float(pb[mm].mean()), 2), 'became': round(float(y[mm].mean()), 2), 'diff': round(float(dm.mean()), 2),
                              't': round(float(dm.mean() / (dm.std(ddof=1) / math.sqrt(len(dm)))), 2),
                              'before_diff': round(float(dm0.mean()), 2), 'before_t': round(float(dm0.mean() / (dm0.std(ddof=1) / math.sqrt(len(dm0)))), 2)}
out['byPos'] = pos
print(); [print(k, v) for k, v in pos.items()]

# -- the outcome itself: rungs, positions, goalies -----------------------------------------------------------------
rung = lambda v: np.where(v >= 70, 70, np.where(v >= 60, 60, np.where(v >= 50, 50, np.where(v >= 40, 40, 20))))
m40 = (y0 >= 40) | (y >= 40)
o = {'r': round(float(np.corrcoef(y0, y)[0, 1]), 4), 'n40': int(m40.sum()), 'rung_changed_40+': int((rung(y0) != rung(y))[m40].sum()),
     'skaters_n40': int((m40 & ~G).sum()), 'skaters_rung_changed_40+': int((rung(y0) != rung(y))[m40 & ~G].sum()),
     'moved5': int((np.abs(y - y0) >= 5).sum()), 'moved10': int((np.abs(y - y0) >= 10).sum())}
for nm, m in (('F', Fm), ('D', Dm), ('G', G)):
    o[nm] = {'n': int(m.sum()), 'mean': [round(float(y0[m].mean()), 2), round(float(y[m].mean()), 2)],
             **{f'{c}+': [int((y0[m] >= c).sum()), int((y[m] >= c).sum())] for c in (40, 50, 60, 70)}}
hist = lambda v: {str(b): int(((v >= b) & (v < b + 5)).sum()) for b in range(20, 85, 5)}
o['goalie_hist'] = {'old': hist(y0[G]), 'new': hist(y[G])}; o['skater_hist'] = {'old': hist(y0[~G]), 'new': hist(y[~G])}
o['goalie_changed'] = int((np.abs(y - y0)[G] > .01).sum())
big = sorted(zip(y - y0, tr, y0, y), key=lambda t: -abs(t[0]))[:25]
o['biggest'] = [[r['name'], r['year'], r['pick'], r['pos'], int(round(a)), int(round(b))] for _, r, a, b in big]
out['outcome'] = o
print(); print(json.dumps({k: v for k, v in o.items() if k != 'biggest'}))
for b in o['biggest']: print('  ', b)

# -- Star% (P of a 60+ outcome): the rung logistic on the class-out grades -----------------------------------------
r_old = H.odds_fit(pc, y0, (('p30', 30), ('p40', 40), ('p50', 50), ('p60', 60))); r_new = H.odds_fit(pb, y, (('p30', 30), ('p40', 40), ('p50', 50), ('p60', 60)))
sg = lambda ab, x: 1 / (1 + math.exp(-(ab[0] + ab[1] * (x - 30))))
out['rungs'] = {'old': r_old, 'new': r_new, 'n60': [int((y0 >= 60).sum()), int((y >= 60).sum())],
                'at': {str(x): {k: [round(sg(r_old[k], x), 3), round(sg(r_new[k], x), 3)] for k in r_old} for x in (30, 40, 45, 50, 55, 60, 65)}}
ll = lambda p, t: float(-np.mean(t * np.log(np.clip(p, 1e-9, 1)) + (1 - t) * np.log(np.clip(1 - p, 1e-9, 1))))
out['rungs']['p60_logloss_in_sample'] = {'old': round(ll(np.array([sg(r_old['p60'], x) for x in pc]), (y0 >= 60) * 1.0), 4),
                                         'new': round(ll(np.array([sg(r_new['p60'], x) for x in pb]), (y >= 60) * 1.0), 4)}
print(); print('rungs', json.dumps(out['rungs']))

# -- board files: past classes, live board, pipeline ---------------------------------------------------------------
B0 = json.load(open(os.path.join(HERE, 'before', 'hockey.json'))); B1 = json.load(open(H.OUT))
if B1['asof'] != B0['asof']:
    def moves(key, idf, n=10):
        a = {idf(r): r for r in B0[key]}; mv = []
        for r in B1[key]:
            q = a.get(idf(r))
            if q: mv.append([r['name'], r.get('pos'), q['fv'], r['fv'], round(r['fvx'] - q['fvx'], 2), q.get('p60'), r.get('p60'), r.get('prov', 0)])
        mv.sort(key=lambda t: (-abs(t[4])))
        return {'n': len(mv), 'mean_dfvx': round(float(np.mean([t[4] for t in mv])), 2), 'mean_abs_dfvx': round(float(np.mean([abs(t[4]) for t in mv])), 2),
                'fv_changed': sum(1 for t in mv if t[2] != t[3]), 'top': mv[:n],
                'top_by_board': [[r['name'], r.get('pos'), a[idf(r)]['fv'], r['fv'], round(r['fvx'] - a[idf(r)]['fvx'], 2), a[idf(r)].get('p60'), r.get('p60')]
                                 for r in B1[key][:15] if idf(r) in a],
                'new_rows': [r['name'] for r in B1[key] if idf(r) not in a][:20], 'gone': [n_ for n_ in a if n_ not in {idf(r) for r in B1[key]}][:20]}
    out['board'] = moves('board', lambda r: r['name']); out['pipe'] = moves('pipe', lambda r: (r['name'], r['year'], r['pick']))
    out['pipe']['gone'] = [list(g) for g in out['pipe']['gone']]
    for key in ('board', 'pipe'):
        for pos_, f in (('F', lambda r: r.get('pos') not in ('D', 'G')), ('D', lambda r: r.get('pos') == 'D'), ('G', lambda r: r.get('pos') == 'G')):
            a = {(r['name'], r.get('year'), r.get('pick')): r for r in B0[key]}
            dd = [r['fvx'] - a[(r['name'], r.get('year'), r.get('pick'))]['fvx'] for r in B1[key] if f(r) and (r['name'], r.get('year'), r.get('pick')) in a and not r.get('prov')]
            out[key]['d_' + pos_] = [len(dd), round(float(np.mean(dd)), 2) if dd else None]
        print('\n' + key, {k: v for k, v in out[key].items() if k not in ('top', 'top_by_board')})
        print(' biggest moves [name, pos, FV before, FV after, d fvx, Star% before, after, prov]'); [print('  ', t) for t in out[key]['top']]
        print(' top of the list'); [print('  ', t) for t in out[key]['top_by_board']]
    a = {(r['name'], r['year'], r['pick']): r for r in B0['past']}
    pm = [[r['name'], r['year'], r['pick'], r['pos'], a[(r['name'], r['year'], r['pick'])]['out'], r['out'], a[(r['name'], r['year'], r['pick'])]['fv'], r['fv']]
          for r in B1['past'] if (r['name'], r['year'], r['pick']) in a]
    pm.sort(key=lambda t: -abs(t[5] - t[4]))
    out['past'] = {'n': [len(B0['past']), len(B1['past'])], 'out_changed': sum(1 for t in pm if t[4] != t[5]), 'grade_changed': sum(1 for t in pm if t[6] != t[7]),
                   'biggest_out': pm[:20], 'biggest_grade': sorted(pm, key=lambda t: -abs(t[7] - t[6]))[:10]}
    print('\npast classes', out['past']['n'], 'Out changed', out['past']['out_changed'], 'grade changed', out['past']['grade_changed'])
    [print('  ', t) for t in out['past']['biggest_out']]; print(' grade'); [print('  ', t) for t in out['past']['biggest_grade']]
else:
    print('board not rebuilt yet')
json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1, default=str)
