"""Arm 3: NFP-BLF decoder (baselines/nfp_blf internals) + simulated annealing over piece order and
per-piece forced rotation.  Objective = strip length xmax of a packing of `target` kits on a virtual
fabric 1.6 L long; target succeeds when xmax <= L.  Difference to nfp_blf's own LS: Metropolis acceptance
with geometric cooling + reheating from the best state (nfp_blf LS is a pure descent)."""
import math, os, random, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "baselines"))
from nesting import Solution
from nfp_blf import solver as B


def solve(inst, time_limit_s, seed, verbose=False):
    t0 = time.perf_counter()
    deadline = t0 + time_limit_s - 3.0
    rng = random.Random(seed)
    ctx = B.Ctx(inst, B.ANGLE_SETS["R4"])
    pk = B.Packer(ctx, deadline)
    q = {t.index: t.quantity for t in inst.pieces}
    best_sol, best_n = Solution(), 0
    L = inst.L

    def nfull(placed, target):
        cnt = {}
        for ti, *_ in placed:
            cnt[ti] = cnt.get(ti, 0) + 1
        return min(min(cnt.get(ti, 0) // q[ti] for ti in q), target)

    def record(placed, target):
        nonlocal best_sol, best_n
        k = nfull(placed, target)
        if k > best_n:
            s = B.build_solution(inst, ctx, placed, k)
            if s.n_sets == k:
                best_sol, best_n = s, k

    stats = dict(evals=0, acc=0, up=0)
    try:
        placed, ok, _ = pk.pack(B.order_kit(inst, inst.UB_area + 1)); record(placed, inst.UB_area + 1)
        n = best_n + 1
        while n <= inst.UB_area:
            placed, ok, _ = pk.pack(B.order_area(inst, n)); record(placed, n)
            if not ok:
                break
            n += 1
        pk.Lcap = 1.6 * L
        nang = {t.index: len(ctx.angles[t.index]) for t in inst.pieces}
        extra = []
        for t in sorted(inst.pieces, key=lambda t: -t.area):
            extra += [(t.index, -1)] * t.quantity
        target = best_n + 1
        cur = None
        while target <= inst.UB_area:
            pk.abort_x = math.inf
            if cur is None:
                sc = []
                for o in (B.order_kit(inst, target), B.order_area(inst, target), B.order_inter(inst, target)):
                    o = [(g, -1) for g in o]
                    pl, ok, xm = pk.pack(o)
                    sc.append((xm, o, pk.state, pl))
                cur_f, cur, cur_state, placed = min(sc, key=lambda z: z[0])
            best = (cur_f, cur, cur_state, placed)
            T0, Tmin = 0.02 * L, 0.0005 * L
            T, it = T0, 0
            while cur_f > L:
                if time.perf_counter() > deadline:
                    raise B.Timeout
                cand = list(cur); N = len(cand); kmin = N
                for _ in range(rng.choice((1, 1, 2, 3))):
                    i = rng.randrange(N); r = rng.random()
                    if r < 0.2:
                        cand[i] = (cand[i][0], rng.randrange(-1, nang[cand[i][0]])); kmin = min(kmin, i); continue
                    w = rng.choice((6, 30, 120, N)); j = min(N - 1, max(0, i + rng.randint(-w, w)))
                    if cand[i][0] == cand[j][0]:
                        continue
                    if r < 0.6:
                        cand[i], cand[j] = cand[j], cand[i]
                    else:
                        v = cand.pop(i); cand.insert(j, v)
                    kmin = min(kmin, i, j)
                if kmin == N:
                    continue
                pk.abort_x = cur_f + 5 * T
                pl, ok, xm = pk.pack(cand, base=cur_state, k=kmin)
                stats["evals"] += 1; it += 1
                if ok and (xm <= cur_f or rng.random() < math.exp(-(xm - cur_f) / T)):
                    stats["acc"] += 1
                    cur, cur_f, cur_state, placed = cand, xm, pk.state, pl
                    if xm < best[0]:
                        best = (cur_f, cur, cur_state, placed)
                T = max(Tmin, T * 0.995)
                if T <= Tmin and it % 400 == 0:      # reheat from best
                    T = T0 * 0.5; cur_f, cur, cur_state, placed = best
            s = B.build_solution(inst, ctx, placed, target)
            if s.n_sets == target:
                best_sol, best_n = s, target
            target += 1
            if target > inst.UB_area:
                break
            old = len(cur); cur = cur + extra
            pk.abort_x = math.inf
            placed, ok, xm = pk.pack(cur, base=cur_state, k=old)
            cur_f, cur_state = xm, pk.state
    except B.Timeout:
        pass
    if verbose:
        print(inst.name, best_n, stats)
    if best_n and B.verify(inst, best_sol):
        best_sol = Solution()
    return best_sol
