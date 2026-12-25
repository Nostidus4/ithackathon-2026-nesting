import json,sys
T='/Users/mac/Documents/ITHackathon/data/official_repo/train'
for s in "000339 000043 000890 000450 000444 000832 000547 000768 000902 000422 000290 000200 000882 000589 000874 000266".split():
    d=json.load(open(f'{T}/set_{s}.json')); d['W']=749
    json.dump(d,open(f'{T}/v5p6_set_{s}.json','w'))
