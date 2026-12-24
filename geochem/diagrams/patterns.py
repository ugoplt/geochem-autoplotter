"""
Normalized multi-element curves, shared by the REE and spider diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from ..style import log_scale

# Beyond this many samples the individual curves fade
_CROWDED = 100


def plot_patterns(ax, df: pd.DataFrame, norm: dict, elements: list[str],
                  group_col: str = None, sample_style: dict = None, log: bool = True):
    """
    One curve per sample plus the median of each group.

    The samples of a group share a single line artist, broken by NaN between two
    samples: a 5000-row file draws as fast as a small one.
    """
    x = np.arange(len(elements))
    style = {"ls": "-", **(sample_style or {})}
    normalized = df[elements] / pd.Series(norm)[elements]
    if normalized.notna().any(axis=1).sum() > _CROWDED:            # a haze behind the medians
        style.update(marker="", alpha=0.25 * style.get("alpha", 1))

    def draw(rows, color, label):
        curves = np.column_stack([rows.to_numpy(float), np.full(len(rows), np.nan)])
        ax.plot(np.tile([*x, np.nan], len(rows)), curves.ravel(), color=color,
                gid=f"group:{label}", **style)
        ax.plot(x, rows.median(), "-o", ms=5, lw=1.8, color=color, label=label,
                zorder=4)

    if group_col and group_col in df.columns:
        colors = [p["color"] for p in plt.rcParams["axes.prop_cycle"]]
        for i, (cat, index) in enumerate(df.groupby(group_col).groups.items()):
            if normalized.loc[index].notna().any(axis=None):
                draw(normalized.loc[index], colors[i % len(colors)], str(cat))
    else:
        draw(normalized, "#0072B2", "All samples")
    ax.legend(frameon=False)

    if log:
        log_scale(ax, "y")
    ax.set_xticks(x)
    ax.xaxis.set_minor_locator(plt.NullLocator())
