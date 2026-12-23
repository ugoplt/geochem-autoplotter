"""
Trace element discrimination diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from ..style import mark_reference
from .fertility import _require_whole_rock


def _req(df, *cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Required columns missing: {missing}")
    _require_whole_rock(df)


def _widen(frame, values):
    """Log-axis limits: `frame`, extended to hold every positive value."""
    v = values[np.isfinite(values) & (values > 0)]
    low, high = frame
    if len(v):
        low, high = min(low, v.min() / 1.2), max(high, v.max() * 1.2)
    return low, high


# ── Nb/Y vs Zr/Y (Fitton et al. 1997) ─────────────────────────────────────────

def delta_nb(nb, zr, y):
    """ΔNb of Fitton et al. (1997): > 0 above the lower bound of the Iceland array."""
    return 1.74 + np.log10(nb / y) - 1.92 * np.log10(zr / y)


def nb_y_zr_y(df: pd.DataFrame, group_col: str = None,
               figsize=(7, 6)) -> plt.Figure:
    """Nb/Y vs Zr/Y for basalts, with the ΔNb = 0 line of Fitton et al. (1997)."""
    _req(df, "Nb", "Y", "Zr")
    fig, ax = plt.subplots(figsize=figsize)

    x = df["Zr"] / df["Y"]
    y = df["Nb"] / df["Y"]

    xf = np.logspace(0, 1.3, 50)
    ax.loglog(xf, 10 ** (1.92 * np.log10(xf) - 1.74), "k--", lw=0.8)
    ax.text(1.15, 0.35, "ΔNb > 0: plume-type basalts\n(Iceland array)", fontsize=8,
            color="0.4", style="italic")
    ax.text(4.6, 0.09, "ΔNb < 0: N-MORB", fontsize=8, color="0.4", style="italic")

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(x, y, s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("Zr/Y")
    ax.set_ylabel("Nb/Y")
    ax.set_title("Nb/Y vs Zr/Y (basalts; Fitton et al. 1997)")
    fig.tight_layout()
    return fig


# ── Zr/TiO2 vs Nb/Y (Winchester & Floyd 1977) ─────────────────────────────────

# Boundaries in (Nb/Y, Zr/TiO2 × 0.0001). Measured on the published figure by the
# BIRDS project (https://github.com/DarioTorresSanchez/BIRDS), MIT licence,
# copyright (c) 2026 Darío Torres Sánchez. Dashed: approximate in the original.
WF77_SOLID = [
    [(1.5747, 4.9055), (1.8575, 1.3401), (1.1850, 0.0963)],
    [(0.3311, 0.7094), (0.9250, 0.1300)],
    [(0.9250, 0.1300), (1.1800, 0.0957)],
    [(0.6409, 0.0845), (0.9250, 0.1300)],
    [(0.6409, 0.0845), (0.6409, 0.00162)],          # sub-alkaline | alkaline
    [(1.1800, 0.0951), (5.3345, 0.0395)],
    [(0.6409, 0.0191), (1.3850, 0.0247), (2.8587, 0.0152)],
    [(2.8587, 0.0152), (5.3345, 0.0395)],
    [(2.8587, 0.0152), (2.8587, 0.0041)],
    [(0.3190, 0.0250), (0.6409, 0.0269)],
    [(0.4822, 0.0139), (0.6409, 0.0187)],
]
WF77_DASHED = [
    [(0.0229, 0.0597), (0.3190, 0.0250)],
    [(0.1948, 0.1186), (0.5685, 0.0869)],
    [(0.0735, 0.0122), (0.4440, 0.0138)],
    [(0.0277, 0.0047), (0.2127, 0.0055), (0.4822, 0.0139)],
    [(1.9093, 1.1504), (2.0547, 0.5975), (2.9656, 0.3286), (4.2025, 0.2516),
     (5.9009, 0.1889), (8.9166, 0.1484)],
    [(6.2634, 0.0398), (8.9797, 0.0398)],
]
WF77_LABELS = [
    ("Sub-alkaline\nbasalt", 0.0950, 0.00187), ("Andesite /\nbasalt", 0.0422, 0.00753),
    ("Andesite", 0.0230, 0.03000), ("Rhyodacite /\ndacite", 0.0424, 0.09694),
    ("Rhyolite", 0.2616, 0.29180), ("Comendite /\npantellerite", 0.7917, 1.63223),
    ("Phonolite", 5.3886, 1.89660), ("Trachyte", 2.8289, 0.14663),
    ("Trachy-\nandesite", 1.7967, 0.03440), ("Alkali\nbasalt", 1.3710, 0.00493),
    ("Basanite /\nnephelinite", 5.8718, 0.00842),
]


def zr_ti(df: pd.DataFrame, group_col: str = None,
          figsize=(7, 6)) -> plt.Figure:
    """Zr/TiO2 vs Nb/Y immobile element classification (Winchester & Floyd 1977)."""
    _req(df, "Zr", "TiO2", "Nb", "Y")
    fig, ax = plt.subplots(figsize=figsize)

    x = df["Nb"] / df["Y"]
    y = df["Zr"] / (df["TiO2"] * 10000)

    for lines, style in ((WF77_SOLID, "-"), (WF77_DASHED, "--")):
        for line in lines:
            ax.plot(*zip(*line), style, color="0.35", lw=0.8)
    for name, lx, ly in WF77_LABELS:
        ax.text(lx, ly, name, ha="center", va="center", fontsize=7,
                color="0.4", style="italic")

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(x, y, s=35, zorder=5, color="#0072B2")

    ax.set_xscale("log")
    ax.set_yscale("log")
    # published frame, widened when a sample falls outside it
    ax.set_xlim(*_widen((0.01, 10), x))
    ax.set_ylim(*_widen((0.001, 5), y))
    ax.set_xlabel("Nb/Y")
    ax.set_ylabel("Zr/TiO$_2$×0.0001")
    ax.set_title("Zr/TiO₂ vs Nb/Y (Winchester & Floyd 1977)")
    fig.tight_layout()
    return fig


# ── Th/Yb vs Nb/Yb (Pearce 2008) ─────────────────────────────────────────────

# MORB-OIB array of Pearce (2008, Fig. 2a), a band of constant Th/Nb. Bounds measured
# on the published figure by the BIRDS project (see WF77_SOLID for the reference).
MORB_OIB_TH_NB = (0.043, 0.096)

# Sun & McDonough (1989): (Nb/Yb, Th/Yb)
_OCEANIC_BASALTS = {
    "N-MORB": (2.33 / 3.05, 0.12 / 3.05), "E-MORB": (8.30 / 2.37, 0.60 / 2.37),
    "OIB": (48.0 / 2.16, 4.00 / 2.16),
}


def th_yb_nb_yb(df: pd.DataFrame, group_col: str = None,
                figsize=(7, 6)) -> plt.Figure:
    """Th/Yb vs Nb/Yb — tectonic discrimination (Pearce 2008)."""
    _req(df, "Th", "Nb", "Yb")
    fig, ax = plt.subplots(figsize=figsize)

    x = df["Nb"] / df["Yb"]
    y = df["Th"] / df["Yb"]

    xf = np.array([0.1, 100])
    low, high = (ratio * xf for ratio in MORB_OIB_TH_NB)
    ax.loglog(xf, low, "k--", lw=0.8)
    ax.loglog(xf, high, "k--", lw=0.8)
    ax.fill_between(xf, low, high, alpha=0.08, color="gray")
    for name, (nx, ny) in _OCEANIC_BASALTS.items():
        ax.scatter(nx, ny, marker="s", s=22, color="0.45", zorder=4)
        ax.annotate(name, (nx, ny), textcoords="offset points", xytext=(6, -9),
                    fontsize=7, color="0.4")
    ax.text(0.13, 3, "Above the array:\nsubduction or crustal input", fontsize=8,
            color="0.4", style="italic")
    ax.text(9, 0.27, "MORB-OIB array", fontsize=8, color="0.4", style="italic")

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(x, y, s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("Nb/Yb")
    ax.set_ylabel("Th/Yb")
    ax.set_title("Th/Yb vs Nb/Yb (Pearce 2008)")
    fig.tight_layout()
    return fig


# ── La/Yb vs Nb/Yb ────────────────────────────────────────────────────────────

def la_yb_nb_yb(df: pd.DataFrame, group_col: str = None,
                figsize=(7, 5)) -> plt.Figure:
    """La/Yb vs Nb/Yb — source enrichment vs tectonic setting."""
    _req(df, "La", "Nb", "Yb")
    fig, ax = plt.subplots(figsize=figsize)

    x = df["Nb"] / df["Yb"]
    y = df["La"] / df["Yb"]

    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(x, y, s=35, zorder=5, color="#0072B2")

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Nb/Yb")
    ax.set_ylabel("La/Yb")
    ax.set_title("La/Yb vs Nb/Yb")
    fig.tight_layout()
    return fig


# ── Cr vs Ni ──────────────────────────────────────────────────────────────────

def cr_ni(df: pd.DataFrame, group_col: str = None,
          figsize=(6, 5)) -> plt.Figure:
    """Cr vs Ni — mafic/ultramafic discrimination and olivine/pyroxene control."""
    _req(df, "Cr", "Ni")
    fig, ax = plt.subplots(figsize=figsize)

    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["Ni"], grp["Cr"], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(df["Ni"], df["Cr"], s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("Ni (ppm)")
    ax.set_ylabel("Cr (ppm)")
    ax.set_title("Cr vs Ni")
    fig.tight_layout()
    return fig


# ── Zr vs Nb ──────────────────────────────────────────────────────────────────

def zr_nb(df: pd.DataFrame, group_col: str = None,
          figsize=(6, 5)) -> plt.Figure:
    """Zr vs Nb — source heterogeneity and degree of partial melting."""
    _req(df, "Zr", "Nb")
    fig, ax = plt.subplots(figsize=figsize)

    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["Nb"], grp["Zr"], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(df["Nb"], df["Zr"], s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("Nb (ppm)")
    ax.set_ylabel("Zr (ppm)")
    ax.set_title("Zr vs Nb")
    fig.tight_layout()
    return fig
