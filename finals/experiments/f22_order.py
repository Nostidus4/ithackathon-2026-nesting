"""F22 (#83), level 1: annealing on the ORDER of the pieces inside one marker, decoded by bottom-left placement.

search(o, items, seconds, seed) -> (length, placed) gives a start layout for sparrow, which closes the raster gaps afterwards.
Decoder: positions lie on a grid of STEP mm. Every piece is rasterised conservatively (each cell its interior touches), so for a pair of
pieces the colliding grid offsets form a small bitmap (a raster no-fit polygon). Such bitmaps are OR-ed into one map per piece type and the
first free cell is the left-most, then lowest position; holes and concave parts are used as they are. No overlap is possible by construction.
One process, wall clock; `python experiments/f22_order.py 228,9968 [seconds] [--engine]` prints the measurements.
"""
from __future__ import annotations
import json, math, random, sys, time
from pathlib import Path
import numpy as np
from scipy.fft import irfft2, next_fast_len, rfft2
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server.core import area, length, max_overlap, rot, to_placements

STEP, SUB = 5.0, 2            # grid of positions (mm); pieces are rasterised SUB times finer, which halves the gaps
CACHE = 300e6                 # bytes of shifted bitmaps kept in memory
T0, T1 = .006, .0003          # temperature as a share of the current length
SPREAD = .1                   # weight of the area-weighted mean right edge: tells apart orders of equal length


def raster(v, f):
    """Cells (size f, origin = lower left corner of the bounding box) whose interior meets the interior of polygon v."""
    v = np.asarray(v, float); v = (v - v.min(0)) / f; w, h = np.maximum(1, np.ceil(v.max(0) - 1e-7).astype(int))
    R = np.zeros((w, h), bool); X = np.zeros((w, h + 1), np.int64); c = np.arange(w)
    for (x1, y1), (x2, y2) in zip(v, np.roll(v, -1, 0)):
        if x1 > x2: x1, y1, x2, y2 = x2, y2, x1, y1
        if x2 - x1 < 1e-9:                                                # vertical: only cells it really cuts, not a grid line
            i = int(x1)
            if 1e-7 < x1 - i < 1 - 1e-7: R[i, int(min(y1, y2) + 1e-7):max(0, math.ceil(max(y1, y2) - 1e-7))] = True
            continue
        g = (y2 - y1) / (x2 - x1)
        for i in range(int(x1 + 1e-7), min(w, math.ceil(x2 - 1e-7))):
            a, b = y1 + g * (max(x1, i) - x1), y1 + g * (min(x2, i + 1) - x1)
            if a > b: a, b = b, a
            R[i, int(a + 1e-7):max(0, math.ceil(b - 1e-7))] = True
        k = c[(c + .5 >= x1) & (c + .5 < x2)]                             # crossings of the column centres, for the inside
        np.add.at(X, (k, np.clip(np.ceil(y1 + g * (k + .5 - x1) - .5).astype(int), 0, h)), 1)
    return R | (np.cumsum(X, 1)[:, :h] % 2 == 1)


class Decoder:
    """Tokens are (item index, angle); decode(order) places them one by one, each as far left, then as low, as possible."""
    def __init__(self, o, items, step=STEP, sub=SUB):
        self.W, self.items, self.step, self.sub = o.W, items, step, sub
        self.tok = [(i, a) for i, it in enumerate(items) for a in it.angles]; self.id = {t: k for k, t in enumerate(self.tok)}
        V = [np.array(rot(items[i].piece["vertices"], int(round(a)) % 360), float) for i, a in self.tok]
        self.lo = [v.min(0) for v in V]; self.wh = [v.max(0) - v.min(0) for v in V]
        self.area = [area(items[i].piece["vertices"]) for i, _ in self.tok]
        for (i, _), d in zip(self.tok, self.wh):
            if d[1] > o.W + 1e-6: raise ValueError(f"piece {items[i].piece['id']} is higher than the cloth")
        self.R = [np.pad(q, [(0, -n % sub) for n in q.shape]) for q in (raster(v, step / sub) for v in V)]; self.fft = {}; self.nfp = {}; self.pack = {}; self.mem = 0; self.half = [None] * len(V)
        for k, (i, a) in enumerate(self.tok):                             # the turned raster is exact too, and NFP(a', b') is NFP(a, b) reflected: half the pairs
            m = self.id.get((i, 0.0))
            if a == 180 and m is not None and self.R[k].shape[1] * step / sub <= o.W:
                self.R[k] = self.R[m][::-1, ::-1]; self.half[k], self.half[m] = m, k
                self.lo[k] = self.lo[k] + self.wh[k] - np.array(self.R[k].shape) * step / sub
        # a turned raster is anchored at its upper right corner, so its piece may sit up to one grid step above its own origin
        self.wh = [w + (a == 180 and h is not None) * (np.array(q.shape) * step / sub - w) for w, h, q, (_, a) in zip(self.wh, self.half, self.R, self.tok)]
        self.ny = [int((o.W - d[1]) / step + 1e-7) + 1 for d in self.wh]
        self.total = sum(self.area[self.id[i, it.angles[0]]] * len(it.slots) for i, it in enumerate(items))
        self.alloc(int(1.6 * self.total / o.W / step + 2 * max(d[0] for d in self.wh) / step) + 2)

    def alloc(self, nx):
        """Flat maps of blocked positions, 8 rows of the grid per byte. Between two columns lie guard bytes that are always blocked: a bitmap
        may stick out at the top or the bottom without clipping, so one bitmap is one OR over contiguous memory."""
        g = [max(r.shape[1] for r in self.R) // self.sub] * len(self.ny)
        self.nx = nx; self.base = {}; self.row = [n // 8 + 1 + (h + self.R[t].shape[1] // self.sub) // 8 + 2 for t, (n, h) in enumerate(zip(self.ny, g))]
        self.empty = [np.tile(np.packbits(np.arange(r * 8) >= n, bitorder="little"), nx) for r, n in zip(self.row, self.ny)]; self.F = [np.empty_like(e) for e in self.empty]

    def spec(self, k, size):
        """Spectra of the SUB x SUB phases of raster k: offsets are multiples of SUB cells, so only equal phases meet and the FFTs stay coarse."""
        z = self.fft.get((k, size))
        if z is None:
            B = np.zeros((self.sub, self.sub) + size, np.float32)
            for p in range(self.sub):
                for q in range(self.sub): v = self.R[k][p::self.sub, q::self.sub]; B[p, q, :v.shape[0], :v.shape[1]] = v
            self.fft[k, size] = z = rfft2(B)
        return z

    def pair(self, a, b):
        """(first dx, first dy, bitmap): grid offsets of b relative to a at which the two collide."""
        m = self.nfp.get((a, b))
        if m is None:
            s = self.sub; d = [np.arange(-((q - 1) // s), (p - 1) // s + 1) for p, q in zip(self.R[a].shape, self.R[b].shape)]
            size = tuple(next_fast_len(-(-len(x) // 16) * 16 + 16, real=True) for x in d)            # few different sizes: spectra are shared
            C = irfft2((self.spec(a, size) * np.conj(self.spec(b, size))).sum((0, 1)), size) > .5
            M = np.ascontiguousarray(C[np.ix_(d[0], d[1])]); m = (int(d[0][0]), int(d[1][0]), M)
            f = (-int(d[0][-1]), -int(d[1][-1]), np.ascontiguousarray(M[::-1, ::-1])); self.nfp[b, a] = f; self.nfp[a, b] = m
            if self.half[a] is not None and self.half[b] is not None:        # a half turn also swaps the corners the offsets are measured from
                e = [(p - q) // s for p, q in zip(self.R[a].shape, self.R[b].shape)]; a, b = self.half[a], self.half[b]
                self.nfp[b, a] = (m[0] - e[0], m[1] - e[1], M); self.nfp[a, b] = (f[0] + e[0], f[1] + e[1], f[2])
        return m

    def shifted(self, a, b, k):
        """pair() as (flat offset, bytes in the layout of map b), moved up by k rows (0-7)."""
        m = self.pack.get((a, b, 0))
        if m is None:
            lx, ly, M = self.pair(a, b); y = ly & 7; Z = np.zeros((M.shape[0], self.row[b] * 8), bool); Z[:, y:y + M.shape[1]] = M
            m = self.pack[a, b, 0] = (lx * self.row[b] + (ly >> 3), np.packbits(Z, bitorder="little"))
            self.mem += m[1].size
        if k:
            z = m[1] << k; z[1:] |= m[1][:-1] >> (8 - k); m = (m[0], z)
            if self.mem < CACHE: self.pack[a, b, k] = m; self.mem += z.size      # beyond that the shift is simply repeated
        return m

    def block(self, F, t, order, pos, i, j):
        r = self.row[t]; get = self.pack.get
        for o, (x, y) in zip(order[i:j], pos[i:j]):
            p, M = get((o, t, y & 7)) or self.shifted(o, t, y & 7); p += x * r + (y >> 3)
            if p < 0: M = M[-p:]; p = 0
            S = F[p:p + len(M)]; np.bitwise_or(S, M[:len(S)], S)

    def decode(self, order, keep=(), limit=math.inf, deadline=math.inf):
        """order: token ids. keep: grid positions of an unchanged prefix. -> (energy, length, positions), or None when the energy must
        exceed `limit` or the deadline has passed. The maps after each quarter of the kept prefix are reused: after accepting an order that
        differs from position k on, call forget(k)."""
        q = max(1, len(order) // 4)
        pos = list(keep); ends = [x * self.step + self.wh[t][0] for t, (x, _) in zip(order, pos)]
        L = max(ends, default=0.0); mass = sum(self.area[t] * e for t, e in zip(order, ends)); done = {}
        for j in range(len(pos), len(order)):
            t = order[j]; F = self.F[t]; k = done.get(t)
            if time.time() > deadline: return None
            if k is None:
                k = c = len(keep) // q * q; B = self.base.setdefault(c, {}) if c else {}; z = B.get(t)
                if z is not None: np.copyto(F, z)
                else:
                    F[:] = self.empty[t]; self.block(F, t, order, pos, 0, c)
                    if c: B[t] = F.copy()
            self.block(F, t, order, pos, k, j)                            # only pieces placed since this type was last used
            done[t] = j; p = int((F != 255).argmax()); v = int(F[p])
            if v == 255: self.alloc(self.nx * 2); return self.decode(order, keep, limit, deadline)
            x, y = divmod(p, self.row[t]); y = 8 * y + (~v & (v + 1)).bit_length() - 1; pos.append((x, y)); e = x * self.step + self.wh[t][0]
            L = max(L, float(e)); mass += self.area[t] * e
            if L + SPREAD * mass / self.total > limit: return None
        return L + SPREAD * mass / self.total, L, pos

    def forget(self, k):
        for c in [c for c in self.base if c > k]: del self.base[c]

    def placed(self, order, pos):
        """Engine frame."""
        return [(self.tok[t][0], self.tok[t][1], float(x * self.step - self.lo[t][0]), float(y * self.step - self.lo[t][1])) for t, (x, y) in zip(order, pos)]

    def starts(self):
        """Area, height and length descending; where turning is allowed also with every second copy turned."""
        for key in (lambda t: self.area[t], lambda t: self.wh[t][1], lambda t: self.wh[t][0]):
            for alt in ((0, 1) if any(len(it.angles) > 1 for it in self.items) else (0,)):
                yield sorted((self.id[i, it.angles[alt * k % len(it.angles)]] for i, it in enumerate(self.items) for k in range(len(it.slots))), key=lambda t: (-key(t), t))


def search(o, items, seconds, seed=0, stats=None):
    """Best layout found within `seconds` of wall clock (the first decode is always finished). -> (length, placed)."""
    t0 = time.time(); end = t0 + seconds; r = random.Random(seed); D = Decoder(o, items); cur = best = None; n = 0; first = []
    for od in D.starts():
        d = D.decode(od, deadline=end if best else math.inf)
        if d is None: break
        n += 1; first.append(float(d[1]))
        if best is None or d[1] < best[0]: best = (d[1], od, d[2])
        if cur is None or d[0] < cur[0]: cur = (d[0], od, d[2])
    ts = time.time(); n0 = n; N = len(cur[1]); turn = {t: [D.id[i, b] for b in items[i].angles if b != a] for t, (i, a) in enumerate(D.tok)}
    can = [bool(turn[t]) for t in range(len(D.tok))]; E, od, pos = cur; idle = 0
    while (now := time.time()) < end and N > 1 and idle < 1000:           # idle: nothing left to change (all pieces alike)
        T = T0 * (T1 / T0) ** ((now - ts) / max(end - ts, 1e-9)) * E; new = list(od); u = r.random(); i, j = r.randrange(N), r.randrange(N)
        if u < .25 and can[od[i]]: new[i] = r.choice(turn[od[i]])
        elif u < .65: new[i], new[j] = new[j], new[i]
        else: new.insert(j, new.pop(i))
        k = next((k for k in range(N) if new[k] != od[k]), None)
        if k is None: idle += 1; continue
        idle = 0; d = D.decode(new, pos[:k], E - T * math.log(1 - r.random()), end); n += 1     # Metropolis: threshold drawn first, so bad orders stop early
        if d is None: continue
        E, od, pos = d[0], new, d[2]; D.forget(k)
        if d[1] < best[0] - 1e-9: best = (d[1], new, d[2])
    if stats is not None: stats.update(starts=first, decodes=n, setup=ts - t0, rate=(n - n0) / max(time.time() - ts, 1e-9), seconds=time.time() - t0)
    placed = D.placed(best[1], best[2]); x0 = min(x for q in to_placements(items, placed, shift=False) for x, _ in q["vertices"])
    placed = [(i, a, x - x0, y) for i, a, x, y in placed]; return length(to_placements(items, placed)), placed


def warm(L, placed, items):
    x0 = min(x for q in to_placements(items, placed, shift=False) for x, _ in q["vertices"])
    return {"strip_width": L + .05, "items": [(i, a, x - x0 + .01, y) for i, a, x, y in placed]}


if __name__ == "__main__":
    from server.core import MarkerRun, Order, ROOT, build_items
    names = sys.argv[1].split(","); sec = float(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2][0] != "-" else 15.0
    for name in names:
        o = Order.parse(json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8")), name); S = o.sizes
        c = {s: 5 // len(S) + (i < 5 % len(S)) for i, s in enumerate(S)}; it = build_items(o, c, "free"); st = {}
        A = sum(o.kit_area[s] * k for s, k in c.items()); u = lambda L: f"{L:.1f} mm ({100 * A / L / o.W:.2f} %)"
        D = Decoder(o, it); od = next(D.starts()); D.decode(od); t = time.time()
        for _ in range(5): D.decode(od)
        full = 5 / (time.time() - t); L, P = search(o, it, sec, 0, st); ov = max_overlap(to_placements(it, P), o.W)
        print(f"{name} {c} pieces {len(P)} types {len(D.tok)} | full decodes/s {full:.0f}, in annealing {st['rate']:.0f}/s ({st['decodes']}), setup {st['setup']:.2f} s, "
              f"wall {st['seconds']:.2f} s | starts {[round(x) for x in st['starts']]} -> {u(L)} overlap {ov[0]:.4f} out {ov[1]:.4f}", flush=True)
        if "--engine" in sys.argv:
            for lab, w in (("scratch", None), ("order start", warm(L, P, it))):
                b = MarkerRun(o, it, 20, 1, 1, .5 if w is None else .4, w).run(); pl = to_placements(it, b[1]); print(f"  sparrow 20 s, {lab}: {u(length(pl))} overlap {max_overlap(pl, o.W)[0]:.4f}", flush=True)
