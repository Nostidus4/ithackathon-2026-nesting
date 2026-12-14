"""Shared helpers for the dev200 analysis (single-threaded, light)."""
import json, re, os, math
ROOT = "/Users/mac/Documents/ITHackathon"
BENCH = f"{ROOT}/results/bench/dev200/s0"
OUT = f"{ROOT}/results/bench/dev200/analysis"
TRAIN = f"{ROOT}/data/official_repo/train"

def load_summary():
    rows = {}
    for l in open(f"{BENCH}/summary.jsonl"):
        l = l.strip()
        if not l.startswith("{"): continue
        d = json.loads(l)
        if "set" not in d: continue
        rows[(d["set"], d["cfg"])] = d
    return rows

def parse_log(path):
    """-> dict(commits=[(t,n,phaseB?)], done_n, wall, fallback_n, ub, excess)"""
    r = dict(commits=[], done_n=None, wall=None, fallback_n=None, ub=None, excess=None, phaseB_n=None)
    inB = False
    for l in open(path):
        m = re.search(r"fallback n=(\d+)/(\d+)", l)
        if m: r["fallback_n"], r["ub"] = int(m[1]), int(m[2])
        m = re.search(r"\[\s*([\d.]+)s\] commit n=(\d+)/(\d+)", l)
        if m: r["commits"].append((float(m[1]), int(m[2]), inB))
        m = re.search(r"phase B: n=(\d+) next plan excess=([\d.]+) mm", l)
        if m: inB = True; r["phaseB_n"] = int(m[1]); r["excess"] = float(m[2])
        m = re.search(r"done n=(\d+)/(\d+) source=\S+ wall=([\d.]+)s", l)
        if m: r["done_n"], r["wall"] = int(m[1]), float(m[3])
    return r

def infer_blocks(pl, Q):
    """Blocks from output order: block of k kits has k*Q placements, set_ids in [a, a+k-1]."""
    blocks, i, N = [], 0, len(pl)
    while i < N:
        a = pl[i]["set_id"]
        ok = False
        for k in (1, 2, 3, 4, 5, 6):
            seg = pl[i:i + k * Q]
            if len(seg) < k * Q: break
            ids = {p["set_id"] for p in seg}
            nxt = pl[i + k * Q]["set_id"] if i + k * Q < N else None
            if ids == set(range(a, a + k)) and (nxt is None or nxt == a + k):
                blocks.append((i, i + k * Q, k)); i += k * Q; ok = True; break
        if not ok:
            return blocks, False
    return blocks, True
