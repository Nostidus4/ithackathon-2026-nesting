"""Run any CPU-heavy command under the same machine lock as bench.py: python experiments/with_lock.py CMD ARGS..."""

import fcntl, subprocess, sys

f = open("/tmp/finals_bench.lock", "w")
fcntl.flock(f, fcntl.LOCK_EX)
sys.exit(subprocess.run(sys.argv[1:]).returncode)
