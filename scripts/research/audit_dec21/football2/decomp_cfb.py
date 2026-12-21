#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Where the CFB game model trails the closing line: the walk-forward margin (dump.mjs) against the close by pocket.
    python3 scripts/research/audit_dec21/football2/decomp_cfb.py <dump.json.gz> [out.json]
Seasons 2017-2025 are the reading; 2026 is printed beside them as a diagnostic and is never used to choose anything.
gap = mean |result - model| - mean |result - close| on lined games, t clustered by game day."""
import collections, gzip, json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
LAST = 2025                      # the last season read as history; 2026-27 is the lockbox
P4 = {'SEC', 'Big Ten', 'ACC', 'Big 12', 'Pac-12'}


def clt(d, cl):
    by = collections.defaultdict(float)
    for x, c in zip(d, cl):
        by[c] += x
    v = np.array(list(by.values())); G = len(v)
    return float(d.sum() / np.sqrt((v ** 2).sum() * G / (G - 1))) if G > 1 and (v ** 2).sum() > 0 else 0.0


def load(path):
    D = json.load(gzip.open(path)); F = D['feats']
    rf = json.load(open(os.path.join(ROOT, 'scripts', 'data', 'cfb_roster_feats.json')))['feats']
    rows = [r for r in D['rows'] if r['L'] is not None and r['y'] is not None]
    for r in rows:
        r['fcs'] = int(r['hc'] != 'fbs' or r['ac'] != 'fbs')
        hp, ap = (r['hconf'] in P4 or r['hn'] == 'Notre Dame'), (r['aconf'] in P4 or r['an'] == 'Notre Dame')
        r['tier'] = 'FBS-FCS' if r['fcs'] else 'P4-P4' if hp and ap else 'G5-G5' if not hp and not ap else 'P4-G5'
        R = rf.get(str(r['S']), {})
        for k in ('offRet', 'qbRet', 'offIn'):
            v = [R.get(str(t), {}).get(k) for t in (r['h'], r['a']) if R.get(str(t), {}).get(k) is not None]
            r[k + 'Min'] = min(v) if v else None
            r[k + 'Max'] = max(v) if v else None
    return rows, F


def table(name, rows, key, out):
    g = collections.defaultdict(list)
    for r in rows:
        k = key(r)
        if k is not None:
            g[k].append(r)
    print('--', name); out[name] = {}
    for k in sorted(g, key=lambda z: (str(type(z)), z)):
        rr = g[k]; y = np.array([r['y'] for r in rr]); m = np.array([r['m'] for r in rr]); L = np.array([r['L'] for r in rr])
        d = np.abs(y - m) - np.abs(y - L); fav = np.sign(L)
        o = {'n': len(rr), 'model': round(float(np.abs(y - m).mean()), 3), 'close': round(float(np.abs(y - L).mean()), 3), 'gap': round(float(d.mean()), 3),
             't': round(clt(d, [r['date'][:10] for r in rr]), 2), 'share': round(float(d.sum()), 0), 'dist': round(float(np.abs(m - L).mean()), 2),
             'toFav': round(float(((m - L) * fav).mean()), 2), 'resFav': round(float(((y - L) * fav).mean()), 2)}
        out[name][str(k)] = o
        print(f"{str(k):>14} n {o['n']:5d} model {o['model']:6.3f} close {o['close']:6.3f} gap {o['gap']:+.3f} t {o['t']:5.2f} sum {o['share']:6.0f} |m-L| {o['dist']:5.2f} "
              f"model-close toward fav {o['toFav']:+.2f} result-close toward fav {o['resFav']:+.2f}")


def cut(v, edges, labels):
    if v is None:
        return None
    for e, l in zip(edges, labels):
        if v < e:
            return l
    return labels[-1]


def main():
    rows, F = load(sys.argv[1]); out = {}
    for tag, sel in (('2017-%d' % LAST, [r for r in rows if r['S'] <= LAST]), ('2023-%d (FPI era)' % LAST, [r for r in rows if 2023 <= r['S'] <= LAST]),
                     ('2026 diagnostic', [r for r in rows if r['S'] == 2026])):
        print('=====', tag, len(sel)); o = out[tag] = {}
        table('all', sel, lambda r: 'all', o)
        table('week', sel, lambda r: cut(r['w'], [2, 5, 10, 15], ['1', '2-4', '5-9', '10-14', '15+']), o)
        table('tier', sel, lambda r: r['tier'], o)
        table('tier x week 1-4', sel, lambda r: r['tier'] if r['w'] <= 4 else None, o)
        table('close size', sel, lambda r: cut(abs(r['L']), [3.5, 7.5, 14.5, 21.5, 28.5], ['0-3', '3.5-7', '7.5-14', '14.5-21', '21.5-28', '28.5+']), o)
        table('close size, FBS only', sel, lambda r: None if r['fcs'] else cut(abs(r['L']), [7.5, 14.5, 21.5], ['0-7', '7.5-14', '14.5-21', '21.5+']), o)
        table('FPI in the margin', sel, lambda r: None if r['fcs'] else ('fpi' if r['g'] is not None else 'none'), o)
        table('returning offense, lower side (weeks 1-4)', sel, lambda r: None if r['w'] > 4 or r['fcs'] else cut(r['offRetMin'], [-.6, 0], ['low', 'mid', 'high']), o)
        table('returning QB, lower side (weeks 1-4)', sel, lambda r: None if r['w'] > 4 or r['fcs'] else cut(r['qbRetMin'], [-.6, 0], ['low', 'mid', 'high']), o)
        table('incoming transfers, higher side (weeks 1-4)', sel, lambda r: None if r['w'] > 4 or r['fcs'] else cut(r['offInMax'], [.1, .25], ['low', 'mid', 'high']), o)
        table('returning offense, lower side (weeks 5+)', sel, lambda r: None if r['w'] <= 4 or r['fcs'] else cut(r['offRetMin'], [-.6, 0], ['low', 'mid', 'high']), o)
        table('neutral', sel, lambda r: r['n'], o)
        table('market gap input |md|', sel, lambda r: cut(abs(r['md'] or 0), [.01, 1, 2.5], ['0', '0-1', '1-2.5', '2.5+']), o)
    if len(sys.argv) > 2:
        json.dump(out, open(sys.argv[2], 'w'), indent=0)


if __name__ == '__main__':
    main()
