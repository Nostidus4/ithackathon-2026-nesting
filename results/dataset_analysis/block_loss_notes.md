# block_loss: void decomposition of 15 existing layouts (8 high util >=0.878, 7 low 0.78-0.80)
Script experiments/analysis/block_loss_decomp.py (+ _run.sh, _agg.py); per-set json in block_loss_out/, table block_loss_summary.csv.
Whole layout up to X_used (block seams not separated), 2 mm raster, strict/loose bracket, 12 rotations (30 deg), instance pieces only. Sheet-area fractions.
| part | high (8) | low (7) |
| util | .886 | .793 |
| (1) gap overhead 0.5mm | .016 | .011 |
| (2) wall <30mm | .006 | .018 |
| (3) frag: no piece fits | .051-.081 | .060 |
| (4) region where >=1 piece fits | .021-.039 | .102-.137 |
| (5) concave pockets (cross-cut of 3+4) | .038 | .061 |
(3) widths: <10mm .056/.044, 10-40mm .010/.016, >=40mm 0/0.0003.
Fitting types are always the small ones; kit-area share of fitting types 0.2-4.5 %; greedy whole-piece fill capped by demand = 0.6-2.3 pts of sheet (high .74-1.37, low .87-1.14).
