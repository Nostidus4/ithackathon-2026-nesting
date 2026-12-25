import sys, os, json, statistics as st
sys.path.insert(0, os.path.dirname(__file__))
import pocket, gate0
from multiprocessing import Pool
def one(a):
    s, prot = a
    pocket.PROT = prot
    pocket.host_guests.__defaults__ = (prot, 72, pocket.GAP)
    x, ps, ak = pocket.load(s)
    plans, pk = pocket.plan_set(ps, ak, "large")
    return s, sum(p["absorbed"] for p in plans)
if __name__ == "__main__":
    ss = gate0.sets(); out = {}
    for prot in (10.0, 30.0):
        with Pool(2) as p: r = p.map(one, [(s, prot) for s in ss])
        v = [a for _, a in r]; out[prot] = dict(median=st.median(v), mean=st.mean(v), max=max(v))
        print(prot, out[prot], flush=True)
    json.dump(out, open(f"{gate0.OUT}/gate0_sens.json", "w"))
