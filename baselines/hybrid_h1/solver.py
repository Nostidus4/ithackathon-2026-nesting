"""H1 (warm-start compaction) + H4 (threshold-aware time allocation) hybrid.

B (module tiling) -> valid layout with n_B kits (fallback) -> load into the C overlap-min core ->
insert kit n_B+1 at minimum-overlap positions -> GLS separation inside the fixed 6000x1500 box ->
exact verify -> accept -> try n_B+2 ...   Every accepted layout is re-validated with nesting.validate.
"""
import ctypes, json, math, os, time
import numpy as np

from nesting import Solution
from nesting.solution import materialise
from nesting.validate import validate
from module_tiling.solver import solve as solve_B
from . import ovlcore as oc

NA = oc.NA
INFO = {}
LAST = {}

DEFAULT = dict(
    fracB=0.30,        # fraction of T given to B
    rot="d4",          # allowed angle set for the C core
    cont=0,            # 1 = continuous fine rotation in moves
    tol=0.03, roff=0.5 + 1e-5,
    compact=0,         # left-compaction rounds before insertion
    ins_ng=1500,       # samples when inserting a piece (1 ~ random + refine)
    chunks=1,          # restarts of the n_B+1 attempt (each re-inserts the kit)
    ng=40, nf=40, stagn=25, swap=60, disrupt=0,
    reserve=7.0,
    mode="shrink", ext_dens=0.75, nsteps=5, slice_div=6.0, dmin=0.3, dgrow=1.3, dmax=60.0,
)


def exact_ok(inst, sol):
    try:
        r = validate(inst, sol.to_json_dict(inst))
    except Exception as e:  # noqa
        INFO["validate_exc"] = repr(e)
        return False
    return bool(r["valid"]) and r["n"] == sol.n_sets


def xmax_of(inst, sol):
    m = 0.0
    for p in sol.placements:
        m = max(m, float(materialise(inst, p)[:, 0].max()))
    return m


def load_solution(ctx, inst, sol):
    """Solution (theta multiples of 90deg) -> C state arrays. Returns None if angles are off-grid."""
    types, a, x, y = [], [], [], []
    for p in sol.placements:
        k = (p.theta / (2 * math.pi) * NA) % NA
        ki = int(round(k)) % NA
        if abs(k - round(k)) > 1e-3:
            return None
        types.append(p.type_index); a.append(ki); x.append(p.tx); y.append(p.ty)
    return (types, np.array(a, np.int32), np.array(x), np.array(y))


def run(inst, T, seed, cfg):
    cfg = {**DEFAULT, **cfg}
    t0 = time.time()
    INFO.clear(); INFO["cfg"] = {k: v for k, v in cfg.items() if k != "solB"}
    end = t0 + T - cfg["reserve"]
    solB = cfg["solB"] if cfg.get("solB") is not None else solve_B(inst, cfg["fracB"] * T, seed)
    nB = solB.n_sets
    INFO["nB"] = nB; INFO["tB"] = time.time() - t0
    best = solB
    if nB == 0 or not exact_ok(inst, solB):
        INFO["status"] = "B_empty_or_invalid"
        return solB
    xm = xmax_of(inst, solB)
    A, L, W = inst.A_set, inst.L, inst.W
    dens = nB * A / (xm * W)
    INFO["xmaxB"] = xm; INFO["densB"] = dens
    INFO["gap_pts"] = ((nB + 1) * A / (L * W) - dens) * 100.0
    INFO["gap_mm"] = (nB + 1) * A / (W * dens) - L      # extra length needed at B's density
    INFO["UB"] = inst.UB_area
    UB = inst.UB_area
    if nB >= UB:
        return solB

    oc.set_roff(cfg["roff"])
    ctx = oc.prepare(inst, {"rot": cfg["rot"], "tol": cfg["tol"], "kmax": 12})
    L_ = ctx.L
    L_.set_container(L + 2.0 * A / (0.6 * W) + 100.0, W, NA)   # grid sized for the extended strip
    L_.seed_rng(seed + 1)
    L_.set_disrupt(cfg["disrupt"])
    kit = oc.pieces_of_kit(inst)
    cap = (UB + 4) * len(kit) + 8
    L_.init_state(cap, ctx.cell)
    snapB = load_solution(ctx, inst, solB)
    if snapB is None:
        INFO["status"] = "angles_offgrid"
        return solB
    oc.load_snapshot(ctx, snapB)
    INFO["ov_load"] = L_.total_overlap()
    if cfg["compact"]:
        tc = time.time()
        mv = L_.compact_left(cfg["compact"], 8.0)
        INFO["compact_move_mm"] = mv; INFO["compact_t"] = time.time() - tc
        INFO["xmax_after_compact"] = L_.max_x()
        if not oc.verify(ctx, oc.get_snapshot(ctx, snapB[0])):
            INFO["compact_invalid"] = True
    base = oc.get_snapshot(ctx, snapB[0])      # best valid snapshot (state)
    best_snap = base
    hb = ctypes.c_double(0)
    cont = cfg["cont"]
    log = []
    target = nB + 1
    chunk_i = 0

    def sep(budget):
        return L_.separate(max(0.2, min(budget, end - time.time())), cfg["ng"], cfg["nf"], cfg["stagn"], cfg["swap"], cont, ctypes.byref(hb))

    def finish(types, rec):
        """verify exact + build solution; returns (sol, snap) or None."""
        snap = oc.get_snapshot(ctx, types)
        if not oc.verify(ctx, snap):
            rec["why"] = "verify_fail"; return None
        sol = oc.to_solution(inst, ctx, snap)
        if sol.n_sets == len(types) // len(kit) and exact_ok(inst, sol):
            return sol, snap
        rec["why"] = "exact_fail"
        return None

    def insert(types, k):
        for _ in range(k):
            for ti in kit:
                L_.insert_piece(ti, cfg["ins_ng"]); types.append(ti)

    while time.time() < end - 2 and target <= UB:
        rem = end - time.time()
        left_chunks = max(1, cfg["chunks"] - chunk_i)
        budget = rem / left_chunks
        L_.set_len(L)
        oc.load_snapshot(ctx, best_snap)
        types = list(best_snap[0])
        rec = dict(target=target, ok=False)
        ts = time.time()
        if cfg["mode"] == "direct":
            insert(types, target - len(types) // len(kit))
            rec["ov_insert"] = L_.total_overlap()
            ov = sep(budget)
            rec["ov_final"] = ov
            if ov <= 0:
                r = finish(types, rec)
                if r:
                    best, best_snap = r; best_snap = r[1]; best = r[0]; rec["ok"] = True
        else:  # shrink: extended strip, extra kit appended in the tail, then shrink to L
            CL0 = L + inst.A_set / (cfg["ext_dens"] * W) * (target - len(types) // len(kit))
            L_.set_len(CL0)
            insert(types, target - len(types) // len(kit))
            rec["CL0"] = CL0; rec["ov_insert"] = L_.total_overlap()
            ov = sep(min(budget, max(5.0, budget * 0.25)))
            rec["ov_CL0"] = ov
            steps = 0
            if ov <= 0:
                ok_snap = oc.get_snapshot(ctx, types); ok_len = CL0
                d = max(2.0, (CL0 - L) / cfg["nsteps"])
                while ok_len > L and time.time() < end - 1:
                    new = max(L, ok_len - d)
                    L_.set_len(new)
                    oc.load_snapshot(ctx, ok_snap)
                    L_.scale_x(new / ok_len)
                    ov = sep(min(max(3.0, (end - time.time()) / cfg["slice_div"]), 25.0))
                    steps += 1
                    rec.setdefault("trace", []).append((round(new, 1), round(d, 2), round(ov, 1), round(time.time() - ts, 1)))
                    if ov <= 0:
                        ok_snap = oc.get_snapshot(ctx, types); ok_len = new
                        d = min(d * cfg["dgrow"], cfg["dmax"])
                    else:
                        d *= 0.5
                        if d < cfg["dmin"]:
                            break
                rec["final_len"] = ok_len; rec["steps"] = steps
                LAST.update(snap=ok_snap, len=ok_len, ctx=ctx)
                if ok_len <= L:
                    L_.set_len(L)
                    oc.load_snapshot(ctx, ok_snap)
                    r = finish(types, rec)
                    if r:
                        best, best_snap = r[0], r[1]; rec["ok"] = True
        rec["t"] = round(time.time() - ts, 1)
        log.append(rec)
        if rec["ok"]:
            target += 1; chunk_i = 0
            continue
        chunk_i += 1
        if chunk_i >= cfg["chunks"]:
            break
    INFO["log"] = log; INFO["n"] = best.n_sets; INFO["time"] = time.time() - t0
    d = os.environ.get("H1_INFO_DIR")
    if d:
        try:
            os.makedirs(d, exist_ok=True)
            json.dump(dict(inst=inst.name, **INFO), open(os.path.join(d, inst.name + ".json"), "w"), default=float)
        except Exception:
            pass
    # final safety
    if best is not solB and not exact_ok(inst, best):
        return solB
    return best


def make(**kw):
    def solve(instance, time_limit_s, seed):
        return run(instance, time_limit_s, seed, kw)
    return solve


solve = make()                                   # d4, no compaction
solve_cont = make(cont=1)                        # d4 + fine rotation
solve_compact = make(compact=3)
solve_rand = make(ins_ng=1)
solve_c3 = make(chunks=3)
solve_direct = make(mode="direct")
solve_shrink_cont = make(cont=1)
solve_B50 = make(fracB=0.5)
solve_compact_shrink = make(compact=3)
solve_best = make(fracB=0.5, cont=1)
