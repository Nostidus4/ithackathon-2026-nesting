"""Render a solution to PNG."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon as MPoly

from .instance import Instance
from .solution import Solution, materialise


def plot_solution(inst: Instance, sol: Solution, path: str, title: str = "", dpi: int = 110,
                  color_by: str = "type") -> None:
    """color_by: 'type' (colour per piece type) or 'set' (colour per set)."""
    cmap = plt.get_cmap("tab20")
    fig, ax = plt.subplots(figsize=(14, 14 * inst.W / inst.L + 0.8))
    ax.add_patch(plt.Rectangle((0, 0), inst.L, inst.W, fill=False, ec="k", lw=1))
    sets = {}
    for pl in sol.placements:
        key = pl.type_index if color_by == "type" else sets.setdefault(pl.set_id, len(sets))
        col = cmap(key % 20)
        t = inst.pieces[pl.type_index]
        if t.is_circle:
            ax.add_patch(Circle((pl.tx, pl.ty), t.radius, fc=col, ec="k", lw=0.3, alpha=0.85))
        else:
            ax.add_patch(MPoly(materialise(inst, pl), closed=True, fc=col, ec="k", lw=0.3, alpha=0.85))
    ax.set_xlim(-20, inst.L + 20)
    ax.set_ylim(-20, inst.W + 20)
    ax.set_aspect("equal")
    n = sol.n_sets
    ax.set_title(f"{title or inst.name}: n={n} (UB_area={inst.UB_area}), util={n * inst.A_set / (inst.L * inst.W):.3f}")
    fig.tight_layout()
    fig.savefig(path, dpi=dpi)
    plt.close(fig)
