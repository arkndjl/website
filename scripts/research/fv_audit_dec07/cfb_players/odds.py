"""Diagnostic: the shipped CFB distribution (data/fv_dist.json cfb) applied to the all-time rows (model only, no
consensus), two ways: 'fit' = the early term as the fit defines it (not his last college season, known only after
the fact), 'live' = as the live board sets it (fv_dist.mjs cfbZ: years >= 4 is the last season). Predicted mean and
40+/50+/60+ odds against realized, by band of the grade. PFN era and box era apart."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from calib import load, ct, ROOT
M = json.load(open(os.path.join(ROOT, 'data/fv_dist.json')))['cfb']

def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))

def dist(fv, z, M=M):
    H = M['hinges']
    mu = sum(c * ((max(0, fv - H[i - 1]) if i else fv - 40)) / 10 for i, c in enumerate(M['loc']))
    s = math.exp(max(-3, min(3, sum(g * z.get(k, 0) for k, g in M['scale'].items()))))
    F = [ncdf((c - mu) / s) for c in M['cuts']]
    p = [max(0, (F[k] if k < len(F) else 1) - (F[k - 1] if k else 0)) for k in range(len(F) + 1)]
    lo = [20] + M['edges']
    t = lambda T: sum(v for v, l in zip(p, lo) if l >= T)
    return {'mean': sum(v * m for v, m in zip(p, M['binMean'])), 'p40': t(40), 'p50': t(50), 'p60': t(60), 'p30': t(30)}

def z_of(r, mode):
    y = max(1, r['years'])
    early = (0 if r['final'] else 1) if mode == 'fit' else (0 if y >= 4 else 1)
    return {'under': 1.0 if y <= 2.5 else 0.0, 'early': early, 'walkon': 1.0 if not r['stars'] else 0.0, 'cons': 0}

BANDS = [(20, 25), (25, 30), (30, 35), (35, 40), (40, 45), (45, 50), (50, 55), (55, 60), (60, 99)]

def card(R, mode, bandkey='fm'):
    out = []
    for lo, hi in BANDS:
        S = [r for r in R if lo <= r[bandkey] < hi]
        if len(S) < 5: continue
        D = [dist(r['fm'], z_of(r, mode)) for r in S]; cls = [r['cls'] for r in S]
        row = {'band': f'{lo}-{hi if hi < 99 else ""}', 'n': len(S), 'grade': round(np.mean([r['fm'] for r in S]), 1), 'mean': round(np.mean([d['mean'] for d in D]), 1), 'became': round(np.mean([r['out'] for r in S]), 1)}
        row['t_mean'] = ct([r['out'] - d['mean'] for r, d in zip(S, D)], cls)[1]
        for T in (40, 50, 60):
            pr = np.mean([d[f'p{T}'] for d in D]); re = np.mean([r['out'] >= T for r in S])
            row[f'p{T}'] = [round(pr, 3), round(re, 3)]; row[f't{T}'] = ct([(r['out'] >= T) - d[f'p{T}'] for r, d in zip(S, D)], cls)[1]
        out.append(row)
    return out

def show(name, T):
    print('\n##', name)
    f = lambda t: ' n/a' if t is None else '%+5.1f' % t
    for r in T:
        print('  %-6s n %5d grade %5.1f mean %5.1f became %5.1f (t %s) | 40+ %.3f/%.3f (t %s) 50+ %.3f/%.3f (t %s) 60+ %.3f/%.3f (t %s)' % (
            r['band'], r['n'], r['grade'], r['mean'], r['became'], f(r['t_mean']), *r['p40'], f(r['t40']), *r['p50'], f(r['t50']), *r['p60'], f(r['t60'])))

if __name__ == '__main__':
    R = load(); res = {}
    pf = [r for r in R if not r['box']]
    sets = {'pfn all': pf, 'pfn final': [r for r in pf if r['final']], 'pfn earlier': [r for r in pf if not r['final']],
            'pfn years 3 final (declared juniors)': [r for r in pf if r['final'] and r['years'] <= 3],
            'pfn years 4+ not final (stayed)': [r for r in pf if not r['final'] and r['years'] >= 4],
            'box all': [r for r in R if r['box']]}
    for k, S in sets.items():
        for mode in ('fit', 'live'):
            res[f'{k} | early as {mode}'] = card(S, mode); show(f'{k} | early as {mode}', res[f'{k} | early as {mode}'])
    # how often the live proxy is wrong
    n = len(pf); w1 = sum(1 for r in pf if r['final'] and r['years'] < 4); w2 = sum(1 for r in pf if not r['final'] and r['years'] >= 4)
    hi = [r for r in pf if r['fm'] >= 40]
    res['proxy'] = {'rows': n, 'final but years<4': w1, 'not final but years>=4': w2, 'grade40+': len(hi),
                    'grade40+ final years<4': sum(1 for r in hi if r['final'] and r['years'] < 4), 'grade40+ not final years>=4': sum(1 for r in hi if not r['final'] and r['years'] >= 4)}
    print(res['proxy'])
    json.dump(res, open(os.path.join(os.path.dirname(__file__), 'odds.json'), 'w'), indent=1)
