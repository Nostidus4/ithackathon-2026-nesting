"""Writes server/data/library.json.gz from the record files (results/records/*.json.gz): large pieces and their places in the good markers (issue F46).
  python experiments/build_library.py [OUT] [names ...]"""
import glob, gzip, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, "experiments")]
from record import load, frame
from server import library
from server.planner import Planner

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "server", "data", "library.json.gz")
names = sys.argv[2:] or sorted(os.path.basename(f)[:-8] for f in glob.glob(os.path.join(ROOT, "results", "records", "*.json.gz")))
src = []
for n in names:
    raw, o = load(n); fr = frame(o, json.loads(gzip.open(os.path.join(ROOT, "results", "records", n + ".json.gz")).read()))
    e = library.source_entry(n, o, fr, Planner(o, "free", {}, budget=60)); src.append(e); print(n, len(e["markers"]), "markers", sorted({sum(m["n"]) for m in e["markers"]}))
os.makedirs(os.path.dirname(out), exist_ok=True)
with gzip.open(out, "wt") as f: json.dump({"sources": src}, f, separators=(",", ":"))
print(out, os.path.getsize(out), "bytes")
