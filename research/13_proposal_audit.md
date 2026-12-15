# 13. Audit of the Vietnamese BTC proposal (ThuyetMinh_ITHackathon2026_BTC.pdf)

Scope: pdftotext of the 24-page PDF (built from docs/proposal/btc_build/content_b.js). Build files were NOT edited.
Recomputed from raw data: dev200 summary.jsonl + `nesting.instance.load_instance(...).UB_area`, compare/runs.jsonl + postcheck.jsonl, circles/m9_t100.jsonl, kas_m9/compare_all.txt, loss_anatomy, race, ai_select, periodic/kill8_opus.log, nfp_blf/module_tiling/overlap_min/trivial_shelf CSVs, dataset statistics over the 1000 train instances, and the arXiv text of Gardeyn et al. (Table 1 source).
Status: OK = recomputed/matches; MISMATCH = wrong or wrong subset; UNVERIFIABLE = no raw data found.
Page = PDF page.

## Table 1. Number audit

| # | Claim (page) | Value in PDF | Recomputed / source | Status | Note |
|---|---|---|---|---|---|
| 1 | dev-200 mean n/UB, M9 (2,16) | 0.844 / 0.8438 | 0.84381 | OK | |
| 2 | dev-200 sum n / sum UB, M9 (2,13,16) | 3797 / 4485 | 3797 / 4485 | OK | Sum n/Sum UB = 0.8466, not 0.844; the abstract pairs them, which can confuse (SHOULD clarify "mean of ratios") |
| 3 | dev-200 base mean n/UB; sum n (13,16) | 0.8436; 3793 | 0.84360; 3793 | OK | |
| 4 | W/T/L M9 vs base (13,15,19) | 12/180/8 | 12/180/8 | OK | |
| 5 | paired diff and CI95 (13) | +0.0002 [-0.0021,+0.0024] | +0.00020 [-0.00216,+0.00236] (own bootstrap); analysis report [-0.00210,+0.00239] | OK | |
| 6 | sign test p (13) | 0.50 | 0.5034 | OK | |
| 7 | invalid in 400 runs (2,13,16) | 0 | 0 (rust_validate) | OK | |
| 8 | max wall M9 on dev-200 (2,12,16) | 97.1 s | solver logs max 97.12 | OK | Summary.jsonl walls up to 662 s are the macOS-sleep runs (3 rows >100 s: set_000212/400/402, as stated) |
| 9 | max wall base on dev-200 (13,16 Tab. 8) | 80.1 s | solver logs max 80.25 s (80.1 is the MEAN, 80.118) | MISMATCH | Use 80.2 (or 80.25) |
| 10 | M9 before phase B (13) | 3791 vs 3793 | 3791 (report.txt) | OK | |
| 11 | k=3,4 wins 7 instances, blocks 2.0-5.4% narrower (13) | 7; 2.0-5.4% | discordant table: 7 b_k34_gain sets; widths -2.0% .. -5.4% | OK | |
| 12 | k=1,2 losses 8 instances, 2.5-6.3% wider (13) | 8; 2.5-6.3% | 8 losses; +2.5% .. +6.3% | OK | |
| 13 | Phase B +6 kits in 6 sets; 5/18, 1/19, 0/163 (13) | as stated | 5/18, 1/19, 44+66+53=163 -> 0 | OK | |
| 14 | minimal detectable diff ~0.3 pt (13,16) | 0.3 | 0.0032 | OK | |
| 15 | portfolio max(M9,base) dev-200 (15) | 0.8460; +0.22 pt; sum n 3805 | 0.84598; +0.00217; 3805 | OK | |
| 16 | n/UB median / p5 / max (16) | 0.846 / 0.793 / 0.909 | 0.8462 / 0.7931 / 0.9091 | OK | |
| 17 | gap to UB: 42 instances at -2, 12 at -1, none at UB (16) | 42 / 12 / 0 | 42 / 12 / 0 | OK | |
| 18 | mean density rho dev-200 (16) | 0.828 | 0.8282 is best-of-two (M9,base) density; M9 alone not computed | OK | Subset is best-of-two config, text implies M9 (SHOULD footnote) |
| 19 | Spearman rho vs convexity / largest-piece share (16) | +0.52 / +0.55 | +0.517 / +0.547 (density, best-of-two) | OK | |
| 20 | 20 lowest instances: range 0.769-0.805 (16) | 0.769-0.805 | true for BEST-OF-TWO; for M9 alone 0.750-0.800 | MISMATCH (subset) | State "best-of-two" or recompute for M9 |
| 21 | same 20: 14/20 have UB<=16, median UB 14 (16) | 14/20; 14 | 14/20 OK; median of the 20 UBs = 14.5 | MISMATCH (minor) | research md says 14 |
| 22 | density of that group 0.790 vs 0.828 (16) | 0.790 / 0.828 | 0.7903 / 0.8282 | OK | |
| 23 | 20 lowest-density: 31 vs 25 pieces/kit, largest piece 8.1% vs 13.7%, ~3 pt tercile gap (16) | as stated | 31.1/25.2; 8.1/13.7; 0.816 vs 0.8449 | OK | |
| 24 | Table 9 (e<=30..180 mm: 18/37/61/81/121; +0.0034/.0087/.0140/.0189/.0271) (17) | as stated | identical | OK | |
| 25 | median excess 143 mm = 2.39% (17) | 143; 2.39% | 143.2; 2.39% | OK | |
| 26 | 1% narrower = +0.87 pt; 0.7% needed for 0.85; sigma ~1% (17) | as stated | 0.87 elasticity; (0.85-0.8438)/0.87=0.71%; sigma 1.00% | OK | But B3.6 says +0.99 per 1% on mini_30 (row 54): two elasticities, never reconciled |
| 27 | Dataset: 1000 instances, 6-16 types, 9-40 (median 25) pieces/kit, 4-96 vertices (7) | as stated | 6-16; 9-40 med 25; 4-96 | OK | |
| 28 | UB median 21 (6-44); layout 180-1428 (median ~480) (7,4) | as stated | 21 (6-44); 180-1428 med 483 | OK | |
| 29 | A0 table: kas/sparrow n/UB at T=10,30,60,100 (9) | .8361/.7377; .8434/.7749; .8490/.7958; .8490/.7827 | identical | OK | |
| 30 | A0 diffs and CIs (9) | +.0984[.090,.107]; +.0685[.055,.082]; +.0532[.039,.069]; +.0664[.044,.093] | +.0984[.090,.107]; +.0685[.054,.082]; +.0532[.039,.069]; +.0664[.044,.093] | OK | 30 s lower bound .054 vs .055 is bootstrap noise |
| 31 | A0 W/T/L and sum n (9) | 30/0/0 591/521; 26/4/0 597/546; 23/7/0 601/561; 24/6/0 601/555 | identical | OK | |
| 32 | vs best sparrow over 4 budgets: 22/8/0, 0.8490 vs 0.8072, +4.2 pt (9) | as stated | 22/8/0; 0.8490 vs 0.8072; +0.0418 | OK | |
| 33 | "UB<15 +0.71 (3/4/0), 15-30 +1.25 (10/2/0), >=30 +2.36 (11/0/0)" (9) | as stated | identical numbers hold vs sparrow at 100 s. Versus best-of-4 (the comparison in the same sentence): +0.29 (2/5/0), +0.83 (9/3/0), +1.91 (11/0/0) | MISMATCH (subset) | Text reads as if vs best-of-4; fix wording to "vs sparrow 100 s" |
| 34 | sparrow worse at 100 s than 60 s on 6 instances (9) | 6 | 6 | OK | |
| 35 | demo-checker false alarms for sparrow, 4-5 per budget; 0 after jitter; kas none (9) | 4-5 | 4,5,4,5; after 0; kas 0 | OK | |
| 36 | NFP-BLF (<11 s) 0.7626 (9) | 0.7626, <11 s | c_R4_area 0.7626, max runtime 10.95 s | OK | Different from Table 4 "A NFP+BLF 0.779" (row 40) |
| 37 | Fig. 4, set_000278 at 30 s: kas 18 bo, tail 17 mm; sparrow 17, tail 244 mm (10) | as stated | kas 18, 16.7 mm; sparrow 17, 244.3 mm | OK | |
| 38 | shelf 0.351 (10) | 0.351 | 0.3512 (mini_30) | OK | |
| 39 | B module tiling 0.794; C overlap-min 0.755; H1 0.797; H2 0.793 (10,22) | as stated | 0.7944; 0.7548 (d4_t120); 0.7970; 0.7927 | OK | |
| 40 | A "NFP+BLF" 0.779 labelled "constructive, 120 s" (10) | 0.779 | = c_R4_area_ls (with local search, 117 s); constructive = 0.7626 | MISMATCH (label) | Same method gets 0.7626 in the text, 0.779 in Table 4/Fig. 3; label it "NFP+BLF+LS" |
| 41 | B1.2: "constructive baselines stop at 0.755-0.794" (3) | 0.755-0.794 | 0.755 is C = overlap-min, not constructive (Table 4 itself labels it so) | MISMATCH (wording) | |
| 42 | sparrow reference 0.803 (120 s, 2 thr), "load median 12" (10) | 0.803; 12 | 0.8032; 12 | OK | Called a "lower bound" yet it is ABOVE A0 sparrow 0.7827 @100 s (Tab. 3); explain protocol difference (SHOULD) |
| 43 | KAS-H3a 0.838; KAS-H3e 0.847/0.8471; 600 bo (10,13) | as stated | H3e 600, 0.8471 (compare_all); H3a 0.838 (research/07) | OK | |
| 44 | ACC-2 601 bo, 0.8502, wall 80.4 s; base 599/602 (0.8468/0.8503) wall 80.7; M9 602/604 (0.8510/0.8531) wall 97.3; +3/+2; mean +2.5 (+0.0035) (12,13) | as stated | identical (compare_all.txt) | OK | |
| 45 | Phase B feasible 2/60 runs, +1 bo once (set_000693, 92.2 s) (12,13) | as stated | exp_kas_m9.md: 2/60, 693 s1 92.2 s | OK | |
| 46 | ND4: "phase B currently adds only ~0.5 bo/60 runs" (19) | 0.5 | Observed +1 in 60 (mini_30); +6 in 200 = ~1.8 per 60 (dev-200). 0.5 is a pre-run estimate in exp_kas_m9.md | MISMATCH (stale) | Contradicts B3.4/B3.5 |
| 47 | Fig. 6b: 693: 21->34, 037: 7->28, 278: 4->19 (12) | as in figure | final n 34/28/19 = new0 in compare_all | OK | |
| 48 | Binary size 1 483 872 B (12) | 1 483 872 | matches dev200/bin_m9 and compare/bin; current kas/target/release/kas is 1 502 880 B | OK (stale risk) | Re-measure if the submitted binary is the new build |
| 49 | Circle polygon m=48: area +0.14% (11) | 0.14% | 0.143% | OK | |
| 50 | E1: 8x1 wider than 4x2 by 0.69% [0.38,1.01]; 6 inst x 3 reps (11) | as stated | +0.0069 [+0.0038,+0.0101], n=36 | OK | |
| 51 | Loss anatomy: 17.6 = 12.0 + 2.6 + 1.5 + 1.35 (+0.14); rounding 3.4; tail 0.8; rho 0.829; 85.02 (13,14) | as stated | 12.02+2.58+1.47+1.35+0.14=17.56; 3.37; 0.79; 0.8288; 85.02 | OK | Waterfall 74% label = 12.02/16.21 OK |
| 52 | Composition lossless 0.8285 vs 0.8288; seam excess 1.6 pt ~ 8.3 mm/seam; floor 4.7; addressable 12-13 (4,13) | as stated | 0.8285/0.8288; 1.60; ~100 mm/12 seams; 4.7; 12-13 | OK | 8.3 mm is derived (100/12), not logged |
| 53 | Table 6 (delta 0/0.5/1/2/4%: 602/606/608/614/627; .8496/.8545/.8594/.8665/.8847; +0/.49/.99/1.69/3.51) (14) | as stated | identical (elasticity.txt) | OK | |
| 54 | "1% narrower = +1 pt; to reach 0.86 need ~1%" (14) | ~1% | 1.0% gives 0.8594 (<0.86); ~1.07% needed | MISMATCH (minor) | |
| 55 | T20->T80 -0.92% width, ~0.46%/doubling (15) | as stated | research/10 L107 | OK | |
| 56 | Sparrow ceiling: 79.9/81.3/84.8% at 30/120/1200 s; "about 1.1 pt per doubling" (14) | 1.1 | 120->1200 s: 3.5 pt / 3.32 doublings = 1.05 OK; but 30->120 s = 1.4 pt / 2 doublings = 0.7 | MISMATCH (minor) | The sentence applies 1.1 to a span where it is 0.7 |
| 57 | sparrow density 0.813 @120 s on 8 instances (14) | 0.813 | 81.3% (S1) | OK | |
| 58 | Circles: 20/20 valid, wall 97.1, 0.821 (18 circ), 0.845 (2 ctrl), >shelf 20/20, >hex 6/6, hex 0.60-0.76 UB (14) | as stated | 20/20; 97.1; 0.8206; 0.8452; 20/20; 6/6; 0.600-0.756 | OK | |
| 59 | Radius range 20-740 (14) | 20-740 | README: regimes 20-700, max radius 740 | OK | |
| 60 | Robustness q0: 18/18 valid, wall max 97.5 s; 2 instances equal to shelf (q0_15, q0_17) (14) | as stated | exp_kas_m9.md sec.4: 97.5; solver logs 97.24; q0_15 26=26, q0_17 4=4 | OK | 97.5 is external wall; abstract's "max 97.1" is solver-log on dev-200: different scopes (SHOULD unify wording) |
| 61 | Neg. results: E1, S (Spearman 0.08-0.36; best-of-8 0.9-1.25%; gain <=0.1-0.2%) (15) | as stated | race/analysis_T80: 0.08/0.31/0.29/0.36; research S: +0.90/+1.25; <=0.2% | OK | |
| 62 | P1: median period/width 1.001, threshold 0.985, 1/8 gains a bo (15) | 1.001; 1/8 | log: median bestP/w = 1.0009 OK; "1/8 instance +1 bo" not recoverable from the log; research/exp_P1 says the kill test "not executed" | OK / UNVERIFIABLE | Ratio OK; "1/8" unverifiable; exp_P1_periodic.md is stale vs the log |
| 63 | H3d 0/6; H3b 0/23; GHFI 0/30; LNS 35 s 0/8, 300 s 1/8; k<=6 0.836 (15,22) | as stated | LNS 0/8, 1/8; H3b 0/23; k<=6 0.8364 | OK | GHFI 0/30 not re-checked |
| 64 | Q4: k=3 ~0.7% wider than k=2; DP +3..+6 bo offline (22) | as stated | exp_Q4: 0.7% wider; +3..+6 | OK | |
| 65 | Portfolio: 38 runs, 0.8488 vs 0.8471, +0.0017 = 1 bo (set_000925), H3e unique best 9, H3a 1, others 0 (15) | as stated | complementarity_table.csv: 0.8488/0.8471; 1 bo (925); 9/1/0 | OK | Table has 6 methods x 30; "38 runs" UNVERIFIABLE |
| 66 | C1: ceiling +0.0022; best 0.8450 vs 0.8438, CI [+0.0001,+0.0033], p=0.04 raw, ~0.12 Bonferroni; 20 labelled; noise 13-17% (same cfg), 10-17% (cross cfg); >=5 seeds ~50 CPU-h (7,15) | as stated | result.json / exp_C1: all identical (cross-config pairs on mini_30 actually span 13-23%; 17% mini, 10% dev) | OK | Phrase "10-17%" blends mini_30 (17%) and dev-200 (10%); say so |
| 67 | Checker demo rejections A 30/30, C 22/30, sparrow 3/30, H3a 2/28, H2 1/30, B 0/30 (15) | as stated | oracle_repair table: 30/30, 22/30, 3/30, 2/28, 1/30, 0/30 | OK | |
| 68 | Table 1 (ESICUP, Gardeyn Table 2) (3) | all 18 cells | ELS/GCS/FLD/ROMA/sparrow E(rho) match arXiv 2509.13329 Table 2; best 92.62/79.83 (and 90.92 SHIRTS) match | OK | |
| 69 | Conversion to fabric: 8.5%, 7.8% (1-0.7827/0.8490), 4.9% (1-0.8072/0.8490), range 4.9-7.8% (2,6) | as stated | 8.48%; 7.82%; 4.92% | OK | Ratio of mean n/UB (same UB per instance) |
| 70 | mini_30 run takes ~55 min (8) | 55 | plan figure 30 x 110 s (09b); actual 30 x ~97 s = ~49 min | UNVERIFIABLE | Soften to "about 50 min" |
| 71 | +-1 bo per instance = +-0.001-0.016 n/UB (8) | 0.001-0.016 | 1/UB per instance = 0.023-0.167 (UB 6-44); effect on a 30-mean = 0.0008-0.0056 | MISMATCH | No reading of the sentence reproduces 0.016 |
| 72 | "kerf 1.6%" in Fig. 2 box L0-L1 (8) | 1.6% | loss anatomy: kerf = 1.35 pt of n/UB | UNVERIFIABLE | Check the figure source |
| 73 | Fig. 2 "+rot180 0.848", "H3a 0.838 (+18/=12/-0)" (8) | as stated | H3f_rot 0.8479; 07: +18/=12/-0 | OK | |
| 74 | Validators agree on 329/329 layouts (12) | 329/329 | no raw log found | UNVERIFIABLE | |
| 75 | RAM max placeholder (12) | «ĐIỀN: đo sau» | results/bench/ram/rss_samples.tsv is empty (0 lines) | UNVERIFIABLE | MUST fill or remove |
| 76 | Table 8 mini_30 reference "kas 0.8490 vs sparrow 0.7827 @100 s" (16) | as stated | A0 run | OK | Same mini_30 kas @100 s appears as 0.8490 (A0), 0.8502 (ACC-2), 0.8510/0.8531 (M9) in different runs; explained only implicitly (SHOULD one sentence) |
| 77 | Abstract/B3 intro: "n/UB is the mean over 30 instances of mini_30" (7) | mini_30 | headline numbers are dev-200 (200) | MISMATCH (definition) | Rewrite as "mean over the evaluated set" |
| 78 | B5.1 "best-of-N: block narrower by ~0.6-1.0%" (18) vs Table 7 "best-of-8 0.9-1.25%" (15) | two ranges | 0.57%/1.03% are best-of-2/best-of-4 (dev-200); 0.9-1.25% best-of-8 (race) | OK / inconsistent | Same quantity quoted with two ranges; label by N |

Counts: 78 rows (claim groups, roughly 170 individual figures) checked. OK = 63 (rows 62 and 65 carry an unverifiable sub-claim), MISMATCH = 11 (rows 9, 20, 21, 33, 40, 41, 46, 54, 56, 71, 77), UNVERIFIABLE = 4 (rows 70, 72, 74, 75).

### Mismatch list (strictness order)
1. Row 9: base wall max "80.1 s" is the mean; max = 80.25 s (B3.5 and Table 8).
2. Row 33: UB-class breakdown (+0.71/+1.25/+2.36) is vs sparrow@100 s, but is placed after the best-of-4 comparison (true best-of-4 numbers +0.29/+0.83/+1.91; W/T/L 2/5/0, 9/3/0, 11/0/0).
3. Row 71: "+-1 bo = +-0.001-0.016 n/UB" cannot be reproduced.
4. Row 46: ND4 "0.5 bo / 60 runs" contradicts 1/60 (B3.4) and +6/200 (B3.5).
5. Row 20/21: bottom-20 range and median UB refer to best-of-two (0.769-0.805; median 14.5), not M9.
6. Rows 40/41: A = 0.779 (with local search) labelled "constructive" while the text quotes NFP-BLF 0.7626; C (overlap-min) counted among "constructive".
7. Row 56: "1.1 pt per doubling" inconsistent with 30->120 s (0.7).
8. Row 54: reaching 0.86 needs ~1.07%, not "about 1%".
9. Row 77: n/UB defined on mini_30 only while headline = dev-200.

## Table 2. Language and consistency findings

| # | Page / section | Issue | Suggested fix |
|---|---|---|---|
| L1 | p.1-2, A1/A3/A5 | Unfilled placeholders «ĐIỀN: ...» (team name, members, MSSV, dates, signature p.24), «XÁC NHẬN với BTC» (B5.4), the RAM cell (B3.4b), the "rà soát và hiểu toàn bộ nội dung" confirmation (B5.4) | MUST fill/remove before submission (deadline 20/12) |
| L2 | p.2 | Section numbering jumps A3 -> A5 (no A4) | Check against the BTC template; renumber if template has no A4 |
| L3 | p.22 Bảng 12 last row | "C2: nén có mục tiêu: đang chạy / đang chờ" - unfinished status in a submitted document; C2 appears nowhere else (not in B3, B5.3) | Delete the row or fill the result |
| L4 | p.7 B3 intro | Garbled sentence: "Máy chạy: mini_30 (30/1000 instance huấn luyện), Apple M1 Pro (8 lõi...)" mixes dataset and machine | "Tập: mini_30 (30/1000 instance huấn luyện). Máy chạy: Apple M1 Pro (...)" |
| L5 | p.2, 7 | "dev-200" described as "xác nhận" (Bảng 2) but also "tinh chỉnh ngưỡng và xác nhận" (B3.1) and mini_30 subset used for tuning | One consistent role statement; flag that 0.844 is on a set containing tuning data |
| L6 | passim | "bộ" has 6+ meanings: kit (n bộ), bộ giải, bộ dữ liệu, bộ kiểm thử (hidden test set AND automated test suite), bộ phát hiện va chạm, bộ rập | Use "bộ sản phẩm" or "kit" for the unit; "trình giải" (solver), "tập kiểm thử ẩn" vs "bộ kiểm thử tự động" |
| L7 | passim | "tập" vs "bộ dữ liệu" for the same concept: "tập huấn luyện/tập phát triển" (Bảng 2, B3.1) vs "Bộ dữ liệu huấn luyện" (B3.8), "bộ dữ liệu tổng hợp" | Pick "tập dữ liệu" for splits; "bộ dữ liệu chuẩn" for benchmarks |
| L8 | B3.10 | "lời giải" used once ("cả lời giải thành n = 0"); everywhere else "nghiệm" (71x) | Replace with "nghiệm" |
| L9 | Hình 4 caption p.10 vs rest | "KAS 18 bộ" uses KAS for the solver output; Bảng 2 defines kas = solver, KAS = method. Also B3.3 "KAS tăng lên 0.838 ... 0.8502 ... 0.8521" mixes method names with versions (H3a/H3e are "KAS-" while ACC-2/M9 are kas) | Use "kas" for the Rust solver in captions/results, "KAS" for the method; "KAS-H3a/H3e" only for the Python versions |
| L10 | B3.3, B3.5, B3.9, Table 6 | Mixed units: "+0.098 n/UB", "+9.8 điểm n/UB", "+0.22 điểm", "Tăng (điểm)" without defining 1 điểm = 0.01 n/UB | Define once (in B3 intro / Bảng 2) |
| L11 | B2.6 p.7 | English spellings/leakage in Vietnamese prose: "overlap-minimisation", "neighbourhood", "local search", "algorithm selection"; British "-isation" vs elsewhere "-ization" | Italicise or translate; unify spelling |
| L12 | passim | Untranslated jargon: "wall", "anytime", "ablation", "winner's curse", "seed", "tail" (partly defined in Bảng 2: wall only) | Add to Bảng 2 or translate on first use |
| L13 | p.6 B2.3 table | Row 3 left cell ends with "(không kế thừa — phần của nhóm)", which sits in the "Kế thừa" column and reads as a contradiction | Move to the right column or reword |
| L14 | p.5-6 B3.4b | Heading "B3.4b" breaks the B3.x numbering; Bảng 5 sits under it | Renumber to B3.5 and shift, or fold into B3.4 |
| L15 | numbers | Decimal point used throughout (0.844) while Vietnamese convention is a comma; thousands inconsistent: "1 483 872" (spaces) vs "3797", "1000", "4485" | State the convention once, or switch; use thin-space thousands consistently |
| L16 | Fig. 2 caption p.8 | Caption says "(L0-L7)" but boxes show L0-L1, L2, L3, L4, H3e, L7 and an unlabelled last box; L5/L6 missing | Re-label boxes L0..L7 |
| L17 | passim | Several tables/figures not referenced from the text (Bảng 2, 4 only by name inside prose, Bảng 5, 10, 11, 12; Hình 1 explicit only in B2.2) | Add pointers or accept |
| L18 | Abstract / B3.5 / B3.8 | Max time "97.1 s" (abstract, dev-200 solver logs) vs 97.3 s (mini_30 M9), 97.5 s (q0 robustness) | Say "97.1 s on dev-200 (solver log); 97.5 s worst case in all tests" |
| L19 | Citations | All [1]-[27] are cited and all appear in B4 (checked programmatically). First-appearance order is not monotone ([7,8] before [6]; [4],[5],[17] first cited late; [27] before [21]); Lectra [5] has year "2025" without access date | Optional: renumber by first appearance; add "truy cập" date for web sources [5],[20] |
| L20 | B1.2 | Sentence "TOPOS [6] là nguồn gốc của các bộ dữ liệu TROUSERS, SHIRTS, SWIM" is a factual claim about dataset origin not backed by [6] alone | Cite [20] or soften |
| L21 | Table 4 note | "0.803 là cận dưới" yet higher than the fair A0 sparrow 0.7827; reader may suspect inconsistency | One sentence on the protocol difference (more compute per n) |
| L22 | B3.6 / B3.12 | Two elasticities quoted for "1% narrower": +0.99 pt (mini_30, offline DP) and +0.87 pt (dev-200) | State datasets in both places |

Diacritics/spelling: no spelling errors or doubled words found in the pdftotext (the only repeated tokens are the legitimate "song song"); units are consistent (mm, s; no digit-unit glue). Cross-references checked: every "Hình N" (1-10), "Bảng N" (1-12) and "B3.x/B5.x" pointer resolves to the right object; table/figure numbers are sequential.

## Prioritised fix list

MUST (before submission)
1. Fill all «ĐIỀN»/«XÁC NHẬN» placeholders; fill or delete the RAM cell (ram/rss_samples.tsv is empty, so measure or drop) (L1).
2. Fix base max wall 80.1 -> 80.2/80.25 s (B3.5, Table 8) (row 9).
3. Fix the UB-class sentence in B3.3: say it is vs sparrow at 100 s, or give the best-of-4 numbers (row 33).
4. Remove or correct "+-1 bo = +-0.001-0.016 n/UB" (B3.1) (row 71).
5. Fix ND4 "~0.5 bo/60 runs" to the measured values (1/60 on mini_30; +6/200 on dev-200) (row 46).
6. Remove the "C2: đang chạy / đang chờ" row or fill it (L3).
7. B3.12: label the bottom-20 range/density as best-of-two, and median UB 14.5 (rows 20, 21).

SHOULD
8. Make the NFP-BLF story consistent: 0.7626 (constructive) vs 0.779 (with LS) in Table 4, Fig. 3, B3.3, B1.2; recognise C as overlap-min not constructive (rows 40, 41).
9. Redefine n/UB in the B3 intro for dev-200 vs mini_30 (row 77); clarify Sum n/Sum UB vs mean ratio in the abstract (row 2).
10. B3.7: "1.1 pt per doubling" only for 120->1200 s; 30->120 s is 0.7 (row 56). B3.6: "0.86 needs ~1.07%" (row 54); reconcile 0.99 vs 0.87 elasticity (L22).
11. Explain sparrow 0.803 (Table 4) vs 0.7827 (Table 3) and the several mini_30 kas @100 s values (0.8490/0.8502/0.8510/0.8531) in one sentence each (L21, row 76).
12. Terminology pass: "bộ" ambiguity, tập vs bộ dữ liệu, lời giải -> nghiệm, kas vs KAS in captions, points vs n/UB units (L6-L10).
13. Fig. 2 labelling (L0-L7), B3.4b heading, A4 gap, B2.3 parenthetical (L13, L14, L16, L2).
14. Re-measure the binary size if the submitted build is the current one (1 502 880 B vs quoted 1 483 872 B) (row 48).
15. Soften or source "~55 min per mini_30 run", "kerf 1.6%" (Fig. 2), "329/329 layouts", "38 runs" (rows 65, 70, 72, 74).
16. Unify "max time 97.1 s" scope (L18); add access dates to web references (L19).
