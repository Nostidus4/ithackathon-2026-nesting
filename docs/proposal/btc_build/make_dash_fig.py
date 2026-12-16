"""Composite of KAS-AI dashboard screenshots -> ../fig_v2/fig_dash_v4.png
(a) Tổng quan (full width); (b) Dự báo tiêu hao and (c) Doanh nghiệp side by side.
Crop boxes are for the 1440-px-wide editorial dashboard screenshots (docs/proposal/fig_v2/dash_v4_*.png)."""
import os, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/fig_v2/"
ov = Image.open(P + "dash_v4_overview.png").convert("RGB").crop((30, 95, 1410, 945))
fc = Image.open(P + "dash_v4_forecast.png").convert("RGB").crop((128, 96, 1312, 1104))
bz = Image.open(P + "dash_v4_business.png").convert("RGB").crop((128, 96, 1312, 1104))
W = 6.5
top_h = W * ov.height / ov.width
half_w = (W - 0.1) / 2
bot_h = half_w * fc.height / fc.width
title = 0.17
H = title + top_h + title + bot_h
fig = plt.figure(figsize=(W, H), dpi=300)
def place(im, x, y, w, h, t):
    fig.text(x / W, (y + h + 0.03) / H, t, fontsize=6.5, fontweight="bold", va="bottom")
    ax = fig.add_axes([x / W, y / H, w / W, h / H]); ax.imshow(im); ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values(): s.set_color("#999"); s.set_linewidth(0.5)
place(ov, 0, bot_h + title, W, top_h, "(a) Tổng quan: sơ đồ thật, mỗi màu là một bộ; bộ thứ 19 tô cam")
place(fc, 0, 0, half_w, bot_h, "(b) Dự báo tiêu hao (fresh150)")
place(bz, W - half_w, 0, half_w, bot_h, "(c) Doanh nghiệp: máy tính ROI (đầu vào giả định)")
fig.savefig(P + "fig_dash_v4.png", dpi=300); print("ok")
