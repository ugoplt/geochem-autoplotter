"""
Major element diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import pandas as pd

from ..iron import total_fe2o3, total_feo
from ..style import mark_reference


# ── Harker diagrams ────────────────────────────────────────────────────────────

HARKER_Y_COLS = ["TiO2", "Al2O3", "Fe2O3T", "MgO", "CaO", "Na2O", "K2O", "P2O5"]
HARKER_LABELS = {
    "TiO2": "TiO$_2$ (wt%)", "Al2O3": "Al$_2$O$_3$ (wt%)",
    "Fe2O3T": "Fe$_2$O$_3$T (wt%)", "MgO": "MgO (wt%)",
    "CaO": "CaO (wt%)", "Na2O": "Na$_2$O (wt%)",
    "K2O": "K$_2$O (wt%)", "P2O5": "P$_2$O$_5$ (wt%)",
}


def harker(df: pd.DataFrame, group_col: str = None,
           figsize=(12, 10)) -> plt.Figure:
    """Harker variation diagrams (all available oxides vs SiO2)."""
    if "SiO2" not in df.columns:
        raise ValueError("SiO2 column required for Harker diagrams")

    iron = total_fe2o3(df)
    if iron is not None:
        df = df.assign(Fe2O3T=iron)
    y_available = [c for c in HARKER_Y_COLS if c in df.columns]
    n = len(y_available)
    if n == 0:
        raise ValueError("At least one oxide besides SiO2 required for Harker diagrams")
    ncols = 3
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, squeeze=False)
    axes = axes.flatten()

    for i, ycol in enumerate(y_available):
        ax = axes[i]
        x = df["SiO2"]
        y = df[ycol]
        if group_col and group_col in df.columns:
            for cat, grp in df.groupby(group_col):
                ax.scatter(grp["SiO2"], grp[ycol], label=cat, s=30, zorder=3)
        else:
            ax.scatter(x, y, s=30, zorder=3)
        ax.set_xlabel("SiO$_2$ (wt%)")
        ax.set_ylabel(HARKER_LABELS.get(ycol, ycol))
        ax.set_title(HARKER_LABELS.get(ycol, ycol), fontsize=9)

    for j in range(n, len(axes)):
        axes[j].set_visible(False)

    fig.suptitle("Harker Variation Diagrams", y=1.01)
    fig.tight_layout()
    handles, labels = axes[0].get_legend_handles_labels()
    if handles:                       # one legend for all panels, below them
        fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0),
                   ncols=min(len(labels), 6), frameon=False)
    return fig


# ── TAS diagram ────────────────────────────────────────────────────────────────

# Field corners of Le Bas et al. (1986), as printed in Le Maitre et al. (2002).
# The outer fields are open in the original; here they are closed beyond the frame,
# extending the last boundary drawn (U3|Ph to the left, Ph|T to the right).
_TOP = 30.0
_F_PH_TOP = (52.5 - (_TOP - 14.0) * (57.6 - 52.5) / (14.0 - 11.7), _TOP)
_PH_T_TOP = (61.0 + (_TOP - 13.5) * (61.0 - 57.6) / (13.5 - 11.7), _TOP)

TAS_FIELDS = {
    "Picrobasalt":        [(41, 0), (41, 3), (45, 3), (45, 0)],
    "Basalt":             [(45, 0), (45, 5), (52, 5), (52, 0)],
    "Basaltic andesite":  [(52, 0), (52, 5), (57, 5.9), (57, 0)],
    "Andesite":           [(57, 0), (57, 5.9), (63, 7), (63, 0)],
    "Dacite":             [(63, 0), (63, 7), (69, 8), (77, 0)],
    "Rhyolite":           [(77, 0), (69, 8), (69, _TOP), (100, _TOP), (100, 0)],
    "Trachybasalt":       [(45, 5), (49.4, 7.3), (52, 5)],
    "Basaltic trachyandesite": [(52, 5), (49.4, 7.3), (53, 9.3), (57, 5.9)],
    "Trachyandesite":     [(57, 5.9), (53, 9.3), (57.6, 11.7), (63, 7)],
    "Trachyte / Trachydacite": [(63, 7), (57.6, 11.7), (61, 13.5), _PH_T_TOP,
                                (69, _TOP), (69, 8)],
    "Tephrite / Basanite": [(41, 3), (41, 7), (45, 9.4), (49.4, 7.3), (45, 5), (45, 3)],
    "Phonotephrite":      [(49.4, 7.3), (45, 9.4), (48.4, 11.5), (53, 9.3)],
    "Tephriphonolite":    [(53, 9.3), (48.4, 11.5), (52.5, 14), (57.6, 11.7)],
    "Phonolite":          [(57.6, 11.7), (52.5, 14), _F_PH_TOP, _PH_T_TOP, (61, 13.5)],
    "Foidite":            [(0, 3), (41, 3), (41, 7), (45, 9.4), (48.4, 11.5),
                           (52.5, 14), _F_PH_TOP, (0, _TOP)],
}

# name → (label position, text)
TAS_LABELS = {
    "Picrobasalt": (43, 1.5, "Picro-\nbasalt"), "Basalt": (48.5, 2.5, "Basalt"),
    "Basaltic andesite": (54.5, 2.9, "Basaltic\nandesite"),
    "Andesite": (60, 3.4, "Andesite"), "Dacite": (67.5, 4, "Dacite"),
    "Rhyolite": (76, 6, "Rhyolite"),
    "Trachybasalt": (48.8, 5.7, "Trachy-\nbasalt"),
    "Basaltic trachyandesite": (52.9, 6.9, "Basaltic\ntrachy-\nandesite"),
    "Trachyandesite": (57.7, 8.6, "Trachy-\nandesite"),
    "Trachyte / Trachydacite": (64.2, 11.2, "Trachyte\nTrachydacite"),
    "Tephrite / Basanite": (43.9, 6.1, "Tephrite\nBasanite"),
    "Phonotephrite": (49, 9.4, "Phono-\ntephrite"),
    "Tephriphonolite": (52.9, 11.7, "Tephri-\nphonolite"),
    "Phonolite": (56.9, 14.2, "Phonolite"), "Foidite": (42.5, 12, "Foidite"),
}

TAS_COLORS = {
    "Picrobasalt": "#9ecae1", "Basalt": "#4292c6",
    "Basaltic andesite": "#74c476", "Andesite": "#41ab5d",
    "Dacite": "#fd8d3c", "Rhyolite": "#d94701",
    "Trachybasalt": "#6baed6",
    "Trachyte / Trachydacite": "#bcbddc", "Trachyandesite": "#9e9ac8",
    "Basaltic trachyandesite": "#756bb1", "Tephrite / Basanite": "#fee391",
    "Phonotephrite": "#fec44f", "Tephriphonolite": "#fe9929",
    "Phonolite": "#ec7014", "Foidite": "#cc4c02",
}

# Alkaline / sub-alkaline boundary of Irvine & Baragar (1971): (SiO2, Na2O + K2O)
# plotting coordinates of Rickwood (1989, Table 1). Not defined beyond its ends.
ALKALINE_BOUNDARY = [
    (39.2, 0.0), (40.0, 0.4), (43.2, 2.0), (45.0, 2.8), (48.0, 4.0), (50.0, 4.75),
    (53.7, 6.0), (55.0, 6.4), (60.0, 8.0), (65.0, 9.6), (66.4, 10.0),
]


def alkaline_boundary(sio2):
    """Na2O + K2O (wt%) on the boundary at `sio2`; NaN outside 39.2–66.4 wt%."""
    x, y = zip(*ALKALINE_BOUNDARY)
    return np.interp(sio2, x, y, left=np.nan, right=np.nan)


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
        lx, ly, text = TAS_LABELS[name]
        ax.text(lx, ly, text, ha="center", va="center", fontsize=6.5,
                color="0.3", style="italic", clip_on=True)

    # Alkaline boundary
    if show_boundary:
        ax.plot(*zip(*ALKALINE_BOUNDARY), "k--", lw=0.8,
                label="Alkaline boundary\n(Irvine & Baragar 1971)")

    # Data
    total_alkali = df["Na2O"] + df["K2O"]
    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["SiO2"], grp["Na2O"] + grp["K2O"],
                       label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(df["SiO2"], total_alkali, s=35, zorder=5, color="#0072B2")

    # usual frame, widened when a sample falls outside it
    ax.set_xlim(np.nanmin([37, df["SiO2"].min() - 1]), np.nanmax([80, df["SiO2"].max() + 1]))
    ax.set_ylim(0, np.nanmax([16, total_alkali.max() + 1]))
    ax.set_xlabel("SiO$_2$ (wt%)")
    ax.set_ylabel("Na$_2$O + K$_2$O (wt%)")
    ax.set_title("TAS Classification (Le Bas et al. 1986)")
    fig.tight_layout()
    return fig


# ── AFM diagram ────────────────────────────────────────────────────────────────

# Tholeiitic / calc-alkaline boundary of Irvine & Baragar (1971), as (A, F, M):
# plotting coordinates of Rickwood (1989, Table 3).
AFM_BOUNDARY = [
    (58.8, 36.2, 5), (47.6, 42.4, 10), (29.6, 52.6, 17.8), (25.4, 54.6, 20),
    (21.4, 54.6, 24), (19.4, 52.8, 27.8), (18.9, 51.1, 30), (16.6, 43.4, 40),
    (15, 35, 50),
]


def afm_to_xy(a, f, m):
    """Ternary → cartesian: A bottom left (0, 0), M bottom right (1, 0), F on top."""
    total = a + f + m
    return (m + 0.5 * f) / total, np.sqrt(3) / 2 * f / total


def afm(df: pd.DataFrame, group_col: str = None, figsize=(7, 7)) -> plt.Figure:
    """AFM ternary diagram (alkalis – total iron as FeO – MgO), Irvine & Baragar (1971)."""
    iron = total_feo(df)
    if not all(c in df.columns for c in ["Na2O", "K2O", "MgO"]) or iron is None:
        raise ValueError("Na2O, K2O, MgO and an iron oxide required for AFM")

    xd, yd = afm_to_xy(df["Na2O"] + df["K2O"], iron, df["MgO"])

    fig, ax = plt.subplots(figsize=figsize)
    ax.set_aspect("equal")
    ax.axis("off")

    # Triangle
    height = np.sqrt(3) / 2
    ax.add_patch(plt.Polygon([[0, 0], [1, 0], [0.5, height]],
                             fill=False, edgecolor="black", lw=1))
    ax.text(0.5, height + 0.02, "F (FeO$_T$)", ha="center", va="bottom", fontsize=10)
    ax.text(0, -0.03, "A\n(Na$_2$O + K$_2$O)", ha="center", va="top", fontsize=10)
    ax.text(1, -0.03, "M\n(MgO)", ha="center", va="top", fontsize=10)

    # Boundary
    ax.plot(*afm_to_xy(*np.transpose(AFM_BOUNDARY)), "k--", lw=1,
            label="Irvine & Baragar (1971)")
    ax.text(0.5, 0.60, "Tholeiitic", ha="center", fontsize=9, color="0.4", style="italic")
    ax.text(0.42, 0.14, "Calc-alkaline", ha="center", fontsize=9, color="0.4", style="italic")

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(xd[grp.index], yd[grp.index], label=cat, s=30, zorder=5)
    else:
        ax.scatter(xd, yd, s=30, zorder=5, color="#0072B2")
    ax.legend(frameon=False, loc="upper right")

    ax.set_xlim(-0.12, 1.12)
    ax.set_ylim(-0.12, height + 0.08)
    ax.set_title("AFM Diagram")
    fig.tight_layout()
    return fig


# ── K2O vs SiO2 ────────────────────────────────────────────────────────────────

# Rickwood (1989) compiles the published limits between series (Peccerillo & Taylor
# 1976, Ewart 1982, Innocenti et al. 1982, Carr 1985, Middlemost 1985). They do not
# coincide, so each limit is a band: (upper edge, lower edge) as (SiO2, K2O).
K2O_BANDS = {
    "low-K / medium-K": (
        [(45, 0.20), (48, 0.41), (61, 0.97), (70, 1.38), (75, 1.51)],
        [(45, 0.15), (48, 0.30), (61, 0.80), (70, 1.23), (75, 1.44)]),
    "medium-K / high-K": (
        [(45, 0.98), (49, 1.28), (52, 1.50), (63, 2.48), (70, 3.10), (75, 3.43)],
        [(45, 0.92), (49, 1.10), (52, 1.35), (63, 2.32), (70, 2.86), (75, 3.25)]),
    "high-K / shoshonitic": (
        [(45, 1.38), (48, 1.70), (56, 3.30), (63, 4.20), (70, 5.10)],
        [(45, 1.37), (48, 1.60), (56, 2.98), (63, 3.87), (70, 4.61)]),
}


def k2o_sio2(df: pd.DataFrame, group_col: str = None, figsize=(7, 5)) -> plt.Figure:
    """K₂O vs SiO₂ magmatic series (Peccerillo & Taylor 1976; limits: Rickwood 1989)."""
    if "SiO2" not in df.columns or "K2O" not in df.columns:
        raise ValueError("SiO2 and K2O required")

    fig, ax = plt.subplots(figsize=figsize)
    for upper, lower in K2O_BANDS.values():
        x, y_up = zip(*upper)
        ax.fill_between(x, y_up, [y for _, y in lower], color="0.6", alpha=0.45, lw=0)
    for x, y, text in [(72, 0.55, "Low-K (tholeiitic)"), (72, 2.25, "Medium-K\n(calc-alkaline)"),
                       (72, 4.1, "High-K\n(calc-alkaline)"), (55, 4.6, "Shoshonitic")]:
        ax.text(x, y, text, ha="center", va="center", fontsize=8, color="0.4", style="italic")

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["SiO2"], grp["K2O"], label=cat, s=35, zorder=5)
        ax.legend(frameon=False, fontsize=8, loc="upper left")
    else:
        ax.scatter(df["SiO2"], df["K2O"], s=35, zorder=5, color="#0072B2")

    ax.set_xlim(np.nanmin([45, df["SiO2"].min() - 1]), np.nanmax([80, df["SiO2"].max() + 1]))
    ax.set_ylim(0, np.nanmax([6, df["K2O"].max() * 1.1]))
    ax.set_xlabel("SiO$_2$ (wt%)")
    ax.set_ylabel("K$_2$O (wt%)")
    ax.set_title("K$_2$O vs SiO$_2$ (limits: Rickwood 1989)")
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
        # Ca held in apatite, Ca5(PO4)3: 5/3 per P, so 10/3 per P2O5 (Frost et al. 2001)
        Ca = Ca - 10 / 3 * df["P2O5"].fillna(0) / 141.94

    ACNK = Al / (Ca + Na + K)
    ANK  = Al / (Na + K)

    fig, ax = plt.subplots(figsize=figsize)
    ax.axhline(1, color="gray", lw=0.8, ls="--")
    ax.plot([1, 1], [1, 4], color="gray", lw=0.8, ls="--")
    for x, y, text in [(0.75, 0.7, "Peralkaline"), (0.75, 3.5, "Metaluminous"),
                       (1.75, 3.5, "Peraluminous")]:
        ax.text(x, y, text, ha="center", fontsize=8, color="0.4", style="italic")

    mark_reference(ax)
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


# ── Na2O+K2O-CaO vs SiO2 (modified alkali-lime index) ────────────────────────────────────

# Frost et al. (2001, Fig. 2): MALI = a + b SiO2 + c SiO2². The three curves cross
# zero at the 51, 56 and 61 wt% SiO2 of Peacock's alkali-lime index.
MALI_BOUNDARIES = {
    "alkalic / alkali-calcic":      (-41.86, 1.112, -0.00572),
    "alkali-calcic / calc-alkalic": (-44.72, 1.094, -0.00527),
    "calc-alkalic / calcic":        (-45.36, 1.0043, -0.00427),
}


def mali_boundary(name, sio2):
    """MALI on the boundary `name` at `sio2` (wt%)."""
    a, b, c = MALI_BOUNDARIES[name]
    return a + b * sio2 + c * sio2 ** 2


def anorthite_alkali(df: pd.DataFrame, group_col: str = None,
                     figsize=(7, 5)) -> plt.Figure:
    """(Na₂O+K₂O−CaO) vs SiO₂ — Frost et al. (2001) MALI index."""
    needed = ["SiO2", "Na2O", "K2O", "CaO"]
    if not all(c in df.columns for c in needed):
        raise ValueError(f"Required: {needed}")

    mali = df["Na2O"] + df["K2O"] - df["CaO"]
    fig, ax = plt.subplots(figsize=figsize)

    x = np.linspace(51, 75, 100)
    for name, style in zip(MALI_BOUNDARIES, ("k:", "k--", "k-")):
        ax.plot(x, mali_boundary(name, x), style, lw=0.8)

    for ly, text in [(10.2, "Alkalic"), (8.5, "Alkali-calcic"),
                     (6.8, "Calc-alkalic"), (5.1, "Calcic")]:
        ax.text(75.4, ly, text, va="center", fontsize=8, color="0.4", style="italic")

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["SiO2"], mali[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(df["SiO2"], mali, s=35, zorder=5, color="#0072B2")

    ax.set_xlabel("SiO$_2$ (wt%)")
    ax.set_ylabel("Na$_2$O + K$_2$O − CaO (wt%)")
    ax.set_title("MALI Index (Frost et al. 2001)")
    ax.set_xlim(np.nanmin([45, df["SiO2"].min() - 1]), np.nanmax([82, df["SiO2"].max() + 1]))
    fig.tight_layout()
    return fig
