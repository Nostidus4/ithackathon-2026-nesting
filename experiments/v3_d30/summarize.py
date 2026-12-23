import json, glob, collections
R = '/Users/mac/Documents/ITHackathon/results/bench/v3_d30'
rows = []
for f in sorted(glob.glob(R + '/runs/*_[AB].json')):
    j = json.load(open(f))
    for r in j['recs']:
        st = r['status']; cov = [x[0] for x in r.get('rounds', []) if x[0].startswith('COVER')]
        rows.append((j['tag'], j['mode'], r['k'], r['gsize'], r['delta'], sum(r['ncand'].values()) if isinstance(r['ncand'], dict) else None,
                     r['rounds'][0][1]['nconf'] if r.get('rounds') else None, st, cov[0] if cov else '', r.get('total_secs'), round(r.get('ls_share') or 0, 2), r.get('valid')))
print('tag mode k gsize delta ncand nconf status cover secs ls_share valid')
for r in rows: print(*r)
tot = collections.Counter((r[1], r[7]) for r in rows)
print(dict(tot))
