"""Rows of bench_final.py / ab_cfg.py made with BENCH_KEEP=1 -> marker rows for refine.py merge: every marker of every one-click run becomes a column.
python experiments/pool.py OUT.jsonl RUNS.jsonl [...]"""

import json, os, sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from record import frame, load

if __name__ == "__main__":
    k = 0
    with open(sys.argv[1], "w") as f:
        for g in sys.argv[2:]:
            for l in open(g):
                r = json.loads(l)
                if not r.get("result") or r.get("mode") != "free":
                    continue
                for m, q in frame(load(r["dataset"])[1], r["result"]).items():
                    f.write(
                        json.dumps(dict(dataset=r["dataset"], mode="free", n=m, flips=(), L=q["L"], placed=q["placed"]))
                        + "\n"
                    )
                    k += 1
    print(k, "markers")
