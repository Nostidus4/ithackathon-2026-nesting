#!/usr/bin/env python3
"""V3-D19 stage 1: offline `kas recompress` on dumped n+1 plans (sequential, one process at a time).
usage: stage1.py KAS_BIN PLAN_DIR TRAIN_DIR OUT_JSON LABEL --time S [--window MM] [--threads N] [--then-lp] [--attempt S] [--sets a,b]
Plan files are named set_XXXXXX_nNN_exEEE.E_0.json; the file list is the 6 plans of results/v3_d15/dumps_eval.json."""
import json, subprocess, sys, os, time, argparse
ap = argparse.ArgumentParser()
ap.add_argument('kas'); ap.add_argument('plans'); ap.add_argument('train'); ap.add_argument('out'); ap.add_argument('label')
ap.add_argument('--time', default='20'); ap.add_argument('--window'); ap.add_argument('--threads', default='2')
ap.add_argument('--then-lp', action='store_true'); ap.add_argument('--attempt', default='8'); ap.add_argument('--sets')
ap.add_argument('--seed', default='0'); ap.add_argument('--win-width'); ap.add_argument('--win-pitch'); ap.add_argument('--sep'); ap.add_argument('--widen'); ap.add_argument('--step0')
a = ap.parse_args()
FILES = {'set_000173': 'set_000173_n20_ex118.7_0.json', 'set_000287': 'set_000287_n12_ex87.8_0.json',
         'set_000408': 'set_000408_n17_ex79.1_0.json', 'set_000583': 'set_000583_n9_ex92.1_0.json',
         'set_000621': 'set_000621_n17_ex78.1_0.json', 'set_000888': 'set_000888_n13_ex84.4_0.json'}
sets = a.sets.split(',') if a.sets else list(FILES)
rows = json.load(open(a.out)) if os.path.exists(a.out) else []
for s in sets:
    outp = f'/tmp/d19_{s}_{a.label}.json'
    cmd = [a.kas, 'recompress', '--instance', f'{a.train}/{s}.json', '--layout', f'{a.plans}/{FILES[s]}', '--out', outp,
           '--time', a.time, '--threads', a.threads, '--attempt', a.attempt, '--seed', a.seed]
    if a.window: cmd += ['--window', a.window]
    for f in ('win_width','win_pitch','sep','widen','step0'):
        if getattr(a, f): cmd += ['--' + f.replace('_','-'), getattr(a, f)]
    if a.then_lp: cmd += ['--then-lp', '--compact-time', '20']
    t = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    try:
        r = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        r = {'error': (p.stderr or p.stdout)[-300:]}
    # re-validate with the exact CLI validator (extent <= L plans only matter, but report anyway)
    v = subprocess.run([a.kas, 'validate', '--instance', f'{a.train}/{s}.json', '--output', outp, '--json'], capture_output=True, text=True)
    try: r['validator'] = {k: json.loads(v.stdout)[k] for k in ('valid', 'n', 'min_gap', 'codes')}
    except Exception: r['validator'] = None
    r.update({'set': s, 'label': a.label, 'wall': time.time() - t, 'load': os.getloadavg()[0]})
    rows.append(r)
    print(s, a.label, {k: r.get(k) for k in ('excess_before', 'excess_after', 'gain_mm', 'fits', 'valid', 'attempts', 'successes', 'secs')}, flush=True)
    json.dump(rows, open(a.out, 'w'), indent=1)
