"""Where is the cloth lost: position (first and last end, top and bottom selvedge, middle), width of the gap, and the pieces around it. One-click results against the records."""

import sys, json, gzip, os, collections

F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [F, F + "/experiments"]
os.chdir(F)
import numpy as np, shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from record import load

OUTD = (
    F + "/results/weak_positions/"
)  # usage: weak_positions.py ROWS.jsonl (bench_final.py rows made with BENCH_KEEP=1)
geoms = lambda g: [x for x in (g.geoms if hasattr(g, "geoms") else [g]) if x.area > 0]


def analyse(o, raw, res, H=None):
    fab = 0
    w = collections.Counter()
    near = collections.Counter()
    pic = []
    name = {p["id"]: p for p in raw["pieces"]}
    for m in res["markers"]:
        q = [z for z in res["placements"] if z["marker_id"] == m["marker_id"]]
        P = [Polygon(z["vertices"]).buffer(0) for z in q]
        ids = [z.get("piece_id", z.get("id")) for z in q]
        x0 = min(p.bounds[0] for p in P)
        x1 = max(p.bounds[2] for p in P)
        L = x1 - x0
        v = sum(m["spreads"])
        fab += v * L * o.W
        big = max(p.area for p in P)
        tree = STRtree(P)
        gaps = []
        free = box(x0, 0, x1, o.W).difference(unary_union(P))
        wide = free.buffer(-10).buffer(10.5).intersection(free)
        w["narrow"] += v * (free.area - wide.area)
        for g in geoms(wide):
            b = g.bounds
            k = "end" if b[0] < x0 + 1 or b[2] > x1 - 1 else "edge" if b[1] < 1 or b[3] > o.W - 1 else "middle"
            w[k] += v * g.area
            gaps.append((k, g))
            r = []
            N = [i for i in tree.query(g.buffer(5)) if P[i].distance(g) < 5]
            c = [(P[i].buffer(8).intersection(g.boundary).length, i) for i in N]
            c.sort(reverse=True)
            s = tuple(sorted("L" if P[i].area > 0.25 * big else "s" for _, i in c[:2]))
            near["+".join(s) if len(s) == 2 else "one piece"] += v * g.area
            for l, i in c[:2]:
                near["id", ids[i]] += v * g.area / 2
        pic.append((v * L * o.W, m, P, gaps, x0, x1, free.area))
    return fab, w, near, pic


if __name__ == "__main__":
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MP

    R = {}
    for l in open(sys.argv[1]):
        r = json.loads(l)
        R[r["dataset"]] = r
    COL = {"end": "#d62728", "edge": "#ff9f1c", "middle": "#5b2a86"}
    T = {}
    for n, r in R.items():
        raw, o = load(n)
        out = []
        for tag, res in (
            ("one click", r["result"]),
            ("record", json.loads(gzip.open(f"results/records/{n}.json.gz").read())),
        ):
            fab, w, near, pic = analyse(o, raw, res)
            s = {k: 100 * w[k] / fab for k in ("end", "edge", "middle", "narrow")}
            tot = sum(s.values())
            N = {k: 100 * a / fab for k, a in near.items() if isinstance(k, str)}
            top = sorted(((a / fab * 100, k[1]) for k, a in near.items() if isinstance(k, tuple)), reverse=True)[:3]
            out.append((tag, tot, s, N, top, pic))
            T[n, tag] = (tot, s, N, top)
        fig, ax = plt.subplots(2, 1, figsize=(15, 7.5))
        for a, (tag, tot, s, N, top, pic) in zip(ax, out):
            _, m, P, gaps, x0, x1, fr = max(pic, key=lambda t: t[0])
            big = max(p.area for p in P)
            for p in P:
                a.add_patch(
                    MP(
                        np.array(p.exterior.coords) - [x0, 0],
                        fc="#dfe9f5" if p.area > 0.25 * big else "#f7f7f7",
                        ec="#55606b",
                        lw=0.5,
                    )
                )
            for k, g in gaps:
                a.add_patch(MP(np.array(g.exterior.coords) - [x0, 0], fc=COL[k], ec="none", alpha=0.85))
            a.set_xlim(0, x1 - x0)
            a.set_ylim(0, o.W)
            a.set_aspect("equal")
            a.set_xticks([])
            a.set_yticks([])
            a.set_title(
                f"{n}  {'Bấm một lần 10 phút' if tag == 'one click' else 'Kỷ lục'}: {100 - tot:.2f}%  |  vải thừa: giữa {s['middle']:.1f}, mép {s['edge']:.1f}, hai đầu {s['end']:.1f}, khe hẹp {s['narrow']:.1f} (% vải)",
                fontsize=11,
            )
        fig.text(
            0.5,
            0.01,
            "Tím: hở giữa    Cam: hở ở mép trên/dưới    Đỏ: hở hai đầu    Xanh nhạt: mảnh lớn    (sơ đồ tốn vải nhất của đơn)",
            ha="center",
        )
        fig.tight_layout(rect=(0, 0.03, 1, 1))
        fig.savefig(OUTD + n + ".png", dpi=110)
        plt.close(fig)
    print("order | one click: loss = middle edge end narrow | record the same | difference")
    for n in sorted(R, key=lambda n: -T[n, "one click"][0]):
        a, b = T[n, "one click"], T[n, "record"]
        print(
            "%-9s" % n[:9],
            *[
                "%.2f = " % t[0] + " ".join("%.2f" % t[1][k] for k in ("middle", "edge", "end", "narrow"))
                for t in (a, b)
            ],
            "diff " + " ".join("%+.2f" % (a[1][k] - b[1][k]) for k in ("middle", "edge", "end", "narrow")),
            sep=" | ",
        )
        print(
            "          neighbours",
            {k: round(v, 2) for k, v in sorted(a[2].items(), key=lambda t: -t[1])},
            "pieces",
            [(round(x, 2), y) for x, y in a[3]],
        )
    for t in ("one click", "record"):
        print(
            t,
            "mean",
            {k: round(float(np.mean([T[n, t][1][k] for n in R])), 2) for k in ("middle", "edge", "end", "narrow")},
        )
