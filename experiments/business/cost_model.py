"""Mo hinh chi phi/ROI KAS-AI. Moi tham so 'ASSUMPTION' la gia dinh minh hoa."""
import json
# ---- measured
budgets = {10:0.8361, 30:0.8434, 60:0.8490, 100:0.8490}
# ---- assumptions (VND)
HW_PRICE = 25_000_000; HW_MONTHS = 48          # ASSUMPTION
WATT = (30, 65); TARIFF = (1987, 3152)          # TARIFF: EVN QD1279 production<6kV normal / business<6kV normal (ex VAT, 10/5/2025)
STAFF_H = 10; STAFF_RATE = 60_000               # ASSUMPTION h/month, VND/h
SETUP = 30_000_000; SETUP_MONTHS = 24           # ASSUMPTION one-off integration/training, amortised
FX = 26_000                                     # ASSUMPTION VND/USD
AZ = 0.392                                      # USD/h Azure F8s v2 Linux southeastasia (API 16/12/2026)
hw_m = HW_PRICE/HW_MONTHS
kwh = lambda w: w*24*30/1000
elec_hi = kwh(WATT[1])*TARIFF[1]; elec_lo = kwh(WATT[0])*TARIFF[0]
staff_m = STAFF_H*STAFF_RATE; setup_m = SETUP/SETUP_MONTHS
cost_m = hw_m+elec_hi+staff_m+setup_m
r = dict(hw_m=hw_m, kwh_lo=kwh(WATT[0]), kwh_hi=kwh(WATT[1]), elec_lo=elec_lo, elec_hi=elec_hi,
         staff_m=staff_m, setup_m=setup_m, cost_m=cost_m)
r['cloud_24x7_usd']=AZ*24*30; r['cloud_24x7_vnd']=AZ*24*30*FX
r['cloud_176h_usd']=AZ*176; r['cloud_176h_vnd']=AZ*176*FX
r['thr']={t:dict(per_h=3600/t, per_day24=24*3600/t, per_day8=8*3600/t, nUB=q, rel_loss=(0.8490-q)/0.8490) for t,q in budgets.items()}
# marginal compute cost per marker at 100 s, 24/7 full load
r['marker_cost_100s']=(hw_m+elec_hi)/(30*24*36)
r['marker_cost_10s']=(hw_m+elec_hi)/(30*24*360)
S=[0.029,0.047,0.055,0.063,0.077]; V=[50_000,100_000,500_000]; P=[30_000,40_000,60_000]
r['sav']={p:{s:[v*s*p for v in V] for s in S} for p in P}
r['be']={p:{s:cost_m/(s*p) for s in S} for p in P}
upfront = HW_PRICE+SETUP
base = 100_000*0.055*40_000
r['base']=dict(sav=base, net=base-cost_m, roi=(base-cost_m)/cost_m, payback_days=upfront/((base-(elec_hi+staff_m))/30))
cons = 50_000*0.029*30_000
r['cons']=dict(sav=cons, net=cons-cost_m, roi=(cons-cost_m)/cost_m, payback_days=upfront/((cons-(elec_hi+staff_m))/30))
r['upfront']=upfront
# ROI/payback table price 40k, s=5.5%
r['roi_tab']={v:dict(sav=v*0.055*40_000, roi=(v*0.055*40_000-cost_m)/cost_m, pb=upfront/((v*0.055*40_000-elec_hi-staff_m)/30)) for v in V}
r['roi_tab_cons']={v:dict(sav=v*0.029*30_000, roi=(v*0.029*30_000-cost_m)/cost_m, pb=upfront/((v*0.029*30_000-elec_hi-staff_m)/30)) for v in V}
json.dump(r, open('cost_model_out.json','w'), indent=1, default=str)
print(json.dumps(r, indent=1, default=str))
