"""Figure: AI loop after deployment (design / future work). Writes ../fig_v2/fig_ai_loop.png"""
import os, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
HERE = os.path.dirname(os.path.abspath(__file__)); PROP = os.path.dirname(HERE)
fig = plt.figure(figsize=(6.5, 3.8), dpi=220)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 65); ax.set_ylim(0, 38); ax.axis("off")
FS = 7.6; INK, GR, INK2 = "#1b1b1b", "#9a9993", "#52514e"; BL, GN, OR, RD = "#2a78d6", "#2f8f5b", "#d9822b", "#c2452d"
LBLUE, LORANGE, LRED, LGREEN, LGRAY = "#dce9f9", "#fbe9d4", "#f7dcd5", "#dbeee2", "#eeede9"
plt.rcParams.update({"font.family": "DejaVu Sans"})
def box(x, y, w, h, text, fc, ec, ls="-", step=2.0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.7", fc=fc, ec=ec, lw=1.2, ls=ls))
    L = text.split("\n"); top = y + h / 2 + step * (len(L) - 1) / 2
    for i, l in enumerate(L):
        ax.text(x + w / 2, top - step * i, l, ha="center", va="center", fontsize=FS, color=INK, fontweight="bold" if i == 0 else "normal")
def arrow(x0, y0, x1, y1, c=INK2, ls="-"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=9, lw=1.3, color=c, ls=ls))
W, G, X0 = 11.9, 1.1, 0.45
xs = [X0 + i * (W + G) for i in range(5)]
Y1, H1 = 28.0, 9.4
row1 = [("Đơn hàng\n(bộ rập)", LGRAY, GR), ("AI dự báo\nbáo giá, mua vải\nan toàn", LORANGE, OR), ("KAS tối ưu\nsơ đồ + DXF", LBLUE, BL),
        ("Cắt thực tế", LGREEN, GN), ("Ghi nhận kết quả\nsố bộ thật, vải dùng,\nlỗi/thiếu vải,\nthời gian", LGRAY, GR)]
for x, (t, fc, ec) in zip(xs, row1): box(x, Y1, W, H1, t, fc, ec)
for i in range(4): arrow(xs[i] + W + 0.05, Y1 + H1 / 2, xs[i + 1] - 0.05, Y1 + H1 / 2)
Y2, H2 = 15.6, 8.4
row2 = [("(c) Gợi ý thiết kế\nrập (tương quan)", xs[0]), ("(a) Huấn luyện lại\ndự báo (có giám sát;\nđơn thiếu vải\ntrọng số cao)", xs[1]), ("(b) Chọn cấu hình/\nseed cho KAS:\ncontextual bandit", xs[2])]
for t, x in row2:
    box(x, Y2, W, H2, t, "white", OR, ls="--", step=1.9)
    arrow(x + W / 2, Y2 + H2 + 0.05, x + W / 2, Y1 - 0.05, c=OR, ls="--")
Y3, H3 = 8.0, 5.0
box(xs[0], Y3, xs[4] + W - xs[0], H3, "Kho dữ liệu của xưởng (tại chỗ; chỉ đặc trưng tổng hợp được dùng để huấn luyện)", LGRAY, GR, step=2.0)
for t, x in row2: arrow(x + W / 2, Y3 + H3 + 0.05, x + W / 2, Y2 - 0.05, c=OR, ls="--")
arrow(xs[4] + W / 2, Y1 - 0.05, xs[4] + W / 2, Y3 + H3 + 0.05, c=INK2)
box(xs[0], 0.8, xs[4] + W - xs[0], 5.2, "Chốt an toàn: mọi nghiệm đều qua validator chính xác;\nAI không bao giờ được thay nghiệm hợp lệ bằng nghiệm chưa kiểm chứng", LRED, RD, step=2.2)
fig.savefig(f"{PROP}/fig_v2/fig_ai_loop.png", dpi=220); print("ok")
