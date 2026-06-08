"""
Multi-element spider diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from .normalization import (
    PRIMITIVE_MANTLE_SUN1989, NMORB_SUN1989, SPIDER_ORDER_PM
)


def _spider(df: pd.DataFrame, norm_values: dict, norm_label: str,
            group_col: str, title: str, figsize: tuple) -> plt.Figure:
    available = [e for e in SPIDER_ORDER_PM if e in df.columns and e in norm_values]
    if len(available) < 3:
        raise ValueError(f"Not enough elements for spider diagram. Found: {available}")

    x_pos = np.arange(len(available))
    fig, ax = plt.subplots(figsize=figsize)

    def _plot(sub_df, color=None, label=None):
        for _, row in sub_df.iterrows():
            y = [row[e] / norm_values[e] for e in available]
            ax.plot(x_pos, y, "-", lw=0.6, color=color, alpha=0.4)
        medians = [sub_df[e].median() / norm_values[e] for e in available]
        ax.plot(x_pos, medians, "-o", ms=5, lw=1.8, color=color, label=label)

    if group_col and group_col in df.columns:
        cycle = [p["color"] for p in plt.rcParams["axes.prop_cycle"]]
        for i, (cat, grp) in enumerate(df.groupby(group_col)):
            _plot(grp, color=cycle[i % len(cycle)], label=cat)
        ax.legend(frameon=False)
    else:
        _plot(df, color="#0072B2", label="All samples")
        ax.legend(frameon=False)

    ax.set_yscale("log")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(available, rotation=45, ha="right")
    ax.set_ylabel(f"Sample / {norm_label}")
    ax.set_title(title)
    ax.grid(axis="x", lw=0.3, color="gray", alpha=0.5)
    fig.tight_layout()
    return fig


def spider_pm(df: pd.DataFrame, group_col: str = None,
              figsize=(11, 5)) -> plt.Figure:
    """Multi-element spider diagram normalized to Primitive Mantle (Sun & McDonough 1989)."""
    return _spider(df, PRIMITIVE_MANTLE_SUN1989,
                   "Primitive Mantle (Sun & McDonough 1989)",
                   group_col,
                   "Primitive Mantle-normalized Spider Diagram",
                   figsize)


def spider_morb(df: pd.DataFrame, group_col: str = None,
                figsize=(11, 5)) -> plt.Figure:
    """Multi-element spider diagram normalized to N-MORB (Sun & McDonough 1989)."""
    return _spider(df, NMORB_SUN1989,
                   "N-MORB (Sun & McDonough 1989)",
                   group_col,
                   "N-MORB-normalized Spider Diagram",
                   figsize)
