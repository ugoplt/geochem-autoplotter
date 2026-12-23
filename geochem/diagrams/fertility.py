"""
Fertility / magma-source discrimination diagrams.

Sr/Y and (La/Yb)N are classic indicators of high-pressure (deep-crustal),
hydrous, "adakite-like" magmas associated with fertile porphyry Cu systems.
High Sr/Y and high (La/Yb)N reflect amphibole ± garnet in the residue and
suppressed plagioclase fractionation.

Thresholds drawn (whole rock): the adakite-like criteria of Richards & Kerrich
(2007), Sr/Y ≥ 20 and La/Yb ≥ 20, with Y ≤ 18 ppm and Yb ≤ 1.9 ppm. La/Yb = 20 is
the raw ratio, i.e. (La/Yb)N = 13.6 on the McDonough & Sun (1995) chondrite. They
describe a magma type; on their own they do not prove a rock is mineralized.

These follow the uniform  fn(df, group_col=None)  signature.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from ..style import mark_reference
from .normalization import CHONDRITE_MCDONOUGH1995 as _CH

_ADAKITE_SRY = 20.0
_ADAKITE_LAYB_N = 20.0 / (_CH["La"] / _CH["Yb"])      # La/Yb = 20, normalized


def _require(df, cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Required columns missing: {missing}")


def _log_limits(values, *thresholds):
    """Limits holding the data and the thresholds, with room for the labels."""
    v = values[np.isfinite(values) & (values > 0)]
    v = [*v, *thresholds]
    return min(v) / 1.5, max(v) * 2.5


def _scatter_by_group(ax, df, x, y, group_col):
    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=str(cat), s=30, zorder=5)
        ax.legend(frameon=False, fontsize=8)
    else:
        ax.scatter(x, y, s=28, zorder=5, color="#0072B2", alpha=0.8)


# ── Sr/Y vs Y ────────────────────────────────────────────────────────────────────

def sr_y(df, group_col=None, threshold=_ADAKITE_SRY, show_threshold=True,
         figsize=(7, 6)) -> plt.Figure:
    """
    Sr/Y vs Y — adakite / porphyry-fertility discrimination.

    `threshold` draws a reference line (default 20, Richards & Kerrich 2007).
    NB: it is a *whole-rock* criterion; apatite mineral chemistry has much lower
    Sr/Y — set your own threshold or show_threshold=False for minerals.
    """
    _require(df, ["Sr", "Y"])
    y_val = df["Y"]
    sry = df["Sr"] / df["Y"]

    fig, ax = plt.subplots(figsize=figsize)
    if show_threshold:
        ax.axhspan(threshold, 1e4, color="#41ab5d", alpha=0.07)
        ax.axhline(threshold, color="#41ab5d", lw=1, ls="--")
        ax.text(0.97, threshold * 1.15,
                f"Sr/Y ≥ {threshold:g} (type adakite, roche totale)",
                transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                fontsize=8, color="#2c7a3f", style="italic")

    _scatter_by_group(ax, df, y_val, sry, group_col)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_ylim(*_log_limits(sry, *([threshold] if show_threshold else [])))
    ax.set_xlabel("Y (ppm)")
    ax.set_ylabel("Sr/Y")
    ax.set_title("Sr/Y vs Y — fertilité")
    fig.tight_layout()
    return fig


# ── (La/Yb)N vs Y ────────────────────────────────────────────────────────────────

def la_yb(df, group_col=None, threshold=_ADAKITE_LAYB_N, show_threshold=True,
          figsize=(7, 6)) -> plt.Figure:
    """
    (La/Yb)N vs Y — REE-fractionation fertility indicator.
    Default threshold: La/Yb = 20 before normalization (Richards & Kerrich 2007),
    a whole-rock criterion (set your own for minerals).
    """
    _require(df, ["La", "Yb", "Y"])
    layb_n = (df["La"] / _CH["La"]) / (df["Yb"] / _CH["Yb"])
    y_val = df["Y"]

    fig, ax = plt.subplots(figsize=figsize)
    if show_threshold:
        ax.axhspan(threshold, 1e4, color="#41ab5d", alpha=0.07)
        ax.axhline(threshold, color="#41ab5d", lw=1, ls="--")
        ax.text(0.97, threshold * 1.15,
                f"(La/Yb)$_N$ ≥ {threshold:.3g} (type adakite, roche totale)",
                transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                fontsize=8, color="#2c7a3f", style="italic")

    _scatter_by_group(ax, df, y_val, layb_n, group_col)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_ylim(*_log_limits(layb_n, *([threshold] if show_threshold else [])))
    ax.set_xlabel("Y (ppm)")
    ax.set_ylabel("(La/Yb)$_N$")
    ax.set_title("(La/Yb)$_N$ vs Y — fertilité")
    fig.tight_layout()
    return fig


# ── Sr/Y vs (La/Yb)N cross-plot ──────────────────────────────────────────────────

def fertility_crossplot(df, group_col=None, figsize=(7, 6)) -> plt.Figure:
    """
    Sr/Y vs (La/Yb)N — combined fertility cross-plot.
    Adakite-like magmas plot in the upper-right quadrant (both ratios high).
    """
    _require(df, ["Sr", "Y", "La", "Yb"])
    sry = df["Sr"] / df["Y"]
    layb_n = (df["La"] / _CH["La"]) / (df["Yb"] / _CH["Yb"])

    fig, ax = plt.subplots(figsize=figsize)
    # adakite-like quadrant
    ax.axvspan(_ADAKITE_LAYB_N, 1e4, ymin=0, ymax=1, color="#41ab5d", alpha=0.05)
    ax.axhspan(_ADAKITE_SRY, 1e4, color="#41ab5d", alpha=0.05)
    ax.axhline(_ADAKITE_SRY, color="0.5", lw=0.8, ls="--")
    ax.axvline(_ADAKITE_LAYB_N, color="0.5", lw=0.8, ls="--")
    ax.text(0.97, 0.97, "type adakite", transform=ax.transAxes, ha="right", va="top",
            fontsize=9, color="#2c7a3f", style="italic", fontweight="bold")

    _scatter_by_group(ax, df, layb_n, sry, group_col)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(*_log_limits(layb_n, _ADAKITE_LAYB_N))
    ax.set_ylim(*_log_limits(sry, _ADAKITE_SRY))
    ax.set_xlabel("(La/Yb)$_N$")
    ax.set_ylabel("Sr/Y")
    ax.set_title("Sr/Y vs (La/Yb)$_N$ — fertilité")
    fig.tight_layout()
    return fig
