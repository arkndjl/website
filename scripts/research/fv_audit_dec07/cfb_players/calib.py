"""Diagnostic (no prereg): CFB season grade (mean outcome fvx, model only, no consensus) against NFL outcome on the
all-time rows (scripts/data/cfb_alltime_rows.json.gz), drafts 2015-23. Reads only; writes calib.json here."""
import gzip, json, os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
AV_BY_FV = [[20, 0], [30, 0.4], [40, 1.7], [50, 3.7], [60, 5.0], [65, 6.3], [70, 7.2], [75, 8.1], [80, 10.1]]
MATURE = 2023
P4 = {'Big Ten', 'ACC', 'SEC', 'Big 12'}

def fv_from_av(av):
    if av <= 0: return 20.0
    f, a = zip(*AV_BY_FV); return float(np.interp(av, a, f))

def load():
    src = json.load(gzip.open(os.path.join(ROOT, 'scripts/data/cfb_alltime_rows.json.gz')))
    hz = {int(k): v for k, v in json.load(open(os.path.join(ROOT, 'data/cfb_horizon.json')))['h'].items()}
    A = json.load(open(os.path.join(ROOT, 'static/data/cfb-all.json'))); c = {k: i for i, k in enumerate(A['cols'])}
    conf = {}
    for r in A['rows']:
        if r[c['div']] == 'FBS' and r[c['conf']]: conf[r[c['team']]] = r[c['conf']]
    out = []
    for r in src:
        d = r['draft'] or r['last'] + 1
        if r['av'] is None or d > MATURE: continue
        avs = r['av'] / hz.get(r['draft'], 1.0) if r['av'] and r['draft'] else r['av']
        cf = conf.get(r['team'])
        lvl = 'P4' if (cf in P4 or r['team'] == 'Notre Dame') else ('G5' if cf else '?')
        out.append(dict(r, cls=d, out=fv_from_av(avs), lvl=lvl, box=r['s'] < 2019, to=d - r['s']))
    return out

def ct(d, cls):
    """mean and class-clustered t of d"""
    d = np.asarray(d, float); cls = np.asarray(cls)
    if len(d) < 2: return float(d.mean()) if len(d) else None, None
    u = sorted(set(cls)); G = len(u); m = d.mean()
    if G < 3: return float(m), None
    s = np.array([(d[cls == k] - m).sum() for k in u])
    se = np.sqrt(G / (G - 1) * (s ** 2).sum()) / len(d)
    return float(m), float(m / se) if se > 0 else None

BANDS = [(20, 25), (25, 30), (30, 35), (35, 40), (40, 45), (45, 50), (50, 55), (55, 60), (60, 99)]
WIDE = [(20, 30), (30, 40), (40, 50), (50, 60), (60, 99)]

def table(R, bands=BANDS, key='fvx'):
    T = []
    for lo, hi in bands:
        S = [r for r in R if lo <= r[key] < hi]
        if not S: continue
        g = np.mean([r[key] for r in S]); b = np.mean([r['out'] for r in S])
        m, t = ct([r['out'] - r[key] for r in S], [r['cls'] for r in S])
        T.append({'band': f'{lo}-{hi if hi < 99 else ""}', 'n': len(S), 'given': round(g, 1), 'became': round(b, 1), 'gap': round(m, 1), 't': None if t is None else round(t, 2),
                  'p40': round(np.mean([r['out'] >= 40 for r in S]), 3), 'p50': round(np.mean([r['out'] >= 50 for r in S]), 3), 'p60': round(np.mean([r['out'] >= 60 for r in S]), 3)})
    return T

def show(name, T):
    print('\n##', name)
    for r in T: print('  %-6s n %5d given %5.1f became %5.1f gap %+5.1f t %s  40+ %.3f 50+ %.3f 60+ %.3f' % (r['band'], r['n'], r['given'], r['became'], r['gap'], r['t'], r['p40'], r['p50'], r['p60']))

if __name__ == '__main__':
    R = load(); res = {}
    print('rows', len(R), 'finals', sum(r['final'] for r in R), 'box', sum(r['box'] for r in R))
    cuts = {'all': lambda r: True, 'final': lambda r: r['final'], 'earlier': lambda r: not r['final'],
            'pfn era (2019+)': lambda r: not r['box'], 'box era (2014-18)': lambda r: r['box'],
            'pfn final': lambda r: r['final'] and not r['box'], 'box final': lambda r: r['final'] and r['box'],
            'pfn earlier': lambda r: not r['final'] and not r['box'], 'box earlier': lambda r: not r['final'] and r['box']}
    for k, f in cuts.items():
        res[k] = table([r for r in R if f(r)]); show(k, res[k])
    for era, f in (('pfn', lambda r: not r['box']), ('box', lambda r: r['box'])):
        E = [r for r in R if f(r)]
        for g in ['QB', 'RB', 'WR', 'TE', 'EDGE', 'DL', 'LB']:
            k = f'{era} pos {g}'; res[k] = table([r for r in E if r['g'] == g], WIDE); show(k, res[k])
        for y in (1, 2, 3, 4, 5):
            k = f'{era} years {y}{"+" if y == 5 else ""}'; res[k] = table([r for r in E if (r['years'] == y if y < 5 else r['years'] >= 5)], WIDE); show(k, res[k])
        for l in ('P4', 'G5'):
            k = f'{era} level {l}'; res[k] = table([r for r in E if r['lvl'] == l], WIDE); show(k, res[k])
        for s in (2, 3, 4, 5):
            k = f'{era} stars {s}'; res[k] = table([r for r in E if (r['stars'] or 0) == s or (s == 2 and (r['stars'] or 0) < 2)], WIDE); show(k, res[k])
        for c in sorted({r['cls'] for r in E}):
            k = f'{era} class {c}'; res[k] = table([r for r in E if r['cls'] == c], WIDE); show(k, res[k])
        for t in (1, 2, 3):
            k = f'{era} seasons to draft {t}{"+" if t == 3 else ""}'; res[k] = table([r for r in E if (r['to'] == t if t < 3 else r['to'] >= 3)], WIDE); show(k, res[k])
    json.dump(res, open(os.path.join(os.path.dirname(__file__), 'calib.json'), 'w'), indent=1)
