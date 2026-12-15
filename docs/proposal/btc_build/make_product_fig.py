"""Composite product figure (2x2): dashboard story page, layout viewer, comparison page, real kas terminal excerpt.
Run from anywhere with the repo .venv python; writes ../fig_v2/fig_product_grid.png"""
import os, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); PROP = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(PROP))
def load(p, box=None):
    im = Image.open(p).convert("RGB")
    return im.crop(box) if box else im
story = load(f"{PROP}/fig_v2/dash_story.png", (480, 240, 2720, 1680))
viewer = load(f"{ROOT}/web-react/screenshots/v3/viewer_single_light_desktop.png")
compare = load(f"{PROP}/fig_v2/dash_compare_dev200.png")
# real log excerpt (copied from results/bench/kas_m9/mini_new_s1/set_000278.log; long numeric fields trimmed with an ellipsis)
log = [l.rstrip("\n") for l in open(f"{ROOT}/results/bench/kas_m9/mini_new_s1/set_000278.log")]
import re
def trim(l):
    l = re.sub(r" min_gap=Some\(([0-9]\.[0-9]{3})[0-9]*\)", r" min_gap=\1…", l)
    l = l.replace(" jitter=true", "")
    l = l.replace("kas: ", "")
    return l
keep = [trim(l) for l in log if ("fallback" in l or "commit n=" in l or l.startswith("kas: done"))]
lines = ["$ kas --input set_000278.json \\", "      --output out.json --time 100"] + keep
fig, axs = plt.subplots(2, 2, figsize=(6.5, 4.5), dpi=300)
fig.subplots_adjust(left=0.01, right=0.99, top=0.95, bottom=0.01, wspace=0.03, hspace=0.12)
titles = ["(a) Trang Câu chuyện", "(b) Trình xem bố cục", "(c) Trang So sánh (200 instance)", "(d) Bộ giải kas, dòng lệnh"]
for ax, t in zip(axs.flat, titles):
    ax.set_title(t, fontsize=6.5, loc="left", pad=2, fontweight="bold")
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_color("#999999"); sp.set_linewidth(0.5)
axs[0, 0].imshow(story); axs[0, 1].imshow(viewer); axs[1, 0].imshow(compare)
ax = axs[1, 1]; ax.set_facecolor("#1e1e1e"); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
n = len(lines)
for i, l in enumerate(lines):
    ax.text(0.03, 0.95 - i * 0.105, l, family="monospace", fontsize=5.8, color="#7ee787" if i < 2 else "#d4d4d4", va="top", ha="left")
fig.savefig(f"{PROP}/fig_v2/fig_product_grid.png", dpi=300)
print("ok", lines)
