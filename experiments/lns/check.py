import sys, json
sys.path.insert(0,'/Users/mac/Documents/ITHackathon/src')
from nesting.instance import load_instance
from nesting.validate import validate
from nesting.oracle import oracle_check_many
from nesting.oracle_repair import repair
R='/Users/mac/Documents/ITHackathon'
for path in sys.argv[1:]:
    s=path.split('/')[-2]
    inst=load_instance(f"{R}/data/official_repo/train/{s}.json")
    out=json.load(open(path))
    ex=validate(inst,out,method='exact'); o=oracle_check_many([(inst,out)])[0]
    row=dict(set=s,n=ex['n'],exact=ex['valid'],oracle=o['valid'],min_gap=ex['min_gap_found'])
    if not o['valid'] or not ex['valid']:
        fx,rep=repair(inst,out)
        ex2=validate(inst,fx,method='exact'); o2=oracle_check_many([(inst,fx)])[0]
        row.update(rep_ok=rep['ok'],exact_after=ex2['valid'],oracle_after=o2['valid'],max_disp=rep['max_displacement'])
        if ex2['valid'] and o2['valid']: json.dump(fx,open(path.replace('.json','_repaired.json'),'w'))
    print(json.dumps(row),flush=True)
