#!/usr/bin/env python3
"""Markdown tables from stage1.json (offline modes) and stage2.json (paired solver runs).
usage: report.py stage1 STAGE1_JSON | stage2 STAGE2_JSON"""
import json, sys, statistics as st

kind, path = sys.argv[1], sys.argv[2]
d = json.load(open(path))
if kind == "stage1":
    modes = [m for m in ("xpush", "full", "lp", "lp+full", "slp", "slp-rot") if m in d[0]]
    print("| mode | mean mm | median | min | max | mean s | max s | valid, same n |")
    print("|---|---|---|---|---|---|---|---|")
    for m in modes:
        g = [r[m]["gain_mm"] for r in d]; t = [r[m]["secs"] for r in d]
        ok = sum(1 for r in d if r[m]["validate"]["valid"] and r[m]["validate"]["n"] == r[m].get("n_in"))
        print(f"| {m} | {st.mean(g):.1f} | {st.median(g):.1f} | {min(g):.1f} | {max(g):.1f} | {st.mean(t):.1f} | {max(t):.1f} | {ok}/{len(d)} |")
    print()
    print("| set | " + " | ".join(modes) + " |")
    print("|---|" + "---|" * len(modes))
    for r in d:
        print(f"| {r['set']} | " + " | ".join(f"{r[m]['gain_mm']:.1f}" for m in modes) + " |")
else:
    by = {}
    for r in d:
        by.setdefault(r["set"], {})[r["tag"]] = r
    print("| set | UB | n base | n flag | util base | util flag | excess (phase B, base log) | compactions: n, excess before -> after, s | squeeze commit | valid | load b/f |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    w = t = l = 0
    for s, v in by.items():
        b, f = v.get("base"), v.get("flag")
        if not (b and f): continue
        dn = f["n"] - b["n"]; w += dn > 0; l += dn < 0; t += dn == 0
        comp = "; ".join(f"{c[0]}: {c[1]:.0f}->{c[2]:.0f}, {c[3]:.1f}s" for c in f["compacts"][:3]) + (f" (+{len(f['compacts'])-3} more)" if len(f["compacts"]) > 3 else "")
        print(f"| {s} | {b['ub']} | {b['n']} | {f['n']} | {b['util']:.4f} | {f['util']:.4f} | {b['phaseB_excess']} | {comp} (total {f['compact_secs']:.1f}s) | {f['squeeze_commit']} | {b['valid'] and f['valid']} | {b['load']:.1f}/{f['load']:.1f} |")
    print(f"\nflag vs base: wins {w}, ties {t}, losses {l}; kits gained {sum(v['flag']['n']-v['base']['n'] for v in by.values() if 'flag' in v and 'base' in v)}")
