"""Run CPU benchmarks on one Colab High-RAM session (8 vCPU), through the official CLI.
  cr.py start SESSION NAME "CMD" [--ref REF] [--extra DIR]    detached; returns at once
  cr.py wait  SESSION NAME                                    polls, then downloads out/NAME to .cache/colab/NAME
CMD runs in finals/ with $OUT, $EXTRA, ENGINE_BIN set. The session must exist (colab new -s SESSION --high-mem). Never touch sessions you did not create."""
import argparse, json, subprocess, sys, tempfile, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
def sh(*c, t=1500):
    r = subprocess.run(c, capture_output=True, text=True, timeout=t); return r.returncode, r.stdout + r.stderr
def remote(s, code, t=1200):
    f = Path(tempfile.mkdtemp()) / "x.py"; f.write_text(code); rc, o = sh("colab", "exec", "-s", s, "-f", str(f), "--timeout", str(t), t=t + 60)
    return o
def put(s, local, dest):
    rc, o = sh("colab", "upload", "-s", s, str(local), dest)
    if rc: sys.exit("upload failed: " + o[-300:])
p = argparse.ArgumentParser(); p.add_argument("op"); p.add_argument("session"); p.add_argument("name"); p.add_argument("cmd", nargs="?"); p.add_argument("--ref", default="HEAD"); p.add_argument("--extra"); a = p.parse_args()
if a.op == "start":
    top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip(); sha = subprocess.check_output(["git", "rev-parse", "--short=10", a.ref], text=True).strip()
    d = Path(tempfile.mkdtemp()); subprocess.check_call(f"git -C {top} archive --format=tar.gz -o {d}/src.tgz {sha} finals/server finals/experiments finals/data finals/engine finals/tests finals/requirements.txt", shell=True)
    put(a.session, d / "src.tgz", f"/content/src-{sha}.tgz")
    if a.extra: subprocess.check_call(["tar", "czf", str(d / "ex.tgz"), "-C", a.extra, "."]); put(a.session, d / "ex.tgz", f"/content/ex-{a.name}.tgz")
    script = f"""set -e
export PATH=$HOME/.cargo/bin:$PATH; mkdir -p /content/s-{sha} /content/out/{a.name} /content/ex-{a.name}
[ -d /content/s-{sha}/finals ] || tar xzf /content/src-{sha}.tgz -C /content/s-{sha}
[ -f /content/ex-{a.name}.tgz ] && tar xzf /content/ex-{a.name}.tgz -C /content/ex-{a.name}
command -v cargo >/dev/null || curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
cd /content/s-{sha}/finals; [ -f engine/target/release/marker ] || (cd engine && cargo build --release)
export ENGINE_BIN=$PWD/engine/target/release/marker OUT=/content/out/{a.name} EXTRA=/content/ex-{a.name} PYTHONPATH=$PWD SOLVER_PROCS=8
{a.cmd}
"""
    print(remote(a.session, f"""import subprocess, pathlib
o = pathlib.Path("/content/out/{a.name}"); o.mkdir(parents=True, exist_ok=True); (o / "exit").unlink(missing_ok=True); (o / "job.sh").write_text({script!r})
subprocess.Popen("bash job.sh > log.txt 2>&1; echo $? > exit", shell=True, cwd=o, start_new_session=True); print("started")""", 60)[-200:])
else:
    miss = 0
    while True:
        o = remote(a.session, f"""import os
p="/content/out/{a.name}/"; print("EXIT", open(p+"exit").read().strip() if os.path.exists(p+"exit") else "running"); print(open(p+"log.txt").read()[-300:] if os.path.exists(p+"log.txt") else "")""", 60)
        if "EXIT" not in o: miss += 1
        else: miss = 0
        if miss > 5: sys.exit("session lost: " + o[-300:])
        if "EXIT" in o and "EXIT running" not in o: break
        time.sleep(60)
    remote(a.session, f"import subprocess; subprocess.run('tar czf /content/{a.name}.tgz -C /content/out {a.name}', shell=True)", 120)
    dst = HERE / ".cache" / "colab"; dst.mkdir(parents=True, exist_ok=True); rc, x = sh("colab", "download", "-s", a.session, f"/content/{a.name}.tgz", str(dst / f"{a.name}.tgz")); 
    subprocess.check_call(["tar", "xzf", str(dst / f"{a.name}.tgz"), "-C", str(dst)]); print(o[-400:]); print("saved to", dst / a.name)
