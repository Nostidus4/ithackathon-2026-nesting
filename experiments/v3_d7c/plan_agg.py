import json, glob, numpy as np
R = {}
for f in glob.glob('../../results/bench/v3_d7c/plan_*.json'): R.update(json.load(open(f)))
base = {x['set']: x for x in json.load(open('/Users/mac/Documents/ITHackathon/results/dataset_analysis/dev50.json'))['baseline']}
print('| set | n | A_kit | rest density | lattice types used (w mm) | L lattice | L rest | L total | ratio to 6000 | all-lattice-types L |'); print('|'+'---|'*10)
for rho_rest in (0.836, 0.82):
  print('rest density', rho_rest)
  for s in sorted(base):
    if s not in {r['set'] for r in R.values()}: continue
    for dn in (0,1):
        n = base[s]['n']+dn; Akit = base[s]['A']; 
        ts = [r for r in R.values() if r['set']==s and r['n']==n]
        used=[]; Lsum=0; Aused=0
        for r in ts:
            Ar = r['area']*r['q']*n
            if r['w'] is None: continue
            dens = Ar/(r['w']*1500)
            if dens > rho_rest: used.append((r['type'], round(r['w']), round(dens,3))); Lsum += r['w']; Aused += Ar
        Lrest = (n*Akit - Aused)/(rho_rest*1500)
        print(f"| {s} | {n} | {Akit:.0f} | {rho_rest} | {used} | {Lsum:.0f} | {Lrest:.0f} | {Lsum+Lrest:.0f} | {(Lsum+Lrest)/6000:.3f} | baseline-density L {n*Akit/(0.836*1500):.0f} |")
