"""Robustness gate on synthetic orders (no data set is read): limits, sizes, quantities, short budgets and awkward shapes.

python experiments/stress.py [--budget 10] [--names near,keyhole] [--part 1/4] [--jobs 4] [--list]        (needs ENGINE_BIN; SOLVER_PROCS defaults to 2)

Every case says what must happen: at least so many valid plans, really different from each other, best first and only the first one
recommended; or a message that contains a given text. `--names`: parts of case names, or =name for one exact case. Exit code 1 when a case fails.
"""

from __future__ import annotations
import argparse, math, os, re, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field

os.environ.setdefault("SOLVER_PROCS", "2")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

SIZES = ["S", "M", "L", "XL"]
ORDER = {"S": 60, "M": 80, "L": 70, "XL": 40}
MODES = ("free", "one_way", "per_set")


# ---- shapes (mm)
def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def body(w, h, curve=0.18):
    """Torso: curved armhole on the right, neck on the left."""
    right = [(w - curve * w * math.sin(math.pi * t / 8), h * (0.28 + 0.44 * t / 8)) for t in range(1, 8)]
    left = [(0.12 * w * math.sin(math.pi * t / 8), h * (0.65 - 0.3 * t / 8)) for t in range(1, 8)]
    return [
        [round(x, 3), round(y, 3)]
        for x, y in [(0, 0), (w, 0), (w, h * 0.28), *right, (w, h * 0.72), (w, h), (0, h), *left]
    ]


def sleeve(w, h):
    return [[0, 0], [w, h * 0.12], [w, h * 0.88], [0, h]] + [
        [round(-0.35 * h * math.sin(math.pi * t / 10), 3), round(h * (1 - t / 10), 3)] for t in range(1, 10)
    ]


def kit(sizes=SIZES, small=6):
    """A shirt per size (4.5 % larger each): two fronts, a back, two sleeves and `small` kinds of rectangles, two of each."""
    out = []
    for i, s in enumerate(SIZES):
        if s not in sizes:
            continue
        f = 1 + 0.045 * i
        out += [
            piece("F", s, body(560 * f, 300 * f), 2),
            piece("B", s, body(580 * f, 560 * f, 0.1)),
            piece("A", s, sleeve(420 * f, 360 * f), 2),
        ]
        out += [piece(f"R{k}", s, rect((60 + 23 * k) * f, (35 + 11 * (k % 4)) * f), 2) for k in range(small)]
    return out


def piece(pid, size, vertices, quantity=1):
    return {"id": pid, "size": size, "quantity": quantity, "vertices": vertices}


def everywhere(vertices, pid="Z", quantity=1, sizes=SIZES):
    return [piece(pid, s, vertices, quantity) for s in sizes]


def reshape(pieces, fn):
    return [{**p, "vertices": fn(p["vertices"])} for p in pieces]


def twice(v):
    return [q for p in v for q in (p, p)]


def midpoints(v):
    return [q for a, b in zip(v, v[1:] + v[:1]) for q in (a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])]


def resample(v, n):
    from shapely.geometry import Polygon

    ring = Polygon(v).exterior
    return [list(ring.interpolate(i / n, normalized=True).coords[0]) for i in range(n)]


BOWTIE = [[0, 0], [200, 100], [200, 0], [0, 110]]
SELFTOUCH = [[0, 0], [200, 0], [200, 200], [0, 200], [0, 100], [50, 150], [150, 100], [50, 50], [0, 100]]
KEYHOLE = [
    [0, 0],
    [300, 0],
    [300, 300],
    [0, 300],
    [0, 150],
    [100, 150],
    [100, 200],
    [200, 200],
    [200, 100],
    [100, 100],
    [100, 150],
    [0, 150],
]
BRIDGE = [
    [0, 0],
    [300, 0],
    [300, 300],
    [0, 300],
    [0, 150.01],
    [100, 150.01],
    [100, 200],
    [200, 200],
    [200, 100],
    [100, 100],
    [100, 150],
    [0, 150],
]
SPIKE = [[0, 0], [100, 0], [100, 50], [300, 50.002], [100, 50.004], [100, 100], [0, 100]]


# ---- cases
@dataclass
class Case:
    name: str
    input: dict
    mode: str = "free"
    limits: dict = field(default_factory=dict)
    plans: int = 3  # at least this many; 0 = the order is impossible
    text: str = ""  # part of the message (regular expression) when it is impossible
    budget: float | None = None  # overrides --budget
    near: float | None = None  # table length = near * the shortest single XL set found in a run of its own
    maybe: bool = False  # may also end without a plan, if the message gives the shortest marker found
    piece_rot: list = field(default_factory=list)


def order(qty=None, pieces=None, W=1500):
    qty = qty or ORDER
    return {"W": W, "order": qty, "pieces": pieces or kit(list(qty))}


def cases() -> list[Case]:
    K, dense, out = kit(), kit(small=20), []

    def add(name, inp, mode="free", limits=None, **kw):
        out.append(Case(name, inp, mode, limits or {}, **kw))

    add("base", order())
    # limits
    for m in MODES:
        for f in (1.001, 1.01, 1.03):
            add(f"near{f}-{m}", order(), m, near=f)
        add(f"sets1-{m}", order(), m, {"max_sets": 1})
        add(f"sets2-{m}", order(), m, {"max_sets": 2})
    for m in ("free", "one_way"):
        for f in (1.0, 1.003, 1.01, 1.03):
            add(f"dense-near{f}-{m}", order(pieces=dense), m, near=f, maybe=f < 1.01)
    add("layers1", order(), limits={"max_layers": 1})
    add("layers3-sets2", order(), "per_set", {"max_layers": 3, "max_sets": 2})
    add("all-limits", order(), "one_way", {"max_layers": 5, "max_sets": 1}, near=1.02)
    add("sets1-layers1", order(), limits={"max_layers": 1, "max_sets": 1})
    add(
        "table-too-short",
        order(),
        limits={"max_length": 600},
        plans=0,
        text="Bàn cắt 600 mm quá ngắn|không giác được|ngắn nhất giác được",
    )
    # quantities
    add("onesize", order({"M": 305}))
    add("onesize-one_way", order({"M": 530}), "one_way")
    add("onesize-per_set", order({"M": 530}), "per_set")
    add("onesize-sets1", order({"M": 40}), limits={"max_sets": 1})
    add("one-product", order({"L": 1}))
    add("two", order({"S": 1, "XL": 1}))
    add("1111", order(dict.fromkeys(SIZES, 1)))
    for m in ("free", "per_set"):
        add(f"primes-{m}", order({"S": 3, "M": 5, "L": 7, "XL": 2}), m)
    add("skew", order({"S": 1, "M": 900, "L": 700, "XL": 3}))
    add("huge", order({"S": 100003, "M": 250007, "L": 99991, "XL": 54321}))
    add("million", order({"S": 1000000, "M": 999999, "L": 999983, "XL": 1}))
    add("missing-size", order({"S": 20, "L": 30}, K))
    add("zero-size", order({"S": 20, "M": 0, "L": 30}, K))
    # pieces per set, short budgets
    add("5s", order(), budget=5)
    add("5s-near-one_way", order(), "one_way", budget=5, near=1.01)
    for n in (45, 85, 125):
        add(f"pcs{n}-5s", order(pieces=kit(small=(n - 5) // 2)), budget=5)
    add("pcs45", order(pieces=dense))
    add("pcs45-one_way", order(pieces=dense), "one_way")
    add(
        "pcs1",
        order(pieces=[piece("A", s, body(500 * (1 + 0.04 * i), 400 * (1 + 0.04 * i))) for i, s in enumerate(SIZES)]),
    )
    add("pcs1-onesize", order({"M": 105}, [piece("A", "M", body(500, 400))]))
    add(
        "pcs1-one-layer", order({"M": 1}, [piece("A", "M", body(500, 400))]), plans=1
    )  # one piece, once: there is one plan
    add("pcs3", order(pieces=kit(small=0)))
    # how the outline is written
    add("closed", order(pieces=reshape(K, lambda v: v + [v[0]])))
    add("double-vertices", order(pieces=reshape(K, twice)))
    add("clockwise", order(pieces=reshape(K, lambda v: v[::-1])))
    add("collinear", order(pieces=reshape(K, midpoints)))
    for off in (1e4, 1e5, 1e6):
        add(f"offset{off:.0e}", order(pieces=reshape(K, lambda v: [[x + off, y + off] for x, y in v])))
    add("negative", order(pieces=reshape(K, lambda v: [[x - 5000, y - 3000] for x, y in v])))
    add("smooth400", order(pieces=reshape(K, lambda v: resample(v, 400))))
    add("smooth1500-5s", order(pieces=reshape(K, lambda v: resample(v, 1500))), budget=5)
    # the same piece id twice in a size
    add("same-id-other-shape", order(pieces=K + everywhere(rect(200, 90), "F")))
    add("same-id-same-shape", order(pieces=K + [dict(p) for p in K if p["id"] == "F"]))
    add("same-id-per_set", order(pieces=K + everywhere(rect(200, 90), "F")), "per_set")
    # awkward shapes
    for name, v in (
        ("spike", SPIKE),
        ("sliver", rect(400, 0.5)),
        ("tiny", rect(0.05, 0.05)),
        ("bowtie", BOWTIE),
        ("selftouch", SELFTOUCH),
        ("keyhole", KEYHOLE),
        ("bridge", BRIDGE),
        ("fullwidth", rect(80, 1500)),
        ("fullwidth-near", rect(80, 1499.995)),
    ):
        add(name, order(pieces=K + everywhere(v)))
    two = {"M": 20, "L": 30}
    for h in (1499.9, 1499.99, 1499.999, 1500.0, 1500.005):
        add(f"width{h}", order(two, kit(two) + everywhere(rect(80, h), sizes=list(two))))
    add("width-cloth1500.008", order(two, kit(two) + everywhere(rect(80, 1500.0), sizes=list(two)), W=1500.008))
    add(
        "width-only", order({"M": 20}, [piece("Z", "M", rect(80, 1500.0), 2)]), plans=1
    )  # full-width bars: every layout is the same row
    add("taller-than-cloth", order(pieces=K + everywhere(rect(80, 1501))), plans=0, text="Z.*lớn hơn khổ vải")
    add("narrow-cloth", order(W=700))
    add("wide-cloth", order(W=3200))
    add("fixed-rotation", order(), piece_rot=[{"size": s, "id": "F", "angle": 180} for s in SIZES])
    return out


# ---- running and judging
def solve(inp, mode, limits, budget, piece_rot=()):
    from server.runner import run_job

    return run_job(
        {
            "kind": "plan",
            "input": inp,
            "mode": mode,
            "limits": limits,
            "piece_rot": list(piece_rot),
            "time_budget_s": budget,
        }
    )


def signature(plan):
    """What the cutting room sees: mixes, spreads and where every piece lies (to 1 mm)."""
    return tuple(
        sorted(
            (
                tuple(sorted(m["counts"].items())),
                tuple(m["spreads"]),
                tuple(
                    sorted(
                        (
                            q["piece_id"],
                            q["size"],
                            round(min(x for x, _ in q["vertices"])),
                            round(min(y for _, y in q["vertices"])),
                        )
                        for q in m["placements"]
                    )
                ),
            )
            for m in plan["markers"]
        )
    )


def judge(c: Case, job, limits) -> list[str]:
    """The reasons why this result is not acceptable."""
    from server.validate import validate

    if job.status == "infeasible" and (c.plans == 0 or c.maybe):
        text = c.text or "ngắn nhất giác được dài"
        return [] if re.search(text, job.error or "") else [f"message lacks /{text}/: {job.error}"]
    if job.status != "done":
        return [f"{job.status}: {job.error}"]
    if c.plans == 0:
        return ["found a plan for an impossible order"]
    bad = []
    for p in job.plans:
        result = {
            "markers": [{"marker_id": m["marker_id"], "spreads": m["spreads"]} for m in p["markers"]],
            "placements": [q for m in p["markers"] for q in m["placements"]],
        }
        check = validate(c.input, result, c.mode, limits, c.piece_rot)
        if not check["ok"]:
            bad.append(f"{p['id']} not valid: {check['errors'][0]['message']}")
    if len(job.plans) < c.plans:
        bad.append(f"{len(job.plans)} plans, expected {c.plans}")
    if len({signature(p) for p in job.plans}) < len(job.plans):
        bad.append("two plans are the same")
    texts = [
        p["name"] + p["description"] for p in job.plans if p["name"] != "Phương án thay thế"
    ]  # other mixes: the markers themselves tell them apart
    if len(set(texts)) < len(texts):
        bad.append("two plans carry the same text")
    fabric = [p["metrics"]["total_fabric_m"] for p in job.plans]
    if any(b < a - 1e-6 for a, b in zip(fabric, fabric[1:])):
        bad.append(f"not best first: {fabric}")
    if [p["recommended"] for p in job.plans] != [True] + [False] * (len(job.plans) - 1):
        bad.append("the first plan alone must be recommended")
    return bad


def run_case(name: str, default_budget: float):
    c = next(c for c in cases() if c.name == name)
    budget = c.budget or default_budget
    limits = dict(c.limits)
    try:
        if c.near:
            one = solve({**c.input, "order": {"XL": 1}}, c.mode, {}, default_budget)
            if not one.plans:
                return name, [f"probe: {one.error}"], ""
            limits["max_length"] = math.ceil(one.plans[0]["markers"][0]["length_mm"] * c.near * 10) / 10
        t = time.time()
        job = solve(c.input, c.mode, limits, budget, c.piece_rot)
        took = time.time() - t
        bad = judge(c, job, limits)
        # from 60 s on the budget is a hard limit; below, the final shortening and checks of very detailed outlines do not fit in it
        if took > budget + (1 if budget >= 60 else 20):
            bad.append(f"took {took:.1f} s of {budget:g} s")
        eff = f"{job.plans[0]['metrics']['efficiency']:.2f} %" if job.plans else (job.error or "")[:110]
        kinds = ", ".join(p["name"] for p in job.plans)
        return name, bad, f"{len(job.plans)} plans, {took:.1f} s, {eff}" + (f" [{kinds}]" if kinds else "")
    except Exception as e:
        return name, [f"{type(e).__name__}: {str(e)[:300]}"], ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--budget", type=float, default=10.0)
    ap.add_argument("--names", default="")
    ap.add_argument("--part", default="1/1", help="k/n: the k-th of n equal parts")
    ap.add_argument("--jobs", type=int, default=1, help="cases at the same time (each uses SOLVER_PROCS cores)")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    want = [w for w in a.names.split(",") if w]
    k, n = map(int, a.part.split("/"))
    names = [c.name for c in cases()]
    unknown = [w for w in want if not any(w[1:] == x if w[0] == "=" else w in x for x in names)]
    if unknown:
        ap.error("no such case: " + ", ".join(unknown))
    names = [x for x in names if not want or any(w[1:] == x if w[0] == "=" else w in x for w in want)][k - 1 :: n]
    if a.list:
        print("\n".join(names))
        return 0
    failed = []
    with ProcessPoolExecutor(a.jobs) as pool:
        for f in as_completed([pool.submit(run_case, x, a.budget) for x in names]):
            name, bad, info = f.result()
            failed += [name] * bool(bad)
            print(f"{'FAIL' if bad else 'ok':4s} {name:24s} {info}" + "".join("\n     - " + b for b in bad), flush=True)
    print(
        f"{len(names) - len(failed)} of {len(names)} cases passed"
        + (": failed " + ", ".join(sorted(failed)) if failed else "")
    )
    return 1 if failed or not names else 0


if __name__ == "__main__":
    sys.exit(main())
