"""Select C2 instances from dev-200 'new' logs (phase B 'next plan excess'): near-miss 30 < e <= 120 mm, control e > 120 mm (20 random, seed 7)."""
import re, glob, json, random, os
R = "/Users/mac/Documents/ITHackathon"
rows = {}
for f in sorted(glob.glob(f"{R}/results/bench/dev200/s0/new/*.log")):
    s = os.path.basename(f)[:-4]
    m = re.search(r"phase B: n=(\d+) next plan excess=([0-9.]+) mm", open(f).read())
    if m: rows[s] = float(m.group(2))
near = sorted(s for s, e in rows.items() if 30 < e <= 120)
ctrl_pool = sorted(s for s, e in rows.items() if e > 120)
random.Random(7).shuffle(ctrl_pool)
ctrl = sorted(ctrl_pool[:20])
json.dump(dict(near=near, control=ctrl, excess=rows, n_with_excess=len(rows), le30=sum(e <= 30 for e in rows.values()),
               le60=sum(e <= 60 for e in rows.values()), le120=sum(e <= 120 for e in rows.values())),
          open(f"{R}/experiments/c2/instances.json", "w"), indent=1)
print(len(rows), "near", len(near), "ctrl", len(ctrl), "le30", sum(e <= 30 for e in rows.values()), "le60", sum(e <= 60 for e in rows.values()), "le120", sum(e <= 120 for e in rows.values()))
