import json, os, re, sys, collections
R = "/Users/mac/Documents/ITHackathon/results/bench"
S = f"{R}/sparrow_s1"


def jl(p):
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


old = {json.loads(l)["set"]: json.loads(l) for l in open(f"{R}/sparrow_ref/a120_summary.jsonl")}


def good(r, k):
    """exact-valid AND oracle-valid, or made so by oracle_repair"""
    ev = r["raw_valid"] if k == "raw" else r.get("peel_valid")
    return bool((ev and r.get(f"oracle_{k}")) or r.get(f"repair_{k}_ok"))


def best_a(rows):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["set"]].append(r)
    out = {}
    for s, rs in by.items():
        ok = [r for r in rs if r.get("status") == "ok" and r["fits"] and good(r, "raw")]
        if ok:
            b = max(ok, key=lambda r: r["n_target"])
            out[s] = dict(n=b["n_target"], dens=b["density_raw"], valid=True, oracle=b.get("oracle_raw"),
                          repair=b.get("repair_raw_ok"), ntried=len(rs), wall=sum(r["wall_s"] for r in rs))
        else:
            out[s] = dict(n=0, dens=None, valid=False, ntried=len(rs))
    return out


def single(rows):  # b / c : one run, peel
    out = {}
    for r in rows:
        if r.get("status") != "ok":
            continue
        if r["fits"] and good(r, "raw"):
            n, dens, orc, rep = r["n_target"], r["density_raw"], r.get("oracle_raw"), r.get("repair_raw_ok")
        elif good(r, "peel"):
            n, dens, orc, rep = r["peel_n"], r["peel_density"], r.get("oracle_peel"), r.get("repair_peel_ok")
        else:
            n, dens, orc, rep = 0, None, None, None
        out[r["set"]] = dict(n=n, dens=dens, valid=n > 0, oracle=(orc if not rep else "repaired"), repair=rep, target=r["n_target"],
                             sp_dens=r["sp_density"], len=r["len"], peel_n=r["peel_n"], wall=r["wall_s"],
                             up=r["uptime_start"])
    return out


A = {}
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/src")
from nesting.instance import load_instance  # noqa: E402
for _s in old:
    A[_s] = load_instance(f"/Users/mac/Documents/ITHackathon/data/official_repo/train/{_s}.json").A_set


def warm(rows):
    out = {}
    for r in rows:
        if r.get("status") != "ok":
            continue
        n = r.get("final_n", 0)
        L = r.get("final_len")
        dens = (n * A[r["set"]] / (L * 1500.0)) if (n and L) else None
        out[r["set"]] = dict(n=n, dens=dens, len=L, valid=r.get("final_valid"), oracle=r.get("oracle"),
                             peel_n=r.get("peel_n"), target=r["n_target"], wall=r.get("wall_s"))
    return out


def main():
    cfg = {
        "old": {s: dict(n=d["best_n"], dens=d["best_res"]["density"], valid=d["best_res"]["valid"]) for s, d in old.items()},
        "a": best_a(jl(f"{S}/a_s1.jsonl")),
        "b": single(jl(f"{S}/b_s3.jsonl")),
        "b2": warm(jl(f"{S}/b2_warm.jsonl")),
        "b3": warm(jl(f"{S}/b3_warm.jsonl")),
        "c3": warm(jl(f"{S}/c3_warm.jsonl")),
        "c": single(jl(f"{S}/c_s4.jsonl")),
    }
    sets = [s for s in sorted(old) if any(s in cfg[k] for k in ("a", "b", "b2", "b3", "c", "c3"))]
    UB = {s: old[s]["UB"] for s in old}
    print("set UB | " + " | ".join(f"{k}: n n/UB dens ok" for k in cfg))
    for s in sets:
        row = [s, UB[s]]
        for k, d in cfg.items():
            x = d.get(s)
            if not x:
                row.append("-")
            else:
                dd = x.get("dens")
                row.append(f"{x['n']} {x['n']/UB[s]:.3f} {('%.3f' % dd) if dd else '-'} {x.get('valid')}/{x.get('oracle')}")
        print(" | ".join(map(str, row)))
    print("MEAN n/UB (paired on sets present in each cfg):")
    for k, d in cfg.items():
        ss = [s for s in sets if s in d]
        if ss:
            print(k, len(ss), "all-sets mean %.4f" % (sum(d[s]["n"] / UB[s] for s in ss) / len(ss)),
                  "| same-sets-as-old %.4f" % (sum(old[s]["best_n"] / UB[s] for s in ss) / len(ss)))
    return cfg


if __name__ == "__main__":
    main()
