"""usage: drive.py <stage> ; stages: speed, s4, a, b, c, ceil   (resumable)"""
import json, sys, os
import lib
from lib import *

SETS15 = ["set_000033", "set_000041", "set_000278", "set_000400", "set_000459",  # mandated
          "set_000048", "set_000096", "set_000249", "set_000264", "set_000270",
          "set_000412", "set_000590", "set_000787", "set_000925", "set_000537", "set_000070"]
CEIL = ["set_000278", "set_000400", "set_000041", "set_000033", "set_000459", "set_000096", "set_000264", "set_000070"]
S4SETS = ["set_000033", "set_000278", "set_000459", "set_000264", "set_000412"]


def old():
    return {json.loads(l)["set"]: json.loads(l) for l in open(f"{ROOT}/results/bench/sparrow_ref/a120_summary.jsonl")}


def best_split():
    p = f"{OUT}/best_split.json"
    return json.load(open(p)) if os.path.exists(p) else dict(expl=96, cmpr=24)


if __name__ == "__main__":
    st = sys.argv[1]
    O = old()
    if st == "speed":
        # same instance, same n, same time, same seed; old build vs native vs simd, 2 workers, then simd 6 workers
        s, n = "set_000278", 19
        for b, w in [("old", 2), ("native", 2), ("simd", 2), ("simd", 6)]:
            tag = "speed"
            r = run_sparrow(s, n, f"speed_{b}_w{w}", tlim=60, binname=b, workers=w)
            log(r, "speed")
    if st == "s4":
        for s in S4SETS:
            n = O[s]["best_n"] + 1
            for e, c in [(96, 24), (60, 60), (36, 84)]:
                tag = f"s4_{e}_{c}"
                if (s, n) in done_keys(tag):
                    continue
                r = run_sparrow(s, n, tag, expl=e, cmpr=c)
                log(r, tag)
    if st == "a":  # S1 only: separate runs for n and n+1, 120s each, 6 workers native
        for s in SETS15:
            for n in (O[s]["best_n"], O[s]["best_n"] + 1):
                if (s, n) in done_keys("a_s1"):
                    continue
                r = run_sparrow(s, n, "a_s1", tlim=120)
                log(r, "a_s1")
    if st == "b":  # S1+S3 one run n+1 peel
        for s in SETS15:
            n = O[s]["best_n"] + 1
            if (s, n) in done_keys("b_s3"):
                continue
            r = run_sparrow(s, n, "b_s3", tlim=120)
            log(r, "b_s3")
    if st == "c":  # S1+S3+S4best
        bs = best_split()
        for s in SETS15:
            n = O[s]["best_n"] + 1
            if (s, n) in done_keys("c_s4"):
                continue
            r = run_sparrow(s, n, "c_s4", expl=bs["expl"], cmpr=bs["cmpr"])
            log(r, "c_s4")
    if st == "b2":  # S1 + peel + warm-start, 60+60 s
        for s in SETS15:
            n = O[s]["best_n"] + 1
            if (s, n) in done_keys("b2_warm"):
                continue
            r = run_peel_warm(s, n, "b2tmp", 60, 60)
            log(r, "b2_warm")
    if st == "b3":  # S1 + (n+1 run 60s) -> drop exactly one kit -> warm start n for 60 s
        for s in SETS15:
            n = O[s]["best_n"] + 1
            if (s, n) in done_keys("b3_warm"):
                continue
            r = run_peel_warm(s, n, "b3tmp", 60, 60, force_drop=True)
            log(r, "b3_warm")
    if st == "ceil":
        bs = best_split()
        T = 1200
        e = int(T * bs["expl"] / 120); c = T - e
        for s in CEIL:
            UB = O[s]["UB"]
            n = math.ceil(0.9 * UB)
            if (s, n) in done_keys("ceil"):
                continue
            r = run_sparrow(s, n, "ceil", expl=e, cmpr=c, snaps=[30, 60, 120, 300, 600, 900, 1200])
            log(r, "ceil")

    if st == "ceilfix":  # from each 1200 s final that does not fit: drop 1 kit, warm 120 s
        for l in open(f"{OUT}/ceil.jsonl"):
            c = json.loads(l)
            s, n = c["set"], c["n_target"]
            if c["fits"] or (s, n) in done_keys("ceilfix"):
                continue
            r = drop_warm_from_final(s, n, f"{OUT}/ceil/{s}_n{n}/output/final_{s}_n{n}.json", "ceilfix_tmp", 120)
            log(r, "ceilfix")

    if st == "c3":  # S1 + S3(drop-1 + warm) + S4 best split (50/50 inside both stages)
        bs = best_split()
        for s in SETS15:
            n = O[s]["best_n"] + 1
            if (s, n) in done_keys("c3_warm"):
                continue
            r = run_peel_warm(s, n, "c3tmp", 60, 60, force_drop=True, frac_expl=bs["expl"] / (bs["expl"] + bs["cmpr"]))
            log(r, "c3_warm")

    if st == "ceilfix2":  # for non-fitting ones: (drop 2, 120 s) and (drop 1, 300 s)
        for l in open(f"{OUT}/ceil.jsonl"):
            c = json.loads(l)
            s, n = c["set"], c["n_target"]
            fx = [json.loads(x) for x in open(f"{OUT}/ceilfix.jsonl")]
            f1 = [x for x in fx if x["set"] == s][0]
            if f1["fits"]:
                continue
            src = f"{OUT}/ceil/{s}_n{n}/output/final_{s}_n{n}.json"
            for drop, t2, tag in [(2, 120, "ceilfix_d2"), (1, 300, "ceilfix_d1_300")]:
                if (s, n) in done_keys(tag):
                    continue
                r = drop_warm_from_final(s, n, src, tag + "_tmp", t2, drop=drop)
                log(r, tag)
