"""Racing for fresh jobs (issue #86): at 40 % of a fresh job's time compare its length with what the run should have reached by then, and
stop it when it is clearly behind. Experiments (240 runs, 10 orders): rank correlation with the final length is 0.65 at 40 % of the time,
so a run that is behind then rarely recovers, and the saved core-seconds buy more runs.

Expectation. The model predicts the utilisation of a mix with an error of about 1.4 %, a repeated mix has its own history with a seed-to-seed
spread of about 0.8 %: both are combined by precision. The remaining gain (length at 40 % divided by the final length) is learnt at run time
from jobs that were not subject to the rule (audit jobs, first runs), starting from the prior of the experiments (1.1 %).
Stopped runs are not dropped from the model or from the history: that would keep only the survivors and make the expectation too optimistic
(more and more stops). They enter with the projected final length, current / (1 + gain)."""
from __future__ import annotations

FRAC = 0.4             # share of the job's time at which the check happens
GAIN_PRIOR, GAIN_PRIOR_N = 0.011, 4.0
MODEL_SD, RUN_SD = 0.014, 0.008      # relative sd of the model's predicted length and of a run of a repeated mix
THR = -0.005         # stop when the run is behind its expectation by more than this (relative); chosen with experiments/race_replay.py (leave-one-order-out: stop rate about 0.6)
AUDIT = 0.15           # share of eligible jobs that are never stopped, so that the gain is learnt without selection bias


class Racer:
    def __init__(self, thr=THR, audit=AUDIT):
        self.thr, self.audit = thr, audit; self.gsum = GAIN_PRIOR * GAIN_PRIOR_N; self.gn = GAIN_PRIOR_N

    @property
    def gain(self): return self.gsum / self.gn

    def observe(self, at_check, final):
        """A run that was not subject to the rule: its length at the check and at the end."""
        if final > 0 and at_check < 1e8: self.gsum += at_check / final - 1; self.gn += 1

    def expected(self, model_len, hist):
        """Expected final length: model prediction (or None) combined with the finished lengths of this mix by precision."""
        pm = [(model_len, 1 / (MODEL_SD * model_len) ** 2)] if model_len else []
        pr = [(L, 1 / (RUN_SD * L) ** 2) for L in hist]; ps = pm + pr
        if not ps: return None
        w = sum(p for _, p in ps); return sum(L * p for L, p in ps) / w

    def excess(self, cur, model_len, hist):
        e = self.expected(model_len, hist)
        return None if e is None else cur / (e * (1 + self.gain)) - 1

    def should_stop(self, cur, model_len, hist):
        x = self.excess(cur, model_len, hist); return x is not None and x > self.thr

    def projected(self, cur): return cur / (1 + self.gain)
