"""How long the app's plan job runs beyond the planner's search: the real kinds/plan.py (layers, last shortening, validation, plans), one order.
    python experiments/app_tail.py OUT.jsonl BUDGET NAME [SEED]      # run from finals/; prints wall time against the budget"""
import json, sys, time
sys.path.insert(0, ".")
from server import kinds
from server.job import Job
from server.kinds import plan
from server.schemas import JobRequest
out, budget, name = sys.argv[1], float(sys.argv[2]), sys.argv[3]
req = JobRequest(kind="plan", input=json.load(open(f"data/{name}.json")), name=name, time_budget_s=budget).model_dump()
job = Job(req); job.t0 = time.time(); plan.run(job); job.t1 = time.time(); wall = job.t1 - job.t0
best = job.plans[0]["metrics"]; row = dict(dataset=name, budget=budget, wall_s=round(wall, 2), over_s=round(wall - budget, 2), plans=len(job.plans), eff=best.get("efficiency_pct", best.get("efficiency")), log=[l["msg"] for l in job.log if "ngắn" in l["msg"]][-1:])
open(out, "a").write(json.dumps(row) + "\n"); print(row)
