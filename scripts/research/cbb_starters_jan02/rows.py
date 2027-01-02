"""What knowing tonight's starters would add to a CBB margin past the closing line (Noah, Jan 2 2027). Research only.

    python3 scripts/research/cbb_starters_jan02/rows.py    # Barttorvik game logs 2016-26 -> .rows.json (not committed)
    python3 scripts/research/cbb_starters_jan02/score.py   # tune 2016-20, held 2021-26 -> results.json

No source open to us posts CBB starters before tip (ESPN and NCAA.com show them at tip, StatBroadcast bars ClaudeBot,
RotoWire has no college lineups page), so the lineup is read from the game itself: a likely starter (top five of the
rotation by minutes a game to date) counts as out when he logged no minutes that night. That is the most a pregame
lineup could tell, the value of the information, not a form that can be served.
"""
import sys, json, gzip, math
from collections import defaultdict
import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
ROWS = os.path.join(HERE, '.rows.json')
import cbb_games as C

def vals(logs, mode, repl=-3.0, n0=150.0, bench=C.BENCH, top=5):
    """mode 'proxy' = sat last game (the shipped history term); 'oracle' = sat this game; 'start' = the likely
    starters (top `top` by minutes a game to date among the rotation) read from this game, the rest from the last"""
    out = {}
    for t, gl in logs.items():
        st = {}
        for k in range(len(gl)):
            v = 0.0
            if k >= 3:
                last, now = gl[k - 1][1], gl[k][1]
                bs = [(mn, bm) for g, mn, bm in st.values() if g < 0.6 * k or mn / g < 12]
                rp = (sum(b for _, b in bs) + repl * bench) / (sum(m for m, _ in bs) + bench)
                rot = {pid: z for pid, z in st.items() if not (z[0] < 0.6 * k or z[1] / z[0] < 12)}
                tops = set(sorted(rot, key=lambda p: -rot[p][1] / rot[p][0])[:top])
                for pid, (g, mn, bm) in rot.items():
                    ref = now if (mode == 'oracle' or (mode == 'start' and pid in tops)) else last
                    if pid in ref:
                        continue
                    bpm = (bm + -1.0 * n0) / (mn + n0)
                    v += max(0.0, bpm - rp) * (mn / k) / 40
            out[(t, gl[k][0])] = v
            for pid, (mn, gb) in gl[k][1].items():
                s = st.setdefault(pid, [0, 0.0, 0.0]); s[0] += 1; s[1] += mn; s[2] += gb * mn
    return out

games = C.load_hist()
rows = []
for s in range(2016, 2027):
    logs = C.bt_logs(s)
    V = {m: vals(logs, m) for m in ('proxy', 'oracle', 'start')}
    n = 0
    for g in games:
        if g['season'] != s or g.get('spread') is None or g.get('hs') is None or 'hb' not in g:
            continue
        d = C.et_date(g['date'])
        kh, ka = (g['hb'], d), (g['ab'], d)
        if kh not in V['proxy'] or ka not in V['proxy']:
            continue
        f = {m: (V[m][ka] - V[m][kh]) * 0.70 for m in V}
        rows.append({'s': s, 'y': g['hs'] - g['as'] + g['spread'], **f})
        n += 1
    print(s, n, flush=True)
json.dump(rows, open(ROWS, 'w'))
