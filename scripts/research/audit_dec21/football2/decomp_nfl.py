#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Where the NFL game model trails the closing line: the committed walk-forward file against the close by pocket.
    python3 scripts/research/audit_dec21/football2/decomp_nfl.py [out.json]
Seasons 2015-2025 are the reading; 2026 is printed beside them as a diagnostic and is never used to choose anything."""
import collections, gzip, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
LAST = 2025


def clt(d, cl):
    by = collections.defaultdict(float)
    for x, c in zip(d, cl):
        by[c] += x
    v = np.array(list(by.values())); G = len(v)
    return float(d.sum() / np.sqrt((v ** 2).sum() * G / (G - 1))) if G > 1 and (v ** 2).sum() > 0 else 0.0


def table(name, rows, key, out):
    g = collections.defaultdict(list)
    for r in rows:
        k = key(r)
        if k is not None:
            g[k].append(r)
    print('--', name); out[name] = {}
    for k in sorted(g, key=lambda z: (str(type(z)), z)):
        rr = g[k]; y = np.array([r['res'] for r in rr]); m = np.array([r['m'] for r in rr]); L = np.array([r['L'] for r in rr])
        d = np.abs(y - m) - np.abs(y - L); fav = np.sign(L)
        o = {'n': len(rr), 'model': round(float(np.abs(y - m).mean()), 3), 'close': round(float(np.abs(y - L).mean()), 3), 'gap': round(float(d.mean()), 3),
             't': round(clt(d, [(r['S'], r['wk']) for r in rr]), 2), 'dist': round(float(np.abs(m - L).mean()), 2), 'toFav': round(float(((m - L) * fav).mean()), 2),
             'resFav': round(float(((y - L) * fav).mean()), 2)}
        out[name][str(k)] = o
        print(f"{str(k):>12} n {o['n']:5d} model {o['model']:6.3f} close {o['close']:6.3f} gap {o['gap']:+.3f} t {o['t']:5.2f} |m-L| {o['dist']:5.2f} "
              f"model-close toward fav {o['toFav']:+.2f} result-close toward fav {o['resFav']:+.2f}")


def cut(v, edges, labels):
    for e, l in zip(edges, labels):
        if v < e:
            return l
    return labels[-1]


def main():
    R = [r for r in json.load(gzip.open(os.path.join(ROOT, 'scripts', 'data', 'games_wf', 'nfl.json.gz'))) if r['m'] is not None and r['L'] is not None and r['res'] is not None]
    out = {}
    for tag, sel in (('2015-%d' % LAST, [r for r in R if r['S'] <= LAST]), ('2021-%d' % LAST, [r for r in R if 2021 <= r['S'] <= LAST]), ('2026 diagnostic', [r for r in R if r['S'] == 2026])):
        print('=====', tag, len(sel)); o = out[tag] = {}
        table('all', sel, lambda r: 'all', o)
        table('season', sel, lambda r: r['S'], o)
        table('week', sel, lambda r: 'playoffs' if r['po'] else cut(r['wk'], [2, 5, 10, 15], ['1', '2-4', '5-9', '10-14', '15+']), o)
        table('close size', sel, lambda r: cut(abs(r['L']), [3, 3.5, 7, 7.5, 10.5], ['0-2.5', '3', '3.5-6.5', '7', '7.5-10', '10.5+']), o)
        table('model against close', sel, lambda r: cut(abs(r['m'] - r['L']), [1, 2, 3.5], ['0-1', '1-2', '2-3.5', '3.5+']), o)
    if len(sys.argv) > 1:
        json.dump(out, open(sys.argv[1], 'w'), indent=0)


if __name__ == '__main__':
    main()
