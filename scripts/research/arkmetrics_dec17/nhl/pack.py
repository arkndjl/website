#!/usr/bin/env python3
"""results.json for the NHL ARKMETRICS audit: player.json (score.py) and team.json (team.py) in one file, flat keys the
glossary and the handoff point at. Nothing is typed here; every number is read from the two files.
    python3 scripts/research/arkmetrics_dec17/nhl/pack.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, 'player.json'))); T = json.load(open(os.path.join(HERE, 'team.json')))
B, N, MW, GS = 'pWAR (board, LOSO coefficients)', 'pWAR (new form, LOSO coefficients)', 'Marcel WAR', 'MoneyPuck game score a 60'
sk = P['R1']['skaters']
out = {
    'asof': P['asof'], 'seasons': P['seasons'], 'target': P['target'],
    'player': {g: {k: v for k, v in P['R1'][g].items()} for g in P['R1']},
    'team': T['R2'], 'teamGuard': T['guard'], 'boardVsRaw': T['boardVsRaw'], 'boardVsMarcel': T['boardVsMarcel'], 'sides': T['R3'],
    'candidates': {g: P['groups'][g]['cands'] for g in 'FDG'}, 'stack': {g: {'steps': P['groups'][g]['steps'], 'stack': P['groups'][g]['stack'], 'final': P['groups'][g]['final']} for g in 'FD'},
    'holm': P['holm'],
    # the numbers the glossary and the Applying ARKMETRICS page read
    'key': {
        'skaterR': {'pwar': sk[N]['r'], 'pwarBefore': sk[B]['r'], 'marcel': sk[MW]['r'], 'gameScore': sk[GS]['r'], 'war': sk['WAR a 60']['r'],
                    'points': sk['points a 60']['r'], 'raw': sk['pWAR raw (pw0)']['r'], 'n': sk[N]['n']},
        'goalieR': {'pwar': P['R1']['G'][B]['r'], 'marcel': P['R1']['G'][MW]['r'], 'war': P['R1']['G']['WAR a 60']['r'], 'n': P['R1']['G']['n']},
        'teamR2': {'pwar': T['R2'][N]['predictTeam'], 'pwarBefore': T['R2'][B]['predictTeam'], 'rawHpm': T['R2']['pWAR raw ARKHPM (nested weights)']['predictTeam'],
                   'marcel': T['R2'][MW]['predictTeam'], 'gameScore': T['R2'][GS]['predictTeam'], 'war': T['R2']['WAR (descriptive)']['predictTeam'],
                   't': T['guard']['t'], 'pairsBetter': T['guard']['pairsBetter'], 'pairs': T['guard']['pairs'], 'teamSeasons': T['R2'][N]['teamSeasons']},
        'shotShareF': {k: P['groups']['F']['cands']['S2 shot share'][k] for k in ('t', 'split_t', 'won', 'seasons', 'wmse', 'base_wmse', 'r')},
        'gameScoreD': {k: P['groups']['D']['cands']['S1 game score'][k] for k in ('t', 'split_t', 'won', 'seasons', 'wmse', 'base_wmse', 'r')},
        'sideOff': T['R3']['offense (go) against goals for a game']['describeHeld'],
        'sideDef': T['R3']['defense (gd, goalies in it) against goals against a game']['describeHeld'],
    }}
json.dump(out, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
print(json.dumps(out['key'], indent=1))
