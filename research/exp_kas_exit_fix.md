# kas "lingering after done" - root cause and fix (2026-12-14)

Symptom: dev-200 base runs with external wall >> kas log wall: set_000212 102.3 s (log 80.21), set_000400 434.9 s (log 80.07),
set_000402/new 662.9 s.

Root cause: NOT a kas hang. The Mac went to idle sleep during the run (pmset log: 17:34:36 sleep 23 s; 19:19:16 sleep 355 s, DarkWake
19:25:11; ...). Rust `Instant` on macOS (mach_absolute_time) does not advance during system sleep, so all of kas's clocks
(deadlines, watchdog, "wall=") froze while real time advanced. Evidence: set_000212 base .json mtime 17:33:33 (t=3.25 s),
.log mtime 17:35:12 (the "done" line was written 99 s after start although it prints 80.21 s); set_000400 json 19:18:55, log 19:25:14.
Code path after "done" (sched.rs run(): finished.store, drop(handles), return) is trivial; main returns -> exit() does not join threads.

Fix (kas/crates/kas/src/sched.rs, watchdog thread): additionally compares `SystemTime` (wall clock) with `start + hard + 1.5 s`;
if reached and the run is not finished, `process::exit(0)` (output file is always the last atomic commit). Does not stop a sleeping
machine, but a process never outlives --time by more than wake-up latency once it runs again, independent of Instant.
Test: kas/crates/kas/tests/e2e.rs `exit_time_within_budget` (set_000212, --time 10, exit <= 11 s, configs --no-k34 --no-tail / default / --threads 2).

Benchmark advice: run the driver under `caffeinate -dims -w <pid>` (a 300 s `caffeinate -i -t 300` was running; the earlier
"Vorssaint keep awake" assertion was released 17:32). Timings of the sleep-affected runs must be discarded (or use log wall).
