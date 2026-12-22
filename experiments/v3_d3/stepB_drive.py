"""Step B orchestrator: per set,k: plain(Ttot) vs early (0.25 Ttot plain + 0.75 Ttot periodic) vs warm (plain Ttot then 0.75 Ttot periodic).
No idle-machine wait; load recorded in each row.  usage: stepB_drive.py 'set:k set:k ...' (k=1 -> Ttot 60, k=2 -> 120)"""
import sys, json, subprocess, os
R = "/Users/mac/Documents/ITHackathon"; O = f"{R}/results/bench/v3_d3/stepB"
env = dict(os.environ, PATH=os.path.expanduser("~/.rustup/toolchains/stable-aarch64-apple-darwin/bin:") + os.environ["PATH"], PYTHONPATH=f"{R}/src")
def blk(s, k, t, out):
    subprocess.run(["caffeinate", "-i", f"{R}/kas/target/release/blk", "batch", "--sets", s, "--k", str(k), "--seeds", "0,1", "--t", str(t), "--workers", "2", "--jobs", "1", "--out", out], stdout=subprocess.DEVNULL, check=True)
    rows = [json.loads(l) for l in open(f"{out}/results.jsonl")]
    rows = [r for r in rows if r["set"] == s and r["k"] == k and r["T"] == t]
    ws = {r["seed"]: r["width"] for r in rows}
    sd = min(ws, key=ws.get)
    return f"{out}/blocks/{s}_k{k}_T{t}_s{sd}.json", ws
for sk in sys.argv[1].split():
    s, k = sk.split(":"); k = int(k); T = 60 * k; Te = T // 4; Tp = T - Te
    pf, wp = blk(s, k, T, f"{O}/plain"); ef, we = blk(s, k, Te, f"{O}/early_blk")
    json.dump(dict(set=s, k=k, T=T, plain_w=wp, early_blk_w=we), open(f"{O}/plainw_{s}_k{k}.json", "w"))
    tit = "5" if k == 1 else "8"
    for var, f, bud in (("early", ef, Tp), ("warm", pf, Tp)):
        subprocess.run(["caffeinate", "-i", f"{R}/.venv/bin/python", f"{R}/.claude/worktrees/v3-d3/experiments/v3_d3/stepB.py", s, str(k), var, f, str(bud), tit, "main"], env=env, stdout=subprocess.DEVNULL)
    print("done", sk, flush=True)
