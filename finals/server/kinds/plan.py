"""kind=plan: choose size mixes, nest them, then pick layers with an integer programme (three or more alternative plans)."""
from __future__ import annotations
import time
from ..core import to_placements
from ..endgame import endgame, worthwhile
from ..job import Job
from ..plans import PLAN_TITLES, mix_text
from ..planner import CFG, Infeasible, Planner
from ..polish import polish_columns

PHASES = ((.2, "Khảo sát tỷ lệ cỡ"), (.65, "Giác và ghép các sơ đồ tốt"), (1.0, "Nén các sơ đồ được chọn"))
ACTIONS = {"fresh": "Giác mới", "merge": "Ghép và nén", "cont": "Nén tiếp"}
MAX_PLANS = 3


def run(job: Job):
    job.phase = PHASES[0][1]
    available = max(3.0, job.budget - min(12, .08 * job.budget)); last = CFG["endgame"] * available       # everything below stays inside job.budget
    if not worthwhile(last): last = 0.0
    planner = Planner(job.o, job.mode, job.lim, job.prot, available - last, _progress_reporter(job))
    job.add_stopper(planner.stop)
    job.say(f"{len(planner.cand)} tỷ lệ cỡ ứng viên, {planner.procs} luồng tính")
    if CFG["islands"] > 1:
        from ..pool import pooled_run
        pooled_run(planner, CFG["islands"], job)
    else: planner.run()
    if last and not planner.stop_flag:
        job.phase = "Dồn sức nén các sơ đồ nặng"; endgame(planner, available - job.elapsed(), CFG["width"], job)       # not `last`: the planner ends up to 1 s early, or a little late
    job.phase = "Chọn số lớp và kiểm tra"
    usable = planner.usable()
    job.say(f"Đã giác {planner.jobs} lượt, có {len(usable)} sơ đồ hợp lệ. Giải quy hoạch nguyên để chọn số lớp")
    picks = _choose_layer_assignments(planner, usable)
    if picks and _polish(job, planner, usable, picks): usable = planner.usable(); picks = _choose_layer_assignments(planner, usable)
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


def _polish(job: Job, planner: Planner, usable: dict, picks: list) -> int:
    """Shorten the markers of the chosen plans with the time that is left (a few seconds; less when the user pressed stop)."""
    job.phase = "Rút ngắn lần cuối"
    before = sum(usable[mix].L * v for mix, v in picks[0][1].items())
    left = 3.0 if planner.stop_flag else job.budget - (time.time() - job.t0) - 3.0
    shorter = polish_columns(planner, list({mix: 0 for _, layers in picks for mix in layers}), min(8.0, max(2.0, left)))
    if shorter:
        after = sum(planner.cols[mix].L * v for mix, v in picks[0][1].items())
        job.say(f"Rút ngắn lần cuối: {shorter} sơ đồ ngắn hơn, bớt {(before - after) / 1000:.2f} m vải ({100 * (1 - after / before):.2f}%)")
        job.note_efficiency(100 * planner.total_area / (after * planner.o.W))
    return shorter


def _plan_from_layers(job: Job, planner: Planner, usable: dict, rank: int, objective: str, layers: dict) -> dict:
    longest_first = sorted(layers.items(), key=lambda t: -usable[t[0]].L * t[1])
    specs = [(dict(zip(planner.S, mix)), y, to_placements(planner.items(mix, usable[mix].flips), usable[mix].placed)) for mix, y in longest_first]
    name, description = PLAN_TITLES["fabric" if rank == 0 else "alt" if objective == "fabric" else objective]
    return job.make_plan(job.o, specs, f"P{rank + 1}", name, description, rank == 0)
