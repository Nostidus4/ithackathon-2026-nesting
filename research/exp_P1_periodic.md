# Exp P1 — periodic-boundary block (pinned copies, fixed point): STATUS = kill test NOT RUN (machine never idle); dev evidence only

Code: `experiments/periodic/{periodic.py,compose.py,run_set.py,drive.sh}`; engine `external/sparrow_lns` (unmodified; `-e` made a parameter by re-exec'ing lnslib's function source in-process). Outputs `results/bench/periodic/`.

## Method as implemented
Block B (best of 2 seeds of the H3e T80 library, min x = 0), rigid period P0 = period(B) (slide of B against B+P). Iteration: pinned = FULL copies B-P and B+P (truncated copies leave empty space that movable pieces escape into), movable = B, sparrow pinned compress (`-e 1 -c tit`, tit 5 s, 2 workers); pieces whose centroid lands inside a pinned copy are mapped back by -/+P; B' accepted only if exact check (B' with B'+-P and itself, gap >= 1.0003, height <= 1500) passes AND rigid period(B') < best. Composition: DP like h3.compose with off[p,p] = P exactly, other pairs rigid; validated with nesting.validate + oracle (+repair).
Target-mode variant (copies placed at P(1-s), sparrow must separate): tested at s = 1%, 0.3%, 0.15% on set_000033 k=1, 8-10 s explore: infeasible every time (loss 133 K -> 5.7 K, never 0). So the engine cannot absorb even a 1 mm wall overlap on a jammed T80 block in 8 s.

## What was run (all under load 8-23 with kas running, so NOT valid timing measurements)
set_000033 k=1 (w = 720.05 mm, P_rigid = 720.44): fixed-point loop, tit 3-5 s: best P over 3 runs = 719.92 (40 s), 717.96 (16 s, but invalid: an escaped piece mapped back overlapped, caught only after I added the intra-block gap check), 720.44 (16 s, valid, no gain). Valid best: P/w = 0.9998, i.e. 0.1 mm. Composition with p: n = 8 = base DP n = ACC-2 n.
Single-set, loaded machine, 1 seed: anecdote, not the 8-set test.

## Kill test (8 sets) — not executed
The driver (`drive.sh kill8 "037:1 278:1 572:1 249:1 101:2 400:2 070:2 293:2"`) waited the full 3 h for (no `kas --input` and 1-min load < 4); the other agent's kas passes kept the load at 8-12 the whole time, TIMEOUT before the first set. No per-set table exists. Rerun when the machine is free: `experiments/periodic/drive.sh kill8 "set_000037:1 ..."`; ~2 min/set.

## Verdict
No go/kill verdict against 0.985/0.995 can be given from data. Indicative (1 set, loaded machine): ratio 0.9998 >> 0.995 and the target-mode separation fails at 0.15%, which points to KILL, consistent with H3d (T80 blocks are jammed; sparrow gets mm only with much longer runs).
