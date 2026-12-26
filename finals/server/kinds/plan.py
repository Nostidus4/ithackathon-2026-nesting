"""kind=plan: choose size mixes, nest them, then pick layers with an integer programme (three or more alternative plans)."""
from __future__ import annotations
import time
from ..core import to_placements
from ..job import Job
from ..plans import PLAN_TITLES, mix_text
from ..planner import Infeasible, Planner

PHASES = ((.2, "Khảo sát tỷ lệ cỡ"), (.65, "Giác và ghép các sơ đồ tốt"), (1.0, "Nén các sơ đồ được chọn"))
ACTIONS = {"fresh": "Giác mới", "merge": "Ghép và nén", "cont": "Nén tiếp"}
MAX_PLANS = 3


def run(job: Job):
    job.phase = PHASES[0][1]
    planner = Planner(job.o, job.mode, job.lim, job.prot, max(3.0, job.budget - min(12, .08 * job.budget)), _progress_reporter(job))
    job.add_stopper(planner.stop)
    job.say(f"{len(planner.cand)} tỷ lệ cỡ ứng viên, {planner.procs} luồng tính")
    planner.run()
    job.phase = "Chọn số lớp và kiểm tra"
    usable = planner.usable()
    job.say(f"Đã giác {planner.jobs} lượt, có {len(usable)} sơ đồ hợp lệ. Giải quy hoạch nguyên để chọn số lớp")
    picks = _choose_layer_assignments(planner, usable)
    if not picks: raise Infeasible("Không ghép được các sơ đồ thành phương án đúng số lượng với giới hạn đã nhập.")
    for i, (objective, layers) in enumerate(picks):
        job.plans.append(_plan_from_layers(job, planner, usable, i, objective, layers))
    if len(job.plans) < MAX_PLANS: job.say("Đơn hàng và giới hạn này chỉ cho ít hơn 3 phương án khác nhau")


def _progress_reporter(job: Job):
    """Planner callback: efficiency trace, phase, live preview and a log line at most once a second."""
    last_log = [0.0]
    def report(planner, action, mix, utilisation):
        job.note_efficiency(100 * utilisation)
        done = planner.elapsed() / planner.budget
        job.phase = next((text for limit, text in PHASES if done < limit), PHASES[-1][1])
        column = planner.cols.get(mix)
        if column is not None and column.placed and job.preview_due():
            job.set_preview(dict(zip(planner.S, mix)), column.L, 100 * planner.util(mix, column.L), to_placements(planner.items(mix, column.flips), column.placed))
        if time.time() - last_log[0] > 1:
            last_log[0] = time.time()
            job.say(f"{ACTIONS[action]} sơ đồ {mix_text(mix, planner.S)}: hiệu suất toàn đơn hàng {100 * utilisation:.2f}%")
    return report


def _choose_layer_assignments(planner: Planner, usable: dict) -> list:
    """[(objective, {mix: layers})], cheapest fabric first: best fabric, fewest markers, fewest spreads, then alternatives."""
    picks, seen = [], []
    for objective in ("fabric", "markers", "spreads"):
        layers = planner.ilp(usable, objective)
        if layers and set(layers) not in seen: seen.append(set(layers)); picks.append((objective, layers))
    while len(picks) < MAX_PLANS:
        layers = planner.ilp(usable, "fabric", forbid=seen)
        if not layers or set(layers) in seen: break
        seen.append(set(layers)); picks.append(("alt", layers))
    picks.sort(key=lambda t: sum(usable[mix].L * v for mix, v in t[1].items()))
    return picks


def _plan_from_layers(job: Job, planner: Planner, usable: dict, rank: int, objective: str, layers: dict) -> dict:
    longest_first = sorted(layers.items(), key=lambda t: -usable[t[0]].L * t[1])
    specs = [(dict(zip(planner.S, mix)), y, to_placements(planner.items(mix, usable[mix].flips), usable[mix].placed)) for mix, y in longest_first]
    name, description = PLAN_TITLES["fabric" if rank == 0 else "alt" if objective == "fabric" else objective]
    return job.make_plan(job.o, specs, f"P{rank + 1}", name, description, rank == 0)
