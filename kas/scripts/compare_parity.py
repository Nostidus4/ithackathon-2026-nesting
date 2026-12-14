#!/usr/bin/env python3
"""GATE 1 comparison: Rust validate-batch vs Python exact (and node oracle).

Usage (repo root): .venv/bin/python kas/scripts/compare_parity.py [--bin kas/target/release/validate-batch]
Criteria: (a) verdict == python verdict, (b) same error-code counts, (c) |min_gap diff| <= 1e-9 and n equal,
(d) oracle: python-valid layouts where oracle says invalid are the known `ft` false positives (listed, and
checked against nothing here -- see compare output); python-invalid must be oracle-invalid except documented groups.
"""
import argparse, json, os, subprocess, sys, tempfile
from collections import Counter, defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FIX = os.path.join(ROOT, "kas", "tests", "fixtures", "parity")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(ROOT, "kas", "target", "release", "validate-batch"))
    ap.add_argument("--manifest", default=os.path.join(FIX, "manifest.json"))
    a = ap.parse_args()
    man = json.load(open(a.manifest))
    out = os.path.join(tempfile.gettempdir(), "kas_parity_rust.json")
    r = subprocess.run([a.bin, a.manifest, "--out", out], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr); sys.exit(2)
    rust = {x["id"]: x for x in json.load(open(out))["results"]}
    tot = Counter(); bad = []
    gap_max = 0.0
    for e in man:
        rr, py = rust[e["id"]], e["py"]
        if "error" in rr:
            bad.append((e["id"], "rust error " + rr["error"])); continue
        tot["n"] += 1
        ok = True
        if rr["valid"] != py["valid"]:
            ok = False; bad.append((e["id"], f"verdict rust={rr['valid']} py={py['valid']}")); tot["verdict_mismatch"] += 1
        elif rr["n"] != py["n"]:
            ok = False; bad.append((e["id"], f"n rust={rr['n']} py={py['n']}"))
        if rr["codes"] != py["codes"]:
            ok = False; tot["codes_mismatch"] += 1; bad.append((e["id"], f"codes rust={rr['codes']} py={py['codes']}"))
        mg_r, mg_p = rr["min_gap"], py["min_gap"]
        if (mg_r is None) != (mg_p is None):
            ok = False; bad.append((e["id"], f"min_gap None mismatch {mg_r} {mg_p}"))
        elif mg_r is not None:
            d = abs(mg_r - mg_p); gap_max = max(gap_max, d if (py["valid"] or abs(mg_p) < 1e3) else 0)
            if d > 1e-9:
                ok = False; bad.append((e["id"], f"min_gap rust={mg_r!r} py={mg_p!r}")); tot["gap_mismatch"] += 1
        tot["ok" if ok else "fail"] += 1
    print("parity vs python exact:", dict(tot), "max|dgap|=%.3g" % gap_max)
    for b in bad[:40]:
        print("  ", b)
    # oracle
    oc = Counter(); fp = []
    for e in man:
        if "oracle" not in e:
            continue
        pv, ov = e["py"]["valid"], e["oracle"]["valid"]
        oc[(e["group"], pv, ov)] += 1
        if pv and not ov:
            fp.append(e["id"])
    print("oracle (group, py_valid, oracle_valid):")
    for k, v in sorted(oc.items()):
        print("  ", k, v)
    print("py-valid but oracle-invalid (ft false positives expected):", len(fp))
    t = sum(x["secs"] for x in rust.values() if "secs" in x)
    print("total rust validate secs %.2f over %d layouts" % (t, len(rust)))
    sys.exit(1 if tot["fail"] else 0)


if __name__ == "__main__":
    main()
