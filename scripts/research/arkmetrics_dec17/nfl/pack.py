#!/usr/bin/env python3
"""One results file for the glossary, the handoff and the context map: results_rate.json (D1, P1, P2), results_p1_guard.json,
results_st.json (P3) and the fit script's own step for the by-component form (data/nfl_rate_fit.json), with Holm over the four.
    python3 scripts/research/arkmetrics_dec17/nfl/pack.py   -> results.json"""
import json, math, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
J = lambda *p: json.load(open(os.path.join(*p)))  # noqa: E731
r, g, s, fit = J(HERE, 'results_rate.json'), J(HERE, 'results_p1_guard.json'), J(HERE, 'results_st.json'), J(ROOT, 'data', 'nfl_rate_fit.json')
d1, p1, p2, p3 = r['D1'], r['P1'], r['P2'], s['pooled']
pv = lambda t: .5 * (1 + math.erf(t / math.sqrt(2)))  # noqa: E731   one-sided, lower error
tests = {
    'D1': {'what': 'ARKV a 60 snaps over the average regular against rXP/60, qualified players', 'target': 'weeks 1-9 rate x weeks 10+ snaps -> weeks 10+ team margin, held-out R2, 2018-25',
           'before': d1['rxp_q']['heldR2'], 'after': d1['xvr_q']['heldR2'], 't': d1['xvr_q vs rxp_q']['t'], 'better': d1['xvr_q vs rxp_q']['better'], 'of': d1['xvr_q vs rxp_q']['of'],
           'all': {'before': d1['rxp']['heldR2'], 'after': d1['xvr']['heldR2'], 't': d1['xvr vs rxp']['t'], 'better': d1['xvr vs rxp']['better']},
           'avRate': {'qualified': d1['avr_q']['heldR2'], 'all': d1['avr']['heldR2']},
           'yearToYear': {'rxp': r['reliability']['rXP/60']['r'], 'xv60': r['reliability']['ARKV rate']['r'], 'av': r['reliability']['AV rate']['r'], 'n': r['reliability']['rXP/60']['n'],
                          'byGroup': {'rxp': r['reliability']['rXP/60']['byGroup'], 'xv60': r['reliability']['ARKV rate']['byGroup']}}},
    'P1': {'what': 'pXP/60 by component (the shipped form on the AV part and the ARKV part, then .6 / .4)', 'target': "next season's rXP/60, weighted MSE, one target season out, 2016-24",
           'before': p1['base'], 'after': p1['wmse'], 't': p1['t'], 'better': p1['wins'], 'of': p1['of'], 'tQual': p1['tQual'], 'byGroup': p1['byGroup'],
           'guard': {'what': 'predict team, held-out R2, 2018-24 pairs', 'before': g['base']['teamHeldR2'], 'after': g['byComponent']['teamHeldR2'], 't': g['t'], 'better': g['better'], 'of': g['of']},
           'served': {'what': "the fit script's own step on the board's rows (ARKV on the shipped weights), data/nfl_rate_fit.json", 'before': fit['forms']['marcelM']['wmse'],
                      'after': fit['forms']['marcelC']['wmse'], 't': fit['forms']['marcelC']['vs_marcelM']['t'], 'better': fit['forms']['marcelC']['vs_marcelM']['wins'], 'of': 9, 'form': fit['form']}},
    'P2': {'what': 'pXP/60 season weights by group', 'target': "next season's rXP/60, weighted MSE, one target season out, 2016-24", 'before': p2['base'], 'after': p2['wmse'], 't': p2['t'],
           'better': p2['wins'], 'of': p2['of']},
    'P3': {'what': 'kickers and punters: three seasons at 1 / .7 / .5 against the one-season shrink', 'target': "next season's points over expected a play, weighted MSE, 30+ plays, 2016-24",
           'before': p3['wmse']['shrink1'], 'after': p3['wmse']['marcel3'], 'zero': p3['wmse']['zero'], 't': p3['marcel3 vs shrink1']['t'], 'better': p3['marcel3 vs shrink1']['wins'],
           'of': p3['marcel3 vs shrink1']['of'], 'pairs': p3['pairs'],
           'kick': {'zero': s['kinds']['kick']['wmse']['zero'], 'shrink1': s['kinds']['kick']['wmse']['shrink1'], 'marcel3': s['kinds']['kick']['wmse']['marcel3'],
                    'tShrinkVsZero': s['kinds']['kick']['shrink1 vs zero']['t'], 't': s['kinds']['kick']['marcel3 vs shrink1']['t'], 'r': s['kinds']['kick']['r']},
           'punt': {'zero': s['kinds']['punt']['wmse']['zero'], 'shrink1': s['kinds']['punt']['wmse']['shrink1'], 'marcel3': s['kinds']['punt']['wmse']['marcel3'],
                    'tShrinkVsZero': s['kinds']['punt']['shrink1 vs zero']['t'], 't': s['kinds']['punt']['marcel3 vs shrink1']['t'], 'r': s['kinds']['punt']['r']}},
}
ps = sorted((pv(tests[k]['t']), k) for k in tests)
run = 0.0
for i, (p, k) in enumerate(ps):
    run = max(run, min(1.0, p * (len(ps) - i)))
    tests[k]['pHolm'] = round(run, 4)
tests['D1']['result'] = 'pass' if tests['D1']['pHolm'] < .05 and tests['D1']['t'] <= -2 and tests['D1']['better'] >= 6 else 'fail'
tests['P1']['result'] = 'pass' if tests['P1']['pHolm'] < .05 and tests['P1']['t'] <= -2 and tests['P1']['better'] >= 7 and tests['P1']['guard']['after'] >= tests['P1']['guard']['before'] - .005 else 'fail'
tests['P1']['shipped'] = fit['form'] == 'marcelC'
tests['P2']['result'] = 'pass' if tests['P2']['pHolm'] < .05 and tests['P2']['t'] <= -2 and tests['P2']['better'] >= 7 else 'fail'
tests['P3']['result'] = 'pass' if tests['P3']['pHolm'] < .05 and tests['P3']['t'] <= -2 and tests['P3']['better'] >= 6 else 'fail'
json.dump({'asof': '2026-12-17', 'seasons': [2016, 2025], 'tests': tests}, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
print(json.dumps({k: {a: v.get(a) for a in ('before', 'after', 't', 'better', 'of', 'pHolm', 'result')} for k, v in tests.items()}, indent=1))
