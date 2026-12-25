import json, numpy as np
R=[json.loads(l) for l in open("/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/results/bench/v5_p5_spill/spill.jsonl")]
d={r["set"]:r for r in R}; R=list(d.values()); N=len(R)
print("sets",N,"validated +1:",sum(r["valid_plus1"] for r in R))
hs=np.array([max(r["evA"]["hole_share"],r["evB"]["hole_share"]) for r in R]); hA=np.array([r["evA"]["hole_share"] for r in R])
print("hole share A (holes-first) pct of A_kit: mean %.1f median %.1f p10 %.1f p90 %.1f max %.1f"%tuple(100*np.array([hA.mean(),np.median(hA),*np.percentile(hA,[10,90]),hA.max()])))
print("hole share >=50%%: %d, >=80%%: %d"%((hA>=.5).sum(),(hA>=.8).sum()))
tail=np.array([r["tail"] for r in R]); print("free tail mm: mean %.0f median %.0f"%(tail.mean(),np.median(tail)))
sf=[];
for r in R:
    ev=min((r["evA"],r["evB"]),key=lambda e:(e["n_missing"]>0,e["shortfall"] if e["shortfall"] is not None else 1e9))
    sf.append(ev["shortfall"] if ev["shortfall"] is not None else np.nan)
sf=np.array(sf); ok=~np.isnan(sf)
print("all placed (incl. 600mm virtual ext):",ok.sum(),"; shortfall mm (greedy, actual) median %.0f p10 %.0f p25 %.0f min %.0f"%(np.nanmedian(sf),*np.nanpercentile(sf,[10,25]),np.nanmin(sf)))
# estimate: remaining area not in holes / (1500*0.8) - tail
est=np.array([(r["evA"]["rem_area_est_frac"]*r["ak"]/(1500*0.8))-r["tail"] for r in R]); print("ESTIMATE shortfall (rem area/(1500*.8) - tail) mm: median %.0f p10 %.0f min %.0f; <=30mm: %d; <=0: %d"%(np.median(est),np.percentile(est,10),est.min(),(est<=30).sum(),(est<=0).sum()))
ex=np.array([r["excess"] if r["excess"] is not None else np.nan for r in R]); m=~np.isnan(ex)&ok
print("excess logged: have",(~np.isnan(ex)).sum(),"median %.0f"%np.nanmedian(ex))
if m.sum()>3: print("corr(excess, greedy shortfall)=%.2f ; corr(excess, hole share)=%.2f ; corr(excess, est shortfall)=%.2f"%(np.corrcoef(ex[m],sf[m])[0,1],np.corrcoef(ex[~np.isnan(ex)],hA[~np.isnan(ex)])[0,1],np.corrcoef(ex[~np.isnan(ex)],est[~np.isnan(ex)])[0,1]))
for t in (50,100,200):
    s=(ex<=t); print("E<=%d: %d sets, validated +1: %d, mean greedy shortfall %.0f, mean hole share %.1f%%"%(t,s.sum(),sum(r["valid_plus1"] for r,x in zip(R,s) if x),np.nanmean(sf[s]) if s.any() else 0,100*hA[s].mean() if s.any() else 0))
print("mean util gain: %.4f pt"%(100*np.mean([r["util_gain"] for r in R])))
print("near-miss (greedy shortfall<=30):",[(r["set"],round(s)) for r,s in zip(R,sf) if not np.isnan(s) and s<=30])
print("near-miss est<=30:",[(r["set"],round(e)) for r,e in zip(R,est) if e<=30][:20])
print("best 8 greedy:",sorted([(round(s),r["set"],r["excess"]) for r,s in zip(R,sf) if not np.isnan(s)])[:8])
