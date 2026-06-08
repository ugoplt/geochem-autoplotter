"""
Trace element discrimination diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import pandas as pd


def _req(df, *cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Required columns missing: {missing}")


# ── Nb/Y vs Zr/Y (Winchester & Floyd 1977) ────────────────────────────────────

def nb_y_zr_y(df: pd.DataFrame, group_col: str = None,
               figsize=(7, 6)) -> plt.Figure:
    """Nb/Y vs Zr/Y — volcanic rock classification (Winchester & Floyd 1977)."""
    _req(df, "Nb", "Y", "Zr")
    fig, ax = plt.subplots(figsize=figsize)

    x = df["Zr"] / df["Y"]
    y = df["Nb"] / df["Y"]

    # Field boundaries (approximate)
    xf = np.logspace(-1, 2, 300)
    ax.loglog(xf, 0.01 * xf**1.2, "k-", lw=0.7)
    ax.loglog(xf, 0.1  * xf**0.5, "k-", lw=0.7)
    ax.loglog(xf, 0.5  * xf**0.3, "k-", lw=0.7)

    # Labels
    ax.text(0.5, 0.04, "Tholeiitic\nbasalt", fontsize=8, color="0.4", style="italic")
    ax.text(3, 0.3,    "Andesite/\nBasalt", fontsize=8, color="0.4", style="italic")
    ax.text(10, 1,     "Rhyodacite/\nDacite", fontsize=8, color="0.4", style="italic")
    ax.text(30, 5,     "Rhyolite/\nComendite", fontsize=8, color="0.4", style="italic")

    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(x, y, s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("Zr/Y")
    ax.set_ylabel("Nb/Y")
    ax.set_title("Nb/Y vs Zr/Y (Winchester & Floyd 1977)")
    fig.tight_layout()
    return fig


# ── Zr vs Ti (Winchester & Floyd 1977) ────────────────────────────────────────

def zr_ti(df: pd.DataFrame, group_col: str = None,
          figsize=(7, 6)) -> plt.Figure:
    """Zr/TiO2 vs Nb/Y immobile element classification (Winchester & Floyd 1977)."""
    _req(df, "Zr", "TiO2", "Nb", "Y")
    fig, ax = plt.subplots(figsize=figsize)

    x = df["Nb"] / df["Y"]
    y = df["Zr"] / (df["TiO2"] * 10000)

    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(x, y, s=35, zorder=5, color="#0072B2")

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Nb/Y")
    ax.set_ylabel("Zr/TiO$_2$×0.0001")
    ax.set_title("Zr/TiO₂ vs Nb/Y (Winchester & Floyd 1977)")
    fig.tight_layout()
    return fig


# ── Th/Yb vs Nb/Yb (Pearce 2008) ─────────────────────────────────────────────

def th_yb_nb_yb(df: pd.DataFrame, group_col: str = None,
                figsize=(7, 6)) -> plt.Figure:
    """Th/Yb vs Nb/Yb — tectonic discrimination (Pearce 2008)."""
    _req(df, "Th", "Nb", "Yb")
    fig, ax = plt.subplots(figsize=figsize)

    x = df["Nb"] / df["Yb"]
    y = df["Th"] / df["Yb"]

    # MORB-OIB array
    xf = np.logspace(-1, 2, 300)
    ax.loglog(xf, 0.1 * xf, "k--", lw=0.8, label="MORB-OIB array")
    ax.loglog(xf, xf, "k--", lw=0.8)
    ax.fill_between(xf, 0.1 * xf, xf, alpha=0.08, color="gray")

    ax.text(0.2, 0.5, "Continental\nCrust influence", fontsize=7,
            color="0.4", style="italic")
    ax.text(20, 0.5, "OIB", fontsize=8, color="0.4", style="italic")
    ax.text(0.3, 0.015, "N-MORB", fontsize=8, color="0.4", style="italic")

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
