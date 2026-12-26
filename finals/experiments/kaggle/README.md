**Rule (user, 26 Dec): only work that needs a GPU may run on Kaggle. No CPU work there (nesting, data generation, benchmarks): run it locally under `experiments/with_lock.py`.**
`kr.py run` and `kr.py build` refuse unless `--gpu` is given (it turns the GPU on in the kernel metadata). Do not pass `--gpu` for CPU work.

# Kaggle runner (GPU jobs only, see rule)

Runs commands from a **committed git ref** of this repo on Kaggle and brings the outputs back. One account, private datasets and kernels,
no GPU (the Rust engine is CPU-only). Needs `~/.kaggle/accounts/acc1/access_token` (or `KAGGLE_TOKEN_FILE`); the token is only passed to the
kaggle CLI through the environment and is never printed or uploaded.

    cd finals/experiments/kaggle
    ../../../.venv/bin/python kr.py build [REF]      # once per engine tree: compiles on Kaggle (~1 min), stores the binary as private dataset
    ../../../.venv/bin/python kr.py run  REF --name job1 --extra DIR --cmd 'python experiments/gen_data.py $OUT/d.jsonl --smoke'
    ../../../.venv/bin/python kr.py run  REF --name gen --shards 5 --cmd 'python experiments/gen_data.py $OUT/d.jsonl --shard {i}/{n}'
    kr.py status --name job1 ; kr.py fetch --name job1 --out DIR

* In the session: cwd = `finals/` of the ref, `ENGINE_BIN` set, `$OUT` (= /kaggle/working/out) is returned in `.cache/<name>/` (git-ignored),
  `$EXTRA` = folder of `--extra DIR` (uploaded as a private dataset, keyed by content hash), `$KR_CPUS` = core count. Each `--cmd` writes `cmdK.log`; `kr_summary.json` has exit codes and timings.
* Uploaded: `finals/{server,experiments,data,engine,tests}` of REF (no web, no results). Commit first: uncommitted changes are not uploaded.
* Python in the session already has numpy/scipy/pandas; shapely is pip-installed (internet is on).
* Measured limits: 4 CPU cores, 31 GB RAM per session; **at most 5 concurrent CPU sessions per account** ("Maximum batch CPU session count of 5"),
  push is rate limited (HTTP 429) and `kr.py` retries both. 12 h per session (not reached). Do not use more accounts to get around this.
* Kaggle speed is only comparable to Kaggle speed. The engine is time-boxed, so a slower CPU shows as shorter layouts at the same `T`.

## Sharing the account between agents / worktrees
The account has 5 CPU sessions in total. `--shards N` holds at most `--max-parallel` (default 2, env `KR_MAX_PARALLEL`) of them and runs the rest afterwards;
a single `run` holds one. Dataset names are content keyed (`nst-src-<commit>`, `nst-bin-<engine tree>`, `nst-extra-<hash>`) and a concurrent create is tolerated;
job names are yours: `run` refuses a `--name` that is still running. `.cache/` is per worktree. `kaggle kernels delete` stops a session you started by mistake.
