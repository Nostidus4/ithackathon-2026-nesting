import json,statistics as st
exec(open('experiments/race/analyze.py').read().split("g=defaultdict")[0])
for k in (1,2):
  for t in (40,50,60,65,70):
    r=[W(x['trace'],t)/W(x['trace'],80)-1 for x in rows if x['k']==k]
    print("k",k,"W(%d)/W(80)-1 = %.2f%%"%(t,100*st.mean(r)))
