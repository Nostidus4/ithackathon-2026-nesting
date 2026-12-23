"""Small tree-only PackingSolver probe, from repo root. Requires local D5 and D16 worktrees."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

root = Path('.claude/worktrees')
sys.path.insert(0, str(root/'v3-d5/experiments/v3_d5'))
from ps_convert import convert
from geomcheck import load_polys_ps, check

binary = 'external/packingsolver/build/src/irregular/packingsolver_irregular'
maps = json.loads((root/'v3-d16/results/bench/v3_d16/maps/S3.json').read_text())
for name in maps:
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d)/'in.json', Path(d)/'cert.json'
        spec = convert(name, 2, [0,90,180,270], spacing=1.005)
        pieces = json.loads(Path(f'data/official_repo/train/{name}.json').read_text())['pieces']
        for item,p in zip(spec['item_types'],pieces):
            if p['id'] in maps[name]:
                item['allowed_rotations'] = [dict(start=a,end=a) for a in maps[name][p['id']]]
        src.write_text(json.dumps(spec))
        t = time.monotonic()
        proc = subprocess.run(['nice','-n','19',binary,'--input',src,'--certificate',dst,
                               '--time-limit','2','--seed','0','-v','0','--use-tree-search','1',
                               '--use-tree-search-periodic-packing','0','--use-tree-search-maximal-spaces','0',
                               '--use-local-search-direct-trigonometry','0'],capture_output=True,text=True,timeout=20)
        out = dict(name=name, wall=time.monotonic()-t, rc=proc.returncode)
        if dst.exists() and proc.returncode == 0:
            out.update(check(load_polys_ps(dst,name),name,2))
        else:
            out.update(valid=False, error=proc.stderr[-300:])
        print(json.dumps(out),flush=True)
