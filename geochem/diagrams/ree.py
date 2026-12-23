"""
REE diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from ..style import mark_reference
from .normalization import (
    CHONDRITE_MCDONOUGH1995, CHONDRITE_BOYNTON1984, REE_ORDER
)


def ree_pattern(df: pd.DataFrame, group_col: str = None,
                normalization: str = "mcdonough1995",
                figsize=(9, 5)) -> plt.Figure:
    """
    REE pattern normalized to chondrite.
    normalization: 'mcdonough1995' | 'boynton1984'
    """
    norm = CHONDRITE_MCDONOUGH1995 if normalization == "mcdonough1995" else CHONDRITE_BOYNTON1984
    norm_label = "McDonough & Sun (1995)" if normalization == "mcdonough1995" else "Boynton (1984)"

    available = [e for e in REE_ORDER if e in df.columns and e in norm]
    if len(available) < 3:
        raise ValueError(f"Need at least 3 REE columns, found: {available}")

    x_pos = np.arange(len(available))
    fig, ax = plt.subplots(figsize=figsize)

    def _plot_lines(sub_df, color=None, label=None, alpha=1.0):
        for _, row in sub_df.iterrows():
            y = [row[e] / norm[e] for e in available]
            ax.plot(x_pos, y, "-o", ms=4, lw=0.8,
                    color=color, alpha=alpha * 0.7)
        # median line
        medians = [sub_df[e].median() / norm[e] for e in available]
        ax.plot(x_pos, medians, "-o", ms=5, lw=1.8,
                color=color, label=label, alpha=alpha)

    if group_col and group_col in df.columns:
        prop_cycle = plt.rcParams["axes.prop_cycle"]
        colors = [p["color"] for p in prop_cycle]
        for i, (cat, grp) in enumerate(df.groupby(group_col)):
            _plot_lines(grp, color=colors[i % len(colors)], label=cat)
        ax.legend(frameon=False)
    else:
        _plot_lines(df, color="#0072B2", label="All samples")
        ax.legend(frameon=False)

    ax.set_yscale("log")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(available)
    ax.set_ylabel(f"Sample / Chondrite ({norm_label})")
    ax.set_title("REE Pattern (Chondrite-normalized)")
    ax.grid(axis="x", lw=0.3, color="gray", alpha=0.5)
    fig.tight_layout()
    return fig


def la_yb_yb(df: pd.DataFrame, group_col: str = None,
              figsize=(7, 5)) -> plt.Figure:
    """(La/Yb)N vs YbN — degree of REE fractionation vs HREE enrichment."""
    if "La" not in df.columns or "Yb" not in df.columns:
        raise ValueError("La and Yb required")
    norm = CHONDRITE_MCDONOUGH1995
    la_yb_n = (df["La"] / norm["La"]) / (df["Yb"] / norm["Yb"])
    yb_n    = df["Yb"] / norm["Yb"]

    fig, ax = plt.subplots(figsize=figsize)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            i = grp.index
            ax.scatter(yb_n[i], la_yb_n[i], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(yb_n, la_yb_n, s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("Yb$_N$ (chondrite-normalized)")
    ax.set_ylabel("(La/Yb)$_N$")
    ax.set_title("(La/Yb)N vs YbN")
    ax.set_xscale("log")
    ax.set_yscale("log")
    fig.tight_layout()
    return fig


def eu_anomaly(df: pd.DataFrame, group_col: str = None,
               figsize=(7, 5)) -> plt.Figure:
    """Eu/Eu* anomaly vs SiO2 (or vs La/Yb if no SiO2)."""
    if not all(c in df.columns for c in ["Eu", "Sm", "Gd"]):
        raise ValueError("Eu, Sm, Gd required for Eu anomaly")
    norm = CHONDRITE_MCDONOUGH1995
    eu_star = np.sqrt((df["Sm"] / norm["Sm"]) * (df["Gd"] / norm["Gd"]))
    eu_eu   = (df["Eu"] / norm["Eu"]) / eu_star

    fig, ax = plt.subplots(figsize=figsize)
    ax.axhline(1, color="gray", lw=0.8, ls="--")

    if "SiO2" in df.columns:
        x, xlabel = df["SiO2"], "SiO$_2$ (wt%)"
    elif "La" in df.columns and "Yb" in df.columns:
        x = (df["La"] / norm["La"]) / (df["Yb"] / norm["Yb"])
        xlabel = "(La/Yb)$_N$"
    else:
        x = np.arange(len(df))
        xlabel = "Sample index"

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            i = grp.index
            ax.scatter(x[i], eu_eu[i], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(x, eu_eu, s=35, zorder=5, color="#0072B2")

    ax.set_xlabel(xlabel)
    ax.set_ylabel("Eu/Eu*")
    ax.set_title("Europium Anomaly")
    fig.tight_layout()
    return fig
