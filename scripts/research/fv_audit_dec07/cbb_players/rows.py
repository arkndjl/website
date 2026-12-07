#!/usr/bin/env python3
"""FV audit, Dec 7 2026, CBB players. Builds the two sets of held-out rows the calibration cuts read, from the careers
kit alone (no game logs): (P) every preseason model board row 2009-26 with the shipped drivers, graded with his college
class held out for the 2009-16 boards (five class folds, as cbb_fvdist_dec02/common.fold_models) and forward after; (D)
every draft-day (season-end) row as scripts/cbb_draftday.build() grades it. Writes /tmp/cbb_audit_rows.pkl.gz.

    python3 scripts/cbb_careers_kit.py && python3 scripts/research/fv_audit_dec07/cbb_players/rows.py
"""
import gzip, json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..'))
import cbb_data as D
import cbb_fit as F
from fv_dist import fv_dist, cbb_z
OUT = '/tmp/cbb_audit_rows.pkl.gz'
FIT = json.load(open(os.path.join(D.ROOT, 'data', 'cbb_fit.json')))
G = np.arange(20, 80.001, 0.25)
_C = {}


def headline(grade, yr, new, pos):
    k = (yr, bool(new), pos)
    if k not in _C: _C[k] = np.array([max(20.0, min(80.0, fv_dist('cbb', float(g), cbb_z(k[0], k[1], k[2], float(g)))['mean'])) for g in G])
    return float(np.interp(grade, G, _C[k]))


def gmap(M, e):
    x, g = np.array(M['e']), np.array(M['g'])
    return np.clip(np.interp(e, x, g) + M.get('topSlope', 0) * np.maximum(0, e - x[-1]), F.FLOOR, 80.0)


def careers():
    cs = json.load(open(os.path.join(D.CACHE, 'careers.json')))
    thr = F.xpm_scale(cs)
    for c in cs: c['nba']['fvx'] = F.xpm_fv(c, thr)
    F.horizon_fv(cs); F.set_context(cs)
    tops = [c['nba']['fvx'] for c in cs if c['last'] in F.SCALE_CLASSES and c['nba']['fvx'] >= 60]
    F.TOP_MEAN = round(float(np.mean(tops)), 2)
    return cs


def pre_rows(cs):
    rows = []
    for c in cs:
        for i, s in enumerate(c['seasons']):
            if s['year'] < 2009: continue
            f = F.features(c, i)
            prev = c['seasons'][i - 1] if i else None
            rows.append({'pid': c['pid'], 'name': c['name'], 'team': s['team'], 'conf': s['conf'], 'yr': s['yr'], 'brole': s['role'], 'year': s['year'], 'last': c['last'],
                         'cls': (c['last'] - 2009) % F.FOLDS, 'y': c['nba']['fvx'], 'yh': c['nba']['fvh'], 'draft': c['nba']['draft'], 'pick': c['nba']['pick'],
                         'new': bool(f['newcomer']), 'pos': F.POS3.get(s['role'], 'F'), 'ppos': F.POS3.get(prev['role'], 'F') if prev else None,
                         'pconf': prev['conf'] if prev else None, 'dob': bool(c.get('dob')), 'nsea': i, 'f': f})
    return rows


def grade_pre(rows):
    """e: class-fold out of fold for 2009-16 rows of players out by 2020, the shipped weights after"""
    for grp in ('newcomer', 'returner'):
        mod = FIT['models'][grp]; rs = [r for r in rows if r['new'] == (grp == 'newcomer')]
        X = F.matrix(rs, mod['kept']); idx = list(range(len(mod['kept'])))
        tr = np.array([r['year'] in F.TRAIN and r['last'] <= 2020 for r in rs]); fo = np.array([r['cls'] for r in rs])
        full = {'std': F.Std(np.zeros((1, len(idx)))), 'idx': idx, 'w': [np.array(w) for w in mod['w']]}
        full['std'].m, full['std'].s = np.array(mod['mean']), np.array(mod['sd'])
        p, P, e = F.predict(full, X)
        for r, a, b in zip(rs, e, P): r['e'] = float(a); r['e_full'] = float(a); r['oof'] = False
        trr = [r for r, t in zip(rs, tr) if t]
        for k in range(F.FOLDS):
            m = F.fit([r for r, t in zip(rs, tr & (fo != k)) if t], X[tr & (fo != k)], idx, mod['lam'])
            te = tr & (fo == k)
            for r, a in zip([r for r, t in zip(rs, te) if t], F.predict(m, X[te])[2]): r['e'] = float(a); r['oof'] = True
    M = FIT['emap']['model']
    g = gmap(M, np.array([r['e'] for r in rows]))
    for r, v in zip(rows, g):
        r['g'] = float(v); r['h'] = headline(float(v), r['yr'], r['new'], r['pos'])
    return rows


if __name__ == '__main__':
    cs = careers()
    P = grade_pre(pre_rows(cs))
    print('preseason rows', len(P), 'oof', sum(r['oof'] for r in P))
    import cbb_draftday as DD
    ex, tr, fwd, ft, fin, y, fit = DD.build()
    s = np.array([r['s'] for r in tr])
    for want in (True, False):
        on = fin == want
        for k in range(F.FOLDS):
            te = on & (ft == k); M = DD.calmap(s[on & (ft != k)], y[on & (ft != k)])
            for r, v in zip([r for r, t in zip(tr, te) if t], DD.apply_map(M, s[te])): r['fvx'] = float(v)
        M = DD.calmap(s[on], y[on])
        F_ = [r for r in fwd if r['final'] == want]
        for r, v in zip(F_, DD.apply_map(M, np.array([r['s'] for r in F_]))): r['fvx'] = float(v)
    trid = {id(r) for r in tr}
    Dd = []
    for r in ex:
        f = r['f']
        Dd.append({'pid': r['pid'], 'name': r['name'], 'team': r['team'], 'yr': r['yr'], 'brole': r['brole'], 'pos': F.POS3.get(r['brole'], 'F'), 'year': r['year'], 'last': r['last'],
                   'y': r['y'], 'final': bool(r['final']), 'oof': id(r) in trid, 'e': f['e'], 's': float(r['s']), 'fvx': r['fvx'], 'on': f['on'], 'lr': f['lr'],
                   'age': f.get('age'), 'age_known': f.get('age_known'), 'power': f.get('power'), 'transfer': f.get('transfer'), 'nprev': f.get('nprev'),
                   'pick': r['nba'].get('pick'), 'draft': r['nba'].get('draft'), 'yh': r['nba'].get('fvh')})
    for r in P: r['fd'] = {k: r['f'].get(k) for k in ('age', 'age_known', 'age_new', 'power', 'transfer', 'tr_up', 'tr_down', 'rg_lrk', 'unranked2', 'ht', 'on3', 'pxpm', 'bpm3', 'min_per', 'mpt', 'nprev', 'rank')}
    pickle.dump({'pre': P, 'dd': Dd}, gzip.open(OUT, 'wb'))
    print('draft-day rows', len(Dd), '->', OUT)
