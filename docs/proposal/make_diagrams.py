"""Algorithm / concept diagrams for the proposal v2 (matplotlib only; graphviz is not installed).
Run from repo root:  PYTHONPATH=src .venv/bin/python docs/proposal/make_diagrams.py
Writes docs/proposal/fig_v2/diag_*.png (>= 220 dpi).  Real data used:
  - layout drawing:   results/bench/kas_m9/mini_new_s1/set_000278.json (+ data/official_repo/train/set_000278.json)
  - anytime curves:   commit lines of results/bench/kas_m9/mini_new_s1/set_*.log
  - loss waterfall:   research/10_loss_anatomy_and_next_ideas.md section 2 (numbers typed below, each tagged with its source)
"""
import json, re, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon as MPoly, Rectangle, FancyArrowPatch

R = "docs/proposal/"; F = R + "fig_v2/"; os.makedirs(F, exist_ok=True)
INK, INK2, GRID = "#1b1b1b", "#52514e", "#e4e3df"
BLUE, ORANGE, RED, GREEN, GRAY = "#2a78d6", "#d9822b", "#c2452d", "#2f8f5b", "#9a9993"
LBLUE, LORANGE, LRED, LGREEN, LGRAY = "#dce9f9", "#fbe9d4", "#f7dcd5", "#dbeee2", "#eeede9"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "figure.dpi": 100, "axes.edgecolor": INK2})
DPI = 220


def box(ax, x, y, w, h, text, fc=LGRAY, ec=GRAY, fs=9, bold_first=True, lw=1.2, color=INK, ha="center", r=0.9, zorder=2, lhs=0.21):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, zorder=zorder))
    lines = text.split("\n")
    n = len(lines); lh = fs * lhs
    y0 = y + h / 2 + (n - 1) * lh / 2 * 1.0
    tx = x + w / 2 if ha == "center" else x + 1.2
    for i, ln in enumerate(lines):
        ax.text(tx, y0 - i * lh * 1.0, ln, ha=ha, va="center", fontsize=fs, color=color,
                fontweight="bold" if (bold_first and i == 0) else "normal", zorder=zorder + 1)


def arrow(ax, p, q, color=INK2, lw=1.4, style="-|>", ls="-", rad=0.0, z=1, ms=11):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=ms, color=color, lw=lw, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}", zorder=z, shrinkA=0, shrinkB=0))


def new(figsize, xlim, ylim):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.axis("off")
    fig.subplots_adjust(0.01, 0.01, 0.99, 0.99)
    return fig, ax


# =====================================================================================
# (a) Pipeline of kas
# =====================================================================================
def diag_pipeline():
    fig, ax = new((6.5, 8.15), (0, 100), (-13, 112))
    FS = 7.6; L_ = 0.27
    def bx(x, y, w, h, t, fc, ec, fs=FS):
        box(ax, x, y, w, h, t, fc, ec, fs=fs, r=1.0, lhs=L_)
    # R1
    y1, h1 = 96, 15
    bx(0.5, y1, 22, h1, "Đầu vào\nJSON: tấm 6000×1500,\ncác loại mảnh", LGRAY, GRAY)
    bx(27, y1, 30, h1, "Tiền xử lý\nhình tròn → đa giác\nngoại tiếp (m = 48)\nkhe thiết kế 1.003 mm", LGRAY, GRAY)
    bx(62, y1, 23, h1, "Dự phòng (< 1 s)\nshelf luôn hợp lệ\n→ ghi file ngay", LORANGE, ORANGE)
    bx(88.5, y1, 11, h1, "Luôn\ncó file\nhợp lệ", LGREEN, GREEN)
    arrow(ax, (22.5, y1 + 7.5), (27, y1 + 7.5)); arrow(ax, (57, y1 + 7.5), (62, y1 + 7.5)); arrow(ax, (85, y1 + 7.5), (88.5, y1 + 7.5), color=GREEN)
    # Phase A
    ya, ha_ = 57, 35
    ax.add_patch(FancyBboxPatch((0.5, ya), 99, ha_, boxstyle="round,pad=0,rounding_size=1.2", fc="white", ec=BLUE, lw=1.8, zorder=1))
    ax.text(2.5, ya + ha_ - 3, "PHA A (0 → 80 s): 4 job song song, mỗi job 2 luồng", fontsize=8.2, fontweight="bold", color=BLUE, va="center")
    for i, (a, b) in enumerate([("Job 1: k = 2", ""), ("Job 2: k = 1", ""), ("Job 3: k = 3", ""), ("Job 4: k = 4", "")]):
        x = 2.5 + i * 24.3
        bx(x, ya + 10.5, 22.2, 17.5, f"{a}\nsparrow GLS:\nkhám phá 40 s\n→ nén 40 s", LBLUE, BLUE)
        arrow(ax, (x + 11.1, ya + 10.5), (x + 11.1, ya + 8.2), color=BLUE, lw=1.1)
    ax.add_patch(Rectangle((2.5, ya + 2.5), 95, 5.7, fc=LBLUE, ec=BLUE, lw=1.0, zorder=2))
    ax.text(50, ya + 5.35, "mỗi khi có khối hẹp hơn: gửi (k, seed, chiều rộng, bố cục) về điều phối", ha="center", va="center", fontsize=FS, color=INK)
    arrow(ax, (42, y1), (42, ya + ha_), color=BLUE)
    # R3
    y3, h3 = 33, 17
    bx(0.5, y3, 44, h3, "Thư viện khối\nmỗi (k, seed): giữ khối hẹp nhất\ncả hướng 0° và quay 180°\n(chỉ giữ khối hợp lệ)", LGRAY, GRAY)
    bx(52, y3, 47.5, h3, "Ghép khối bằng DP (knapsack 1-D)\nmax Σk với Σ chiều rộng ≤ 6000\ntrượt cứng tới khe 1.003 mm\nghép lại mỗi ≥ 1.5 s khi có khối hẹp hơn", LBLUE, BLUE)
    arrow(ax, (22, ya), (22, y3 + h3), color=BLUE); arrow(ax, (44.5, y3 + 8.5), (52, y3 + 8.5), color=BLUE)
    # R4
    y4, h4 = 9, 17
    bx(0.5, y4, 31, h4, "PHA B (80 → 97 s)\nthiếu e mm cho n+1 bộ:\ne ≤ 0.5% L → nén nóng\nkhối dùng nhiều nhất;\nngược lại nén thường", LORANGE, ORANGE)
    bx(36, y4, 29, h4, "Hậu xử lý an toàn\nkẹp biên; xoay vi mô\n1e-8…5e-8 rad để phá\ncạnh song song", LRED, RED)
    bx(70, y4, 29.5, h4, "Validator chính xác\nf64, độc lập: khe ≥ 1 mm,\ntrong tấm, đủ bộ,\nbản sao cứng", LGREEN, GREEN)
    arrow(ax, (31.5, y4 + 8.5), (36, y4 + 8.5)); arrow(ax, (65, y4 + 8.5), (70, y4 + 8.5), color=GREEN)
    arrow(ax, (12, y3), (12, y4 + h4), color=ORANGE, lw=1.3)
    ax.text(13.5, 29.5, "khi 4 job xong", fontsize=7.4, color=ORANGE, va="center")
    arrow(ax, (74, y3), (52, y4 + h4), color=GREEN, lw=1.2, ls="--")
    ax.text(70, 29.2, "mọi ứng viên của DP", fontsize=7.4, color=GREEN, va="center", ha="left", bbox=dict(fc="white", ec="none", pad=0.6))
    # write
    arrow(ax, (84.7, y4), (84.7, 4.3), color=GREEN)
    ax.add_patch(FancyBboxPatch((52, -3.2), 47.5, 7.5, boxstyle="round,pad=0,rounding_size=1", fc=LGREEN, ec=GREEN, lw=1.2, zorder=2))
    ax.text(75.7, 0.5, "Ghi file nguyên tử: chỉ khi hợp lệ và n tăng", ha="center", va="center", fontsize=FS, fontweight="bold")
    # time axis
    y0 = -12.5
    segs = [(0, 1, GRAY, ""), (1, 80, BLUE, "Pha A: job chạy, ghép lại liên tục"), (80, 97, ORANGE, "Pha B"), (97, 100, RED, "")]
    for a, b, c, t in segs:
        xa, xb = 0.5 + a * 0.99, 0.5 + b * 0.99
        ax.add_patch(Rectangle((xa, y0), xb - xa, 3.6, fc=c, ec="white", lw=0.6, alpha=0.92))
        if t: ax.text((xa + xb) / 2, y0 + 1.8, t, ha="center", va="center", fontsize=7.2, color="white", fontweight="bold")
    ax.text(0.5, -7.6, "0 s", ha="left", fontsize=7.2, color=INK2); ax.text(0.5 + 80 * 0.99, -7.6, "80 s", ha="center", fontsize=7.2, color=INK2)
    ax.text(0.5 + 97 * 0.99, -7.6, "97 s", ha="right", fontsize=7.2, color=INK2)
    fig.savefig(F + "diag_a_pipeline.png", dpi=DPI); plt.close(fig)


# =====================================================================================
# (b) block-and-compose concept with a real layout
# =====================================================================================
def read_layout(setname, run="kas_m9/mini_new_s1"):
    inst = json.load(open(f"data/official_repo/train/{setname}.json"))
    pl = json.load(open(f"results/bench/{run}/{setname}.json"))["placements"]
    return inst, pl


def kit_blocks(pl):
    sets = {}
    for p in pl:
        xs = [v[0] for v in p["vertices"]]
        a = sets.setdefault(p["set_id"], [1e18, -1e18]); a[0] = min(a[0], min(xs)); a[1] = max(a[1], max(xs))
    ids = sorted(sets, key=lambda s: sets[s][0]); blocks = []
    for s in ids:
        lo, hi = sets[s]
        if blocks and lo < blocks[-1]["hi"] - 0.5 * (hi - lo):
            blocks[-1]["sets"].append(s); blocks[-1]["hi"] = max(blocks[-1]["hi"], hi)
        else:
            blocks.append({"sets": [s], "lo": lo, "hi": hi})
    return blocks


def draw_pieces(ax, pl, sel=None, cmap_ids=None, ec="#222", lw=0.25, alpha=0.95, dx=0.0, dy=0.0):
    cm = plt.get_cmap("tab20")
    for p in pl:
        if sel is not None and p["set_id"] not in sel: continue
        v = np.array(p["vertices"]) + [dx, dy]
        ax.add_patch(MPoly(v, closed=True, fc=cm(cmap_ids[p["piece_id"]] % 20), ec=ec, lw=lw, alpha=alpha))


def diag_compose():
    setname = "set_000278"
    inst, pl = read_layout(setname)
    L, W = inst["L"], inst["W"]
    ids = sorted({p["piece_id"] for p in pl}); cid = {k: i for i, k in enumerate(ids)}
    blocks = kit_blocks(pl)
    widths = [b["hi"] - b["lo"] for b in blocks]
    n = len({p["set_id"] for p in pl})
    fig = plt.figure(figsize=(6.5, 5.8))
    axb = fig.add_axes([0.01, 0.76, 0.98, 0.23]); ax3 = fig.add_axes([0.01, 0.38, 0.98, 0.36]); ax4 = fig.add_axes([0.01, 0.01, 0.98, 0.33])
    for a in (axb, ax3, ax4): a.axis("off")
    FS = 7.6
    axb.set_xlim(0, 100); axb.set_ylim(0, 40)
    box(axb, 0, 2, 32, 36, "① Nén một khối\nsparrow (GLS) nén k bộ\n(k = 1…4, 9–160 mảnh)\nvào dải hẹp nhất; mỗi mm\ntiết kiệm được nhân n/k lần", LBLUE, BLUE, fs=FS, r=1.5, lhs=0.62)
    box(axb, 34, 2, 32, 36, "② Ghép bằng DP\nthư viện khối {(k, w)}\nmax Σk, Σw + khe ≤ 6000\n(knapsack 1-D chính xác)\nrot180 xen kẽ để ghép sát", LBLUE, BLUE, fs=FS, r=1.5, lhs=0.62)
    box(axb, 68, 2, 32, 36, "③ Đuôi quyết định n\nphần dư < 1 bộ bị bỏ\n(trung bình 0.8 điểm n/UB)\n→ khối k = 3, 4 và pha B\nnhắm tới bộ thứ n+1", LORANGE, ORANGE, fs=FS, r=1.5, lhs=0.62)
    arrow(axb, (32.2, 20), (33.8, 20), ms=8); arrow(axb, (66.2, 20), (67.8, 20), ms=8)
    ax3.set_xlim(-60, L + 60); ax3.set_ylim(-520, W + 420); ax3.set_aspect("equal")
    draw_pieces(ax3, pl, cmap_ids=cid, lw=0.2, alpha=0.95)
    ax3.add_patch(Rectangle((0, 0), L, W, fill=False, ec=INK, lw=1.0))
    for b in blocks: ax3.plot([b["lo"], b["lo"]], [-30, W + 30], color=BLUE, lw=0.6, ls=":")
    last = blocks[-1]["hi"]
    ax3.plot([last] * 2, [-30, W + 30], color=BLUE, lw=0.6, ls=":")
    ax3.add_patch(Rectangle((last, 0), L - last, W, fc=LRED, ec=RED, lw=1.0, hatch="////", alpha=0.55, zorder=0))
    ax3.annotate("", xy=(0, W + 120), xytext=(last, W + 120), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=1.1))
    ax3.text(last / 2, W + 190, f"DP chọn chuỗi {len(blocks)} khối k = 1 (mỗi khối ≈ {np.mean(widths):.0f} mm) → n = {n} bộ", ha="center", fontsize=FS + 0.4, color=BLUE, fontweight="bold")
    ax3.text(L, -200, f"đuôi trống {L - last:.0f} mm", ha="right", fontsize=FS, color=RED)
    ax3.text(L, -400, "x = 6000 mm", fontsize=FS - 0.4, color=INK2, ha="right")
    ax3.text(-40, W / 2, "1500", fontsize=FS - 0.4, rotation=90, va="center", ha="right", color=INK2)
    ax3.text(blocks[0]["lo"] + widths[0] / 2, -200, "1 khối = 1 bộ", ha="center", fontsize=FS - 0.4, color=BLUE)
    ax4.set_xlim(0, 100); ax4.set_ylim(-2, 36)
    ax4.text(0.5, 31, f"Vì sao đuôi quan trọng (thật: {setname}, UB = 21, kas được n = 19;\nlog kas: kế hoạch rẻ nhất cho 20 bộ vượt chiều dài tấm 271.6 mm):", fontsize=FS + 0.2, fontweight="bold", va="center")
    ax4.add_patch(Rectangle((0.5, 13), 70, 8, fc=LBLUE, ec=BLUE, lw=1.1)); ax4.text(35.5, 17, "19 khối k = 1 sát nhau (khe 1.003 mm)", ha="center", va="center", fontsize=FS)
    ax4.add_patch(Rectangle((70.5, 13), 3, 8, fc=LRED, ec=RED, lw=1.0, hatch="////")); ax4.text(75, 17, "đuôi trống (< 1 bộ)", fontsize=FS - 0.2, va="center", color=RED)
    ax4.add_patch(Rectangle((0.5, 3), 70, 8, fc="white", ec=GRAY, lw=1.0, ls="--")); ax4.text(35.5, 7, "20 bộ cần thêm ≈ 271.6 mm", ha="center", va="center", fontsize=FS, color=INK2)
    ax4.add_patch(Rectangle((70.5, 3), 29, 8, fc=LORANGE, ec=ORANGE, lw=1.2)); ax4.text(85, 7, "phần thiếu ≈ 1 bộ → nén\nkhối hẹp hơn", ha="center", va="center", fontsize=FS - 0.4, color=INK)
    ax4.text(0.5, -1.2, "Minh họa không theo tỉ lệ; số liệu 19, 21, 271.6 lấy từ nhật ký chạy của kas trên instance này.", fontsize=FS - 0.8, color=INK2)
    fig.savefig(F + "diag_b_compose.png", dpi=DPI); plt.close(fig)


# =====================================================================================
# (c) scheduler timeline + anytime curves from real logs
# =====================================================================================
def parse_log(path):
    ev, fb, ub = [], None, None
    for ln in open(path):
        m = re.search(r"fallback n=(\d+)/(\d+)", ln)
        if m: fb, ub = int(m.group(1)), int(m.group(2))
        m = re.search(r"\[\s*([\d.]+)s\] commit n=(\d+)/(\d+)", ln)
        if m: ev.append((float(m.group(1)), int(m.group(2))))
        m = re.search(r"done n=(\d+)/(\d+).*wall=([\d.]+)s", ln)
        if m: final = (int(m.group(1)), float(m.group(3)))
    return fb, ub, ev, final


def diag_timeline():
    fig = plt.figure(figsize=(7.0, 6.0))
    ax = fig.add_axes([0.20, 0.52, 0.77, 0.40]); ax2 = fig.add_axes([0.12, 0.09, 0.85, 0.30])
    lanes = [("Job 1: k=2", "khối k = 2, s0"), ("Job 2: k=1", "khối k = 1, s0"), ("Job 3: k=3", "khối k = 3, s0"), ("Job 4: k=4", "khối k = 4, s0")]
    for i, (_, lab) in enumerate(lanes):
        y = 4 - i
        ax.barh(y + 0.0, 40, left=0, height=0.62, color=LBLUE, ec=BLUE, lw=1)
        ax.barh(y + 0.0, 40, left=40, height=0.62, color=BLUE, ec=BLUE, lw=1)
        ax.barh(y, 17, left=80, height=0.62, color=ORANGE, ec=ORANGE, lw=1, alpha=0.9)
        if i == 0:
            ax.text(20, y, "khám phá (explore)", ha="center", va="center", fontsize=8.4, color=INK)
            ax.text(60, y, "nén (compress)", ha="center", va="center", fontsize=8.4, color="white")
            ax.text(88.5, y, "nén nóng", ha="center", va="center", fontsize=8.0, color="white")
        ax.text(-1.5, y, lab + "\n(2 luồng)", ha="right", va="center", fontsize=8)
    ax.barh(0, 97, left=0, height=0.5, color=LGRAY, ec=GRAY, lw=1)
    ax.text(-1.5, 0, "Điều phối\n(1 luồng nhẹ)", ha="right", va="center", fontsize=8.6)
    ax.text(48, 0, "nhận khối → DP + ghép → kiểm tra → ghi file (≥ 1.5 s/lần)", ha="center", va="center", fontsize=8.0)
    ax.barh(5, 1.2, left=0, height=0.5, color=GREEN)
    ax.text(-1.5, 5, "Dự phòng\n(shelf)", ha="right", va="center", fontsize=8.6)
    ax.text(2.5, 5, "< 1 s: có nghiệm hợp lệ ngay", va="center", fontsize=8.0, color=GREEN)
    ax.axvline(80, color=INK2, ls="--", lw=1); ax.text(79.3, 5.85, "80 s: hết pha A\n(job_frac = 0.8)", ha="right", fontsize=8, color=INK2, va="bottom")
    ax.axvline(97, color=RED, ls="--", lw=1.2); ax.text(97.6, 6.15, "97 s: dừng job", ha="left", fontsize=8, color=RED, va="bottom", bbox=dict(fc="white", ec="none", pad=1))
    ax.axvline(100, color=RED, lw=2); ax.text(100.8, 5.1, "100 s:\nbiên cứng", fontsize=7.8, color=RED, va="center", bbox=dict(fc="white", ec="none", pad=1))
    ax.set_xlim(0, 125); ax.set_ylim(-0.7, 7.0); ax.set_yticks([]); ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_xlabel("Thời gian chạy (s)", fontsize=9); ax.spines[["top", "right", "left"]].set_visible(False)
    ax.set_title("(a) Lịch chạy mặc định của kas (--time 100, 8 luồng)", loc="left", fontsize=10, fontweight="bold")
    # anytime curves
    cols = {"set_000693": BLUE, "set_000037": ORANGE, "set_000278": GREEN}
    for s, c in cols.items():
        fb, ub, ev, fin = parse_log(f"results/bench/kas_m9/mini_new_s1/{s}.log")
        t = [0.0] + [e[0] for e in ev] + [fin[1] if False else 97.1]
        n = [fb] + [e[1] for e in ev]; n.append(n[-1])
        ax2.step(t, np.array(n) / ub, where="post", color=c, lw=2, label=f"{s[-6:]} (UB = {ub}): {fb} → {n[-1]} bộ")
        ax2.scatter(t[:-1], np.array(n[:-1]) / ub, color=c, s=20, zorder=3)
    ax2.set_xscale("symlog", linthresh=1.0); ax2.set_xlim(0, 112)
    ax2.set_xticks([0, 1, 2, 5, 10, 20, 40, 80]); ax2.set_xticklabels(["0", "1", "2", "5", "10", "20", "40", "80"])
    ax2.axvline(80, color=INK2, ls="--", lw=1); ax2.axvline(97, color=RED, ls="--", lw=1)
    ax2.set_xlabel("Thời gian (s, thang symlog)", fontsize=9); ax2.set_ylabel("n / UB của nghiệm đang giữ", fontsize=9)
    ax2.grid(True, color=GRID); ax2.set_axisbelow(True); ax2.spines[["top", "right"]].set_visible(False)
    ax2.legend(loc="lower right", bbox_to_anchor=(0.9, 0.02), frameon=False, fontsize=8.4)
    ax2.set_title("(b) Anytime thật: nghiệm tốt nhất theo thời gian (log kas)", loc="left", fontsize=10, fontweight="bold")
    fig.savefig(F + "diag_c_timeline.png", dpi=DPI); plt.close(fig)


# =====================================================================================
# (d) loss anatomy waterfall (numbers: research/10 section 2, ACC-2 outputs, 30 sets)
# =====================================================================================
def diag_waterfall():
    steps = [("Cận trên\ndiện tích\n(UB = 100)", 100.0, "total"),
             ("Phần lẻ\ncủa UB", +3.37, "up"),
             ("Đuôi\ntrống", -0.79, "dn"),
             ("Khe cắt\n(kerf)", -1.35, "dn"),
             ("Khoảng trống\ntrong khối", -12.02, "dn"),
             ("Ranh giới\ngiữa khối", -2.58, "dn"),
             ("Mép\ntrên/dưới", -1.47, "dn"),
             ("Mép\ntrái", -0.14, "dn"),
             ("n/UB đạt\nđược", 85.02, "total")]
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    cur = 0; xs = np.arange(len(steps))
    for i, (lab, v, kind) in enumerate(steps):
        if kind == "total":
            ax.bar(i, v, color=BLUE if i else GRAY, width=0.62); ax.text(i, v + 1.2, f"{v:.2f}", ha="center", fontsize=9.5, fontweight="bold")
            cur = v
        else:
            new_ = cur + v; lo, hi = min(cur, new_), max(cur, new_)
            col = GREEN if kind == "up" else (RED if "Khe" in lab else ORANGE)
            ax.bar(i, hi - lo, bottom=lo, color=col, width=0.62)
            ax.text(i, hi + 1.2, f"{v:+.2f}", ha="center", fontsize=9.2)
            ax.plot([i - 1 + 0.31, i - 0.31], [cur, cur], color=INK2, lw=0.8)
            cur = new_
    ax.plot([len(steps) - 2 + 0.31, len(steps) - 1 - 0.31], [cur, cur], color=INK2, lw=0.8)
    ax.set_xticks(xs); ax.set_xticklabels([s[0] for s in steps], fontsize=7.6)
    ax.set_ylim(60, 114); ax.set_ylabel("điểm n/UB (UB = 100)", fontsize=9)
    ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.spines[["top", "right"]].set_visible(False)
    ax.text(0.01, 0.97, "Phần mất do mật độ = 12.02 + 2.58 + 1.47 + 0.14 = 16.21;  cộng kerf 1.35 → 17.56 điểm", transform=ax.transAxes, fontsize=8.8, va="top", color=INK2)
    ax.text(3.6, 72, "khoảng trống trong khối = 74% phần mất do mật độ\n→ nén khối tốt hơn là đòn bẩy lớn nhất", ha="center", fontsize=8.8, color=ORANGE)
    fig.text(0.01, 0.005, "Dữ liệu: 30 đầu ra của bản Rust đầu tiên (ACC-2), phân tích raster 2 mm; 85.02 + 1.35 + 16.21 + 0.79 − 3.37 = 100.", fontsize=7.4, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(F + "diag_d_waterfall.png", dpi=DPI); plt.close(fig)


# =====================================================================================
# (e) research reasoning chain (hypothesis -> experiment -> result -> decision)
# =====================================================================================
def diag_chain():
    fig, ax = new((6.5, 7.8), (0, 100), (0, 121))
    W_, H_, G_ = 30, 12.2, 2.9
    FS = 7.6
    def node(x, y, text, kind):
        fc, ec = {"hyp": (LGRAY, GRAY), "ok": (LGREEN, GREEN), "neg": (LRED, RED), "adopt": (LBLUE, BLUE), "neu": ("white", GRAY)}[kind]
        box(ax, x, y, W_, H_, text, fc, ec, fs=FS, r=1.0, lhs=0.27)
    xs = [0.5, 35, 69.5]
    for x, t in zip(xs, ["Câu hỏi / giả thuyết", "Thí nghiệm → kết quả", "Quyết định"]):
        ax.text(x + W_ / 2, 118.5, t, ha="center", fontsize=8.6, fontweight="bold", color=INK2)
    rows = [101 - i * (H_ + G_) for i in range(7)]
    R = [
     (("L0–L1 Mất ở đâu?\nn/UB ≈ ρ·c/⌊c⌋; mất do khe\ncắt, đuôi tấm, khoảng trống", "hyp"), ("Phân rã vải thừa (30 set)\nmật độ ρ là đòn bẩy,\nkhông phải khe cắt", "neu"), ("Quyết định\nnâng mật độ ρ trong\nngân sách 120 s", "adopt")),
     (("L2 Xây dựng tuần tự đủ?\nA: NFP+BLF; B: module\ntiling; C: overlap-min", "hyp"), ("A 0.779 · B 0.794 · C 0.755\nH1 0.797 ✗ · H2 0.793 ✗\n(nén khởi tạo; lớn trước)", "neg"), ("Bỏ hướng xây dựng\nmỗi mảnh đặt 1 lần,\nkhông dời lại", "neg")),
     (("L3 Nén liên tục (sparrow)?\nmọi mảnh dời lại được;\nxoay tự do, có khe sẵn", "hyp"), ("sparrow 120 s: 0.803\n~480 mảnh/instance;\nkhông biết bộ lặp lại", "neu"), ("Dùng làm lõi nén\nkhông dùng trực tiếp cho\ntoàn bộ ~480 mảnh", "adopt")),
     (("L4 Khai thác cấu trúc bộ?\nnén khối k bộ (k = 1…4)\n+ DP ghép theo chiều dài", "hyp"), ("H3a 0.838 (+18/=12/−0)\nH3b 0/23 ✗ · k ≤ 6 0.836 ✗\nGHFI 0/30 ✗ · LNS 0/8 ✗\nH3d 0/6 ✗", "ok"), ("Giữ khối + DP; bỏ nhánh âm\nnút thắt = chiều rộng\ncủa khối lặp", "adopt")),
     (("H3e Dồn compute vào khối\nnhiều seed song song,\nưu tiên nén; thêm rot180", "hyp"), ("H3e 0.847 · +rot180 0.848\nsparrow @1200 s: mật độ\n0.848 (khác đơn vị n/UB)", "ok"), ("Cài lại bằng Rust (kas)\nđiều kiện: ≥ 600 bộ,\n0 lỗi (hạn 15/12)", "adopt")),
     (("L7 Rust có tái hiện H3e?\nsong song 4×2 luồng\n(E1: 4×2 tốt hơn 8×1)", "hyp"), ("mini_30: ACC-2 601 bộ,\nM9 0.8521; dev-200 0.844\ncùng ngân sách vs sparrow:\n+5 đến +10 điểm n/UB", "ok"), ("kas là solver chính thức\nM9 vs cơ sở: 12/180/8\n(p = 0.50, không ý nghĩa)", "adopt")),
     (("Giải phẫu: còn gì để lấy?\nranh giới khối 2.6 điểm;\ntrong khối 12.0 điểm", "hyp"), ("P1 khối tuần hoàn ✗ (P/w≈1)\nlấp lỗ ✗ · ghép cặp ✗\nđua seed ✗ (≤ 0.2% độ rộng)", "neg"), ("Còn lại: tăng tính toán;\nchưa có đòn bẩy cấu trúc\nrẻ nào được chứng minh", "neu")),
    ]
    for y, row in zip(rows, R):
        for x, (t, k) in zip(xs, row): node(x, y, t, k)
        arrow(ax, (xs[0] + W_, y + H_ / 2), (xs[1], y + H_ / 2), ms=9); arrow(ax, (xs[1] + W_, y + H_ / 2), (xs[2], y + H_ / 2), ms=9)
    for i in range(len(rows) - 1):
        arrow(ax, (xs[0] + W_ / 2, rows[i]), (xs[0] + W_ / 2, rows[i + 1] + H_), color=GRAY, lw=1.0, ms=8)
    lx = 0.5
    for fc, ec, t in [(LGRAY, GRAY, "giả thuyết"), (LGREEN, GREEN, "kết quả dương"), (LRED, RED, "kết quả âm"), (LBLUE, BLUE, "quyết định")]:
        ax.add_patch(FancyBboxPatch((lx, 1.0), 3.2, 3.2, boxstyle="round,pad=0,rounding_size=0.5", fc=fc, ec=ec, lw=1))
        ax.text(lx + 4.4, 2.6, t, fontsize=7.6, va="center"); lx += 8.5 + len(t) * 1.15
    fig.savefig(F + "diag_e_chain.png", dpi=DPI); plt.close(fig)


if __name__ == "__main__":
    diag_pipeline(); diag_compose(); diag_timeline(); diag_waterfall(); diag_chain()
    print("ok")
