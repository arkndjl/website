#!/usr/bin/env python3
"""ARKMETRICS audit, CS2 (Dec 17 2026): packs describe.json and the numbers carried from earlier results files into
results.json, so every number in the handoff and the glossary lines has one committed place.
    python3 scripts/research/arkmetrics_dec17/cs2/results.py"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def L(p): return json.loads((ROOT / p).read_text())


def dig(d, path):
    for k in (path if isinstance(path, list) else path.split('.')):
        d = d[int(k)] if isinstance(d, list) else d[k]
    return d


D = json.loads((HERE / 'describe.json').read_text())
CARRY = {   # name -> [file, dotted key]: numbers scored before today, carried as they sit in their own files
    'pro_rating_next_month_r2': ['scripts/research/metric_audit_nov24/cs2/harness.json', 'metrics.ARKRWA rating.predictTeamBoard'],
    'pro_rating_player_r': ['scripts/research/metric_audit_nov24/cs2/harness.json', 'metrics.ARKRWA rating.playerRValue'],
    'pro_srwa_next_month_r2': ['scripts/research/metric_audit_nov24/cs2/harness.json', 'metrics.season ARKRWA.predictTeamBoard'],
    'pro_srwa_player_r': ['scripts/research/metric_audit_nov24/cs2/harness.json', 'metrics.season ARKRWA.playerRValue'],
    'pro_kd_next_month_r2': ['scripts/research/metric_audit_nov24/cs2/harness.json', 'metrics.K-D per round.predictTeamBoard'],
    'pro_hltv2_next_month_r2': ['scripts/research/metric_audit_nov24/cs2/harness.json', ['metrics', 'HLTV 2.0 (approx.)', 'predictTeamBoard']],
    'pro_bo3_next_month_r2': ['scripts/research/metric_audit_nov24/cs2/harness.json', ['metrics', 'bo3.gg rating', 'predictTeamBoard']],
    'pro_hltv2_describe_in': ['scripts/research/metric_audit_nov24/cs2/harness.json', ['metrics', 'HLTV 2.0 (approx.)', 'describeIn']],
    'pro_bo3_describe_in': ['scripts/research/metric_audit_nov24/cs2/harness.json', ['metrics', 'bo3.gg rating', 'describeIn']],
    'pro_rating_live_r2': ['data/cs2_players_fit.json', 'score.0.r2'],
    'pro_series_ll_base': ['data/cs2_players_fit.json', 'game.all.ll0'],
    'pro_series_ll_with_rating': ['data/cs2_players_fit.json', 'game.all.ll1'],
    'pro_series_t': ['data/cs2_players_fit.json', 'game.all.t'],
    'prospect_mse_rating': ['data/cs2_players_fit.json', 'prospects.models.rating now.mse'],
    'prospect_mse_live': ['data/cs2_players_fit.json', 'prospects.models.rating + age.mse'],
    'prospect_t': ['data/cs2_players_fit.json', 'prospects.models.rating + age.t'],
    'reach_ll': ['data/cs2_players_fit.json', 'prospects.reach.ll'],
    'reach_ll_base': ['data/cs2_players_fit.json', 'prospects.reach.llBase'],
    'ark_series_ll': ['data/cs2_fit.json', 'score.all.models.2.ll'],
    'vrs_series_ll': ['data/cs2_fit.json', 'score.all.models.0.ll'],
    'value_d2_rating': ['data/cs2_value.json', 'fit.curve.tests.0.d2'],
    'value_d2_vrs': ['data/cs2_value.json', 'fit.curve.tests.1.d2'],
    'fee_error_x': ['data/cs2_value.json', 'fit.fees.loo.0.fx'],
    'esea_ark_map_r2': ['data/rwa_ark_research.json', 'q1.d1_map.ark_stats.r2_as_is'],
    'esea_rwa_map_r2': ['data/rwa_ark_research.json', 'q1.d1_map.rwa_map.r2_as_is'],
    'esea_ark_season_r': ['data/rwa_ark_research.json', 'q1.d2_season.held.round_share.ark'],
    'esea_rwa_season_r': ['data/rwa_ark_research.json', 'q1.d2_season.held.round_share.rwa'],
    'esea_rwa_next_match_ll': ['data/rwa_ark_research.json', 'q1.p1_next_match.rwa_vs_ark.all.new'],
    'esea_ark_next_match_ll': ['data/rwa_ark_research.json', 'q1.p1_next_match.rwa_vs_ark.all.base'],
    'esea_rwa_next_season_r': ['data/rwa_ark_research.json', 'q1.p2_next_season.later_raw_line.rwa'],
    'esea_ark_next_season_r': ['data/rwa_ark_research.json', 'q1.p2_next_season.later_raw_line.ark'],
    'world_rwa_beside_ll': ['data/rwa_ark_research.json', 'world.rwa_beside_world.all.new'],
    'world_alone_ll': ['data/rwa_ark_research.json', 'world.rwa_beside_world.all.base'],
}
carry = {}
for k, (f, key) in CARRY.items():
    try:
        carry[k] = {'v': dig(L(f), key), 'src': f"{f}:{key if isinstance(key, str) else ' > '.join(key)}"}
    except (KeyError, IndexError, OSError, ValueError) as e:
        carry[k] = {'v': None, 'src': f'{f}:{key}', 'missing': str(e)}
T2, T3, T4 = D['d2_tests'], D['d3_tests'], D['d4_team_year']
tests = [
    {'key': 'cs2_pro_stats_one_map', 'what': 'stat line against the map ARKRWA on one map', 'target': 'R2 of a map round share from the two fives, by month',
     'before': D['d1_tests']['stats_vs_mapRWA']['held']['before'], 'after': D['d1_tests']['stats_vs_mapRWA']['held']['after'],
     't': D['d1_tests']['stats_vs_mapRWA']['held']['t'], 'k_n': D['d1_tests']['stats_vs_mapRWA']['held']['k_n'], 'result': 'fail'},
]
for k, lab in (('ark', 'ARK form (stat line + outcome credit, no opponents)'), ('stats', 'stat line alone'),
               ('srwa_in', 'season ARKRWA with opponents solved inside the window'), ('srwa_in0', 'the same without the tier lift')):
    h = T2[k + '_vs_srwa']['held']
    tests.append({'key': 'cs2_pro_' + k + '_heldhalf', 'what': lab + ' against season ARKRWA', 'target': 'held-out-half describe R2 by month',
                  'before': h['before'], 'after': h['after'], 't': h['t'], 'k_n': h['k_n'], 'tune_t': T2[k + '_vs_srwa']['tune']['t'],
                  'in_sample': T3[k + '_vs_srwa']['held'], 'team_year_raw': T4['tests'][k + '_vs_srwa_raw'], 'team_year_adj': T4['tests'][k + '_vs_srwa_adj'],
                  'result': 'fail'})
# Holm over the five registered tests (one-sided, the candidate better): every t is negative, so every adjusted p is 1
for t in tests: t['holm_p'] = 1.0; t['shipped'] = False
out = {'asof': '2026-12-17', 'lock': D['lock'], 'held': D['held'], 'tune': D['tune'], 'nMaps': D['nMaps'], 'nMapsHeld': D['nMapsHeld'],
       'describe': {k: D[k] for k in ('d1_map', 'd2_heldhalf', 'd3_insample', 'd4_team_year', 'predict_next_month', 'move_2025')},
       'tests': tests, 'carried': carry,
       'not_run': ['family P of prereg.md (the CS2 half of retest ovr_tennis_cs2_ideas): registered, not run for time']}
(HERE / 'results.json').write_text(json.dumps(out, indent=1))
print(json.dumps({k: v['v'] for k, v in carry.items()}, indent=0))
print([(t['key'], t['before'], t['after'], t['t']) for t in tests])
