# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Explainer card for the CFB term added on Dec 17 2026 (research/library_adds/arkm_cfb.json).
cards(h) -> {term: card}; every number is read from a fit or season file at build time."""
import os


def wab(h):
    W, R = h.J('data/cfb_wab.json'), h.J('scripts/research/arkmetrics_dec17/cfb/results.json')['resume']
    T = {t['tid']: t for t in h.J('data/cfb_rank.json')['teams']}
    L = R['heldFinalLL']
    logo = lambda p: p if p and p.startswith('/') and os.path.exists(str(h.ROOT) + '/static' + p) else None
    rows = sorted(((tid, v) for tid, v in W['teams'].items() if tid in T), key=lambda x: -x[1]['wab'])
    pts = [[T[tid]['rating'], v['wab']] for tid, v in rows if T[tid].get('rating') is not None]
    return {'ARK WAB (CFB)': {
        'ab': 'ARK WAB',
        'stands': 'ARK wins above bubble (formerly WAB) · college football',
        'what': "A team's wins minus the wins a bubble team would expect against the same schedule, from this season's results alone.",
        'use': 'The ARK WAB column beside the record on the CFB ARK Ranking, the descriptive number next to the rating.',
        'f': ['ARK WAB = Σ (won − P(bubble team wins))', 'bubble = 12th-best FBS team, season-only SRS', 'sd 15 points, home field 2.5'],
        'test': {'t': "the committee's final ranking from one number · negative log likelihood", 'lo': True, 'unit': '',
                 'rows': [['ARK WAB', -L['wab'], 1], ['SRS, season only', -L['srs'], 0], ['losses', -L['losses'], 0], ['win %', -L['winPct'], 0], ['model rating', -L['rating'], 0]],
                 'n': f"fit on 2017-21 · the final release of {R['heldSeasons']} later seasons"},
        'viz': {'kind': 'line', 't': 'ARK WAB against the ARK rating, FBS', 'x': 'ARK rating', 'y': 'ARK WAB', 'series': [{'n': 'FBS teams', 'pts': pts}], 'dots': 2, 'ref': 0},
        'top': {'t': 'highest ARK WAB this season', 'rows': [[T[tid]['team'], f"{v['w']}-{v['l']}", T[tid].get('conf') or '', v['wab'], f"ARK #{T[tid]['rk']}", logo(T[tid].get('logo'))] for tid, v in rows[:10]],
                'dec': 2, 'sign': True},
        'foot': f"bubble rating {W['bubble']:+.1f} · odd games against even games r {R['splitHalfR']:.2f}",
    }}


def cards(h):
    return wab(h)
