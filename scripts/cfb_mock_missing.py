#!/usr/bin/env python3
"""Top draft prospects the CFB mock leaves out, and why (Noah, Dec 21: "We need to make sure we aren't missing players on
the mock draft").

Every draft-eligible board player with a consensus rank of 100 or better, or FV 55+, who is in neither the blended nor the
predictive mock is listed with the reason the files give:

  returning   the declare tracker has him going back (static/data/cfb-declare.json R), with the report behind it
  portal      he is in the transfer portal this cycle (P)
  carried     PFN stopped listing him, so the board carries his old row and the mock's pool never sees him
  odds        the model's Draft% is under a half
  unexplained none of the above: a bug until shown otherwise

A return that rests on one report for a top prospect is held by the tracker (held() in scripts/cfb_declare_track.py), so
"returning" here always has two reports or Noah's word behind it. Writes data/cfb_mock_missing.json and prints each
returning, carried and unexplained player, so a misread headline shows in the board run's log the day it lands.

    python3 scripts/cfb_mock_missing.py
    python3 scripts/cfb_mock_missing.py --test
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'cfb_mock_missing.json')
TOP_CONS, TOP_FV = 100, 55


def j(*p, default=None):
    f = os.path.join(ROOT, *p)
    return json.load(open(f)) if os.path.exists(f) else default


def missing(board, mocks, by, ledger):
    c = {n: i for i, n in enumerate(board['cols'])}
    inmock = {(p['name'], p['school']) for m in mocks for p in (m.get('picks') or [])}
    led = {(v['name'], v['team']): v for v in (ledger.get('players') or {}).values()}
    out = []
    for r in board['rows']:
        g = lambda k: r[c[k]] if k in c else None
        if not g('draft27') or not g('name'): continue
        cons, fv = g('consRk'), g('fv') or 0
        if not ((cons is not None and cons <= TOP_CONS) or fv >= TOP_FV): continue
        k = (g('name'), g('team'))
        if k in inmock: continue
        st = (by.get(f'{k[0]}|{k[1]}') or [None])[0]
        lv = led.get(k) or {}
        why = ('returning' if st == 'R' else 'portal' if st == 'P' else 'carried' if g('carried')
               else 'odds' if (g('draftP') or 0) < .5 else 'unexplained')
        out.append({'name': k[0], 'team': k[1], 'pos': g('pos'), 'cons': cons, 'fv': fv, 'draftP': g('draftP'), 'why': why,
                    'since': g('carried') if why == 'carried' else lv.get('d') if why in ('returning', 'portal') else None,
                    'report': lv.get('t') or lv.get('src') if why in ('returning', 'portal') else None})
    return sorted(out, key=lambda x: (x['cons'] if x['cons'] is not None else 999, -x['fv']))


def main():
    board = j('static', 'data', 'cfb-all.json')
    mocks = [m for m in (j('data', 'cfb_mock.json'), j('data', 'cfb_mock_pred.json')) if m]
    if not board or not mocks: print('mock check: no board or mock'); return
    by = (j('static', 'data', 'cfb-declare.json', default={}) or {}).get('by') or {}
    rows = missing(board, mocks, by, j('scripts', 'data', 'cfb_declare_ledger.json', default={}) or {})
    with open(OUT, 'w') as f: json.dump({'asof': board.get('asof'), 'mock': mocks[0].get('asof'), 'rows': rows}, f, indent=1, ensure_ascii=False); f.write('\n')
    n = {}
    for x in rows: n[x['why']] = n.get(x['why'], 0) + 1
    print('mock check: ' + (', '.join(f'{v} {k}' for k, v in sorted(n.items())) or 'no top prospect missing'))
    for x in rows:
        if x['why'] in ('returning', 'carried', 'unexplained'):
            print(f"  {x['why'].upper():<11} {x['name']} ({x['team']}, {x['pos']}) cons {x['cons']} FV {x['fv']}: {x['report'] or x['since'] or ''}")


def _test():
    board = {'cols': ['name', 'team', 'pos', 'consRk', 'fv', 'draft27', 'draftP', 'carried'],
             'rows': [['A', 'X', 'WR', 1, 78, True, .99, None], ['B', 'Y', 'RB', 64, 48, True, .84, '2026-11-16'],
                      ['C', 'Z', 'QB', 40, 46, True, .02, None], ['D', 'W', 'S', 30, 30, True, .86, None],
                      ['E', 'V', 'OT', 5, 70, True, .99, None], ['F', 'U', 'TE', 300, 40, True, .1, None],
                      ['G', 'T', 'CB', 90, 44, False, None, None], ['H', 'S', 'DL', 80, 45, True, .3, None]]}
    mocks = [{'picks': [{'name': 'E', 'school': 'V'}]}]
    by = {'C|Z': ['R', '2026-12-18']}
    led = {'players': {'c|z': {'name': 'C', 'team': 'Z', 'd': '2026-12-18', 't': 'C signs deal to return'}}}
    got = {x['name']: x['why'] for x in missing(board, mocks, by, led)}
    assert got == {'A': 'unexplained', 'B': 'carried', 'C': 'returning', 'D': 'unexplained', 'H': 'odds'}, got
    print('cfb_mock_missing: ok')


if __name__ == '__main__':
    _test() if '--test' in sys.argv else main()
