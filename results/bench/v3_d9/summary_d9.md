## A. sequential (default first; load-confounded) n=12 vs default; k3/k4 per kit
| config | n | median % | mean % | 95% CI % | W/T/L (narrower/tie/wider) | evals/s vs default | verdict |
| ctrl_old | 12 | -0.03 | -0.05 | [-0.35, +0.22] | 5/2/5 | 1.59x | within noise |
| ef0.2 | 12 | -0.08 | -0.12 | [-0.66, +0.31] | 7/1/4 | 1.32x | within noise |
| ef0.35 | 12 | -0.04 | -0.04 | [-0.17, +0.11] | 6/3/3 | 1.31x | within noise |
| ef0.7 | 12 | -0.48 | -0.70 | [-1.23, -0.23] | 8/1/3 | 2.17x | OUT of noise |
| k3_T180 | 12 | -1.28 | -1.20 | [-1.85, -0.47] | 10/0/2 | 2.97x | OUT of noise |
| k4_T240 | 12 | -0.94 | -0.83 | [-1.52, -0.11] | 9/0/3 | 1.94x | OUT of noise |
| k4_T240_ef0.7 | 12 | -0.84 | -0.78 | [-1.48, -0.07] | 9/0/3 | 2.87x | OUT of noise |
| poles_lo | 12 | -1.57 | -1.53 | [-2.32, -0.70] | 10/0/2 | 4.80x | OUT of noise |
| samples_hi | 12 | -0.89 | -0.68 | [-1.32, -0.01] | 7/1/4 | 1.93x | OUT of noise |
| samples_lo | 12 | -0.11 | -0.38 | [-0.89, +0.13] | 6/0/6 | 2.15x | within noise |
| simd | 12 | -0.78 | -0.57 | [-1.16, +0.05] | 8/0/4 | 2.30x | within noise |
| simpl003 | 12 | -0.83 | -0.64 | [-1.47, +0.13] | 8/0/4 | 2.50x | within noise |

## B. poles replicate, interleaved, seeds 2,3 (base default_s23)
base default_s23: n=12 evals/s=659k
| cfg | n | median % | mean % | 95% CI % | W/T/L | evals/s (k) | verdict |
|---|---|---|---|---|---|---|---|
| poles_lo_s23 | 12 | -0.97 | -1.29 | [-2.08, -0.50] | 9/0/3 | 934 | OUT of noise |
| poles_vlo_s23 | 12 | -1.12 | -0.57 | [-1.38, +0.37] | 8/0/4 | 950 | within noise |

## C. combos k=2 T=120 interleaved seeds 0,1 (base i2_default)
base i2_default: n=12 evals/s=640k
| cfg | n | median % | mean % | 95% CI % | W/T/L | evals/s (k) | verdict |
|---|---|---|---|---|---|---|---|
| i2_pl | 12 | -0.71 | -0.89 | [-1.76, +0.01] | 8/1/3 | 877 | within noise |
| i2_pl_sp | 12 | -0.28 | -0.24 | [-0.88, +0.48] | 8/1/3 | 1019 | within noise |
| i2_pl_sp_sh | 12 | -0.64 | -0.89 | [-1.45, -0.37] | 10/0/2 | 1094 | OUT of noise |

## D. combos k=3 T=180 interleaved seed 0 (base i3_default)
base i3_default: n=4 evals/s=806k
| cfg | n | median % | mean % | 95% CI % | W/T/L | evals/s (k) | verdict |
|---|---|---|---|---|---|---|---|
| i3_pl_sp | 4 | -0.67 | -0.68 | [-0.97, -0.39] | 4/0/0 | 1342 | OUT of noise |
| i3_pl_sp_sh | 4 | +0.51 | +0.59 | [-0.07, +1.26] | 1/1/2 | 1231 | within noise |

## E. binary control
base default: n=12 evals/s=295k
| cfg | n | median % | mean % | 95% CI % | W/T/L | evals/s (k) | verdict |
|---|---|---|---|---|---|---|---|
| ctrl_old | 12 | -0.03 | -0.05 | [-0.35, +0.22] | 5/2/5 | 458 | within noise |
