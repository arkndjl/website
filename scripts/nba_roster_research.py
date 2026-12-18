#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Research: do summer roster moves and rookies reach the NBA game model's projections early in a season?

    python3 scripts/nba_roster_research.py     # writes data/nba_roster_research.json (numpy)

Same walk-forward as the fit (scripts/nba_games_fit.py). Variants of the live model, each judged on all games and on
season openers (games before both teams' 15th), 2015-21 for selection and 2022-26 held out:
    rk       rookies drafted last summer join their team's lineup at their draft slot's rookie ARKPM and minutes
             (a + b ln(pick), fit only on earlier drafts) until they play
    ypk      second- and third-year players shrink toward their slot's value instead of a newcomer's
    rosterE  the two lineups' value difference, fading over each team's first 20 games
    linE     the lineup term, fading the same way (extra weight on tonight's lineup early)
    --newc (data/nba_roster_research_newc.json):
    nwc      players with no NBA line in the two seasons before who weren't drafted last summer at the level such
             newcomers posted in earlier seasons (nba_games.newcomer_level, about -2), not the shrink target
    --scale (data/nba_roster_research_scale.json):
    x1.25    the report part of the lineup (tonight's lineup minus the healthy one) scaled by .89/.71, refit
    --priors (data/nba_roster_research_priors.json):
    rkc      college draftees at slot + final college BPM (scripts/nba_prior_research.py) instead of slot alone
    age      veterans' prior plus the ARKPM aging curve at their age
Kept by the fit's rule: paired t <= -1.5 on 2015-21 and 2022-26 no worse.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nba_games as N
import nba_games_fit as Fit

OUT = os.path.join(N.ROOT, 'data', 'nba_roster_research.json')


def run():
    F = json.load(open(N.FIT))
    games, names = N.load_hist()
    inj = Fit.load_inj()
    P, feats, base = F['P'], F['feats'], F['params']

    def design(params):
        _, data = N.walk(games, names, P, params, inj=inj)
        D = [(g, x) for g, x, _ in data if g.get('fin') and g['S'] >= N.FIRST + 1]
        X = {f: np.array([x[f] for _, x in D], float) for f in D[0][1]}
        y = np.array([g['hs'] - g['as'] for g, _ in D], float)
        S = np.array([g['S'] for g, _ in D])
        line = np.array([g['L'] if g.get('L') is not None else np.nan for g, _ in D])
        return X, y, S, line
    X0, y, S, line = design(base)
    early = X0['gpn'] < 15
    k1 = (S >= N.SCORE_FROM) & (S < N.HOLD_FROM); k2 = S >= N.HOLD_FROM
    ref = Fit.wf(Fit.mat(X0, feats), y, S)
    ok = ~np.isnan(line)

    def score(pr, lab):
        r = {'label': lab}
        for nm, k in (('2015_21', k1), ('2022_26', k2)):
            for sub, kk in (('all', k), ('openers', k & early)):
                e, e0 = np.abs(pr[kk] - y[kk]), np.abs(ref[kk] - y[kk])
                r[f'{sub}{nm}'] = {'n': int(kk.sum()), 'mae': round(float(e.mean()), 4), 'd': round(float(e.mean() - e0.mean()), 4),
                                   't': round(Fit.paired_t(e, e0), 2) if lab != 'live' else None,
                                   'maeLine': round(float(np.abs(line[kk & ok] - y[kk & ok]).mean()), 4)}
        r['kept'] = lab != 'live' and r['all2015_21']['t'] is not None and r['all2015_21']['t'] <= -1.5 and r['all2022_26']['d'] <= 0
        r['keptOpeners'] = lab != 'live' and r['openers2015_21']['t'] is not None and r['openers2015_21']['t'] <= -1.5 and r['openers2022_26']['d'] <= 0
        print(json.dumps(r), flush=True)
        return r
    out = [score(ref, 'live')]
    if '--news' in sys.argv:            # Oct 21, from the injury news study (data/nba_news_fit.json): the model under-prices
        # status news (close moves .89 a lineup point, the model .71), and questionable players weighted by value play 62%
        out.append(score(Fit.wf(Fit.mat(X0, feats + ['linst']), y, S), '+linst (own weight on the report part of the lineup)'))
        X, _, _, _ = design({**base, 'qrate': 0.62})
        out.append(score(Fit.wf(Fit.mat(X, feats), y, S), 'questionable plays .62'))
        out.append(score(Fit.wf(Fit.mat(X, feats + ['linst']), y, S), 'questionable plays .62 +linst'))
        with open(OUT.replace('.json', '_news.json'), 'w') as fh:
            json.dump(out, fh, indent=1)
        return
    if '--scale' in sys.argv:           # Oct 21: the report part of the lineup scaled up by a fixed factor, not fit (the close
        # moves .89 per lineup point, the model .71: x1.25 is the pre-registered test, the rest a sensitivity check). Run
        # Oct 21 against live rs 0; the fit now carries rs .25, so pass the base with rs 0 to rerun it
        for sc in (0.25, 0.5, 1.0, 1.5, 2.0, 3.0):
            X = {**X0, 'lin': X0['lin'] + sc * X0['linst']}
            out.append(score(Fit.wf(Fit.mat(X, feats), y, S), f'report part of the lineup x{1 + sc:g}'))
        with open(OUT.replace('.json', '_scale.json'), 'w') as fh:
            json.dump(out, fh, indent=1)
        return
    if '--fill' in sys.argv:            # Oct 21: injured players' minutes to the bench at its values (live) or to replacement
        X, _, _, _ = design({**base, 'fill': 1})
        out.append(score(Fit.wf(Fit.mat(X, feats), y, S), 'minutes off the report at replacement level'))
        with open(OUT.replace('.json', '_fill.json'), 'w') as fh:
            json.dump(out, fh, indent=1)
        return
    if '--newc' in sys.argv:            # Oct 21: provisional value for newcomers with no NBA line (not last summer's draftees)
        for lab, extra in (('nwc', {'nwc': 1}), ('nwc, shrink to -1.5', {'nwc': 1, 'rook': -1.5}), ('shrink to -1.5', {'rook': -1.5})):
            X, _, _, _ = design({**base, **extra})
            out.append(score(Fit.wf(Fit.mat(X, feats), y, S), lab))
        with open(OUT.replace('.json', '_newc.json'), 'w') as fh:
            json.dump(out, fh, indent=1)
        return
    if '--priors' in sys.argv:          # Oct 21 follow-up: rookies' college BPM, veterans' aging curve
        for lab, extra in (('rkc', {'rkc': 1}), ('age', {'age': 1}), ('rkc+age', {'rkc': 1, 'age': 1})):
            X, _, _, _ = design({**base, **extra})
            out.append(score(Fit.wf(Fit.mat(X, feats), y, S), lab))
        with open(OUT.replace('.json', '_priors.json'), 'w') as fh:
            json.dump(out, fh, indent=1)
        return
    for f in ('rosterE', 'linE'):
        out.append(score(Fit.wf(Fit.mat(X0, feats + [f]), y, S), '+' + f))
    for lab, extra in (('rk', {'rk': 1}), ('rk, rookies 3 games', {'rk': 1, 'rkw': 3.0}), ('rk+ypk', {'rk': 1, 'ypk': 1}), ('ypk', {'ypk': 1})):
        X, _, _, _ = design({**base, **extra})
        out.append(score(Fit.wf(Fit.mat(X, feats), y, S), lab))
        for f in ('rosterE', 'linE'):
            out.append(score(Fit.wf(Fit.mat(X, feats + [f]), y, S), f'{lab} +{f}'))
    with open(OUT, 'w') as fh:
        json.dump(out, fh, indent=1)


if __name__ == '__main__':
    run()
