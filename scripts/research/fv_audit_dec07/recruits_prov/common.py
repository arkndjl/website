"""Shared rows for the recruits / provisional area of the Dec 7 FV audit: the 2011-19 signee rows (frozen Nov 18,
/mnt/project-files/fv/backups-nov18/rows.json.gz) with three held-out grades beside what each signee reached (rfv):
  idx  the NFL recruit index (data/cfb_recruit_retarget.json blocks), refit leaving his class out
  x1 / on1 / y1   the live class table's xFV, On% and Y1 FV (the shipped board model at year 1 on that index)
  B    the shipped backup hurdle (scripts/cfb_backup_fit.py), refit leaving his class out
Nothing here reads a 2026-27 outcome."""
import gzip, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
ROWS = '/mnt/project-files/fv/backups-nov18/rows.json.gz'
CACHE = '/tmp/fv_audit_recruits_rows.json.gz'


def build():
    import cfb_recruit_fit as R
    import cfb_recruit_retarget as T
    import cfb_backup_fit as BF
    rows = json.load(gzip.open(ROWS, 'rt'))['rows']
    ret = json.load(open(os.path.join(ROOT, 'data', 'cfb_recruit_retarget.json')))
    live = json.load(open(os.path.join(ROOT, 'data', 'cfb_recruit_fit.json')))
    use = ret['use']
    tms = [t for t in (R.commit_timing(r) for r in rows) if t]
    R.TM_MEAN = [round(float(np.mean([t[0] for t in tms])), 3), round(float(np.mean([t[1] for t in tms])), 3)]
    T.as_hurdle(rows); sz = R.size_norms(rows)
    years = sorted({r['year'] for r in rows})
    for y in years:
        tr = [r for r in rows if r['year'] != y]; te = [r for r in rows if r['year'] == y]
        ix = T.index_fit(rows, use, sz, tr)
        s = T.index_score(ix, te, sz)
        ixc = T.index_fit(rows, {'on': use['on'] + ['c247'], 'fv': use['fv']}, sz, tr); sc = T.index_score(ixc, te, sz)
        for r, v in zip(te, sc): r['idxc'] = float(v)
        for r in rows: r.pop('_bc', None)
        keep = R.INDEX; R.INDEX = ix
        try:
            for r, v in zip(te, s):
                r['idx'] = float(v)
                for k in (1, 3):
                    q = {x: z for x, z in r.items() if x != '_bc'}; q['k'] = k; q['_dev'] = 0.0
                    p, f, x = R.predict(live['model'], q, live['sizeNorms'])
                    r[f'on{k}'], r[f'y{k}'], r[f'x{k}'] = float(p), float(f), float(x)
        finally: R.INDEX = keep
        for r in rows: r.pop('_bc', None)
        btr = [r for r in tr if r['g'] in BF.POSS]; m = BF.fit(btr)
        for r in te:
            r['B'] = float(BF.predict(m, BF.feats(m['norms'], r['g'], r['ht'], r['wt'], r.get('comp'), r.get('cRank'), r['level']))[0]) if r['g'] in BF.POSS else None
        print('class', y, len(te), flush=True)
    out = [{k: v for k, v in r.items() if not k.startswith('_') and k not in ('on', 'fv')} for r in rows]
    json.dump(out, gzip.open(CACHE, 'wt'))
    return out


def load():
    if os.path.exists(CACHE): return json.load(gzip.open(CACHE, 'rt'))
    return build()


def tstat(d):
    d = np.asarray(d, float)
    return float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))) if len(d) > 1 and d.std() > 0 else 0.0


if __name__ == '__main__':
    build()
