"""Packs the numbers the site reads about the recruit headline into data/cfb_recruit_headline.json (the recruit model
pane, the Process entries "Recruit FV / xFV" and "Class score", their GFX cards): the held-out calibration of the index
against the year-1 xFV (scripts/research/fv_audit_dec07/recruits_prov/calib_cfb.json) and the class score rerun
(class_score.json here). Rerun after either file changes. python3 pack.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
C = json.load(open(os.path.join(ROOT, 'scripts', 'research', 'fv_audit_dec07', 'recruits_prov', 'calib_cfb.json')))
K = json.load(open(os.path.join(HERE, 'class_score.json')))
S = C['summary']; T = C['idx tier']
# the tiers are counts a class by the held-out index (the ARK star tiers' sizes: 6 / 35 / 102 / 265 / 611 / the rest)
LAB = [('6 (1-6)', 'top 6', 6), ('5 (7-41)', '7-41', 5), ('4 (42-143)', '42-143', 4), ('3 (144-408)', '144-408', 3), ('2 (409-1019)', '409-1019', 2), ('1 (1020+)', '1020+', 1)]
n = sum(v['n'] for v in T.values())
form = lambda d, k='index': {'n': d['n'], 'folds': d['folds'], 'xfv': d['base_rmse'], 'index': d['forms'][k]['rmse'], 't': d['forms'][k]['t'], 'up': d['forms'][k]['up']}
out = {
    'date': '2026-12-08', 'classes': [2011, 2019], 'n': n,
    'headline': {'mse': {'index': S['idx']['mse'], 'xfv': S['x1']['mse'], 'y1': S['y1']['mse']}, 'bias': {'index': S['idx']['bias'], 'xfv': S['x1']['bias'], 'y1': S['y1']['bias']},
                 'r': {'index': S['idx']['r'], 'xfv': S['x1']['r']}, 'gain': S['x1_minus_idx']['gain'], 't': S['x1_minus_idx']['t'], 'won': S['x1_minus_idx']['won'],
                 'top41': S['x1_minus_idx_top41']},
    'tiers': [{'tier': lab, 'stars': st, 'n': T[k]['n'], 'index': T[k]['idx'], 'xfv': T[k]['x1'], 'y1': T[k]['y1'], 'on1': T[k]['on1'], 'reached': T[k]['reached'], 't_index': T[k]['t_idx'], 't_xfv': T[k]['t_x1']} for k, lab, st in LAB],
    'classScore': {'basis': 'fv' if K['rule']['switch'] else 'xfv', 'roster': form(K['roster']), 'class': form(K['class']),
                   'blend': {'roster': K['roster']['forms']['blend xFV + index']['t'], 'class': K['class']['forms']['blend xFV + index']['t']},
                   'r_sums': K['class']['r_between_sums'],
                   'realized': {k: K['secondary_realized'][k] for k in ('mean_r_index', 'mean_r_xfv', 't_diff', 'index_higher')},
                   'own': form(K['secondary_winning'])},
}
json.dump(out, open(os.path.join(ROOT, 'data', 'cfb_recruit_headline.json'), 'w'), indent=1); open(os.path.join(ROOT, 'data', 'cfb_recruit_headline.json'), 'a').write('\n')
print(json.dumps(out, indent=1))
