"""The three kinds of job. Each module has one `run(job)` that fills job.plans (and trace, log, preview)."""
from . import marker, plan, renest

RUNNERS = {"plan": plan.run, "marker": marker.run, "renest": renest.run}
