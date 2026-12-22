import json
from analyze import *
two = {}
rd(f'{R}/two/S3_stage2/results.jsonl', two)
s1 = {}
rd(f'{R}/two/S3_stage1/results.jsonl', s1)
s3 = arm('S3')
print('two-stage (S3 42s -> free warm 18s) vs default k2 T60')
print(' ', stats([two[k] / b[k] for k in two if k in b]))
print('S3 T60 const vs default (same pairs)')
print(' ', stats([s3[k] / b[k] for k in two if k in b and k in s3]))
print('two-stage vs S3 T60 const')
print(' ', stats([two[k] / s3[k] for k in two if k in s3]))
print('stage1 (S3 T42) vs default T60')
ks = {(k[0], 2, k[2]): v for k, v in s1.items()}
print(' ', stats([v / b[k] for k, v in ks.items() if k in b]))
for g, ss in GRP.items(): print('  two vs default', g, stats([two[k] / b[k] for k in two if k in b and k[0] in ss]))
