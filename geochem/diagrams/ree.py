"""
REE diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from ..style import log_scale, mark_reference, spans_orders
from .normalization import (
    CHONDRITE_MCDONOUGH1995, CHONDRITE_BOYNTON1984, REE_ORDER
)
from .patterns import plot_patterns
from .standards import REE_STANDARDS, standard_of


def ree_pattern(df: pd.DataFrame, group_col: str = None,
                normalization: str = "mcdonough1995",
                figsize=(9, 5)) -> plt.Figure:
    """
    REE pattern normalized to chondrite.
    normalization: 'mcdonough1995' | 'boynton1984'
    """
    norm = CHONDRITE_MCDONOUGH1995 if normalization == "mcdonough1995" else CHONDRITE_BOYNTON1984
    norm_label = "McDonough & Sun (1995)" if normalization == "mcdonough1995" else "Boynton (1984)"
    return _ree(df, norm, f"Chondrite ({norm_label})", group_col,
                "REE Pattern (Chondrite-normalized)", figsize)


def ree_normalized(df: pd.DataFrame, group_col: str = None,
                   standard: str = "PAAS_McLennan1989", figsize=(9, 5)) -> plt.Figure:
    """REE pattern normalized to any of `standards.REE_STANDARDS`."""
    chosen = standard_of(standard, REE_STANDARDS)
    return _ree(df, chosen.values, f"{chosen.name}, {chosen.reference}", group_col,
                f"REE Pattern ({chosen.name}-normalized)", figsize)


def _ree(df: pd.DataFrame, norm: dict, norm_label: str, group_col: str,
         title: str, figsize: tuple) -> plt.Figure:
    available = [e for e in REE_ORDER if e in df.columns and e in norm]
    if len(available) < 3:
        raise ValueError(f"Need at least 3 REE columns, found: {available}")

    fig, ax = plt.subplots(figsize=figsize)
    plot_patterns(ax, df, norm, available, group_col,
                  sample_style={"marker": "o", "ms": 4, "lw": 0.8, "alpha": 0.7})
    ax.set_xticklabels(available)
    ax.set_ylabel(f"Sample / {norm_label}")
    ax.set_title(title)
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
    ax.set_title("(La/Yb)$_N$ vs Yb$_N$")
    log_scale(ax)
    fig.tight_layout()
    return fig


def eu_ratio(df: pd.DataFrame) -> pd.Series:
    """Eu/Eu* = EuN / √(SmN × GdN), McDonough & Sun (1995) chondrite."""
    norm = CHONDRITE_MCDONOUGH1995
    eu_star = np.sqrt((df["Sm"] / norm["Sm"]) * (df["Gd"] / norm["Gd"]))
    return (df["Eu"] / norm["Eu"]) / eu_star


def eu_anomaly(df: pd.DataFrame, group_col: str = None,
               figsize=(7, 5)) -> plt.Figure:
    """Eu/Eu* anomaly vs SiO2 (or vs La/Yb if no SiO2)."""
    if not all(c in df.columns for c in ["Eu", "Sm", "Gd"]):
        raise ValueError("Eu, Sm, Gd required for Eu anomaly")
    norm = CHONDRITE_MCDONOUGH1995
    eu_eu = eu_ratio(df)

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

    if "La/Yb" in xlabel and spans_orders(x.to_numpy(float)) and not (x <= 0).any():
        log_scale(ax, "x")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Eu/Eu*")
    ax.set_title("Europium Anomaly")
    fig.tight_layout()
    return fig
