"""End-to-end stress of user limits through the same Job path as the web app (needs ENGINE_BIN).
python experiments/stress_limits.py BUDGET [dataset] [name-substring ...]     (takes the machine-wide bench lock)
Every scenario must end either 'done' with all plans valid, or 'infeasible' with a clear Vietnamese message while the
limits really cannot be met. Prints one row per scenario; exit code 1 when a scenario is invalid/error."""

import fcntl, json, sys, time

sys.path.insert(0, ".")
from server.jobs import Job

lock = open("/tmp/finals_bench.lock", "w")
print("waiting for the machine lock", file=sys.stderr)
fcntl.flock(lock, fcntl.LOCK_EX)
B = float(sys.argv[1])
DS = sys.argv[2] if len(sys.argv) > 2 else "Z80252"
only = sys.argv[3:]
raw = json.load(open(f"data/{DS}.json"))
S = list(raw["order"])


def sc(name, mode="free", lim=None, order=None, rot=None, **kw):
    return dict(name=name, mode=mode, lim=lim or {}, order=order, rot=rot, **kw)


SC = [sc("free-nolimit")]
for L in (6000, 4000, 3000, 2000, 1000):
    SC.append(sc(f"len{L}", lim={"max_length": L}))
SC += [
    sc("sets1", lim={"max_sets": 1}),
    sc("sets2", lim={"max_sets": 2}),
    sc("layers3", lim={"max_layers": 3}),
    sc("layers1", lim={"max_layers": 1}),
    sc("sets1-layers2-len1500", lim={"max_sets": 1, "max_layers": 2, "max_length": 1500}),
]
for m in ("one_way", "per_set"):
    SC += [sc(f"{m}-len3000", m, {"max_length": 3000}), sc(f"{m}-sets2", m, {"max_sets": 2}), sc(f"{m}-nolimit", m)]
SC += [
    sc("single-size", order={S[1]: 37}),
    sc("qty-1to5", order={S[0]: 1, S[1]: 2, S[2]: 3, S[3]: 5}),
    sc("qty-primes", order={S[0]: 7, S[1]: 11, S[2]: 13, S[3]: 17}),
    sc(
        "qty-primes-sets2-len2000",
        lim={"max_sets": 2, "max_length": 2000},
        order={S[0]: 7, S[1]: 11, S[2]: 13, S[3]: 17},
    ),
    sc("missing-size", order={S[0]: 20, S[2]: 30}),
    sc("tiny-table", lim={"max_length": 200}),
    sc("table-below-one-set", lim={"max_length": 400}),
    sc("rot-fixed", rot=[{"size": s, "id": raw["pieces"][0]["id"], "angle": 180} for s in S]),
    sc("one-set-each", order={s: 1 for s in S}, lim={"max_length": 4000}),
]
for t in ("len-just-above-1set", "len-just-below-1set"):
    SC.append(sc(t, probe=True))
bad = 0
rows = []
one = None
for c in SC:
    if only and not any(o in c["name"] for o in only):
        continue
    lim = dict(c["lim"])
    if c.get("probe"):
        if one is None:  # shortest single-set length of the largest size, probed with a short budget
            j = Job(
                {
                    "kind": "plan",
                    "input": {**raw, "order": {S[-1]: 1}},
                    "mode": "free",
                    "limits": {},
                    "time_budget_s": 8,
                }
            )
            j.run()
            one = j.plans[0]["markers"][0]["length_mm"]
        lim["max_length"] = one * (1.003 if "above" in c["name"] else 0.985)
    inp = {**raw, "order": c["order"]} if c["order"] else raw
    j = Job({"kind": "plan", "input": inp, "mode": c["mode"], "limits": lim, "piece_rot": c["rot"], "time_budget_s": B})
    t = time.time()
    j.run()
    st = j.status
    ok = all(p["validation"]["ok"] for p in j.plans) if j.plans else None
    eff = j.plans[0]["metrics"]["efficiency"] if j.plans else float("nan")
    mk = [(m["length_mm"], sum(m["counts"].values()), m["layers"]) for m in j.plans[0]["markers"]] if j.plans else []
    worst = max((m[0] for m in mk), default=0)
    sets = max((m[1] for m in mk), default=0)
    lay = max((max(p["markers"][i]["spreads"]) for p in j.plans[:1] for i in range(len(mk))), default=0)
    flag = ""
    if st == "error" or (st == "done" and not ok):
        flag = "FAIL"
    if st == "done" and lim.get("max_length") and worst > lim["max_length"] + 1e-6:
        flag = "FAIL-LEN"
    if st == "infeasible" and not j.error:
        flag = "FAIL-NOMSG"
    bad += bool(flag)
    rows.append(
        dict(
            name=c["name"],
            status=st,
            valid=ok,
            eff=eff,
            plans=len(j.plans),
            maxlen=worst,
            maxsets=sets,
            maxspread=lay,
            n_markers=len(mk),
            sec=round(time.time() - t),
            err=j.error,
            flag=flag,
        )
    )
    r = rows[-1]
    print(
        f"{r['name']:26s} {st:10s} valid={ok} eff={eff:6.2f} plans={r['plans']} maxlen={worst:7.0f}/{lim.get('max_length')} sets={sets}/{lim.get('max_sets')} spread={lay}/{lim.get('max_layers')} mk={len(mk)} {r['sec']}s {flag} {(j.error or '')[:110]}",
        flush=True,
    )
json.dump(rows, open(f"/tmp/stress_{DS}_{int(B)}.json", "w"), indent=1)
sys.exit(1 if bad else 0)
