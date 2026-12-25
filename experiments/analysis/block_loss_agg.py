"""Aggregate results/dataset_analysis/block_loss_out/*.json -> results/dataset_analysis/block_loss_summary.csv + print high/low means."""
import json,glob,csv,numpy as np
R='/Users/mac/Documents/ITHackathon/results/dataset_analysis/'
rows=[]
for f in sorted(glob.glob(R+'block_loss_out/*.json')):
    r=json.load(open(f)); s=r['strict']; l=r['loose']
    m=lambda k:(s[k]+l[k])/2
    row=dict(set=r['set'],util=r['util_xu'],gap=r['gap'],wall=s['wall'],frag_s=s['frag'],frag_l=l['frag'],
      frag_lt10=m('frag_lt10'),frag_10_40=m('frag_10_40'),frag_ge40=m('frag_ge40'),fillreg_s=s['fill'],fillreg_l=l['fill'],
      gaincap_s=s['gain_capped'],gaincap_l=l['gain_capped'],fitkit_s=s['fit_kit_share'],fitkit_l=l['fit_kit_share'],
      pocket=(m('pocket_frag')+m('pocket_fill')),void_nonwall=r_nw if (r_nw:=m('frag')+m('fill')) else 0,minw=r['minw_mm'],nfit_types=s['nfit_types'],
      fit_types=','.join(sorted(s['fit_types'])))
    rows.append(row)
w=csv.DictWriter(open(R+'block_loss_summary.csv','w'),fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
rows.sort(key=lambda r:-r['util'])
for r in rows: print(r['set'],f"u={r['util']:.3f} gap={r['gap']:.3f} wall={r['wall']:.3f} frag={r['frag_s']:.3f}/{r['frag_l']:.3f} (<10:{r['frag_lt10']:.3f},10-40:{r['frag_10_40']:.3f},>=40:{r['frag_ge40']:.3f}) fillreg={r['fillreg_s']:.3f}/{r['fillreg_l']:.3f} gaincap={r['gaincap_s']:.4f}/{r['gaincap_l']:.4f} fitkit={r['fitkit_s']:.3f}/{r['fitkit_l']:.3f} pocket={r['pocket']:.3f} nfit={r['nfit_types']} minw={r['minw']:.0f}")
hi=[r for r in rows if r['util']>=0.85]; lo=[r for r in rows if r['util']<0.82]
for nm,g in (('HIGH',hi),('LOW',lo)):
    if g: print(nm,len(g),{k:round(float(np.mean([(r[k]) for r in g])),4) for k in ['util','gap','wall','frag_s','frag_l','frag_lt10','frag_10_40','frag_ge40','fillreg_s','fillreg_l','gaincap_s','gaincap_l','pocket']})
