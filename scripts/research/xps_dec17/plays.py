#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""XPS research: the scrimmage plays build.py reads, kept small for the play-level weight fit (plays_<y>.parquet)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as B   # noqa: E402

for y in B.YEARS:
    pb = pd.read_parquet(os.path.join(B.C, f'play_by_play_{y}.parquet'), columns=B.PB)
    pb = pb[pb.season_type == 'REG']
    pt = pd.read_parquet(os.path.join(B.C, f'pbp_participation_{y}.parquet'), columns=B.PT)
    m = pb.merge(pt, left_on=['game_id', 'play_id'], right_on=['nflverse_game_id', 'play_id'], how='left')
    scr = m[m.play_type.isin(['pass', 'run']) & m.epa.notna() & (m.qb_kneel != 1) & (m.qb_spike != 1)
            & (m.two_point_attempt != 1) & (m.aborted_play != 1) & m.wp.between(.02, .98)
            & m.offense_players.notna() & m.defense_players.notna()]
    out = scr[['game_id', 'week', 'posteam', 'defteam', 'offense_players', 'defense_players', 'epa']].copy()
    out['epa'] = out.epa.clip(-6, 6)
    out.to_parquet(os.path.join(B.C, f'plays_{y}.parquet'))
    print(y, len(out), flush=True)
