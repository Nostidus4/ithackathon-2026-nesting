"""Composite of three KAS-AI dashboard v4 screenshots (stacked crops) -> ../fig_v2/fig_dash_v4.png"""
import os, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/fig_v2/"
ov = Image.open(P+"dash_v4_overview.png").convert("RGB").crop((168,330,1272,650))
fc = Image.open(P+"dash_v4_forecast.png").convert("RGB").crop((168,1800,1272,2216))
bz = Image.open(P+"dash_v4_business.png").convert("RGB").crop((168,400,1272,640))
hs = [c.height for c in (ov,fc,bz)]
W = 6.5; sc = W/1104
fig = plt.figure(figsize=(W, sum(hs)*sc + 0.5), dpi=300)
tot = fig.get_size_inches()[1]; y = tot
titles = ["(a) Tổng quan: luồng xử lý nhiều tầng","(b) AI dự báo: dự phòng theo độ tin cậy (trả lời sớm hoặc chờ kết quả đầy đủ)","(c) Doanh nghiệp: máy tính ROI với đầu vào giả định"]
for im,t,h in zip((ov,fc,bz),titles,hs):
    y -= 0.16
    fig.text(0.005, y/tot, t, fontsize=6.5, fontweight="bold", va="bottom")
    y -= h*sc
    ax = fig.add_axes([0.0, y/tot, 1.0, h*sc/tot]); ax.imshow(im); ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values(): s.set_color("#999"); s.set_linewidth(0.5)
fig.savefig(P+"fig_dash_v4.png", dpi=300); print("ok", tot)
