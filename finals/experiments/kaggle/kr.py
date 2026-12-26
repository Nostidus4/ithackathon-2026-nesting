#!/usr/bin/env python3
"""RULE: only GPU work goes to Kaggle; `run` and `build` refuse without --gpu.

Run commands from a git ref of this repo on Kaggle CPU sessions (private datasets and kernels, one account).

  kr.py build [REF]                          compile the Rust engine on Kaggle (once per engine tree), keep it as a private dataset
  kr.py run   [REF] --name N --cmd "..." [--cmd "..."] [--extra DIR] [--out DIR] [--no-wait] [--shards N]
  kr.py fetch --name N [--out DIR]           download the output of a finished job
  kr.py status --name N

--shards N starts N kernels ({i}, {n} in --cmd are replaced). Commands run with cwd = finals/ of the checked-out ref, ENGINE_BIN set, files from --extra under /kaggle/input/<extra>/ (path in $EXTRA).
Everything written to $OUT (= /kaggle/working/out) comes back. Credentials: KAGGLE_API_TOKEN is read from the file named by
KAGGLE_TOKEN_FILE (default ~/.kaggle/accounts/acc1/access_token) and is never printed or uploaded.
"""
import argparse, json, os, re, subprocess, sys, tempfile, time, shutil, hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
KAGGLE = os.environ.get("KAGGLE_BIN", str(Path.home() / ".local/bin/kaggle"))
TOKEN_FILE = os.environ.get("KAGGLE_TOKEN_FILE", str(Path.home() / ".kaggle/accounts/acc1/access_token"))
ENV = dict(os.environ, KAGGLE_API_TOKEN=Path(TOKEN_FILE).read_text().strip())
ENV.pop("KAGGLE_CONFIG_DIR", None)


RULE = "Team rule: only work that needs a GPU may run on Kaggle. CPU work (nesting, data generation, benchmarks) runs locally under experiments/with_lock.py. If the job needs a GPU pass --gpu."


def sh(args, **kw):
    return subprocess.run(args, env=ENV, text=True, capture_output=True, **kw)


def kg(*a, check=True):
    r = sh([KAGGLE, *a])
    if check and r.returncode:
        sys.exit(f"kaggle {a[0]} {a[1]} failed: {(r.stdout + r.stderr)[-600:]}")
    return r.stdout + r.stderr


def user():
    m = re.search(r"username: (\S+)", kg("config", "view"))
    return m.group(1)


def git(*a):
    return subprocess.check_output(["git", "-C", str(REPO), *a], text=True).strip()


def dataset_exists(slug):
    r = sh([KAGGLE, "datasets", "status", slug]); return r.returncode == 0 and "ready" in r.stdout.lower()


def make_dataset(slug, folder, title):
    u, name = slug.split("/")
    Path(folder, "dataset-metadata.json").write_text(json.dumps({"title": title, "id": slug, "licenses": [{"name": "other"}], "isPrivate": True}))
    r = sh([KAGGLE, "datasets", "create", "-p", str(folder), "--dir-mode", "zip"]); out = r.stdout + r.stderr
    if r.returncode and "already exists" not in out: sys.exit("dataset create failed: " + out[-400:])   # "exists": another worktree made it first, wait for it
    for _ in range(60):
        if dataset_exists(slug): return
        time.sleep(5)
    sys.exit("dataset not ready: " + out[-300:])


def src_tar(ref, dest):
    """finals/{server,experiments,data,engine,tests} at REF (engine without target). No web, no results, no personal files."""
    subprocess.check_call(f"git -C {REPO} archive --format=tar.gz -o {dest} {ref} finals/server finals/experiments finals/data finals/engine finals/tests finals/requirements.txt", shell=True)


KERNEL = r'''
import os, sys, json, subprocess, tarfile, glob, time, shutil
T0 = time.time(); CMDS = %(cmds)s; ENGINE_HASH = "%(eh)s"; BIN_DS = "%(bin)s"; EXTRA = "%(extra)s"
W = "/kaggle/working"; OUT = W + "/out"; os.makedirs(OUT, exist_ok=True); SRC = "/tmp/src"; os.makedirs(SRC, exist_ok=True)
def run(c, **kw): return subprocess.run(c, shell=True, **kw)
for t in glob.glob("/kaggle/input/**/src.tar.gz", recursive=True): tarfile.open(t).extractall(SRC)
for d in glob.glob("/kaggle/input/**/finals", recursive=True): shutil.copytree(d, SRC + "/finals", dirs_exist_ok=True)   # Kaggle may unpack archives itself
print(subprocess.run("ls /kaggle/input /kaggle/input/*", shell=True, capture_output=True, text=True).stdout)
F = SRC + "/finals"; os.chdir(F)
binp = [p for p in glob.glob("/kaggle/input/**/marker", recursive=True) if os.path.isfile(p)]
if binp: os.makedirs(F + "/engine/target/release", exist_ok=True); shutil.copy(binp[0], F + "/engine/target/release/marker"); os.chmod(F + "/engine/target/release/marker", 0o755)
else:
    run("curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal >/dev/null 2>&1")
    env = dict(os.environ, PATH=os.path.expanduser("~/.cargo/bin") + ":" + os.environ["PATH"])
    r = run("cd engine && cargo build --release 2>&1 | tail -5", env=env)
    shutil.copy(F + "/engine/target/release/marker", OUT + "/marker")
EXTRA = (glob.glob("/kaggle/input/**/" + EXTRA, recursive=True) or [""])[0] if EXTRA else ""
os.environ.update(ENGINE_BIN=F + "/engine/target/release/marker", OUT=OUT, EXTRA=EXTRA, PYTHONPATH=F, KR_CPUS=str(os.cpu_count()))
for p in ("numpy", "scipy", "shapely"):
    try: __import__(p)
    except ImportError: run("pip -q install " + p)
info = {"cpus": os.cpu_count(), "mem_gb": round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)}
codes = []
for i, c in enumerate(CMDS):
    t = time.time(); log = open(OUT + f"/cmd{i}.log", "w"); r = run(c, stdout=log, stderr=subprocess.STDOUT); codes.append((c[:200], r.returncode, round(time.time() - t, 1)))
json.dump({"info": info, "commands": codes, "wall": round(time.time() - T0, 1)}, open(OUT + "/kr_summary.json", "w"), indent=1)
'''


def ensure_bin(ref, gpu=False):
    tree = git("rev-parse", f"{ref}:finals/engine")[:10]; slug = f"{user()}/nst-bin-{tree}"
    if dataset_exists(slug): return slug
    print("building engine on Kaggle for tree", tree, flush=True)
    bname = f"nst-build-{tree}"
    if status(f"{user()}/{bname}")[0].upper().endswith(("RUNNING", "QUEUED")): r = f"{user()}/{bname}"       # someone else is already building it
    else: r = submit(ref, bname, ["true"], None, bin_slug=None, gpu=gpu)
    out = HERE / ".cache" / f"bin-{tree}"; wait_done(r); fetch(r, out)
    b = next(out.rglob("marker"), None)
    if not b: sys.exit("build failed, see " + str(out))
    d = Path(tempfile.mkdtemp()); shutil.copy(b, d / "marker"); make_dataset(slug, d, f"nst-bin-{tree}"); return slug


def prepare(ref, extra, bin_slug="auto", gpu=False):
    """Datasets a job needs (created once, reused): engine binary, source tar of REF, optional extra folder."""
    u = user(); sha = git("rev-parse", "--short=8", ref)
    if bin_slug == "auto": bin_slug = ensure_bin(ref, gpu)
    ssl = f"{u}/nst-src-{sha}"
    if not dataset_exists(ssl):
        d = Path(tempfile.mkdtemp()); src_tar(ref, d / "src.tar.gz"); make_dataset(ssl, d, f"nst-src-{sha}")
    sources = [ssl] + ([bin_slug] if bin_slug else []); es = None
    if extra:
        h = hashlib.sha1(subprocess.check_output(f"cd {extra} && find . -type f | sort | xargs sha1sum", shell=True)).hexdigest()[:8]
        es = f"{u}/nst-extra-{h}"
        if not dataset_exists(es): make_dataset(es, extra, f"nst-extra-{h}")
        sources.append(es)
    return {"u": u, "eh": git("rev-parse", f"{ref}:finals/engine")[:10], "bin": bin_slug, "sources": sources, "es": es}


def submit(ref, name, cmds, extra, bin_slug="auto", prep=None, gpu=False):
    if not gpu: sys.exit(RULE)
    P = prep or prepare(ref, extra, bin_slug, gpu); u, eh, bin_slug, sources, es = P["u"], P["eh"], P["bin"], P["sources"], P["es"]
    k = Path(tempfile.mkdtemp()); slug = f"{u}/{name}"
    if status(slug)[0].upper().endswith(("RUNNING", "QUEUED")): sys.exit(f"job name {name} is still running (maybe from another worktree): pick another --name")
    (k / "script.py").write_text(KERNEL % dict(cmds=json.dumps(cmds), eh=eh, bin=bin_slug or "", extra=(extra and es.split('/')[1]) or ""))
    (k / "kernel-metadata.json").write_text(json.dumps({"id": slug, "title": name, "code_file": "script.py", "language": "python", "kernel_type": "script",
        "is_private": True, "enable_gpu": gpu, "enable_internet": True, "dataset_sources": sources, "competition_sources": [], "kernel_sources": []}))
    while True:                                              # 429 (rate) and "Maximum batch CPU session count of 5" (slots) mean: wait and retry
        r = sh([KAGGLE, "kernels", "push", "-p", str(k)]); txt = r.stdout + r.stderr
        if r.returncode == 0: print(txt.strip().splitlines()[0]); return slug
        if "429" in txt or "Maximum batch CPU session" in txt: time.sleep(60 if "Maximum" in txt else 20); continue
        sys.exit("push failed: " + txt[-500:])


def status(slug):
    out = kg("kernels", "status", slug, check=False); m = re.search(r'status "?([A-Za-z_.]+)', out)
    return (m.group(1) if m else out.strip()[:100]), out


def wait_done(slug, every=20):
    while True:
        s, raw = status(slug)
        if s.upper().endswith(("COMPLETE", "ERROR", "CANCELED", "CANCEL_ACKNOWLEDGED")): print(s); return s
        time.sleep(every)


def fetch(slug, out):
    Path(out).mkdir(parents=True, exist_ok=True); kg("kernels", "output", slug, "-p", str(out), check=False)
    if (Path(out) / "out").is_dir():                                            # flatten: files of $OUT land directly in --out
        for f in (Path(out) / "out").iterdir(): shutil.move(str(f), str(Path(out) / f.name))
        (Path(out) / "out").rmdir()
    print("fetched to", out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("op", choices=["build", "run", "fetch", "status"]); ap.add_argument("ref", nargs="?", default="HEAD")
    ap.add_argument("--name"); ap.add_argument("--cmd", action="append", default=[]); ap.add_argument("--extra"); ap.add_argument("--out"); ap.add_argument("--no-wait", action="store_true"); ap.add_argument("--max-parallel", type=int, default=int(os.environ.get("KR_MAX_PARALLEL", 2)), help="sessions this call may hold at once (the account has 5, shared by all agents)"); ap.add_argument("--gpu", action="store_true", help="REQUIRED: the job really needs a GPU (turns the GPU on in the kernel)"); ap.add_argument("--only", help="with --shards: comma list of shard numbers to start"); ap.add_argument("--shards", type=int, default=0, help="run N kernels; {i} and {n} in --cmd are replaced by the shard number and N")
    a = ap.parse_args()
    if a.op == "build":
        if not a.gpu: sys.exit(RULE)
        print(ensure_bin(a.ref, True)); return
    if a.op in ("fetch", "status"):
        slug = f"{user()}/{a.name}"
        if a.op == "status": print(status(slug)[1]); return
        fetch(slug, a.out or HERE / ".cache" / a.name); return
    if a.shards:                                             # at most 5 sessions run at once; the others wait for a free slot inside submit()
        from concurrent.futures import ThreadPoolExecutor
        prep = prepare(a.ref, a.extra, gpu=a.gpu); ids = [int(x) for x in a.only.split(",")] if a.only else list(range(a.shards))
        def one(i):                                          # a worker holds one session from push to fetch, so at most --max-parallel run
            sl = submit(a.ref, f"{a.name}-{i}", [c.replace("{i}", str(i)).replace("{n}", str(a.shards)) for c in a.cmd], a.extra, prep=prep, gpu=a.gpu)
            wait_done(sl); fetch(sl, Path(a.out or HERE / ".cache" / a.name) / str(i))
        with ThreadPoolExecutor(min(len(ids), a.max_parallel)) as ex: list(ex.map(one, ids))
        return
    slug = submit(a.ref, a.name, a.cmd, a.extra, gpu=a.gpu)
    if a.no_wait: return
    wait_done(slug); fetch(slug, a.out or HERE / ".cache" / a.name)


if __name__ == "__main__": main()
