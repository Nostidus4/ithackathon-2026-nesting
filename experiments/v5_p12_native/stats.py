import json,sys,random,math,statistics as st
def load(p):
    return {(r['set'],r['k'],r['T'],r['seed']):r for r in map(json.loads,open(p))}
def boot(x,n=5000):
    random.seed(1);m=[st.median(random.choices(x,k=len(x))) for _ in range(n)];m.sort();return m[int(.025*n)],m[int(.975*n)]
def ci(ratios):
    l=[math.log(r) for r in ratios];lo,hi=boot(l);return math.exp(st.median(l)),math.exp(lo),math.exp(hi)
