#!/bin/bash
# Step A: blk k=2, 40 s, 2 workers, 2 seeds, one process at a time
cd /Users/mac/Documents/ITHackathon
SETS=$(/Users/mac/Documents/ITHackathon/.venv/bin/python - <<'P'
import json
i=json.load(open("/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d2/results/bench/v3_d2/instances.json"))
names=[]
for s,d in i.items():
    names.append(s); seen=set()
    for t,v in d.items():
        if "file" in v:
            key=v["n_keep"]
            if key in seen: continue
            seen.add(key); names.append(v["file"])
print(",".join(names))
P
)
echo $SETS
caffeinate -i kas/target/release/blk batch --sets $SETS --k 2 --seeds 0,1 --t 40 --workers 2 --jobs 1 --out /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d2/results/bench/v3_d2/blk > /private/tmp/claude-501/s/553273331523/scratchpad/blk_d2.log 2>&1
