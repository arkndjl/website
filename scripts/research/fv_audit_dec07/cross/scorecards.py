"""Given against reached by FV band, every board with a scorecard, side by side. Reads the scorecard keys as they stand
(hockey's is missing from data/hockey_fit.json since the Nov 28 refit; rebuilt from the frozen rows into
hockey_scorecard.json beside this file with hockey_prospects.fit(frozen=True, scorecard=True), FIT pointed at /tmp).
    python3 scripts/research/fv_audit_dec07/cross/scorecards.py -> scorecards.json
"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda p: json.load(open(os.path.join(ROOT, p)))
fd = J('data/fv_dist.json'); tf = J('data/tennis_prospects_fit.json')
S = {'CFB': fd['cfb']['scorecard'], 'CBB': fd['cbb']['scorecard'], 'Hockey': json.load(open(os.path.join(HERE, 'hockey_scorecard.json'))),
     'Soccer': J('data/soccer_prospects_fit.json')['scorecard'], 'ATP': tf['atp']['scorecard'], 'WTA': tf['wta']['scorecard']}
print('live hockey_fit.json has a scorecard key:', 'scorecard' in J('data/hockey_fit.json'))
los = sorted({b['lo'] for s in S.values() for b in s['bands']})
out = {'summary': {k: s['summary'] for k, s in S.items()}, 'note': {k: s.get('note') for k, s in S.items()}, 'bands': {}}
print('| FV band | ' + ' | '.join('%s given / became (n)' % k for k in S) + ' |'); print('|---|' + '---|' * len(S))
for lo in los:
    cells = []
    for k, s in S.items():
        b = next((b for b in s['bands'] if b['lo'] == lo), None)
        if not b: cells.append('-'); continue
        d = b['real'] - b['pred']; out['bands'].setdefault(str(lo), {})[k] = {'n': b['n'], 'pred': b['pred'], 'real': b['real'], 'ci': b.get('ci'), 'odds': b.get('odds')}
        flag = ' **' if b.get('ci') and not (b['ci'][0] <= b['pred'] <= b['ci'][1]) else ''
        cells.append('%.1f / %.1f (%d)%s' % (b['pred'], b['real'], b['n'], flag + ('**' if flag else '')))
    hi = next((b.get('hi') for s in S.values() for b in s['bands'] if b['lo'] == lo), None)
    print('| %s | ' % ('%d-%d' % (lo, hi) if hi else '%d+' % lo) + ' | '.join(cells) + ' |')
print('\n| tier | ' + ' | '.join(S) + ' |'); print('|---|' + '---|' * len(S))
print('| slope | ' + ' | '.join('%.3f' % s['summary']['slope'] for s in S.values()) + ' |')
print('| mean miss | ' + ' | '.join('%+.2f' % s['summary']['bias'] for s in S.values()) + ' |')
print('| held-out n | ' + ' | '.join('%d' % s['summary']['n'] for s in S.values()) + ' |')
for t in (40, 50, 60):
    print('| %d+ odds: mean gap, bands inside 90%% | ' % t + ' | '.join(next('%.1f pts, %.0f%%' % (100 * x['ece'], 100 * x['covered']) for x in s['summary']['tiers'] if x['t'] == t) for s in S.values()) + ' |')
# odds off by band (predicted outside the realized share's 90% interval)
print('\nodds cells where the prediction sits outside the realized share\'s 90% interval:')
for k, s in S.items():
    for b in s['bands']:
        for o in b.get('odds', []):
            if o['t'] >= 40 and not (o['ci'][0] <= o['pred'] <= o['ci'][1]):
                print('  %s FV %s %d+: predicted %.1f%%, realized %.1f%% (%.1f-%.1f), n %d' % (k, b['lo'], o['t'], 100 * o['pred'], 100 * o['real'], 100 * o['ci'][0], 100 * o['ci'][1], b['n']))
for k, s in S.items(): print(k, ':', s.get('note'))
json.dump(out, open(os.path.join(HERE, 'scorecards.json'), 'w'), indent=1)
