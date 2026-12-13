# IT Hackathon 2026 — Fabric Cutting Layout (2D Irregular Nesting)

Research repository of our team for the IT Hackathon 2026 (Faculty of IT, International University – VNU-HCM).
Goal: place the maximum number **n** of complete garment kits on a 6000 × 1500 mm fabric (free rotation, no mirroring,
≥ 1 mm gap between pieces, 120 s per instance). Main metric: **n / UB**, with UB = ⌊L·W / A_kit⌋.

> Research-stage code (qualifying round). Every reported number comes from `results/` and was produced by the scripts here.

## Layout
| Path | Content |
|---|---|
| `research/` | Problem analysis, dataset & checker analysis, literature reviews (`04a`, `04b`, `.bib`), algorithm comparison (`06`), per-experiment reports (`exp_*.md`) |
| `src/nesting/` | Shared harness: instance loader, solution I/O (official JSON format), exact validator matched against the official demo checker, geometry utilities, visualisation |
| `baselines/` | Algorithm families: `trivial_shelf`, `nfp_blf` (A), `module_tiling` (B), `overlap_min` (C), `hybrid_h1`, `hybrid_h2` |
| `experiments/` | Benchmark runner (`harness/bench.py`), dataset analysis, checker probe, sparrow reference converters, H3 experiments, dashboard builder, complementarity analysis |
| `results/` | Benchmark CSVs, summaries, layout images, dataset statistics, dev/eval split |
| `web/` | Static results dashboard + layout viewer (`python3 -m http.server -d web 8000`) |
| `tests/` | pytest suite (validator vs official checker oracle, offset clearance) |
| `logs/` | Research, decision, experiment, AI-usage and third-party logs |

## Reproduce
```bash
python3 -m venv .venv && .venv/bin/pip install numpy "shapely>=2" pandas matplotlib scipy pyclipper psutil pytest
git clone https://github.com/miqua2308/ITHackathon.git data/official_repo          # official dataset
.venv/bin/python -m pytest tests -q
.venv/bin/python experiments/harness/bench.py --solver module_tiling.solver:solve --split mini_30 --time 120 --out results/bench/run.csv
.venv/bin/python experiments/analysis/complementarity.py
```
C extensions are rebuilt with `clang -O2 -shared -fPIC -o lib<name>.dylib <name>.c` inside each baseline folder.
The node oracle needs the official demo checker bundle (not redistributed here) in `docs/competition/checker_site/`.

## Third-party
- Reference solver **sparrow** (Gardeyn, Vanden Berghe, Wauters; MIT) — https://github.com/JeroenGar/sparrow, commit `6186a79`, built locally in `external/` (not committed). Used only as an external reference benchmark.
- Python libraries: see `logs/third_party.md`. AI tool usage is disclosed in `logs/ai_usage.md`.
