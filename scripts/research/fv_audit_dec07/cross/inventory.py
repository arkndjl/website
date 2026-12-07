"""Stale fit inventory helper: for each FV-related fit file, the window keys recorded inside it, the scripts that name it,
and the workflows that run those scripts. Prints raw material; the table in FINDINGS.md was written from this by hand.
    python3 scripts/research/fv_audit_dec07/cross/inventory.py
"""
import json, os, re, subprocess, sys, glob
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
FILES = '''data/fv_dist.json data/fv_scale.json data/fv_classes.json data/fv_alltime.json data/fv_mean_games.json data/fv_games_research.json data/fv_lowsample_research.json
data/cfb_fv_refit.json data/cfb_fv_refit_pos.json data/cfb_fv_wide.json data/cfb_fv_reweight.json data/cfb_fv_target.json data/cfb_fv_posvalue.json data/cfb_fv_returns.json data/cfb_fv_boxlines.json data/cfb_fv_candidates.json
data/cfb_backup_fit.json data/cfb_portal_prov.json data/cfb_recruit_fit.json data/cfb_recruit_retarget.json data/cfb_dev_fit.json data/cfb_fcs_up_fit.json data/cfb_fcs_fifth.json data/cfb_move_combine_fit.json
data/cfb_measure_fv.json data/cfb_measure_fv_ship.json data/cfb_frame_backtest.json data/cfb_av_backtest.json data/start_odds_fit.json data/recruit_age_research.json data/arkstars_hist_research.json data/arkstars_research.json
data/cbb_fit.json data/cbb_live_fit.json data/cbb_live_cal.json data/cbb_end_map.json data/cbb_recruits.json data/cbb_lowdiv.json data/cbb_espn_fit.json data/cbb_role_fit.json data/cbb_xpm_fit.json data/cbb_ceiling_fit.json
data/cbb_freshman_bo_fit.json data/cbb_intl_bo_fit.json scripts/data/cbb_intl_fit.json data/cbb_intl.json data/cbb_crowd_research.json data/team_years_dev.json data/backup_age.json scripts/data/cbb_mock_fit.json
data/hockey_fit.json data/hockey_prov_fit.json data/hockey_nhle.json data/hockey_comps.json data/hockey_fv_drivers.json data/hockey_club_research.json data/hockey_badge_backtest.json
data/soccer_prospects_fit.json data/soccer_intl_fit.json data/soccer_mv_fit.json data/soccer_youth_intl_research.json scripts/data/soccer_intl_map.json
data/tennis_prospects_fit.json data/cs2_players_fit.json data/cs2_prospects_lowtier_research.json'''.split()
WIN = re.compile(r'^(asof|classes|class|train|window|seasons|season|cohorts|years|year|first|last|fit|held|heldOut|test|forward|fwd|rows|born|births|cuts|drafts|range|tune|from|to|note|src|method|n|era|folds|span|cycle|cycles|picks)$', re.I)
def brief(v, d=0):
    if isinstance(v, (int, float, str)) or v is None: return str(v)[:110]
    if isinstance(v, list): return (json.dumps(v)[:110]) if len(json.dumps(v)) < 110 else 'list[%d] %s' % (len(v), json.dumps(v[:2])[:80])
    if isinstance(v, dict):
        if d > 0: return 'dict[%d]' % len(v)
        return '{' + ', '.join('%s: %s' % (k, brief(x, 1)) for k, x in list(v.items())[:8] if WIN.match(k)) + '}'
def sh(c): return subprocess.run(c, shell=True, cwd=ROOT, capture_output=True, text=True).stdout
for f in FILES:
    p = os.path.join(ROOT, f)
    if not os.path.exists(p): print('##', f, 'MISSING'); continue
    d = json.load(open(p)); base = os.path.basename(f)
    print('##', f, '(%d KB)' % (os.path.getsize(p) // 1024))
    if isinstance(d, dict):
        for k, v in d.items():
            if WIN.match(k): print('    %s = %s' % (k, brief(v)))
            elif isinstance(v, dict):
                sub = {kk: brief(vv, 1) for kk, vv in v.items() if WIN.match(kk)}
                if sub: print('    %s: %s' % (k, json.dumps(sub)[:260]))
    stem = base.replace('.json', '')
    refs = sh("grep -rlE \"%s\" scripts --include=*.py --include=*.mjs --include=*.js | grep -v research/ | head -12" % base.replace('.', r'\.')).split()
    # constant-built paths ('data', 'x.json')
    print('    named in:', ' '.join(r.replace('scripts/', '') for r in refs) or '-')
    wf = set()
    for r in refs:
        for line in sh("grep -ln \"%s\" .github/workflows/*.yml" % os.path.basename(r)).split(): wf.add(os.path.basename(line))
    print('    workflows running a script that names it:', ' '.join(sorted(wf)) or 'NONE')
