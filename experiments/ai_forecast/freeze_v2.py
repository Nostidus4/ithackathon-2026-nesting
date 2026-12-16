import json, hashlib
OUT = "/Users/mac/Documents/ITHackathon/results/bench/ai_forecast"
h1 = hashlib.sha256(open(f"{OUT}/frozen_model.json", "rb").read()).hexdigest(); assert h1 == open(f"{OUT}/frozen_model.sha256").read().split()[0]
g = json.load(open(f"{OUT}/gating_cv.json"))["pmax"]; J = json.load(open(f"{OUT}/frozen_model.json"))
J["version"] = 2; J["v1_sha256"] = h1; J["point_model_unchanged_from_v1"] = True
J["gating"] = dict(score="pmax = max class probability of the multinomial-logistic over delta classes (0..3)",
    rule="accept order if pmax >= threshold else label 'cho ket qua day du 100 s'", pre_registered_targets={"0.90": g["0.9"]["threshold"], "0.85": g["0.85"]["threshold"]},
    cv_pooled_5x5fold=dict({"0.90": g["0.9"], "0.85": g["0.85"]}), note="thresholds chosen on 5x repeated out-of-fold predictions of the 400 labelled sets: largest coverage with accuracy >= target")
J["headline_no_shortfall"] = "share of orders NOT short of fabric (Q=1000), conformal alpha=0.05 (CV 94.7%, over-buy +1.06%)"
p = f"{OUT}/frozen_model_v2.json"; json.dump(J, open(p, "w"), indent=1, sort_keys=True)
h2 = hashlib.sha256(open(p, "rb").read()).hexdigest(); open(f"{OUT}/frozen_model_v2.sha256", "w").write(f"{h2}  frozen_model_v2.json\n"); print("v1", h1, "\nv2", h2)
