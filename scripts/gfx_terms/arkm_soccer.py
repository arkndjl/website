# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer cards for the soccer terms added on Dec 17 2026 (research/library_adds/arkm_soccer.json).
cards(h) -> {term: card}; every number is read from a fit or season file at build time."""


def proj(h):
    F = h.J('data/soccer_proj_fit.json')
    g1, g3 = F['1y']['grid'], F['3y']['grid']
    e1, e3 = g1[-1], g3[-1]
    f1, f3 = F['1y']['form'], F['3y']['form']
    S = h.seasons('static/data/soccer-war/20*.json', last_complete=False)[-1]
    pl = sorted((p for p in S['players'] if p.get('p3') is not None), key=lambda p: -p['p3'])[:10]
    return {'1Y / 3Y GAR (soccer)': {
        'ab': '1Y / 3Y',
        'stands': 'one-year and three-year projected GAR · soccer',
        'what': 'His projected GAR next season if he plays in the big five, and over the next three seasons with a season out of the big five counted as zero.',
        'use': 'They are the 1Y and 3Y columns on the soccer leaders and overall boards, and they are display only.',
        'f': ['GAR and minutes at full-season pace,', f"two seasons before (GAR and ARKSVAR, K {F['K']:,} min),", f"age against {F['A0']} by position"],
        'test': {'t': 'GAR next season and over three, at the end of a season · RMSE', 'lo': True, 'unit': '',
                 'rows': [['1Y', e1['rmse'][f1], 1], ['1Y, GAR regressed', e1['rmse']['flatFit'], 0], ['1Y, GAR flat', e1['rmse']['flat'], 0],
                          ['3Y', e3['rmse'][f3], 1], ['3Y, GAR regressed', e3['rmse']['flatFit'], 0], ['3Y, GAR flat', e3['rmse']['flat'], 0]],
                 'n': f"one season left out · {e1['seasons'][0]}-{str(e1['seasons'][1])[2:]} · t = {e1[f1]['tVsBase']} and {e3[f3]['tVsBase']}"},
        'viz': {'kind': 'line', 't': '1Y RMSE by share of season played', 'x': 'share of season played', 'y': 'RMSE', 'dots': 1,
                'series': [{'n': '1Y', 'pts': [[g['f'], g['rmse'][f1]] for g in g1]},
                           {'n': 'GAR regressed', 'pts': [[g['f'], g['rmse']['flatFit']] for g in g1]}]},
        'top': {'t': f"highest 3Y · {S['label']}", 'rows': [[p['n'], p.get('pos') or '', p.get('team') or '', p['p3'], f"1Y {p['pj']:.1f}" if p.get('pj') is not None else ''] for p in pl],
                'dec': 1},
        'foot': f"{e1['n']:,} player seasons for 1Y and {e3['n']:,} for 3Y, big five",
    }}


def cards(h):
    return proj(h)
