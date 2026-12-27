"""Numerical check of the propositions on the stored records: old pool C, new markers S."""

import sys, json, gzip, subprocess, os, itertools, random

F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [F, F + "/experiments"]
os.chdir(F)
import numpy as np
from scipy.optimize import linprog, milp, LinearConstraint, Bounds
from record import load, frame

rd = lambda n, o, ref: {
    m: c["L"] / 1000
    for m, c in frame(
        o,
        json.loads(
            gzip.decompress(
                subprocess.run(
                    ["git", "show", f"{ref}:finals/results/records/{n}.json.gz"], capture_output=True, check=True
                ).stdout
            )
        ),
    ).items()
}


def lp(D, q):
    N = list(D)
    A = np.array(N, float).T
    r = linprog([D[n] for n in N], A_eq=A, b_eq=q, method="highs")
    return r.fun, r.eqlin.marginals, {n: x for n, x in zip(N, r.x) if x > 1e-7}


def ip(D, q):
    N = list(D)
    r = milp(
        [D[n] for n in N],
        constraints=LinearConstraint(np.array(N, float).T, q, q),
        integrality=np.ones(len(N)),
        bounds=Bounds(0, np.inf),
        options=dict(time_limit=20, mip_rel_gap=1e-9),
    )
    return r.fun


def dual_range(D, q, Z):
    N = list(D)
    A = np.array(N, float)
    w = []
    for i in range(len(q)):
        e = np.eye(len(q))[i]
        v = [
            linprog(
                s * e,
                A_ub=np.vstack([A, -q]),
                b_ub=np.r_[[D[n] for n in N], -Z + 1e-9 * Z],
                bounds=[(None, None)] * len(q),
                method="highs",
            ).fun
            for s in (1, -1)
        ]
        w.append(-v[1] - v[0])
    return max(w)


tot = dict(LPold=0, LPset=0, IPset=0, new=0)
rng = random.Random(0)
viol = 0
tests = 0
OLD = "dc7662f"
NEW = "65f99e5"
for n in "228 232161 282626 44720 54304 9968 IN51 PPJ-QJM-002-100CT V3207-BLUE Z80252".split():
    raw, o = load(n)
    q = np.array([o.order[s] for s in o.sizes], float)
    a, b = rd(n, o, OLD), rd(n, o, NEW)
    W = o.W / 1000
    C = {m: min(L, b.get(m, 9e9)) for m, L in a.items()}
    S = {m: L for m, L in b.items() if m not in C}
    Z, y, x = lp(C, q)
    Fc = ip(C, q)
    ZS, yS, xS = lp({**C, **S}, q)
    FS = ip({**C, **S}, q)
    r = {m: float(y @ np.array(m)) - L for m, L in S.items()}
    u = {m: min(int(q[i] // m[i]) for i in range(len(q)) if m[i]) for m in S}
    new = [m for m in xS if m in S]
    Fset = ip({**C, **{m: S[m] for m in new}}, q)
    for k in range(1, min(4, len(S)) + 1):
        for T in itertools.combinations(S, k):
            G = Fc - ip({**C, **{m: S[m] for m in T}}, q)
            bd = Fc - Z + sum(max(0, r[m]) * u[m] for m in T)
            tests += 1
            viol += G > bd + 1e-6
    single = {m: Fc - ip({**C, m: S[m]}, q) for m in S}
    print(
        "%-9s pool %d new %d | IP-LP gap of the old pool %.2f m2 | dual width %.3f | gain of all new: LP %.2f IP %.2f m2 | LP support uses %d new, IP gain with only those %.2f m2 | priced in alone %d, IP gain alone >0: %d"
        % (
            n[:9],
            len(C),
            len(S),
            (Fc - Z) * W,
            dual_range(C, q, Z),
            (Z - ZS) * W,
            (Fc - FS) * W,
            len(new),
            (Fc - Fset) * W,
            sum(v > 1e-9 for v in r.values()),
            sum(v > 1e-6 for v in single.values()),
        )
    )
    tot["new"] += (Fc - FS) * W
    tot["IPset"] += (Fc - Fset) * W
    if n == "44720":
        A, B = (0, 0, 2, 3), (2, 0, 6, 2)
        print(
            "   A,B reduced profit m:",
            round(r[A], 4),
            round(r[B], 4),
            "primal support",
            {k: round(v, 1) for k, v in x.items()},
            "LP gain A %.3f B %.3f AB %.3f m2"
            % tuple((Z - lp({**C, **{m: S[m] for m in T}}, q)[0]) * W for T in ([A], [B], [A, B])),
        )
        yA = lp({**C, A: S[A]}, q)[1]
        yB = lp({**C, B: S[B]}, q)[1]
        print(
            "   after A: r_B",
            round(float(yA @ np.array(B)) - S[B], 4),
            " after B: r_A",
            round(float(yB @ np.array(A)) - S[A], 4),
        )
print("bound G <= gap + sum r+ u : violations", viol, "of", tests)
print(
    "one LP picks the set: captures %.1f%% of the gain (%.2f of %.2f m2)"
    % (100 * tot["IPset"] / tot["new"], tot["IPset"], tot["new"])
)
