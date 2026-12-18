#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""pARKPM's spread by sample (Dec 17 2026) -> data/nba_pxpm_interval.json, read by nba_xpm.pxpm_sd().

The standard deviation of next season's ARKPM around pARKPM is sd^2 = c0 + c1 x K / (K + W), W = the minutes pARKPM weighs
(this season + .35 x last season + .1 x the season before). Fit by hand on the fifteen season pairs 2011-25 -> 2012-26
(players with 250+ minutes the next season); the held-out test leaves one pair out and is scored against one spread for
everyone (scripts/research/arkmetrics_dec17/nba/tests.py T4: Gaussian log loss, 80% cover by band of W).
  python3 scripts/nba_pxpm_interval.py --fit [/mnt/project-files]     # needs the project files' player table
  python3 scripts/nba_pxpm_interval.py --test                        # the file's shape and the spread's direction"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
OUT = os.path.join(ROOT, 'data', 'nba_pxpm_interval.json')
Z80 = 1.2816


def fit():
    pf = [a for a in sys.argv[1:] if not a.startswith('--')]
    sys.argv = [sys.argv[0]] + pf[:1]
    sys.path.insert(0, os.path.join(HERE, 'research', 'arkmetrics_dec17', 'nba'))
    import tests as T
    r = T.t4(); f = r['fit_all']
    out = {'form': 'sd^2 = c0 + c1 x K / (K + W), W = MP + .35 MP last season + .1 MP the season before',
           'K': f['K'], 'c0': f['c0'], 'c1': f['c1'], 'z80': Z80, 'pairs': f['pairs'], 'n': f['n'],
           'saw': 'pARKPM as nba_xpm.pxpm builds it (box-blend offense, board D-ARKPM, aging), error against next season box-blend ARKPM, 250+ MP',
           'test': {'logloss_one_sd': r['before'], 'logloss': r['after'], 't': r['t'], 'k_n': r['k_n'], 'cover80': r['cover80'],
                    'r_sd_abs_err': r['r_sd_abs_err'], 'pass': r['pass']},
           'sd_at': {str(w): round(math.sqrt(f['c0'] + f['c1'] * f['K'] / (f['K'] + w)), 2) for w in (0, 250, 500, 1000, 2000, 3000)}}
    json.dump(out, open(OUT, 'w'), indent=1); print(json.dumps(out, indent=1))


def test():
    d = json.load(open(OUT))
    assert d['K'] > 0 and d['c0'] > 0 and d['c1'] >= 0 and d['test']['pass'] is True, 'interval fit'
    sys.path.insert(0, HERE)
    import nba_xpm as X
    a, b = X.pxpm_sd(100), X.pxpm_sd(3000)
    assert a is not None and 1.0 < b < a < 2.5, (a, b)
    print('nba_pxpm_interval ok', a, b)


if __name__ == '__main__':
    (fit if '--fit' in sys.argv else test)()
