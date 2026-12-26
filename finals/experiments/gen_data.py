"""Nest many size mixes and record utilisation: python experiments/gen_data.py OUT.jsonl --shard i/N [--threads 4] [--max-seconds S] [--smoke]
Instances: finals/data/*.json plus $EXTRA/instances/*.json (made by gen_instances.py). One engine process per thread."""
import argparse, glob, itertools, json, math, os, random, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from server.core import Order, MarkerRun, build_items, to_placements, max_overlap

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--shard", default="0/1"); ap.add_argument("--threads", type=int, default=int(os.environ.get("KR_CPUS", 4)))
ap.add_argument("--max-seconds", type=float, default=1e9); ap.add_argument("--smoke", action="store_true"); ap.add_argument("--synth", type=int, default=25, help="random mixes per synthetic instance")
ap.add_argument("--real", type=int, default=120, help="random mixes per real order, besides the full grid"); ap.add_argument("--instances", default=None)
a = ap.parse_args(); si, sn = map(int, a.shard.split("/"))
HERE = os.path.dirname(os.path.abspath(__file__))
inst = {os.path.basename(f)[:-5]: f for f in sorted(glob.glob(HERE + "/../data/*.json"))}
extra = a.instances or os.path.join(os.environ.get("EXTRA", ""), "instances")
inst.update({os.path.basename(f)[:-5]: f for f in sorted(glob.glob(extra + "/*.json"))})
MODES = ["free", "per_set", "one_way"]; MW = [.55, .25, .2]


def mixes(o, k):
    return [n for n in itertools.product(range(k + 1), repeat=len(o.sizes)) if sum(n) == k]


def plan():
    R = random.Random(7); out = []
    for name in sorted(inst):
        d = json.load(open(inst[name])); real = not name[0] in "abc" or name in ("228",)
        real = name in {os.path.basename(f)[:-5] for f in glob.glob(HERE + "/../data/*.json")}
        o = Order.parse(d, name)
        if len(o.sizes) < 2 and real: continue                              # the 1-size, 4-piece toy order
        nsz = len(o.sizes)
        def add(n, mode, spp, seed):
            out.append({"inst": name, "mode": mode, "n": list(n), "spp": round(spp, 3), "seed": seed})
        if real:                                                            # full grid: every mix up to 3 sets, free mode, two run lengths, two seeds
            for k in (1, 2, 3):
                for n in mixes(o, k):
                    for spp in (.15, .4):
                        for sd in (1, 2): add(n, "free", spp, sd)
        cnt = a.real if real else a.synth
        for _ in range(cnt):
            k = R.choices([1, 2, 3, 4], [.2, .3, .3, .2])[0]; n = R.choice(mixes(o, k)); add(n, R.choices(MODES, MW)[0], math.exp(R.uniform(math.log(.08), math.log(1.2))), R.randint(3, 10**6))
    R.shuffle(out); return out


def rand_flips(R, n):
    f = [v // 2 for v in n]; odd = [i for i, v in enumerate(n) if v % 2]; R.shuffle(odd)
    for i in odd[: len(odd) // 2 + (len(odd) % 2) * R.randint(0, 1)]: f[i] += 1
    return f


def main():
    P = plan()[si::sn]
    if a.smoke: P = P[:int(os.environ.get("SMOKE_N", 16))]
    t_end = time.time() + a.max_seconds; lock = threading.Lock(); f = open(a.out, "a"); cache = {}; todo = list(P); done = [0]; t0 = time.time()
    def get(name):
        if name not in cache: cache[name] = Order.parse(json.load(open(inst[name])), name)
        return cache[name]
    def worker():
        while True:
            with lock:
                if not todo or time.time() > t_end: return
                j = todo.pop()
            o = get(j["inst"]); n = dict(zip(o.sizes, j["n"])); R = random.Random(j["seed"]); fl = rand_flips(R, j["n"]) if j["mode"] == "per_set" else None
            items = build_items(o, n, j["mode"], dict(zip(o.sizes, fl)) if fl else None); pieces = sum(len(it.slots) for it in items); T = min(60.0, max(1.5, j["spp"] * pieces))
            A = sum(o.kit_area[s] * n[s] for s in n); run = MarkerRun(o, items, T, j["seed"] % 100003, 1, .5); t = time.time(); res = run.run()
            rec = dict(j, pieces=pieces, T=round(T, 2), wall=round(time.time() - t, 2), area=A)
            if res:
                pl = to_placements(items, res[1]); L = max(x for q in pl for x, _ in q["vertices"]); ov, out = max_overlap(pl, o.W)
                rec.update(L=L, util=A / (L * o.W), ovl=round(ov, 5), out=round(out, 5), trace=run.trace[-1][0] if run.trace else None)
            else: rec.update(L=None, util=None, err=run.err[-200:])
            with lock: f.write(json.dumps(rec) + "\n"); f.flush(); done[0] += 1
    th = [threading.Thread(target=worker) for _ in range(a.threads)]
    [t.start() for t in th]; [t.join() for t in th]
    print(f"shard {si}/{sn}: {done[0]}/{len(P)} runs in {time.time()-t0:.0f}s ({done[0]/(time.time()-t0):.3f} runs/s, {a.threads} threads)")


main()
