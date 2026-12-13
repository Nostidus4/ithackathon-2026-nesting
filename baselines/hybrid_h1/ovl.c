// Overlap-minimisation core (GLS separation local search) for kit nesting.
// Build: clang -O3 -march=native -shared -fPIC -o libovl.dylib ovl.c
// All geometry is in the frame of the piece centroid G.  Shapes are the (conservatively
// offset) polygons; two shapes collide iff their interiors intersect.
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
#include <time.h>

#define MAXK 20
#define EPS_C 2.0
#define INF 1e300

typedef struct {
    int nv, nk;
    double *vx, *vy;      // [NA][nv]
    double *px, *py;      // [NA][nk]
    double pr[MAXK];
    double *bb;           // [NA][4] offset poly bbox rel G
    double *ob;           // [NA][4] original poly bbox rel G
    double rmax, area;
} Type;

static int NT = 0, NA = 720;
static Type T[64];
static double CL, CW;
static int allowed[1024], nal = 0;

// pieces
static int N = 0, CAP = 0;
static int *pt, *pa;
static double *X, *Y;
static double *bx0, *by0, *bx1, *by1;
static int *stamp, curstamp = 0;

// grid
static double cs; static int gw, gh;
typedef struct { int n, cap; int *a; } Cell;
static Cell *cells;

// weights
static int64_t *wk = 0; static double *wv = 0; static int nw = 0, capw = 0;
static int *widx = 0; static int wmask = 0;

// rng
static uint64_t rs = 88172645463325252ULL;
static inline uint64_t rnd64(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static inline double rnd(void) { return (rnd64() >> 11) * (1.0 / 9007199254740992.0); }
static inline int rndi(int n) { return (int)(rnd64() % (uint64_t)n); }
static double gauss(void) { double u = rnd() + 1e-12, v = rnd(); return sqrt(-2 * log(u)) * cos(6.283185307179586 * v); }

// counters
long long c_evals = 0, c_moves = 0, c_pairs = 0, c_iters = 0, c_swaps = 0, c_swapacc = 0;
long long get_counter(int k) { return k == 0 ? c_evals : k == 1 ? c_moves : k == 2 ? c_pairs : k == 3 ? c_iters : k == 4 ? c_swaps : c_swapacc; }

static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }

void seed_rng(uint64_t s) { rs = s * 2654435761ULL + 88172645463325252ULL; for (int i = 0; i < 10; i++) rnd64(); }

void reset_types(void) { NT = 0; }
void set_container(double L, double W, int na) { CL = L; CW = W; NA = na; }

void set_allowed(int n, const int *idx) { nal = n; for (int i = 0; i < n; i++) allowed[i] = idx[i]; }

// poly: offset polygon (nv,2) rel G; orig: original polygon (no,2) rel G; poles (nk,3)
void add_type(int nv, const double *poly, int no, const double *orig, int nk, const double *poles) {
    Type *t = &T[NT++];
    t->nv = nv; t->nk = nk;
    t->vx = malloc(sizeof(double) * NA * nv); t->vy = malloc(sizeof(double) * NA * nv);
    t->px = malloc(sizeof(double) * NA * nk); t->py = malloc(sizeof(double) * NA * nk);
    t->bb = malloc(sizeof(double) * NA * 4); t->ob = malloc(sizeof(double) * NA * 4);
    double rm = 0;
    for (int i = 0; i < nk; i++) t->pr[i] = poles[3 * i + 2];
    for (int a = 0; a < NA; a++) {
        double th = 6.283185307179586 * a / NA, c = cos(th), s = sin(th);
        double x0 = INF, y0 = INF, x1 = -INF, y1 = -INF;
        for (int i = 0; i < nv; i++) {
            double x = poly[2 * i], y = poly[2 * i + 1];
            double u = c * x - s * y, v = s * x + c * y;
            t->vx[a * nv + i] = u; t->vy[a * nv + i] = v;
            if (u < x0) x0 = u; if (u > x1) x1 = u; if (v < y0) y0 = v; if (v > y1) y1 = v;
            if (a == 0) { double r = sqrt(x * x + y * y); if (r > rm) rm = r; }
        }
        t->bb[4 * a] = x0; t->bb[4 * a + 1] = y0; t->bb[4 * a + 2] = x1; t->bb[4 * a + 3] = y1;
        x0 = INF; y0 = INF; x1 = -INF; y1 = -INF;
        for (int i = 0; i < no; i++) {
            double x = orig[2 * i], y = orig[2 * i + 1];
            double u = c * x - s * y, v = s * x + c * y;
            if (u < x0) x0 = u; if (u > x1) x1 = u; if (v < y0) y0 = v; if (v > y1) y1 = v;
        }
        t->ob[4 * a] = x0; t->ob[4 * a + 1] = y0; t->ob[4 * a + 2] = x1; t->ob[4 * a + 3] = y1;
        for (int i = 0; i < nk; i++) {
            double x = poles[3 * i], y = poles[3 * i + 1];
            t->px[a * nk + i] = c * x - s * y; t->py[a * nk + i] = s * x + c * y;
        }
    }
    t->rmax = rm;
    { double ar = 0; for (int i = 0, j = nv - 1; i < nv; j = i++) ar += poly[2 * j] * poly[2 * i + 1] - poly[2 * i] * poly[2 * j + 1]; t->area = fabs(ar) * 0.5; }
}

// ---------------------------------------------------------------- pair overlap
static inline double orient(double ax, double ay, double bx, double by, double cx, double cy) {
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
}
static inline int onseg(double ax, double ay, double bx, double by, double px, double py) {
    return px >= (ax < bx ? ax : bx) && px <= (ax < bx ? bx : ax) && py >= (ay < by ? ay : by) && py <= (ay < by ? by : ay);
}
// closed segment intersection (touching counts as hit)
static inline int seg_hit(double ax, double ay, double bx, double by, double cx, double cy, double dx, double dy) {
    double d1 = orient(cx, cy, dx, dy, ax, ay), d2 = orient(cx, cy, dx, dy, bx, by);
    if ((d1 > 0 && d2 > 0) || (d1 < 0 && d2 < 0)) return 0;
    double d3 = orient(ax, ay, bx, by, cx, cy), d4 = orient(ax, ay, bx, by, dx, dy);
    if ((d3 > 0 && d4 > 0) || (d3 < 0 && d4 < 0)) return 0;
    if (d1 == 0 && d2 == 0) return onseg(ax, ay, bx, by, cx, cy) || onseg(ax, ay, bx, by, dx, dy) || onseg(cx, cy, dx, dy, ax, ay);
    return 1;
}
static int pip(const double *vx, const double *vy, int nv, double ox, double oy, double px, double py) {
    int in = 0;
    for (int i = 0, j = nv - 1; i < nv; j = i++) {
        double xi = vx[i] + ox, yi = vy[i] + oy, xj = vx[j] + ox, yj = vy[j] + oy;
        if ((yi > py) != (yj > py) && px < (xj - xi) * (py - yi) / (yj - yi) + xi) in = !in;
    }
    return in;
}

static double pair_ov(int ta, int aa, double xa, double ya, int tb, int ab, double xb, double yb) {
    const Type *A = &T[ta], *B = &T[tb];
    const double *ba = &A->bb[4 * aa], *bb = &B->bb[4 * ab];
    double ax0 = ba[0] + xa, ay0 = ba[1] + ya, ax1 = ba[2] + xa, ay1 = ba[3] + ya;
    double bx0_ = bb[0] + xb, by0_ = bb[1] + yb, bx1_ = bb[2] + xb, by1_ = bb[3] + yb;
    double ix0 = ax0 > bx0_ ? ax0 : bx0_, iy0 = ay0 > by0_ ? ay0 : by0_;
    double ix1 = ax1 < bx1_ ? ax1 : bx1_, iy1 = ay1 < by1_ ? ay1 : by1_;
    if (ix0 >= ix1 || iy0 >= iy1) return 0.0;
    c_pairs++;
    // pole proxy
    double s = 0;
    int nka = A->nk, nkb = B->nk;
    const double *pxa = &A->px[aa * nka], *pya = &A->py[aa * nka];
    const double *pxb = &B->px[ab * nkb], *pyb = &B->py[ab * nkb];
    for (int i = 0; i < nka; i++) {
        double cx = pxa[i] + xa, cy = pya[i] + ya, ri = A->pr[i];
        for (int j = 0; j < nkb; j++) {
            double dx = cx - (pxb[j] + xb), dy = cy - (pyb[j] + yb);
            double rr = ri + B->pr[j];
            if (dx > rr || dx < -rr || dy > rr || dy < -rr) continue;
            double d2 = dx * dx + dy * dy;
            if (d2 < rr * rr) {
                double pd = rr - sqrt(d2);
                s += pd * (ri < B->pr[j] ? ri : B->pr[j]);
            }
        }
    }
    if (s > 0) return EPS_C + s;
    // exact edge test restricted to the bbox intersection
    int nva = A->nv, nvb = B->nv;
    const double *vxa = &A->vx[aa * nva], *vya = &A->vy[aa * nva];
    const double *vxb = &B->vx[ab * nvb], *vyb = &B->vy[ab * nvb];
    int ea[128], eb[128], na = 0, nb = 0;
    for (int i = 0, j = nva - 1; i < nva; j = i++) {
        double x0 = vxa[j] + xa, y0 = vya[j] + ya, x1 = vxa[i] + xa, y1 = vya[i] + ya;
        double mnx = x0 < x1 ? x0 : x1, mxx = x0 < x1 ? x1 : x0, mny = y0 < y1 ? y0 : y1, mxy = y0 < y1 ? y1 : y0;
        if (mxx < ix0 || mnx > ix1 || mxy < iy0 || mny > iy1) continue;
        if (na < 128) ea[na++] = j * 256 + i;
    }
    for (int i = 0, j = nvb - 1; i < nvb; j = i++) {
        double x0 = vxb[j] + xb, y0 = vyb[j] + yb, x1 = vxb[i] + xb, y1 = vyb[i] + yb;
        double mnx = x0 < x1 ? x0 : x1, mxx = x0 < x1 ? x1 : x0, mny = y0 < y1 ? y0 : y1, mxy = y0 < y1 ? y1 : y0;
        if (mxx < ix0 || mnx > ix1 || mxy < iy0 || mny > iy1) continue;
        if (nb < 128) eb[nb++] = j * 256 + i;
    }
    for (int p = 0; p < na; p++) {
        int j = ea[p] >> 8, i = ea[p] & 255;
        double ax = vxa[j] + xa, ay = vya[j] + ya, bx = vxa[i] + xa, by = vya[i] + ya;
        for (int q = 0; q < nb; q++) {
            int l = eb[q] >> 8, k = eb[q] & 255;
            double cx = vxb[l] + xb, cy = vyb[l] + yb, dx = vxb[k] + xb, dy = vyb[k] + yb;
            if (seg_hit(ax, ay, bx, by, cx, cy, dx, dy)) return EPS_C;
        }
    }
    // containment (one polygon strictly inside the other without edge crossings)
    if (ax0 >= bx0_ && ax1 <= bx1_ && ay0 >= by0_ && ay1 <= by1_) {
        if (pip(vxb, vyb, nvb, xb, yb, vxa[0] + xa, vya[0] + ya)) return EPS_C;
    } else if (bx0_ >= ax0 && bx1_ <= ax1 && by0_ >= ay0 && by1_ <= ay1) {
        if (pip(vxa, vya, nva, xa, ya, vxb[0] + xb, vyb[0] + yb)) return EPS_C;
    }
    return 0.0;
}

// ---------------------------------------------------------------- weights
static inline uint64_t hk(int64_t k) { uint64_t h = (uint64_t)k * 0x9E3779B97F4A7C15ULL; return h >> 20; }
static void w_rebuild_index(void) {
    memset(widx, 0xff, sizeof(int) * (wmask + 1));
    for (int e = 0; e < nw; e++) {
        uint64_t h = hk(wk[e]) & wmask;
        while (widx[h] >= 0) h = (h + 1) & wmask;
        widx[h] = e;
    }
}
static inline double wget(int i, int j) {
    if (nw == 0) return 1.0;
    int64_t k = i < j ? (int64_t)i * 100000 + j : (int64_t)j * 100000 + i;
    uint64_t h = hk(k) & wmask;
    while (widx[h] >= 0) { if (wk[widx[h]] == k) return wv[widx[h]]; h = (h + 1) & wmask; }
    return 1.0;
}
static void w_set(int i, int j, double w) {  // insert or update (rebuild index lazily by caller for new keys)
    int64_t k = i < j ? (int64_t)i * 100000 + j : (int64_t)j * 100000 + i;
    uint64_t h = hk(k) & wmask;
    while (widx[h] >= 0) { if (wk[widx[h]] == k) { wv[widx[h]] = w; return; } h = (h + 1) & wmask; }
    if (nw >= capw) { capw *= 2; wk = realloc(wk, sizeof(int64_t) * capw); wv = realloc(wv, sizeof(double) * capw); }
    wk[nw] = k; wv[nw] = w; widx[h] = nw; nw++;
}
void reset_weights(void) { nw = 0; w_rebuild_index(); }

// ---------------------------------------------------------------- grid
static void grid_range(double x0, double y0, double x1, double y1, int *cx0, int *cy0, int *cx1, int *cy1) {
    int a = (int)floor(x0 / cs), b = (int)floor(y0 / cs), c = (int)floor(x1 / cs), d = (int)floor(y1 / cs);
    if (a < 0) a = 0; if (b < 0) b = 0; if (c >= gw) c = gw - 1; if (d >= gh) d = gh - 1;
    *cx0 = a; *cy0 = b; *cx1 = c; *cy1 = d;
}
static void cell_add(Cell *c, int v) {
    if (c->n == c->cap) { c->cap = c->cap ? c->cap * 2 : 8; c->a = realloc(c->a, sizeof(int) * c->cap); }
    c->a[c->n++] = v;
}
static void cell_del(Cell *c, int v) {
    for (int k = 0; k < c->n; k++) if (c->a[k] == v) { c->a[k] = c->a[--c->n]; return; }
}
static void world_bbox(int i) {
    const double *b = &T[pt[i]].bb[4 * pa[i]];
    bx0[i] = b[0] + X[i]; by0[i] = b[1] + Y[i]; bx1[i] = b[2] + X[i]; by1[i] = b[3] + Y[i];
}
static void grid_insert(int i) {
    int a, b, c, d; grid_range(bx0[i], by0[i], bx1[i], by1[i], &a, &b, &c, &d);
    for (int y = b; y <= d; y++) for (int x = a; x <= c; x++) cell_add(&cells[y * gw + x], i);
}
static void grid_remove(int i) {
    int a, b, c, d; grid_range(bx0[i], by0[i], bx1[i], by1[i], &a, &b, &c, &d);
    for (int y = b; y <= d; y++) for (int x = a; x <= c; x++) cell_del(&cells[y * gw + x], i);
}

void init_state(int cap, double cell) {
    CAP = cap; N = 0;
    pt = realloc(pt, sizeof(int) * cap); pa = realloc(pa, sizeof(int) * cap);
    X = realloc(X, sizeof(double) * cap); Y = realloc(Y, sizeof(double) * cap);
    bx0 = realloc(bx0, sizeof(double) * cap); by0 = realloc(by0, sizeof(double) * cap);
    bx1 = realloc(bx1, sizeof(double) * cap); by1 = realloc(by1, sizeof(double) * cap);
    stamp = realloc(stamp, sizeof(int) * cap); memset(stamp, 0, sizeof(int) * cap); curstamp = 0;
    cs = cell; gw = (int)ceil(CL / cs) + 1; gh = (int)ceil(CW / cs) + 1;
    if (cells) { for (int i = 0; i < gw * gh; i++) free(cells[i].a); free(cells); }
    cells = calloc((size_t)gw * gh, sizeof(Cell));
    if (!wk) { capw = 4096; wk = malloc(sizeof(int64_t) * capw); wv = malloc(sizeof(double) * capw); wmask = (1 << 20) - 1; widx = malloc(sizeof(int) * (wmask + 1)); }
    nw = 0; w_rebuild_index();
}

static int add_piece_raw(int t, int a, double x, double y) {
    int i = N++;
    pt[i] = t; pa[i] = a; X[i] = x; Y[i] = y; world_bbox(i); grid_insert(i);
    return i;
}
static void set_piece(int i, int a, double x, double y) {
    grid_remove(i); pa[i] = a; X[i] = x; Y[i] = y; world_bbox(i); grid_insert(i);
}

void load_state(int n, const int *t, const int *a, const double *x, const double *y) {
    for (int i = 0; i < N; i++) grid_remove(i);
    N = 0;
    for (int i = 0; i < n; i++) add_piece_raw(t[i], a[i], x[i], y[i]);
    nw = 0; w_rebuild_index();
}
void get_state(int *a, double *x, double *y) { for (int i = 0; i < N; i++) { a[i] = pa[i]; x[i] = X[i]; y[i] = Y[i]; } }
int get_n(void) { return N; }

// ---------------------------------------------------------------- evaluation
static double eval_at(int self, int t, int a, double x, double y, double cutoff) {
    c_evals++;
    const double *b = &T[t].bb[4 * a];
    double qx0 = b[0] + x, qy0 = b[1] + y, qx1 = b[2] + x, qy1 = b[3] + y;
    int c0, r0, c1, r1; grid_range(qx0, qy0, qx1, qy1, &c0, &r0, &c1, &r1);
    int st = ++curstamp; double sum = 0;
    for (int cy = r0; cy <= r1; cy++) for (int cx = c0; cx <= c1; cx++) {
        Cell *c = &cells[cy * gw + cx];
        for (int k = 0; k < c->n; k++) {
            int j = c->a[k];
            if (j == self || stamp[j] == st) continue;
            stamp[j] = st;
            if (bx1[j] <= qx0 || bx0[j] >= qx1 || by1[j] <= qy0 || by0[j] >= qy1) continue;
            double o = pair_ov(t, a, x, y, pt[j], pa[j], X[j], Y[j]);
            if (o > 0) { sum += o * wget(self, j); if (sum >= cutoff) return sum; }
        }
    }
    return sum;
}

static inline int feas_range(int t, int a, double *xl, double *xh, double *yl, double *yh) {
    const double *o = &T[t].ob[4 * a];
    *xl = -o[0] + 1e-6; *xh = CL - o[2] - 1e-6; *yl = -o[1] + 1e-6; *yh = CW - o[3] - 1e-6;
    return *xl <= *xh && *yl <= *yh;
}
static inline double clampd(double v, double lo, double hi) { return v < lo ? lo : v > hi ? hi : v; }

// angle neighbourhood for continuous vs discrete
static int cont_angles = 1;

typedef struct { double e; int a; double x, y; } Cand;

static double refine(int self, int t, int *pa_, double *px_, double *py_, double e, double step0) {
    int a = *pa_; double x = *px_, y = *py_;
    double step = step0;
    int da = cont_angles ? (int)(step / (T[t].rmax + 1) * NA / 6.283185307179586 + 0.5) : 0;
    if (cont_angles && da < 1) da = 1;
    int budget = 400;
    while (step > 0.05 && budget > 0) {
        int improved = 0;
        for (int d = 0; d < 6 && budget > 0; d++) {
            double nx = x, ny = y; int na = a;
            if (d == 0) nx += step; else if (d == 1) nx -= step; else if (d == 2) ny += step; else if (d == 3) ny -= step;
            else if (cont_angles) { na = (a + (d == 4 ? da : -da) + NA) % NA; } else continue;
            double xl, xh, yl, yh;
            if (!feas_range(t, na, &xl, &xh, &yl, &yh)) continue;
            nx = clampd(nx, xl, xh); ny = clampd(ny, yl, yh);
            budget--;
            double ne = eval_at(self, t, na, nx, ny, e);
            if (ne < e) { e = ne; x = nx; y = ny; a = na; improved = 1; if (e <= 0) goto done; }
        }
        if (!improved) { step *= 0.5; if (cont_angles) { da = da / 2; if (da < 1) da = 1; } }
    }
done:
    *pa_ = a; *px_ = x; *py_ = y;
    return e;
}

static int rand_angle(void) { return allowed[rndi(nal)]; }

// find best position of piece (self may be -1 for new piece) by sampling + refine.  returns energy
static double search_best(int self, int t, int cur_a, double cur_x, double cur_y, double cur_e,
                          int ng, int nf, int *oa, double *ox, double *oy) {
    Cand top[3]; int nt = 0;
    double worst = cur_e;  // only accept candidates better than current
    double sz = T[t].rmax;
    for (int s = 0; s < ng + nf; s++) {
        int a; double x, y, xl, xh, yl, yh;
        if (s < ng) {
            a = rand_angle();
            if (!feas_range(t, a, &xl, &xh, &yl, &yh)) continue;
            x = xl + rnd() * (xh - xl); y = yl + rnd() * (yh - yl);
        } else {
            if (cont_angles) {
                a = rnd() < 0.5 ? cur_a : (cur_a + (int)(gauss() * 8.0 * NA / 360.0) + NA) % NA;
                if (rnd() < 0.15) a = rand_angle();
            } else a = rnd() < 0.6 ? cur_a : rand_angle();
            if (!feas_range(t, a, &xl, &xh, &yl, &yh)) continue;
            double sg = sz * (0.02 + 0.6 * rnd() * rnd());
            x = clampd(cur_x + gauss() * sg, xl, xh); y = clampd(cur_y + gauss() * sg, yl, yh);
        }
        double e = eval_at(self, t, a, x, y, worst);
        if (e >= worst) continue;
        int p = nt < 3 ? nt++ : 2;
        top[p] = (Cand){e, a, x, y};
        while (p > 0 && top[p].e < top[p - 1].e) { Cand tmp = top[p]; top[p] = top[p - 1]; top[p - 1] = tmp; p--; }
        if (nt == 3) worst = top[2].e < cur_e ? top[2].e : cur_e;
    }
    double be = cur_e; *oa = cur_a; *ox = cur_x; *oy = cur_y;
    for (int k = 0; k < nt; k++) {
        if (top[k].e >= cur_e && cur_e < INF) continue;
        int a = top[k].a; double x = top[k].x, y = top[k].y;
        double e = top[k].e;
        if (e > 0) e = refine(self, t, &a, &x, &y, e, sz * 0.25 + 1);
        if (e < be) { be = e; *oa = a; *ox = x; *oy = y; if (be <= 0) break; }
    }
    return be;
}

// returns index of the new piece
int insert_piece(int t, int ng) {
    int a0 = rand_angle(), a; double x, y, xl, xh, yl, yh;
    while (!feas_range(t, a0, &xl, &xh, &yl, &yh)) a0 = rand_angle();
    int i = add_piece_raw(t, a0, 0.5 * (xl + xh), 0.5 * (yl + yh));
    double e; a = a0; x = X[i]; y = Y[i];
    // temporarily treat as absent: search with self = i
    double cur = INF;
    e = search_best(i, t, a0, X[i], Y[i], cur, ng, 0, &a, &x, &y);
    if (e >= INF) { a = a0; x = X[i]; y = Y[i]; }
    set_piece(i, a, x, y);
    return i;
}

// ---------------------------------------------------------------- separation
typedef struct { int i, j; double o; } PairO;
static PairO *plist = 0; static int pl_n = 0, pl_cap = 0;
static double *piece_o = 0;  // per-piece unweighted overlap

static double compute_all(void) {
    static int *st2 = 0; static int st2cap = 0;
    (void)st2; (void)st2cap;
    pl_n = 0; double tot = 0;
    if (!piece_o) piece_o = malloc(sizeof(double) * CAP);
    for (int i = 0; i < N; i++) piece_o[i] = 0;
    for (int i = 0; i < N; i++) {
        int c0, r0, c1, r1; grid_range(bx0[i], by0[i], bx1[i], by1[i], &c0, &r0, &c1, &r1);
        int st = ++curstamp;
        for (int cy = r0; cy <= r1; cy++) for (int cx = c0; cx <= c1; cx++) {
            Cell *c = &cells[cy * gw + cx];
            for (int k = 0; k < c->n; k++) {
                int j = c->a[k];
                if (j <= i || stamp[j] == st) continue;
                stamp[j] = st;
                if (bx1[j] <= bx0[i] || bx0[j] >= bx1[i] || by1[j] <= by0[i] || by0[j] >= by1[i]) continue;
                double o = pair_ov(pt[i], pa[i], X[i], Y[i], pt[j], pa[j], X[j], Y[j]);
                if (o > 0) {
                    if (pl_n == pl_cap) { pl_cap = pl_cap ? pl_cap * 2 : 1024; plist = realloc(plist, sizeof(PairO) * pl_cap); }
                    plist[pl_n++] = (PairO){i, j, o};
                    tot += o; piece_o[i] += o; piece_o[j] += o;
                }
            }
        }
    }
    return tot;
}

static void update_weights(void) {
    double omax = 0;
    for (int p = 0; p < pl_n; p++) if (plist[p].o > omax) omax = plist[p].o;
    // decay existing
    int m = 0;
    for (int e = 0; e < nw; e++) {
        double w = wv[e] * 0.95; if (w < 1.0) continue;
        wk[m] = wk[e]; wv[m] = w; m++;
    }
    nw = m; w_rebuild_index();
    for (int p = 0; p < pl_n; p++) {
        double w = wget(plist[p].i, plist[p].j);
        double mult = 1.2 + 0.8 * plist[p].o / (omax > 0 ? omax : 1);
        // undo decay for colliding pairs
        w_set(plist[p].i, plist[p].j, (w > 1.0 ? w / 0.95 : 1.0) * mult);
    }
}

static int *sv_a = 0; static double *sv_x = 0, *sv_y = 0;
static void snap_save(void) { for (int i = 0; i < N; i++) { sv_a[i] = pa[i]; sv_x[i] = X[i]; sv_y[i] = Y[i]; } }
static void snap_restore(void) { for (int i = 0; i < N; i++) if (pa[i] != sv_a[i] || X[i] != sv_x[i] || Y[i] != sv_y[i]) set_piece(i, sv_a[i], sv_x[i], sv_y[i]); }

// try to swap piece i with a random piece j of a different type
static void try_swap(int i) {
    int j = rndi(N), tries = 0;
    while ((pt[j] == pt[i]) && tries++ < 10) j = rndi(N);
    if (pt[j] == pt[i]) return;
    c_swaps++;
    double before = eval_at(i, pt[i], pa[i], X[i], Y[i], INF) + eval_at(j, pt[j], pa[j], X[j], Y[j], INF);
    int ai = pa[i], aj = pa[j]; double xi = X[i], yi = Y[i], xj = X[j], yj = Y[j];
    // align bbox centres
    const double *bi = &T[pt[i]].bb[4 * ai], *bj = &T[pt[j]].bb[4 * aj];
    double ci_x = 0.5 * (bi[0] + bi[2]), ci_y = 0.5 * (bi[1] + bi[3]);
    double cj_x = 0.5 * (bj[0] + bj[2]), cj_y = 0.5 * (bj[1] + bj[3]);
    double wxi = xj + cj_x - ci_x, wyi = yj + cj_y - ci_y;   // new pos of i
    double wxj = xi + ci_x - cj_x, wyj = yi + ci_y - cj_y;   // new pos of j
    double xl, xh, yl, yh;
    if (!feas_range(pt[i], ai, &xl, &xh, &yl, &yh)) return; wxi = clampd(wxi, xl, xh); wyi = clampd(wyi, yl, yh);
    if (!feas_range(pt[j], aj, &xl, &xh, &yl, &yh)) return; wxj = clampd(wxj, xl, xh); wyj = clampd(wyj, yl, yh);
    set_piece(i, ai, wxi, wyi); set_piece(j, aj, wxj, wyj);
    int a1 = ai; double x1 = wxi, y1 = wyi; int a2 = aj; double x2 = wxj, y2 = wyj;
    double e1 = eval_at(i, pt[i], a1, x1, y1, INF);
    e1 = refine(i, pt[i], &a1, &x1, &y1, e1, T[pt[i]].rmax * 0.15 + 1);
    set_piece(i, a1, x1, y1);
    double e2 = eval_at(j, pt[j], a2, x2, y2, INF);
    e2 = refine(j, pt[j], &a2, &x2, &y2, e2, T[pt[j]].rmax * 0.15 + 1);
    set_piece(j, a2, x2, y2);
    double after = eval_at(i, pt[i], pa[i], X[i], Y[i], INF) + eval_at(j, pt[j], pa[j], X[j], Y[j], INF);
    if (after < before * 0.98) { c_swapacc++; return; }
    set_piece(i, ai, xi, yi); set_piece(j, aj, xj, yj);
}


static int n_disrupt = 0;
void set_disrupt(int k) { n_disrupt = k; }
// forced swap of two pieces of different type and similar area (bbox-centre aligned), no acceptance test
static void force_swap(void) {
    for (int tr = 0; tr < 30; tr++) {
        int i = rndi(N);
        if (piece_o[i] <= 0 && tr < 20) continue;
        int j = rndi(N);
        if (pt[i] == pt[j]) continue;
        double r = T[pt[i]].area / T[pt[j]].area;
        if (r > 2.0 || r < 0.5) continue;
        int ai = pa[i], aj = pa[j]; double xi = X[i], yi = Y[i], xj = X[j], yj = Y[j];
        const double *bi = &T[pt[i]].bb[4 * ai], *bj = &T[pt[j]].bb[4 * aj];
        double wxi = xj + 0.5 * (bj[0] + bj[2]) - 0.5 * (bi[0] + bi[2]), wyi = yj + 0.5 * (bj[1] + bj[3]) - 0.5 * (bi[1] + bi[3]);
        double wxj = xi + 0.5 * (bi[0] + bi[2]) - 0.5 * (bj[0] + bj[2]), wyj = yi + 0.5 * (bi[1] + bi[3]) - 0.5 * (bj[1] + bj[3]);
        double xl, xh, yl, yh;
        if (!feas_range(pt[i], ai, &xl, &xh, &yl, &yh)) continue; wxi = clampd(wxi, xl, xh); wyi = clampd(wyi, yl, yh);
        if (!feas_range(pt[j], aj, &xl, &xh, &yl, &yh)) continue; wxj = clampd(wxj, xl, xh); wyj = clampd(wyj, yl, yh);
        set_piece(i, ai, wxi, wyi); set_piece(j, aj, wxj, wyj);
        return;
    }
}
// returns best total (unweighted) overlap; state is left at the best snapshot found.
// p: ng, nf, maxstagn, swap_prob*1000
double separate(double tlimit_s, int ng, int nf, int maxstagn, int swap_milli, int cont, double *hist_best) {
    double t_end = now() + tlimit_s;
    cont_angles = cont;
    if (!sv_a) { sv_a = malloc(sizeof(int) * CAP); sv_x = malloc(sizeof(double) * CAP); sv_y = malloc(sizeof(double) * CAP); }
    double best = INF; int stagn = 0;
    int *order = malloc(sizeof(int) * (N + 1));
    double tot;
    for (;;) {
        tot = compute_all();
        c_iters++;
        if (tot < best * (1 - 1e-4)) { best = tot; snap_save(); stagn = 0; }
        else stagn++;
        if (tot <= 0) { best = 0; snap_save(); break; }
        if (now() >= t_end) break;
        if (stagn >= maxstagn) { snap_restore(); tot = compute_all(); stagn = 0; for (int d = 0; d < n_disrupt; d++) force_swap(); if (n_disrupt) compute_all(); }
        update_weights();
        int m = 0;
        for (int i = 0; i < N; i++) if (piece_o[i] > 0) order[m++] = i;
        for (int k = m - 1; k > 0; k--) { int r = rndi(k + 1); int tmp = order[k]; order[k] = order[r]; order[r] = tmp; }
        for (int k = 0; k < m; k++) {
            int i = order[k];
            if ((k & 7) == 0 && now() >= t_end) break;
            double cur = eval_at(i, pt[i], pa[i], X[i], Y[i], INF);
            if (cur <= 0) continue;
            if (swap_milli > 0 && rndi(1000) < swap_milli && N > 1) { try_swap(i); cur = eval_at(i, pt[i], pa[i], X[i], Y[i], INF); if (cur <= 0) continue; }
            int a; double x, y;
            double e = search_best(i, pt[i], pa[i], X[i], Y[i], cur, ng, nf, &a, &x, &y);
            if (e < cur) { set_piece(i, a, x, y); c_moves++; }
        }
    }
    free(order);
    snap_restore();
    *hist_best = best;
    return best;
}

double total_overlap(void) { return compute_all(); }

// ---------------------------------------------------------------- H1 additions
static int cmp_bx0(const void *a, const void *b) { double x = bx0[*(const int *)a], y = bx0[*(const int *)b]; return x < y ? -1 : x > y; }
// greedy left/diagonal compaction keeping zero overlap (moves only if new position has zero overlap)
double compact_left(int rounds, double tlimit_s) {
    double t_end = now() + tlimit_s, moved = 0;
    int *ord = malloc(sizeof(int) * (N + 1));
    static const double steps[] = {256, 64, 16, 4, 1, 0.25};
    static const double dy[] = {0, -1, 1};
    for (int r = 0; r < rounds; r++) {
        for (int i = 0; i < N; i++) ord[i] = i;
        qsort(ord, N, sizeof(int), cmp_bx0);
        double rm = 0;
        for (int k = 0; k < N; k++) {
            if (now() >= t_end) goto out;
            int i = ord[k];
            for (int s = 0; s < 6; s++) {
                for (int d = 0; d < 3; d++) {
                    for (;;) {
                        double xl, xh, yl, yh;
                        if (!feas_range(pt[i], pa[i], &xl, &xh, &yl, &yh)) break;
                        double nx = X[i] - steps[s], ny = Y[i] + dy[d] * steps[s];
                        if (nx < xl) break;
                        ny = clampd(ny, yl, yh);
                        if (eval_at(i, pt[i], pa[i], nx, ny, 1e-9) > 0) break;
                        rm += X[i] - nx; set_piece(i, pa[i], nx, ny);
                    }
                }
            }
        }
        moved += rm;
        if (rm < 1.0) break;
    }
out:
    free(ord);
    return moved;
}
double max_x(void) { double m = 0; for (int i = 0; i < N; i++) if (bx1[i] > m) m = bx1[i]; return m; }

void set_len(double L) { CL = L; }
// scale all x positions by f (anchor x=0), clamp into the (already updated) container
void scale_x(double f) {
    for (int i = 0; i < N; i++) {
        double xl, xh, yl, yh;
        double nx = X[i] * f, ny = Y[i];
        if (feas_range(pt[i], pa[i], &xl, &xh, &yl, &yh)) { nx = clampd(nx, xl, xh); ny = clampd(ny, yl, yh); }
        set_piece(i, pa[i], nx, ny);
    }
}
