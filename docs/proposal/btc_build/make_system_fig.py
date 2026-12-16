"""Central figure: KAS-AI system pipeline (time axis, measured numbers, business value, fallback cascade).
Same visual style as docs/proposal/make_diagrams.py (palette, DejaVu Sans, rounded boxes, bold first line).
Writes ../fig_v2/fig_kasai_system.png (6.5 in wide, 220 dpi, text >= 7.5 pt)."""
import os, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__)); PROP = os.path.dirname(HERE)
INK, INK2 = "#1b1b1b", "#52514e"
BLUE, ORANGE, RED, GREEN, GRAY = "#2a78d6", "#d9822b", "#c2452d", "#2f8f5b", "#9a9993"
LBLUE, LORANGE, LRED, LGREEN, LGRAY = "#dce9f9", "#fbe9d4", "#f7dcd5", "#dbeee2", "#eeede9"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
FS, LH = 7.6, 2.05


def box(x, y, w, h, text, fc, ec, ls="-", lw=1.2, fs=FS, color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.0", fc=fc, ec=ec, lw=lw, ls=ls, zorder=2))
    lines = text.split("\n"); y0 = y + h / 2 + (len(lines) - 1) * LH / 2
    for i, ln in enumerate(lines):
        ax.text(x + w / 2, y0 - i * LH, ln, ha="center", va="center", fontsize=fs, color=color,
                fontweight="bold" if i == 0 else "normal", zorder=3)


def arrow(p, q, color=INK2, ls="-", lw=1.4):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=10, color=color, lw=lw, ls=ls,
                                 shrinkA=0, shrinkB=0, zorder=1))


fig, ax = plt.subplots(figsize=(6.5, 4.75))
ax.set_xlim(0, 100); ax.set_ylim(0, 73); ax.axis("off")
fig.subplots_adjust(0.01, 0.01, 0.99, 0.99)

# ---- row 1: pipeline stages on a time axis --------------------------------------------------
W, G, X0 = 18.2, 2.0, 0.5
xs = [X0 + i * (W + G) for i in range(5)]
YS, HS = 45.5, 21.0
times = ["t = 0", "≈ 1 ms", "< 1 s → 100 s", "t = 5 s", "t ≤ 100 s"]
for x, t in zip(xs, times):
    ax.text(x + W / 2, 69.6, t, ha="center", va="center", fontsize=FS, color=INK2)
arrow((X0, 71.6), (99.5, 71.6), color=GRAY, lw=1.0)
stages = [
    ("① Đầu vào\nbộ rập (1 bộ × n)\nJSON theo đề\nCAD: hướng mở rộng", LGRAY, GRAY),
    ("② Dự báo nhanh\n21 đặc trưng rập\nđúng số bộ: 75%\nsai số vải: 1.3%\n(kiểm tra mới)", LORANGE, ORANGE),
    ("③ KAS tối ưu\ndự phòng < 1 s\nkhối k bộ (sparrow)\n+ ghép DP\n→ tốt dần (anytime)", LBLUE, BLUE),
    ("④ Dự báo hai bước\nnghiệm tạm + rập\nđủ chắc (57% đơn)\n→ đúng ≈ 91%\n(kiểm tra mới)\nchưa chắc → chờ ⑤", LORANGE, ORANGE),
    ("⑤ Sơ đồ cuối\n−7.7% vải/bộ vs\nsparrow cùng 100 s\n(−2.9% canh sợi)\nvalidator: 0 lỗi\n→ JSON / DXF", LGREEN, GREEN),
]
for x, (t, fc, ec) in zip(xs, stages):
    box(x, YS, W, HS, t, fc, ec)
for i in range(4):
    arrow((xs[i] + W, YS + HS / 2), (xs[i + 1], YS + HS / 2))

# ---- row 2: business value ----------------------------------------------------------------------
ax.text(xs[2] + W / 2, 33.0, "Giá trị cho\ndoanh nghiệp", fontsize=8.2, fontweight="bold", color=ORANGE, ha="center", va="center")
YB, HB = 27.5, 11.0
biz = [
    (0, "Thiết kế\ngợi ý rập\n(hướng phát triển)", "white", "--"),
    (1, "Báo giá\ntrong ≈ 1 ms\nchưa cần xếp sơ đồ", LGRAY, "-"),
    (3, "Mua vải\nđủ vải: 96% đơn,\ndư ≈ 1%\n(kiểm tra mới)", LGRAY, "-"),
    (4, "Cắt\nsơ đồ hợp lệ\ntiền tiết kiệm: B2.5", LGRAY, "-"),
]
for i, t, fc, ls in biz:
    box(xs[i], YB, W, HB, t, fc, GRAY, ls=ls)
    arrow((xs[i] + W / 2, YS), (xs[i] + W / 2, YB + HB), color=ORANGE, ls=ls)

# ---- row 3: fallback cascade -------------------------------------------------------------------
box(X0, 13.3, 99.0, 11.0,
    "Nguyên tắc dự phòng nhiều tầng\n"
    "Tối ưu: shelf < 1 s → KAS tốt dần → validator chính xác ⇒ bị ngắt lúc nào cũng có sơ đồ hợp lệ\n"
    "Dự báo: ~1 ms (báo giá) → 5 s nếu mô hình đủ chắc → không chắc thì chờ kết quả đầy đủ",
    LRED, RED)

# ---- row 4: AI loop after deployment (future) ---------------------------------------------------
box(X0, 1.0, 99.0, 9.6,
    "⑥ Sau vận hành (hướng phát triển, Phụ lục B.13): vòng lặp học từ dữ liệu vận hành\n"
    "kết quả mỗi đơn → huấn luyện lại dự báo · chọn cấu hình/seed cho KAS (bandit) · gợi ý thiết kế rập",
    "white", GRAY, ls="--")

fig.savefig(f"{PROP}/fig_v2/fig_kasai_system.png", dpi=220)
print("ok")
