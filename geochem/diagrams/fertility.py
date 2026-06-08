"""
Fertility / magma-source discrimination diagrams.

Sr/Y and (La/Yb)N are classic indicators of high-pressure (deep-crustal),
hydrous, "adakite-like" magmas associated with fertile porphyry Cu systems.
High Sr/Y and high (La/Yb)N reflect amphibole ± garnet in the residue and
suppressed plagioclase fractionation.

Conventional thresholds (whole-rock; also widely applied to apatite):
  Sr/Y      > 40  → fertile / adakitic      (Defant & Drummond 1990; Loucks 2014)
  (La/Yb)N  > 20  → fertile                  (e.g. Richards & Kerrich 2007)

These follow the uniform  fn(df, group_col=None)  signature.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from .normalization import CHONDRITE_MCDONOUGH1995 as _CH

_FERTILE_SRY = 40.0
_FERTILE_LAYB_N = 20.0


def _require(df, cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Required columns missing: {missing}")


def _scatter_by_group(ax, df, x, y, group_col):
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=str(cat), s=30, zorder=5)
        ax.legend(frameon=False, fontsize=8)
    else:
        ax.scatter(x, y, s=28, zorder=5, color="#0072B2", alpha=0.8)


# ── Sr/Y vs Y ────────────────────────────────────────────────────────────────────

def sr_y(df, group_col=None, threshold=_FERTILE_SRY, show_threshold=True,
         figsize=(7, 6)) -> plt.Figure:
    """
    Sr/Y vs Y — adakite / porphyry-fertility discrimination.

    `threshold` draws a reference line (default 40 = whole-rock adakite cutoff).
    NB: the 40 value is a *whole-rock* convention; apatite mineral chemistry has
    much lower Sr/Y — set your own threshold or show_threshold=False for minerals.
    """
    _require(df, ["Sr", "Y"])
    y_val = df["Y"]
    sry = df["Sr"] / df["Y"]

    fig, ax = plt.subplots(figsize=figsize)
    if show_threshold:
        ax.axhspan(threshold, 1e4, color="#41ab5d", alpha=0.07)
        ax.axhline(threshold, color="#41ab5d", lw=1, ls="--")
        ax.text(0.97, threshold * 1.15,
                f"Sr/Y > {threshold:g} (réf. roche totale = fertile)",
                transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                fontsize=8, color="#2c7a3f", style="italic")

    _scatter_by_group(ax, df, y_val, sry, group_col)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Y (ppm)")
    ax.set_ylabel("Sr/Y")
    ax.set_title("Sr/Y vs Y — fertilité")
    fig.tight_layout()
    return fig


# ── (La/Yb)N vs Y ────────────────────────────────────────────────────────────────

def la_yb(df, group_col=None, threshold=_FERTILE_LAYB_N, show_threshold=True,
          figsize=(7, 6)) -> plt.Figure:
    """
    (La/Yb)N vs Y — REE-fractionation fertility indicator.
    Default threshold 20 is a whole-rock convention (set your own for minerals).
    """
    _require(df, ["La", "Yb", "Y"])
    layb_n = (df["La"] / _CH["La"]) / (df["Yb"] / _CH["Yb"])
    y_val = df["Y"]

    fig, ax = plt.subplots(figsize=figsize)
    if show_threshold:
        ax.axhspan(threshold, 1e4, color="#41ab5d", alpha=0.07)
        ax.axhline(threshold, color="#41ab5d", lw=1, ls="--")
        ax.text(0.97, threshold * 1.15,
                f"(La/Yb)$_N$ > {threshold:g} (réf. roche totale)",
                transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                fontsize=8, color="#2c7a3f", style="italic")

    _scatter_by_group(ax, df, y_val, layb_n, group_col)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Y (ppm)")
    ax.set_ylabel("(La/Yb)$_N$")
    ax.set_title("(La/Yb)$_N$ vs Y — fertilité")
    fig.tight_layout()
    return fig


# ── Sr/Y vs (La/Yb)N cross-plot ──────────────────────────────────────────────────

def fertility_crossplot(df, group_col=None, figsize=(7, 6)) -> plt.Figure:
    """
    Sr/Y vs (La/Yb)N — combined fertility cross-plot.
    The fertile field is the upper-right quadrant (both ratios high).
    """
    _require(df, ["Sr", "Y", "La", "Yb"])
    sry = df["Sr"] / df["Y"]
    layb_n = (df["La"] / _CH["La"]) / (df["Yb"] / _CH["Yb"])

    fig, ax = plt.subplots(figsize=figsize)
    # fertile quadrant
    ax.axvspan(_FERTILE_LAYB_N, 1e4, ymin=0, ymax=1, color="#41ab5d", alpha=0.05)
    ax.axhspan(_FERTILE_SRY, 1e4, color="#41ab5d", alpha=0.05)
    ax.axhline(_FERTILE_SRY, color="0.5", lw=0.8, ls="--")
    ax.axvline(_FERTILE_LAYB_N, color="0.5", lw=0.8, ls="--")
    ax.text(0.97, 0.97, "fertile", transform=ax.transAxes, ha="right", va="top",
            fontsize=9, color="#2c7a3f", style="italic", fontweight="bold")

    _scatter_by_group(ax, df, layb_n, sry, group_col)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("(La/Yb)$_N$")
    ax.set_ylabel("Sr/Y")
    ax.set_title("Sr/Y vs (La/Yb)$_N$ — fertilité")
    fig.tight_layout()
    return fig
