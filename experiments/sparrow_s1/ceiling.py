import json, re, os, sys
R = "/Users/mac/Documents/ITHackathon/results/bench/sparrow_s1"
TS = [30, 60, 120, 300, 600, 900, 1200]
rx = re.compile(r"\[(\d+):(\d+):(\d+)\].*?(?:dens: |\| )([\d.]+)%")


def traj(path):
    pts = []
    for l in open(path):
        if "[EXPL] feasible" in l or "[CMPR] success" in l:
            m = rx.search(l)
            if m:
                h, mi, s, d = m.groups()
                pts.append((int(h) * 3600 + int(mi) * 60 + int(s), float(d)))
    return pts


def at(pts, t):
    v = [d for tt, d in pts if tt <= t]
    return max(v) if v else None


def load():
    rows = [json.loads(l) for l in open(f"{R}/ceil.jsonl")] if os.path.exists(f"{R}/ceil.jsonl") else []
    out = []
    for r in rows:
        s, n = r["set"], r["n_target"]
        pts = traj(f"{R}/ceil/{s}_n{n}/output/log.txt")
        snaps = {int(k): v for k, v in (r.get("snaps") or {}).items()}
        out.append(dict(r=r, pts=pts, snaps=snaps))
    return out


if __name__ == "__main__":
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data = load()
    print("set UB n_target(0.9UB) | sparrow density % at", TS, "| peel n at snaps | final")
    fig, ax = plt.subplots(figsize=(8, 5))
    for d in data:
        r = d["r"]
        dens = [at(d["pts"], t) for t in TS]
        sn = d["snaps"]
        pn = [sn.get(t, {}).get("peel_n") if t < 1200 else r.get("peel_n") for t in TS]
        print(r["set"], r["UB"], r["n_target"], dens, pn, "final: fits", r["fits"], "len %.0f" % r["len"], "peel_n", r["peel_n"],
              "valid", r.get("raw_valid"), r.get("peel_valid"), "oracle", r.get("oracle_raw"), r.get("oracle_peel"))
        xs = [t for t, _ in d["pts"]]
        ax.plot(xs, [v for _, v in d["pts"]], label=f"{r['set'][-6:]} (n={r['n_target']}, UB={r['UB']})", lw=1.2)
    ax.set_xscale("log"); ax.set_xlabel("time (s)"); ax.set_ylabel("sparrow density (%) best feasible")
    ax.axvline(120, color="grey", ls=":", lw=0.8)
    ax.axhline(90, color="red", ls="--", lw=0.8)
    ax.grid(alpha=.3); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(f"{R}/ceiling_density_vs_time.png", dpi=140)
