"""
Major element diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Polygon
from matplotlib.collections import PatchCollection
import pandas as pd


def _get(df: pd.DataFrame, col: str):
    """Return series if column exists, else None."""
    return df[col] if col in df.columns else None


def _scatter(ax, x, y, label_col=None, df=None, **kw):
    if label_col is not None and df is not None and label_col in df.columns:
        for cat, grp in df.groupby(label_col):
            ax.scatter(grp[x.name] if hasattr(x, "name") else x,
                       grp[y.name] if hasattr(y, "name") else y,
                       label=cat, **kw)
        ax.legend()
    else:
        ax.scatter(x, y, **kw)


# ── Harker diagrams ────────────────────────────────────────────────────────────

HARKER_Y_COLS = ["TiO2", "Al2O3", "Fe2O3", "MgO", "CaO", "Na2O", "K2O", "P2O5"]
HARKER_LABELS = {
    "TiO2": "TiO$_2$ (wt%)", "Al2O3": "Al$_2$O$_3$ (wt%)",
    "Fe2O3": "Fe$_2$O$_3$T (wt%)", "MgO": "MgO (wt%)",
    "CaO": "CaO (wt%)", "Na2O": "Na$_2$O (wt%)",
    "K2O": "K$_2$O (wt%)", "P2O5": "P$_2$O$_5$ (wt%)",
}


def harker(df: pd.DataFrame, group_col: str = None,
           figsize=(12, 10)) -> plt.Figure:
    """Harker variation diagrams (all available oxides vs SiO2)."""
    if "SiO2" not in df.columns:
        raise ValueError("SiO2 column required for Harker diagrams")

    y_available = [c for c in HARKER_Y_COLS if c in df.columns]
    n = len(y_available)
    ncols = 3
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize)
    axes = axes.flatten()

    for i, ycol in enumerate(y_available):
        ax = axes[i]
        x = df["SiO2"]
        y = df[ycol]
        if group_col and group_col in df.columns:
            for cat, grp in df.groupby(group_col):
                ax.scatter(grp["SiO2"], grp[ycol], label=cat, s=30, zorder=3)
            ax.legend(fontsize=7, frameon=False)
        else:
            ax.scatter(x, y, s=30, zorder=3)
        ax.set_xlabel("SiO$_2$ (wt%)")
        ax.set_ylabel(HARKER_LABELS.get(ycol, ycol))
        ax.set_title(HARKER_LABELS.get(ycol, ycol), fontsize=9)

    for j in range(n, len(axes)):
        axes[j].set_visible(False)

    fig.suptitle("Harker Variation Diagrams", y=1.01)
    fig.tight_layout()
    return fig


# ── TAS diagram ────────────────────────────────────────────────────────────────

# Field boundaries after Le Bas et al. (1986) & Le Maitre (2002)
TAS_FIELDS = {
    "Picro-basalt":       [(41,0),(41,3),(45,3),(45,0)],
    "Basalt":             [(45,0),(45,2),(52,5),(52,0)],
    "Basaltic-andesite":  [(52,0),(52,5),(57,5.9),(57,0)],
    "Andesite":           [(57,0),(57,5.9),(63,7),(63,0)],
    "Dacite":             [(63,0),(63,7),(69,8),(69,0)],
    "Rhyolite":           [(69,0),(69,8),(77,0),(87,0)],
    "Trachyte/Trachydacite": [(63,7),(63,11.5),(69,13),(69,8)],
    "Trachyandesite":     [(57,5.9),(57,9),(63,11.5),(63,7)],
    "Basaltic-trachyandesite": [(52,5),(52,9),(57,9),(57,5.9)],
    "Tephrite/Basanite":  [(41,3),(41,7),(45,9.4),(45,3)],
    "Phonotephrite":      [(45,3),(45,9.4),(49,13.5),(49,3)],  # approx
    "Tephriphonolite":    [(49,3),(49,13.5),(53,14),(53,3)],   # approx
    "Phonolite":          [(53,3),(53,14),(61,13.5),(57,11.5),(57,3)],
    "Foidite":            [(41,0),(41,7),(45,9.4),(45,0)],     # simplified
}

TAS_COLORS = {
    "Picro-basalt": "#9ecae1", "Basalt": "#4292c6",
    "Basaltic-andesite": "#74c476", "Andesite": "#41ab5d",
    "Dacite": "#fd8d3c", "Rhyolite": "#d94701",
    "Trachyte/Trachydacite": "#bcbddc", "Trachyandesite": "#9e9ac8",
    "Basaltic-trachyandesite": "#756bb1", "Tephrite/Basanite": "#fee391",
    "Phonotephrite": "#fec44f", "Tephriphonolite": "#fe9929",
    "Phonolite": "#ec7014", "Foidite": "#cc4c02",
}

# Main dividing lines
TAS_LINES = [
    [(41,0),(41,7)], [(45,0),(45,9.4)], [(52,0),(52,5)],
    [(57,0),(57,5.9)], [(63,0),(63,7)], [(69,0),(69,8)],
    [(41,3),(53,3)], [(45,3),(45,9.4)],
    [(52,5),(69,8)], [(45,9.4),(61,13.5)],
    [(69,8),(69,13)], [(53,14),(65,14)],
]

# Alkaline / sub-alkaline boundary (Irvine & Baragar 1971)
def _alkaline_boundary(sio2):
    return -38.12 + 1.3718*sio2 - 0.01093*sio2**2


def tas(df: pd.DataFrame, group_col: str = None,
        show_boundary: bool = True, figsize=(9, 7)) -> plt.Figure:
    """Total Alkali vs Silica (TAS) classification diagram (Le Bas et al. 1986)."""
    if "SiO2" not in df.columns:
        raise ValueError("SiO2 required for TAS")
    if "Na2O" not in df.columns or "K2O" not in df.columns:
        raise ValueError("Na2O and K2O required for TAS")

    fig, ax = plt.subplots(figsize=figsize)

    # Draw field polygons
    for name, verts in TAS_FIELDS.items():
        poly = Polygon(verts, closed=True,
                       facecolor=TAS_COLORS.get(name, "#eeeeee"),
                       edgecolor="gray", linewidth=0.5, alpha=0.3)
        ax.add_patch(poly)
        cx = np.mean([v[0] for v in verts])
        cy = np.mean([v[1] for v in verts])
        ax.text(cx, cy, name, ha="center", va="center",
                fontsize=5.5, color="0.3", style="italic")

    # Alkaline boundary
    if show_boundary:
        x_b = np.linspace(39, 77, 200)
        y_b = _alkaline_boundary(x_b)
        ax.plot(x_b, y_b, "k--", lw=0.8, label="Alkaline boundary\n(Irvine & Baragar 1971)")

    # Data
    total_alkali = df["Na2O"] + df["K2O"]
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["SiO2"], grp["Na2O"] + grp["K2O"],
                       label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(df["SiO2"], total_alkali, s=35, zorder=5, color="#0072B2")

    ax.set_xlim(35, 90)
    ax.set_ylim(0, 16)
    ax.set_xlabel("SiO$_2$ (wt%)")
    ax.set_ylabel("Na$_2$O + K$_2$O (wt%)")
    ax.set_title("TAS Classification (Le Bas et al. 1986)")
    fig.tight_layout()
    return fig


# ── AFM diagram ────────────────────────────────────────────────────────────────

def afm(df: pd.DataFrame, group_col: str = None, figsize=(7, 7)) -> plt.Figure:
    """AFM ternary diagram (Alkalis – FeOt – MgO). Irvine & Baragar (1971)."""
    req = ["Na2O", "K2O", "MgO"]
    fe_col = next((c for c in ["Fe2O3", "FeO"] if c in df.columns), None)
    if not all(c in df.columns for c in req) or fe_col is None:
        raise ValueError("Na2O, K2O, MgO, and Fe2O3 or FeO required for AFM")

    A = df["Na2O"] + df["K2O"]
    F = df[fe_col]
    M = df["MgO"]
    total = A + F + M
    a = A / total
    f = F / total
    m = M / total

    # Ternary → cartesian
    def tern2cart(a, f, m):
        x = 0.5 * (2 * f + m) / (a + f + m)  # but already normalized
        x = f + 0.5 * a
        y = a * np.sqrt(3) / 2
        # vertices: A=(0.5, sqrt3/2), F=(0,0), M=(1,0)
        x = f * 0 + m * 1 + a * 0.5
        y = f * 0 + m * 0 + a * (np.sqrt(3) / 2)
        return x, y

    xd, yd = tern2cart(a.values, f.values, m.values)

    fig, ax = plt.subplots(figsize=figsize)
    ax.set_aspect("equal")
    ax.axis("off")

    # Triangle
    tri = plt.Polygon([[0, 0], [1, 0], [0.5, np.sqrt(3)/2]],
                      fill=False, edgecolor="black", lw=1)
    ax.add_patch(tri)
    ax.text(0.5, np.sqrt(3)/2 + 0.03, "A\n(Na₂O+K₂O)", ha="center", va="bottom", fontsize=10)
    ax.text(-0.05, -0.04, "F\n(FeO$_t$)", ha="center", va="top", fontsize=10)
    ax.text(1.05, -0.04, "M\n(MgO)", ha="center", va="top", fontsize=10)

    if group_col and group_col in df.columns:
        for cat, idx in df.groupby(group_col).groups.items():
            ax.scatter(xd[df.index.isin(idx)], yd[df.index.isin(idx)],
                       label=cat, s=30, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(xd, yd, s=30, zorder=5, color="#0072B2")

    ax.set_xlim(-0.1, 1.1)
    ax.set_ylim(-0.1, np.sqrt(3)/2 + 0.15)
    ax.set_title("AFM Diagram (Irvine & Baragar 1971)")
    fig.tight_layout()
    return fig


# ── K2O vs SiO2 ────────────────────────────────────────────────────────────────

def k2o_sio2(df: pd.DataFrame, group_col: str = None, figsize=(7, 5)) -> plt.Figure:
    """K₂O vs SiO₂ magmatic series classification (Peccerillo & Taylor 1976)."""
    if "SiO2" not in df.columns or "K2O" not in df.columns:
        raise ValueError("SiO2 and K2O required")

    fig, ax = plt.subplots(figsize=figsize)
    x = np.linspace(45, 80, 200)

    # Series boundaries
    ax.fill_between(x, 0, 1, alpha=0.08, color="#4292c6", label="Low-K tholeiite")
    ax.fill_between(x, 1, x*0.06 - 1.7, alpha=0.08, color="#41ab5d", label="Medium-K calc-alkaline")
    ax.fill_between(x, x*0.06 - 1.7, x*0.06 - 0.3, alpha=0.08, color="#fd8d3c", label="High-K calc-alkaline")
    ax.fill_between(x, x*0.06 - 0.3, 6, alpha=0.08, color="#d94701", label="Shoshonite")

    ax.plot(x, np.ones_like(x), "k-", lw=0.8)
    ax.plot(x, x*0.06 - 1.7, "k-", lw=0.8)
    ax.plot(x, x*0.06 - 0.3, "k-", lw=0.8)

    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["SiO2"], grp["K2O"], label=cat, s=35, zorder=5)
    else:
        ax.scatter(df["SiO2"], df["K2O"], s=35, zorder=5, color="#0072B2")

    ax.set_xlim(45, 80)
    ax.set_ylim(0, 6)
    ax.set_xlabel("SiO$_2$ (wt%)")
    ax.set_ylabel("K$_2$O (wt%)")
    ax.set_title("K$_2$O vs SiO$_2$ (Peccerillo & Taylor 1976)")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    return fig


# ── Shand index ────────────────────────────────────────────────────────────────

def shand(df: pd.DataFrame, group_col: str = None, figsize=(7, 5)) -> plt.Figure:
    """Shand index: A/CNK vs A/NK — peraluminous/metaluminous/peralkaline."""
    needed = ["Al2O3", "CaO", "Na2O", "K2O"]
    mw = {"Al2O3": 101.96, "CaO": 56.08, "Na2O": 61.98, "K2O": 94.20}
    if not all(c in df.columns for c in needed):
        raise ValueError(f"Required: {needed}")

    Al = df["Al2O3"] / mw["Al2O3"]
    Ca = df["CaO"] / mw["CaO"]
    Na = df["Na2O"] / mw["Na2O"]
    K  = df["K2O"]  / mw["K2O"]

    if "P2O5" in df.columns:
        Ca = Ca - df["P2O5"] / 141.94  # subtract apatite Ca

    ACNK = Al / (Ca + Na + K)
    ANK  = Al / (Na + K)

    fig, ax = plt.subplots(figsize=figsize)
    ax.axhline(1, color="gray", lw=0.8, ls="--")
    ax.axvline(1, color="gray", lw=0.8, ls="--")
    ax.plot([1, 1], [1, 4], "k-", lw=0.8)
    ax.text(0.7, 2.5, "Peralkaline", ha="center", fontsize=8, color="0.4", style="italic")
    ax.text(1.3, 0.6, "Metaluminous", ha="center", fontsize=8, color="0.4", style="italic")
    ax.text(1.5, 2.5, "Peraluminous", ha="center", fontsize=8, color="0.4", style="italic")

    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            i = grp.index
            ax.scatter(ACNK[i], ANK[i], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(ACNK, ANK, s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("A/CNK [Al/(Ca+Na+K) mol]")
    ax.set_ylabel("A/NK [Al/(Na+K) mol]")
    ax.set_title("Shand Index")
    ax.set_xlim(0.5, 2.5)
    ax.set_ylim(0.5, 4)
    fig.tight_layout()
    return fig


# ── Na2O+K2O-CaO vs SiO2 (anorthite index) ────────────────────────────────────

def anorthite_alkali(df: pd.DataFrame, group_col: str = None,
                     figsize=(7, 5)) -> plt.Figure:
    """(Na₂O+K₂O−CaO) vs SiO₂ — Frost et al. (2001) MALI index."""
    needed = ["SiO2", "Na2O", "K2O", "CaO"]
    if not all(c in df.columns for c in needed):
        raise ValueError(f"Required: {needed}")

    mali = df["Na2O"] + df["K2O"] - df["CaO"]
    fig, ax = plt.subplots(figsize=figsize)

    x = np.linspace(45, 80, 200)
    # Calcic/Calc-alkalic boundary
    ax.plot(x, -3.11 + 0.197*x - 0.00157*x**2, "k-", lw=0.8)
    # Calc-alkalic/Alkali-calcic boundary
    ax.plot(x, -7.97 + 0.365*x - 0.00317*x**2, "k--", lw=0.8)
    # Alkali-calcic/Alkalic boundary
    ax.plot(x, -8.35 + 0.495*x - 0.00421*x**2, "k:", lw=0.8)

    ax.text(50, -4, "Calcic", fontsize=8, color="0.4", style="italic")
    ax.text(55,  0, "Calc-alkalic", fontsize=8, color="0.4", style="italic")
    ax.text(60,  4, "Alkali-calcic", fontsize=8, color="0.4", style="italic")
    ax.text(65,  8, "Alkalic", fontsize=8, color="0.4", style="italic")

    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["SiO2"], mali[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(df["SiO2"], mali, s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("SiO$_2$ (wt%)")
    ax.set_ylabel("Na$_2$O + K$_2$O − CaO (wt%)")
    ax.set_title("MALI Index (Frost et al. 2001)")
    ax.set_xlim(45, 80)
    fig.tight_layout()
    return fig
