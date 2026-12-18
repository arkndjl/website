#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""ARKMETRICS audit, NBA: results.json and handoff.json from the test files and the committed research files
(no number typed here except the ones carried from the Nov 27 context report, which sat only in a project file).
  python3 scripts/research/arkmetrics_dec17/nba/pack.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
ld = lambda p: json.load(open(os.path.join(ROOT, p)))
T, T5 = json.load(open(os.path.join(HERE, 't1_t4.json'))), json.load(open(os.path.join(HERE, 't5.json')))
RES = 'scripts/research/arkmetrics_dec17/nba/results.json'


def dig(p):
    f, k = p.split(':'); d = ld(f)
    for x in k.split('.'): d = d[int(x)] if isinstance(d, list) else d[x]
    return d


# numbers that sat only in /mnt/project-files/metric-context-nov27/nba.md (carried, not rescored here)
CARRIED = {'src': '/mnt/project-files/metric-context-nov27/nba.md (Nov 27 2026), not rescored',
           'depth_grade_pxpm': {'before': 1.3013, 'after': 1.1850, 't': 12.96, 'k_n': '15/15', 'what': 'next-season ARKPM RMSE, 250+ MP, depth / backup grade on pARKPM against the weighted seasons'},
           'award_left_rate_pxpm': {'before': 1.4574, 'after': 1.3967, 't': 7.64, 'k_n': '8/8', 'what': 'rest-of-season ARKPM RMSE, games-left rate on the pARKPM form'},
           'one_year_vs_pxpm': {'y1': 1.1375, 'pxpm': 1.1395, 't': -0.39, 'k_n': '6/14', 'what': 'next-season ARKPM RMSE at 1,000+ minutes, 1Y against pARKPM (a tie)'},
           'proj_on_pxpm_prior': {'f20': [1.2054, 1.1668], 'f75': [1.4282, 1.4271], 'what': 'rest-of-season ARKPM RMSE at 20% and 75% of a season, Proj on the pARKPM prior (failed its every-cut rule)'}}

res = {'harness': T['harness'], 'T1': T['T1'], 'T2': T['T2'], 'T3': T['T3'], 'T4': T['T4'],
       'T5': {k: v for k, v in T5.items() if k != 'by_season'}, 'post_hoc': T['post_hoc'], 'carried': CARRIED,
       'holm': {'family': ['T1', 'T2', 'T3', 'T4', 'T5'],
                'note': 'T4 (t -3.84) and T5 (t 28.69 against Game Score) clear Holm over five; T1 clears on its primary (t -4.03) and fails its team guard; T2 and T3 fail their primaries'},
       'first_run_note': 'T1 was first scored with the luck term divided by 100 by mistake (a unit error in tests.py); the registered grid was rerun after the fix and only that run is reported'}
json.dump(res, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)

v = lambda p: dig(p)
S = 'data/nba_side_research.json'
metrics = [
    {'m': 'ARKPM (rARKPM)', 'g': 'ARKPM', 'kind': 'descriptive', 'unit': 'rate', 'level': 'player', 'test': 'next-season team net R2, nine pairs (same season is 1 by construction)',
     'v': v('data/nba_rxpm_research.json:metrics.rARKPM (team-adjusted).predict'), 'src': 'data/nba_rxpm_research.json:metrics.rARKPM (team-adjusted).predict',
     'public': [{'name': 'BPM', 'v': v('data/nba_rxpm_research.json:metrics.BPM.predict'), 'src': 'data/nba_rxpm_research.json:metrics.BPM.predict'},
                {'name': 'DPM', 'v': v('data/nba_rxpm_research.json:metrics.DPM.predict'), 'src': 'data/nba_rxpm_research.json:metrics.DPM.predict'},
                {'name': 'WS/48', 'v': v(S + ':public.net.WS/48.team'), 'src': S + ':public.net.WS/48.team'}, {'name': 'PER', 'v': v(S + ':public.net.PER.team'), 'src': S + ':public.net.PER.team'}],
     'note': 'scripts/nba_xpm.py build() / team_adj(); half of it is DPM, which databallr builds with a prior, so ARKPM is not strictly season-only (for_noah)'},
    {'m': 'O-ARKPM', 'g': 'O-ARKPM (NBA)', 'kind': 'descriptive', 'unit': 'rate', 'level': 'player', 'test': 'next-season team offense R2, nine pairs', 'v': v(S + ':sides.o.metrics.O-ARKPM.team'),
     'src': S + ':sides.o.metrics.O-ARKPM.team', 'public': [{'name': 'O-BPM', 'v': v(S + ':sides.o.metrics.O-BPM.team'), 'src': S + ':sides.o.metrics.O-BPM.team'},
                                                         {'name': 'O-DPM', 'v': v(S + ':sides.o.metrics.O-DPM.team'), 'src': S + ':sides.o.metrics.O-DPM.team'}],
     'note': 'level with O-DPM (P better .56) and behind its own box blend (.658): the even team adjustment costs offense; T3 here failed'},
    {'m': 'D-ARKPM', 'g': 'D-ARKPM (NBA)', 'kind': 'descriptive', 'unit': 'rate', 'level': 'player', 'test': 'next-season team defense R2, nine pairs', 'v': v(S + ':sides.d.metrics.D-ARKPM.team'),
     'src': S + ':sides.d.metrics.D-ARKPM.team', 'public': [{'name': 'D-BPM', 'v': v(S + ':sides.d.metrics.D-BPM.team'), 'src': S + ':sides.d.metrics.D-BPM.team'},
                                                         {'name': 'D-DPM', 'v': v(S + ':sides.d.metrics.D-DPM.team'), 'src': S + ':sides.d.metrics.D-DPM.team'}], 'note': 'role_d() in nba_xpm.py'},
    {'m': 'VORA', 'g': 'VORA', 'kind': 'descriptive', 'unit': 'count', 'level': 'player', 'test': 'same-season team win% R2 from summed value',
     'v': v('data/nba_vorx_research.json:metrics.rARKPM.same.r2'), 'src': 'data/nba_vorx_research.json:metrics.rARKPM.same.r2',
     'public': [{'name': 'VORA on the box blend', 'v': v('data/nba_vorx_research.json:metrics.ARKPM box blend.same.r2'), 'src': 'data/nba_vorx_research.json:metrics.ARKPM box blend.same.r2'}],
     'note': 'no public wins-over-replacement number (VORP, win shares) on the same test: a gap'},
    {'m': 'pARKPM', 'g': 'pARKPM (predictive ARKPM)', 'kind': 'predictive', 'unit': 'rate', 'level': 'player', 'test': 'next-season player ARKPM RMSE, 250+ MP, fifteen pairs (rebuilt Dec 17)',
     'v': T['harness']['pxpm_rebuilt']['rmse'], 'src': RES + ':harness.pxpm_rebuilt.rmse',
     'public': [{'name': 'ARKPM as played', 'v': T['harness']['rxpm_file']['rmse'], 'src': RES + ':harness.rxpm_file.rmse'},
                {'name': 'BPM', 'v': v('data/nba_pxpm_research.json:base.BPM.player'), 'src': 'data/nba_pxpm_research.json:base.BPM.player'},
                {'name': 'DPM', 'v': v('data/nba_pxpm_research.json:base.DPM.player'), 'src': 'data/nba_pxpm_research.json:base.DPM.player'}],
     'note': 'on team sums pARKPM (.6745) is level with ARKPM (.6768); data/nba_pxpm_research.json is the Nov 24 run and predates the D-ARKPM and no-DPM changes'},
    {'m': 'pARKPM 80% range', 'g': 'pARKPM (predictive ARKPM)', 'kind': 'predictive', 'unit': 'rate', 'level': 'player', 'test': 'log loss of next-season ARKPM against one spread for everyone, leave one pair out',
     'v': v('data/nba_pxpm_interval.json:test.logloss'), 'src': 'data/nba_pxpm_interval.json:test.logloss',
     'public': [{'name': 'one spread', 'v': v('data/nba_pxpm_interval.json:test.logloss_one_sd'), 'src': 'data/nba_pxpm_interval.json:test.logloss_one_sd'}], 'note': 'new Dec 17: sxsd on the season rows, scripts/nba_pxpm_interval.py'},
    {'m': 'OVR', 'g': 'ARK OVR (overall)', 'kind': 'predictive', 'unit': 'grade', 'level': 'player', 'test': 'next-season value r, after the Nov 30 refit',
     'v': v('scripts/research/dxpm_nov30/ovr_refit.json:live.r'), 'src': 'scripts/research/dxpm_nov30/ovr_refit.json:live.r',
     'public': [{'name': 'pARKPM alone', 'v': v('scripts/research/dxpm_nov30/ovr_refit.json:bare.r'), 'src': 'scripts/research/dxpm_nov30/ovr_refit.json:bare.r'}], 'note': 'scripts/ovr.py'},
    {'m': 'team OVR', 'g': 'ARK OVR (overall)', 'kind': 'predictive', 'unit': 'grade', 'level': 'team', 'test': 'next-season team R2, rates weighted by minutes',
     'v': v('research/ovr_research.json:team.nba.mins.r2'), 'src': 'research/ovr_research.json:team.nba.mins.r2', 'public': [], 'note': ''},
    {'m': 'ARKPM (proj) / Proj', 'g': 'ARKPM (proj)', 'kind': 'predictive', 'unit': 'rate', 'level': 'player', 'test': 'cover of the 80% range, veterans',
     'v': v('data/nba_proj_fit.json:vet.cover80'), 'src': 'data/nba_proj_fit.json:vet.cover80', 'public': [], 'note': 'scripts/nba_proj.py; on the pARKPM prior it is better through mid-season and failed its registered rule (Nov 27 lead)'},
    {'m': '1Y / 3Y', 'g': '1Y / 3Y ARKPM', 'kind': 'predictive', 'unit': 'rate', 'level': 'player', 'test': 'next three seasons RMSE, shipped form against the aged projection',
     'v': v('data/nba_proj3y_fit.json:rawCheck.rmse.F4'), 'src': 'data/nba_proj3y_fit.json:rawCheck.rmse.F4',
     'public': [{'name': 'aged projection', 'v': v('data/nba_proj3y_fit.json:rawCheck.rmse.aged'), 'src': 'data/nba_proj3y_fit.json:rawCheck.rmse.aged'}], 'note': ''},
    {'m': 'aARKPM', 'g': 'aARKPM (NBA rookies)', 'kind': 'predictive', 'unit': 'rate', 'level': 'player', 'test': 'rookies, Spearman with next-three-season VORA',
     'v': v('data/nba_rookie_measure_research.json:targets.fv.axpm.all.rho'), 'src': 'data/nba_rookie_measure_research.json:targets.fv.axpm.all.rho',
     'public': [{'name': 'VORA', 'v': v('data/nba_rookie_measure_research.json:targets.fv.vorx.all.rho'), 'src': 'data/nba_rookie_measure_research.json:targets.fv.vorx.all.rho'}], 'note': 'VORA measures a rookie season at least as well; aARKPM and 3Y lead among qualified rookies'},
    {'m': 'Surplus (contract value)', 'g': 'Contract value (surplus)', 'kind': 'predictive', 'unit': 'dollars', 'level': 'player', 'test': 'team surplus against next-season win share, MAE',
     'v': v('research/payroll_efficiency.json:nba.surplus.mae'), 'src': 'research/payroll_efficiency.json:nba.surplus.mae',
     'public': [{'name': 'no surplus term', 'v': v('research/payroll_efficiency.json:nba.maeBase'), 'src': 'research/payroll_efficiency.json:nba.maeBase'}], 'note': ''},
    {'m': 'xAAV', 'g': 'xAAV', 'kind': 'predictive', 'unit': 'dollars', 'level': 'player', 'test': 'held-out miss on signed deals, % of the cap', 'v': v('data/xaav_fit.json:nba.forms.base.maeA'),
     'src': 'data/xaav_fit.json:nba.forms.base.maeA', 'public': [], 'note': 'the base form; the live form is named in data/xaav_fit.json nba.live. No public NBA contract projection on the same test'},
    {'m': 'MD / PAOE', 'g': 'MD / PAOE (matchups)', 'kind': 'descriptive', 'unit': 'rate', 'level': 'player', 'test': 'none on file', 'v': None, 'src': '', 'public': [],
     'note': 'gap: no held-out or year-to-year number on file; the source has one season a year'},
    {'m': 'lineup sNet / on-off', 'g': 'Opponent adjustment (player and lineup rates)', 'kind': 'descriptive', 'unit': 'rate', 'level': 'unit', 'test': 'none of its own on file', 'v': None, 'src': '', 'public': [],
     'note': 'gap: sNet has no glossary term of its own (hover SNET points at an abbreviation group); lineup terms failed as game inputs (data/nba_lineups_research.json)'},
    {'m': 'G League NBA% / xVORA', 'g': 'G League NBA% / 500% / xVORA', 'kind': 'predictive', 'unit': 'odds', 'level': 'player', 'test': 'NBA next season, held-out AUC',
     'v': v('data/gleague_callup_fit.json:tests.0.auc'), 'src': 'data/gleague_callup_fit.json:tests.0.auc',
     'public': [{'name': 'call-up history alone', 'v': v('data/gleague_callup_fit.json:tests.0.auc_hist'), 'src': 'data/gleague_callup_fit.json:tests.0.auc_hist'}], 'note': ''},
    {'m': 'ARK Ranking', 'g': 'ARK Ranking', 'kind': 'predictive', 'unit': 'rate', 'level': 'team', 'test': 'margin MAE on lined games from ranks alone, 2015-26',
     'v': v('data/rank_vs_public_research.json:nba.tables.lined.all.ark.mae'), 'src': 'data/rank_vs_public_research.json:nba.tables.lined.all.ark.mae',
     'public': [{'name': 'SRS', 'v': v('data/rank_vs_public_research.json:nba.tables.lined.all.srs.mae'), 'src': 'data/rank_vs_public_research.json:nba.tables.lined.all.srs.mae'},
                {'name': 'standings', 'v': v('data/rank_vs_public_research.json:nba.tables.lined.all.standings.mae'), 'src': 'data/rank_vs_public_research.json:nba.tables.lined.all.standings.mae'},
                {'name': 'closing line', 'v': v('data/rank_vs_public_research.json:nba.tables.lined.all.close.mae'), 'src': 'data/rank_vs_public_research.json:nba.tables.lined.all.close.mae'}],
     'note': 'trails the close, as every public rating does'},
    {'m': 'gARKPM-b (working label, one game)', 'g': '', 'kind': 'descriptive', 'unit': 'rate', 'level': 'player', 'test': 'r between the mean single-game value and season ARKPM, 500+ MP, eight seasons',
     'v': T5['mean_r']['gxpmb'], 'src': RES + ':T5.mean_r.gxpmb', 'public': [{'name': 'Game Score a 48', 'v': T5['mean_r']['gs'], 'src': RES + ':T5.mean_r.gs'},
                                                                           {'name': 'plus-minus a 48', 'v': T5['mean_r']['pm'], 'src': RES + ':T5.mean_r.pm'}],
     'note': 'not on the site (no page shows game lines); odd / even reliability at 20 games .708 against .828 for Game Score'}]

contexts = [
    {'id': 'season_total', 'pick': 'VORA', 'g': 'VORA', 'also': ['ARKPM'], 'test': 'same-season team win% R2 from summed value', 'v': v('data/nba_vorx_research.json:metrics.rARKPM.same.r2'),
     'src': 'data/nba_vorx_research.json:metrics.rARKPM.same.r2', 'where': ['nba#leaders (any-minutes view)', 'nba#rookies', 'nba#conviction-awards', 'nba#ARKLIST']},
    {'id': 'season_rate', 'pick': 'ARKPM', 'g': 'ARKPM', 'also': ['O-ARKPM', 'D-ARKPM'], 'test': 'next-season team net R2 against BPM .644 and DPM .623 (same season is 1 by construction)',
     'v': v('data/nba_rxpm_research.json:metrics.rARKPM (team-adjusted).predict'), 'src': 'data/nba_rxpm_research.json:metrics.rARKPM (team-adjusted).predict', 'where': ['nba#leaders (qualified view)', 'nba#charts']},
    {'id': 'side_off', 'pick': 'O-ARKPM', 'g': 'O-ARKPM (NBA)', 'also': [], 'test': 'next-season team offense R2; level with O-DPM (.643), ahead of O-BPM (.617), behind its own box blend (.658)',
     'v': v(S + ':sides.o.metrics.O-ARKPM.team'), 'src': S + ':sides.o.metrics.O-ARKPM.team', 'where': ['nba#leaders']},
    {'id': 'side_def', 'pick': 'D-ARKPM', 'g': 'D-ARKPM (NBA)', 'also': ['MD / PAOE'], 'test': 'next-season team defense R2 against D-DPM .396 and D-BPM .377',
     'v': v(S + ':sides.d.metrics.D-ARKPM.team'), 'src': S + ':sides.d.metrics.D-ARKPM.team', 'where': ['nba#leaders', 'nba#matchups']},
    {'id': 'single_game', 'pick': 'gARKPM-b (working label; not on the site yet)', 'g': '', 'also': ['Game Score'], 'test': 'r between the mean single-game value and season ARKPM (Game Score .853, plus-minus .629)',
     'v': T5['mean_r']['gxpmb'], 'src': RES + ':T5.mean_r.gxpmb', 'where': []},
    {'id': 'career', 'pick': 'VORA (era-adjusted ARKSV / ARKSVAR on the all-time lists)', 'g': 'VORA', 'also': ['ARKPM'], 'test': 'same-season team win% R2', 'v': v('data/nba_vorx_research.json:metrics.rARKPM.same.r2'),
     'src': 'data/nba_vorx_research.json:metrics.rARKPM.same.r2', 'where': ['nba#peak-seasons', 'nba#careers']},
    {'id': 'rookies_now', 'pick': 'VORA', 'g': 'VORA', 'also': ['ARKPM (qualified view)'], 'test': 'rookies 2010-23, Spearman with next-three-season VORA (ARKPM as played .330)',
     'v': v('data/nba_rookie_measure_research.json:targets.fv.vorx.all.rho'), 'src': 'data/nba_rookie_measure_research.json:targets.fv.vorx.all.rho', 'where': ['nba#rookies']},
    {'id': 'next_game', 'pick': 'Proj (ARKPM (proj)) on the boards; the game model keeps its own two-season value + ARC', 'g': 'ARKPM (proj)', 'also': ['pARKPM'],
     'test': 'cover of the 80% range; pARKPM as the game-model value failed Nov 27 (t 1.66 / -0.71)', 'v': v('data/nba_proj_fit.json:vet.cover80'), 'src': 'data/nba_proj_fit.json:vet.cover80', 'where': ['nba#leaders (Proj column)', 'nba#projections', 'nba#games']},
    {'id': 'next_season', 'pick': 'pARKPM', 'g': 'pARKPM (predictive ARKPM)', 'also': ['1Y', 'OVR'], 'test': 'next-season player ARKPM RMSE (ARKPM as played 1.457); on team sums pARKPM .6745 is level with ARKPM .6768',
     'v': T['harness']['pxpm_rebuilt']['rmse'], 'src': RES + ':harness.pxpm_rebuilt.rmse', 'where': ['nba#leaders (pARKPM view)', 'nba#next-up', 'nba#depth-chart']},
    {'id': 'multi_year', 'pick': '3Y', 'g': '1Y / 3Y ARKPM', 'also': ['xAAV', 'Surplus'], 'test': 'next three seasons RMSE against the aged projection 1.195', 'v': v('data/nba_proj3y_fit.json:rawCheck.rmse.F4'),
     'src': 'data/nba_proj3y_fit.json:rawCheck.rmse.F4', 'where': ['nba#leaders (3Y)', 'nba#team-builder', 'nba#contract-value']},
    {'id': 'overall', 'pick': 'OVR', 'g': 'ARK OVR (overall)', 'also': ['pARKPM'], 'test': 'next-season value r (pARKPM alone .801)', 'v': v('scripts/research/dxpm_nov30/ovr_refit.json:live.r'),
     'src': 'scripts/research/dxpm_nov30/ovr_refit.json:live.r', 'where': ['nba#overall', 'player cards in a predictive context']},
    {'id': 'prospect', 'q': 'which rookie will be good (the NBA page has no FV; draft FV is the college board)', 'pick': '3Y (rookie projection)', 'g': '1Y / 3Y ARKPM', 'also': ['aARKPM'],
     'test': 'qualified rookies, Spearman with next-three-season VORA (VORA .604, aARKPM .630)', 'v': v('data/nba_rookie_measure_research.json:targets.fv.r3.qual.rho'),
     'src': 'data/nba_rookie_measure_research.json:targets.fv.r3.qual.rho', 'where': ['nba#rookies (3Y, aARKPM columns)']},
    {'id': 'depth', 'pick': 'pARKPM', 'g': 'Backup watch / xGap', 'also': ['xGap', 'OVR'], 'test': 'next-season ARKPM RMSE, grade on pARKPM against weighted seasons 1.301 (carried from Nov 27)',
     'v': CARRIED['depth_grade_pxpm']['after'], 'src': RES + ':carried.depth_grade_pxpm.after', 'where': ['nba#depth-chart', 'nba#backup-watch']},
    {'id': 'award_odds', 'pick': 'voter models on VORA / ARKPM / D-ARKPM, games left on the pARKPM form', 'g': 'Award odds', 'also': [], 'test': 'rest-of-season ARKPM RMSE of the games-left rate against the Nov 4 shrink 1.457 (carried from Nov 27)',
     'v': CARRIED['award_left_rate_pxpm']['after'], 'src': RES + ':carried.award_left_rate_pxpm.after', 'where': ['nba#predictive-awards']},
    {'id': 'market_value', 'pick': 'Surplus (and xAAV)', 'g': 'Contract value (surplus)', 'also': ['xAAV'], 'test': 'team surplus against next-season win share, MAE (no surplus term .0926)',
     'v': v('research/payroll_efficiency.json:nba.surplus.mae'), 'src': 'research/payroll_efficiency.json:nba.surplus.mae', 'where': ['nba#contract-value', 'nba#payrolls', 'nba#free-agents']},
    {'id': 'team_resume', 'pick': 'record and net rating (Rec, Off, Def on the ARK Ranking table; standings)', 'g': 'NBA rating', 'also': ['team VORA'],
     'test': 'no fitted metric: summed VORA reproduces win% at R2 .938; by rank, standings price the next game at 10.737 and SRS at 10.674, behind the ARK Ranking',
     'v': v('data/rank_vs_public_research.json:nba.tables.lined.all.standings.mae'), 'src': 'data/rank_vs_public_research.json:nba.tables.lined.all.standings.mae', 'where': ['standings#nba', 'nba#ARK-Ranking (Rec)']},
    {'id': 'team_units', 'pick': 'Adj offense / defense rating (opponent-adjusted, shrunk within the season)', 'g': 'Opponent adjustment (player and lineup rates)', 'also': ['Rtg'],
     'test': 'split-half r of the adjusted rating, offense', 'v': v('data/units_nba.json:k.rtg.ro'), 'src': 'data/units_nba.json:k.rtg.ro', 'where': ['nba#offense', 'nba#defense']},
    {'id': 'team_strength', 'pick': 'ARK Ranking', 'g': 'ARK Ranking', 'also': ['team OVR'], 'test': 'margin MAE on lined games from ranks alone (SRS 10.674, the close 10.093)',
     'v': v('data/rank_vs_public_research.json:nba.tables.lined.all.ark.mae'), 'src': 'data/rank_vs_public_research.json:nba.tables.lined.all.ark.mae', 'where': ['nba#ARK-Ranking', 'nba#games']},
    {'id': 'team_season', 'pick': 'season odds (the game model simulated)', 'g': 'Season odds', 'also': [], 'test': 'playoff series log loss after the Nov 13 term (.607 before)',
     'v': v('data/nba_sim_research.json:S2.llNew'), 'src': 'data/nba_sim_research.json:S2.llNew', 'where': ['nba#season-odds', 'nba#bracket']},
    {'id': 'team_future', 'pick': 'team OVR and value under contract', 'g': 'ARK OVR (overall)', 'also': ['team builder verdict'], 'test': 'next-season team R2 from rates weighted by minutes',
     'v': v('research/ovr_research.json:team.nba.mins.r2'), 'src': 'research/ovr_research.json:team.nba.mins.r2', 'where': ['nba#team-OVR', 'nba#team-builder']}]

B = lambda tab, ctx, sort, lead, verdict, f, note='': {'page': 'arkboard-nba', 'tab': tab, 'ctx': ctx, 'sort': sort, 'lead': lead, 'verdict': verdict, 'file': f, 'note': note}
boards = [
    B('VORA/ARKPM leaders', 'D', 'ARKPM on the qualified default, VORA under 1,000 MP', 'the ranked number (VORA or ARKPM), then ARKPM, O-ARKPM, D-ARKPM, pARKPM, Proj, 3Y, OVR', 'fixed', 'layouts/shortcodes/nbaxpm.html:181',
      'sort and lead were right; pARKPM now carries its 80% range under it'),
    B('matchups', 'D', 'MD', 'MD, Allowed, PAOE, OVR', 'open', 'layouts/shortcodes/nbamatchups.html:11', 'ranked by assignment difficulty by design; PAOE (the performance number) has no reliability on file, so no case to lead with it'),
    B('overall', 'P', 'OVR', 'OVR, then pARKPM and the OVR inputs', 'ok', 'layouts/shortcodes/ovr.html:1'),
    B('projections', 'P', 'P50 VORA', 'percentile projections', 'ok', 'layouts/shortcodes/pctl.html:49'),
    B('rookies', 'D', 'VORA (ARKPM on the qualified view)', 'VORA, ARKPM, then pARKPM, 3Y, aARKPM, Proj', 'ok', 'static/data/rookies/nba.json:key', 'key vorx, qkey xpm (scripts/rookies.py)'),
    B('next up', 'P', 'EDGE', 'EDGE, BO%, signals, usage, MPG, ARKPM, pARKPM, CEIL', 'ok', 'static/data/next-up/nba-tab.json:key'),
    B('G League', 'P', 'the view (NBA%)', 'NBA%, REG%, xVORA, xARKPM, OVR after the box line', 'ok', 'layouts/shortcodes/gleague.html:96'),
    B('predictive awards', 'P', 'P(win)', 'P(win), Mkt, OVR', 'ok', 'layouts/shortcodes/awards.html:1'),
    B('conviction awards', 'D', 'the award score on this season', 'score, no OVR', 'ok', 'layouts/shortcodes/awards.html:1'),
    B('charts', 'D', 'career ARKPM with pARKPM dashed; scatter age x ARKPM', 'ARKPM', 'fixed', 'scripts/charts_build.py:97', 'the ARKPM line read "expected plus-minus"; it is ARK Plus-Minus (file refreshes on the next charts run)'),
    B('ARKLIST', 'D', 'ARKPM as played', 'ARKPM', 'ok', 'layouts/shortcodes/arklist.html:1'),
    B('depth chart', 'P', 'depth order', 'pARKPM grade', 'ok', 'layouts/shortcodes/depthchart.html:1', 'grade = pARKPM since Nov 27'),
    B('backup watch', 'P', 'xGap', 'xGap, pARKPM grades, OVR, St OVR', 'ok', 'layouts/shortcodes/backupwatch.html:1'),
    B('lineups', 'D', 'minutes', 'MIN, then sNet (the key column)', 'ok', 'layouts/shortcodes/nbalineups.html:76', 'a team view by minutes; the ranked view is lineup leaders'),
    B('on/off', 'D', 'shrunk on-off', 'sOn-Off', 'ok', 'layouts/shortcodes/nbalineups.html:76'),
    B('lineup leaders', 'D', 'sNet', 'sNet', 'ok', 'layouts/shortcodes/lineupleaders.html:63'),
    B('transactions', 'D', 'date', 'date', 'ok', 'layouts/shortcodes/transactions.html:1'),
    B('games / game table', 'P', 'tip time', 'model line and win chance', 'ok', 'layouts/shortcodes/nbagames.html:1'),
    B('ARK Ranking', 'P', 'Rating', 'Rating, Inj, Full, then Rec, Off, Def', 'ok', 'layouts/shortcodes/nbapower.html:1'),
    B('team OVR', 'P', 'OVR', 'OVR', 'ok', 'layouts/shortcodes/ovrteams.html:1'),
    B('season odds / bracket', 'P', 'title odds', 'xW, playoff, title', 'ok', 'layouts/shortcodes/nbasim.html:1'),
    B('units (offense, defense)', 'D', 'Adj rating', 'G, Adj, Rtg', 'ok', 'layouts/shortcodes/teamunits.html:48'),
    B('team builder', 'P', 'verdict order', 'verdict, vs Repl, xAAV, OVR', 'ok', 'layouts/shortcodes/probuilder.html:1'),
    B('payrolls / cap space / contracts / free agents', 'P', 'Eff+ (teams), the deal (contracts)', 'Eff+, Surplus', 'ok', 'layouts/shortcodes/payrolls.html:1'),
    B('contract value', 'P', 'Contract (surplus over the deal)', 'Contract, Surplus, xAAV, Proj, VORA, OVR', 'ok', 'layouts/shortcodes/nbasurplus.html:92'),
    B('all-time players (peak seasons, careers)', 'D', 'era-adjusted season value', 'ARKSV / ARKSVAR, then the unadjusted number', 'ok', 'layouts/shortcodes/alltime.html:1'),
    B('all-time (teams, offenses, defenses, coaches)', 'D', 'Rtg+', 'Rtg+, Off+, Def+', 'ok', 'layouts/shortcodes/alltime.html:1')]
gfx = [
    {'builder': 'build (table GFX)', 'mode': 'table', 'ctx': 'follows the tab', 'lead': 'the view key after the player (gfxCols set in nbaxpm.html, ovr.html, rookies.html)', 'verdict': 'ok', 'note': 'the new range under pARKPM is dropped from the table card with the other sub-lines (.nbaxpm__od)'},
    {'builder': 'player card (pcTiles block, gfx.js about line 2054)', 'mode': 'player', 'ctx': 'D or P by tab and sort', 'lead': 'VORA first on a descriptive card; after the lead tiles on a predictive one', 'verdict': 'fixed',
     'note': 'VORA was put first on every NBA card, ahead of BO%, NBA% or the pARKPM grade on next up, G League, depth and projections'},
    {'builder': 'pcOvr / teamOvr', 'mode': 'player, team', 'ctx': 'P', 'lead': 'OVR tile only in a predictive context', 'verdict': 'ok', 'note': ''},
    {'builder': 'buildChart', 'mode': 'chart', 'ctx': 'D', 'lead': 'ARKPM, pARKPM dashed', 'verdict': 'ok', 'note': 'label fixed in charts_build.py'},
    {'builder': 'buildProBuilder / buildProWindow / buildProDepth', 'mode': 'pro-builder', 'ctx': 'P', 'lead': 'verdict, OVR', 'verdict': 'ok', 'note': ''},
    {'builder': 'buildPayroll', 'mode': 'payroll', 'ctx': 'P', 'lead': 'payroll, Eff+ and Surplus', 'verdict': 'ok', 'note': ''},
    {'builder': 'buildExplain / buildWide (glossary cards)', 'mode': 'term', 'ctx': '', 'lead': '', 'verdict': 'open', 'note': 'the pARKPM card needs glossary_gfx.py rerun to pick up the new lines; no new card module added'}]

tests = [
    {'key': 'pxpm_3p_luck', 'what': 'pARKPM with three-point luck out of the offensive read', 'target': 'next-season player ARKPM RMSE (guard: team net R2)', 'split': 'leave one season pair out, 15 pairs',
     'before': T['T1']['before'], 'after': T['T1']['after'], 't': T['T1']['t'], 'k_n': T['T1']['k_n'], 'result': 'fail', 'shipped': False,
     'note': f"primary passes, team guard fails ({T['T1']['guard_team'][0]} to {T['T1']['guard_team'][1]}, limit .003)"},
    {'key': 'pxpm_opp3_luck', 'what': "pARKPM's defensive read with the opponents' three-point luck out of the team anchor", 'target': 'next-season team defense R2', 'split': 'leave one pair out, 9 pairs',
     'before': T['T2']['before'], 'after': T['T2']['after'], 't': T['T2']['t'], 'k_n': T['T2']['k_n'], 'result': 'fail', 'shipped': False,
     'note': 'post hoc the player RMSE moved 1.2105 to 1.2045 (t -2.90, 13/15), team net level'},
    {'key': 'oxpm_usage_adj', 'what': "O-ARKPM's team adjustment handed out by usage", 'target': 'next-season team offense R2', 'split': 'leave one pair out, 9 pairs',
     'before': T['T3']['before'], 'after': T['T3']['after'], 't': T['T3']['t'], 'k_n': T['T3']['k_n'], 'result': 'fail', 'shipped': False,
     'note': 'the unadjusted blend reads .658 (t 1.14 against the live number, 4/9)'},
    {'key': 'pxpm_interval', 'what': 'pARKPM spread by sample against one spread', 'target': 'Gaussian log loss of next-season ARKPM, 80% cover by band', 'split': 'leave one pair out, 15 pairs',
     'before': T['T4']['before'], 'after': T['T4']['after'], 't': T['T4']['t'], 'k_n': T['T4']['k_n'], 'result': 'pass', 'shipped': True, 'note': 'cover .80 / .80 / .82 by band; one spread .73 / .80 / .84'},
    {'key': 'nba_single_game', 'what': 'a single-game number: ridge box value anchored to the game margin', 'target': 'r between mean game value and season ARKPM, against Game Score and plus-minus', 'split': 'weights walk forward, 8 seasons',
     'before': T5['mean_r']['gs'], 'after': T5['mean_r']['gxpmb'], 't': T5['t']['gxpmb_vs_gs'], 'k_n': T5['k_n']['gxpmb_vs_gs'], 'result': 'pass', 'shipped': False, 'note': 'no page shows game lines; a lead for a box score column'}]

RT = lambda key, t, was, gate, hint: {'key': key, 't': t, 'was': was, 'gate': gate, 'run_hint': hint, 'sp': ['NBA'], 'ar': 'metrics', 'kind': 'retest', 'how': 'hand',
                                     'after': 'nba:champ:2027', 'lag': 30, 'est': 1, 'trigger': '2026-27 finished'}
retests = [
    RT('pxpm_3p_luck', 'NBA pARKPM: three-point luck out of the offensive read',
       f"Dec 17: next-season player RMSE {T['T1']['before']} to {T['T1']['after']} (t {T['T1']['t']}, {T['T1']['k_n']}) at the picked lam .5, k 150, but team net R2 {T['T1']['guard_team'][0]} to {T['T1']['guard_team'][1]}, past the .003 guard; at lam .25 both held (post hoc)",
       'frozen at lam .25, k 300: player RMSE t <= -2 with the 2026-27 to 2027-28 pair in and team net R2 not lower by more than .003', 'python3 scripts/research/arkmetrics_dec17/nba/tests.py /mnt/project-files T1'),
    RT('pxpm_opp3_luck', "NBA pARKPM: the opponents' three-point luck out of the defensive read",
       f"Dec 17: the registered primary failed (next-season team defense R2 {T['T2']['before']} to {T['T2']['after']}, t {T['T2']['t']}); read after the fact the player RMSE went 1.2105 to 1.2045 (t -2.90, 13 of 15 pairs) with team net level",
       'player RMSE as the primary this time, lam picked leaving a pair out: t <= -2 with 2026-27 in, team defense and net R2 not lower', 'python3 scripts/research/arkmetrics_dec17/nba/tests.py /mnt/project-files posthoc'),
    RT('oxpm_usage_adj', "NBA O-ARKPM: the team adjustment handed out by usage, or part of it kept",
       f"Dec 17: by usage next-season team offense R2 {T['T3']['before']} to {T['T3']['after']} (t {T['T3']['t']}, {T['T3']['k_n']}); the blend with no adjustment reads {T['T3']['share']['0']['teamO']} (t {T['T3']['share']['0']['t_vs_live']}, {T['T3']['share']['0']['k_n']})",
       'next-season team offense R2 above the live O-ARKPM, t >= 2 and 6 of the pairs, with 2026-27 in', 'python3 scripts/research/arkmetrics_dec17/nba/tests.py /mnt/project-files T3'),
    {**RT('nba_single_game', 'NBA single-game number (a ridge box value anchored to the game margin) as a box score column',
          f"Dec 17: its season mean tracks season ARKPM at r {T5['mean_r']['gxpmb']} against {T5['mean_r']['gs']} for Game Score and {T5['mean_r']['pm']} for plus-minus (8 of 8 seasons); odd / even reliability at 20 games {T5['split20']['gxpmb']} against {T5['split20']['gs']}; not built into a page",
          'ships with the first page that shows NBA game lines; the anchor weight is tested then (a part anchor may keep more of the reliability)', 'python3 scripts/research/arkmetrics_dec17/nba/t5_game.py /mnt/project-files'),
     'kind': 'deferred', 'trigger': 'a page that shows NBA player game lines (box scores) is built', 'after': None, 'lag': None}]
for r in retests:
    for k in [k for k, x in r.items() if x is None]: r.pop(k)

handoff = {
    'sport': 'NBA', 'metrics': metrics, 'contexts': contexts, 'boards': boards, 'gfx': gfx, 'tests': tests, 'retests': retests,
    'terms': {'pARKPM': {'append_d': " The board shows an 80% range for next season under it."},
              'SNET': {'note': 'no glossary term of its own; points at the abbreviation group bk'}},
    'bysport_links': [],
    'claude_md': [
        "- pARKPM range (Dec 17): `sxsd` on every ARKPM season row = the sd of next season's ARKPM around pARKPM, sd^2 = c0 + c1 x K / (K + W), W = pARKPM's weighted minutes (`pxpm_sd()` in nba_xpm.py, fit by hand in `scripts/nba_pxpm_interval.py --fit` -> `data/nba_pxpm_interval.json`; held out log loss 1.663 to 1.658, t -3.84, 14 of 15 pairs, 80% cover .80 / .80 / .82 by band where one spread gave .73 / .80 / .84). The board draws the 80% range under pARKPM. `--test` belongs in the build gate.",
        "- NBA audit of Dec 17 (`scripts/research/arkmetrics_dec17/nba/`, `prereg.md` first): three-point luck out of pARKPM's offense passed on players (1.2105 to 1.2031, t -4.03) and failed its team guard; the opponents' three-point luck out of pD-ARKPM failed its team primary (player RMSE t -2.90 after the fact); O-ARKPM's adjustment by usage failed (retests `pxpm_3p_luck`, `pxpm_opp3_luck`, `oxpm_usage_adj`). A single-game value (ridge box value anchored to the margin) tracks season ARKPM at r .953 against .853 for Game Score and waits on a page with game lines (`nba_single_game`).",
        "- NBA player cards: VORA leads a descriptive card and sits after the lead tiles on a predictive one (gfx.js, the NBA block of the player card)."],
    'rules_md': ["NBA contexts (Dec 17): season value VORA, season rate ARKPM (O-ARKPM / D-ARKPM by side), next season pARKPM with its 80% range, three seasons 3Y, overall OVR, tonight the game model's own value, dollars Surplus / xAAV, team strength the ARK Ranking, team so far record and the adjusted unit ratings."],
    'arklog': ['ARKLOG: part shipped · log loss 1.663 to 1.658 · t = -3.84'],
    'outline': [
        "I added an 80% range under pARKPM on the NBA board. The spread around next season's ARKPM is 1.50 points for a player with 250 weighted minutes behind his number and 1.20 at 3,000, and held out it beat one spread for everyone (log loss 1.663 to 1.658, t = -3.84, 14 of 15 season pairs). One spread covered only 73% of the low-minute players inside its 80% range, and the new one covers 80%.",
        "I tried taking three-point luck out of pARKPM twice. On a player's own shooting the player error fell from 1.2105 to 1.2031 (t = -4.03), but the team test went from .6745 to .6712, which was past the guard I had set, so it did not ship. On the opponents' shooting, the team defense test I registered did not move (.4683 to .4687), although the player error fell to 1.2045 when I looked afterwards, so that one is registered to be tested again on the player error.",
        "O-ARKPM still trails its own box blend on next season's team offense (.645 against .658), and handing the team adjustment out by usage made it slightly worse (.6454 to .6447).",
        "A single-game version of ARKPM, a box score value moved so that a team's five add up to the game's margin, tracks a player's season ARKPM at r = .953, compared to .853 for Game Score and .629 for plus-minus, though it is less repeatable from game to game (.708 against .828 over 20 games). The site has no NBA box score page yet, so it is not shown anywhere.",
        "On NBA player cards, VORA had been the first tile on every card, including the predictive ones. It now leads only the descriptive cards."],
    'analogues': [
        {'test': 'pARKPM interval by sample (T4)', 'sports': ['CBB', 'NHL', 'NFL', 'soccer'], 'how': 'the spread of next season around pARKPM (CBB), pWAR a 60, pXP/60 and p/90 as c0 + c1 K / (K + weighted sample), scored on log loss against one spread and on 80% cover by sample band'},
        {'test': 'shooting luck out of the predictive read (T1, T2)', 'sports': ['CBB', 'NHL', 'soccer'], 'how': 'CBB pARKPM with three-point and opponent three-point luck out; NHL pWAR with on-ice shooting and save percentage regressed (PDO); soccer p/90 with finishing over xG regressed. Register the player error and a team guard, and expect the two to pull apart'},
        {'test': 'team adjustment by usage (T3)', 'sports': ['CBB'], 'how': 'CBB rARKPM hands its team adjustment out evenly; the same usage arm and the no-adjustment arm on next-season team offense'},
        {'test': 'single-game value anchored to the margin (T5)', 'sports': ['CBB', 'NHL', 'soccer'], 'how': 'CBB has GBPM; NHL and soccer need player-game xG. Score a game value by how its season mean tracks the season pick and by odd / even reliability, against the naive box number'}],
    'rerun': [
        'python3 scripts/nba_xpm.py --current   (nba-xpm.yml does it): adds sxsd to static/data/nba-xpm/2027.json, which this branch left untouched to keep the merge clean',
        'python3 scripts/charts_build.py nba   (process-refresh.yml does it daily): picks up the corrected ARKPM label',
        'python3 scripts/library_glossary.py && python3 scripts/library_build.py && python3 scripts/glossary_gfx.py: research/library_adds/arkm_nba.json appends two lines to "pARKPM (predictive ARKPM)"',
        'add to scripts/check_build.py: python3 scripts/nba_pxpm_interval.py --test',
        'python3 scripts/nba_pxpm_interval.py --fit /mnt/project-files   by hand after each season (needs the project files player table)',
        'scripts/charts_build.py:239 (CBB) carries the same "expected plus-minus" label for ARKPM; left for the CBB owner'],
    'for_noah': [
        'Name for the single-game number: working label gARKPM (game ARKPM). It would be the lead column of an NBA box score page if one is built.',
        'Label for the pARKPM range: the board shows it as a second line under pARKPM with no label of its own, as Proj does.',
        "ARKPM is half DPM, and databallr builds DPM with a prior from earlier seasons, so ARKPM is not strictly a season-only number. BPM alone is season-only and trails ARKPM on every test on file. Keep ARKPM as the descriptive pick, or show BPM-only as the strict season number: your call.",
        'pARKPM three-point luck at a quarter weight held both the player and the team number after the fact (1.2105 to about 1.204, team .6745 to .673). It is registered as a retest, not shipped.',
        'matchups ranks by MD (assignment difficulty). PAOE is the performance number and has no reliability test on file, since the source posts one season a year.',
        'Proj on the pARKPM prior (Nov 27 lead) is still open: better through mid-season, a tie late.']}
json.dump(handoff, open(os.path.join(HERE, 'handoff.json'), 'w'), indent=1)
print('results.json, handoff.json written;', len(metrics), 'metrics,', len(contexts), 'contexts,', len(boards), 'boards')
