"""
Apatite: where the grain comes from, and what fills its halogen site.

Discriminant functions and fields: Mao, Rukhlov, Rowins, Spence & Coogan (2016), Economic
Geology 111, 1187-1222, doi:10.2113/econgeo.111.5.1187 (CC BY). Functions: table 5, where
Mg is in wt% and the other elements in ppm. Fields: the ellipses of figures 7a, 8a, 8c, 10a
and 10b, read from the vector drawing of the article. Each one holds about 95 % of the
analyses of a group (robust Mahalanobis distance); they overlap, and a grain outside all
of them is common: on the Taurus porphyry (Kelley et al. 2022, doi:10.5066/P99KTPHU),
28 of the 94 grains of the drill cores fall in the porphyry field.

The manganese oxybarometer (Miles et al. 2014) is left out: experiments (Stokes et al.
2019) find that Mn follows the composition of the melt, not its oxygen fugacity.
"""
from __future__ import annotations
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patheffects import withStroke

from ..style import mark_reference, shared_legend
from .fertility import _require, _scatter_by_group, is_apatite
from .major import afm_to_xy

FUNCTIONS = {
    "DP1-1": {"Mn": -0.06461, "Sr": -1.55971, "Y": 2.60894, "La": 0.36314, "Ce": -1.76617, "Eu": 0.62425,
              "Dy": -3.64151, "Yb": 0.70865, "Pb": -1.17835, "Th": 0.41613, "U": 0.96296, "constant": 6.58860},
    "DP1-2": {"Mn": 0.20726, "Sr": -1.03478, "Y": 15.10377, "La": 4.99528, "Ce": -5.80367, "Eu": 0.17409,
              "Dy": -8.77133, "Yb": -4.32634, "Pb": 2.02248, "Th": -0.67191, "U": 0.02096, "constant": -10.44899},
    "DP2-1-1": {"Mn": -2.27538, "Sr": -1.42933, "Y": 1.50398, "Ce": 3.24668, "Eu": -1.08766, "Dy": 0.19248,
                "Yb": 0.76360, "Th": -0.05301, "U": -1.53807, "constant": -3.65487},
    "DP2-1-2": {"Mn": 1.32092, "Sr": 1.57584, "Y": 14.62587, "Ce": -0.00580, "Eu": 1.60487, "Dy": -16.53032,
                "Yb": 3.25087, "Th": -0.24263, "U": -1.15541, "constant": -20.29884},
    "DP2-3-1": {"Mg": 1.03404, "Mn": -3.06854, "Y": 4.04450, "Ce": 3.36803, "Eu": -3.12735, "Dy": -0.23219,
                "Yb": -0.77320, "Pb": -0.10354, "Th": -1.22843, "U": -0.22308, "constant": -4.26271},
    "DP2-3-2": {"Mg": 1.88819, "Mn": -1.83860, "Y": -4.81274, "Ce": -0.32180, "Eu": -3.42123, "Dy": 10.66976,
                "Yb": -5.66223, "Pb": 1.70554, "Th": -1.04324, "U": 1.80304, "constant": 14.23581},
    "DP3-1": {"Mg": 0.87183, "Mn": -4.15589, "Sr": -3.06468, "Y": 6.34102, "Ce": -1.70445, "Eu": -1.80565,
              "Yb": -7.31985, "Pb": -0.28021, "Th": 0.69479, "U": 1.69834, "constant": 21.06949},
    "DP3-2": {"Mg": -1.47257, "Mn": 2.55043, "Sr": -2.98112, "Y": -5.39847, "Ce": 0.55999, "Eu": -2.89836,
              "Yb": 3.78047, "Pb": 2.10840, "Th": -0.41084, "U": -0.13749, "constant": 8.53422},
    "DP3-3": {"Mg": 0.16171, "Mn": -1.17287, "Sr": -4.36445, "Y": 2.63413, "Ce": 0.84517, "Eu": 3.37770,
              "Yb": -3.18441, "Pb": 1.61931, "Th": 1.95632, "U": -0.62125, "constant": 4.47140},
}

# (function in x, function in y): {field: (center x, center y, long axis, short axis, angle in degrees)}
FIELDS = {
    ("DP1-1", "DP1-2"): {
        "Ore deposits": (0.86, -0.10, 3.75, 2.98, 47.57),
        "Carbonatites": (-3.01, -3.19, 5.90, 4.24, 9.64),
        "Unmineralized rocks": (-2.25, 1.74, 6.21, 2.67, -30.85)},
    ("DP2-1-1", "DP2-1-2"): {
        "Porphyry, epithermal": (-1.30, 0.89, 5.03, 3.31, 88.33),
        "IOCG, Kiruna": (1.98, -0.41, 3.92, 3.06, -32.59),
        "Orogenic Au": (-2.31, -1.81, 8.70, 3.33, 88.05),
        "Orogenic Ni-Cu": (-4.23, -2.94, 5.10, 2.04, 31.68),
        "W skarn": (-3.25, -0.70, 4.69, 3.59, -17.34),
        "Au-Co, Cu, Pb-Zn skarn": (-0.83, -1.27, 4.94, 3.51, 74.09)},
    ("DP2-3-1", "DP2-3-2"): {
        "Porphyry, epithermal": (-1.35, -0.96, 4.37, 3.13, 72.75),
        "IOCG, Kiruna": (2.38, 0.68, 4.63, 2.63, -65.58),
        "Orogenic Au": (-1.21, 3.77, 5.25, 3.26, 76.52),
        "Orogenic Ni-Cu": (-2.80, 3.09, 5.97, 2.87, 38.78),
        "W skarn": (-2.85, 1.12, 4.14, 2.27, -47.51),
        "Au-Co, Cu, Pb-Zn skarn": (-0.71, 0.84, 2.73, 1.09, 2.59)},
    ("DP3-1", "DP3-2"): {
        "Porphyry Cu±Mo±Au": (-3.15, 1.52, 5.36, 3.79, -52.98),
        "Alkalic porphyry Cu-Au": (0.12, -2.06, 4.90, 3.10, -33.35),
        "Porphyry Mo": (-0.77, 2.00, 5.45, 3.46, 64.75),
        "Cu-Au breccia": (3.96, 2.03, 3.57, 2.71, -15.80),
        "W skarn": (0.80, 0.65, 4.05, 2.22, 34.92),
        "Au-Co, Cu, Pb-Zn skarn": (5.48, 3.11, 1.71, 0.89, -80.41)},
    ("DP3-1", "DP3-3"): {
        "Porphyry Cu±Mo±Au": (-3.18, -0.95, 4.69, 4.25, -63.99),
        "Alkalic porphyry Cu-Au": (0.12, 0.07, 4.47, 3.22, -16.10),
        "Porphyry Mo": (-0.76, 3.15, 3.70, 2.60, -80.90),
        "Cu-Au breccia": (3.97, -1.70, 4.65, 2.99, -59.29),
        "W skarn": (0.84, 0.07, 4.18, 2.10, 39.48),
        "Au-Co, Cu, Pb-Zn skarn": (5.48, 1.73, 5.44, 0.92, 89.45)},
}

COLORS = {
    "Ore deposits": "#9c3d2e", "Carbonatites": "#3d7a3a", "Unmineralized rocks": "#3a5a94",
    "Porphyry, epithermal": "#3a5a94", "Porphyry Cu±Mo±Au": "#3a5a94", "IOCG, Kiruna": "#404040",
    "Orogenic Au": "#b8651b", "Orogenic Ni-Cu": "#75702a", "W skarn": "#3d7a3a",
    "Au-Co, Cu, Pb-Zn skarn": "#9c3d2e", "Alkalic porphyry Cu-Au": "#8a3f78",
    "Porphyry Mo": "#2b7f86", "Cu-Au breccia": "#75702a",
}

# Metal in the oxides that a microprobe gives, ppm for 1 wt%
OXIDES = {"Mg": ("MgO", 1e4 * 24.305 / 40.304), "Mn": ("MnO", 1e4 * 54.938 / 70.937)}

# F and Cl that fill the site alone, ppm: Ca5(PO4)3F and Ca5(PO4)3Cl
_PHOSPHATE = 5 * 40.078 + 3 * (30.974 + 4 * 15.999)
FULL = {"F": 1e6 * 18.998 / (_PHOSPHATE + 18.998), "Cl": 1e6 * 35.453 / (_PHOSPHATE + 35.453)}


def with_metals(df: pd.DataFrame) -> pd.DataFrame:
    """The table with Mg and Mn in ppm, from their oxides when only these are given."""
    return df.assign(**{metal: df[oxide] * factor for metal, (oxide, factor) in OXIDES.items()
                        if metal not in df.columns and oxide in df.columns})


def elements_of(*functions) -> list:
    return list(dict.fromkeys(e for name in functions for e in FUNCTIONS[name] if e != "constant"))


def discriminant(df: pd.DataFrame, name: str) -> pd.Series:
    """Score of each analysis; none where an element is missing or zero."""
    df, total = with_metals(df), FUNCTIONS[name]["constant"]
    for element in elements_of(name):
        value = df[element] / (1e4 if element == "Mg" else 1)
        total = total + FUNCTIONS[name][element] * np.log10(value.where(value > 0))
    return total


def _level(field, x, y):
    """Below 1 inside the ellipse."""
    cx, cy, long, short, angle = field
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    return (2 * ((x - cx) * c + (y - cy) * s) / long) ** 2 + (2 * ((y - cy) * c - (x - cx) * s) / short) ** 2


def within(field, x, y):
    return _level(field, x, y) <= 1


def _outline(field, points=181):
    cx, cy, long, short, angle = field
    t, a = np.linspace(0, 2 * np.pi, points), np.radians(angle)
    u, v = long / 2 * np.cos(t), short / 2 * np.sin(t)
    return cx + u * np.cos(a) - v * np.sin(a), cy + u * np.sin(a) + v * np.cos(a)


def _draw_fields(ax, fields):
    """Each ellipse, named where it is farthest from the others and from the names already there."""
    named = []
    for name, field in fields.items():
        x, y = _outline(field)
        ax.plot(x, y, color=COLORS[name], lw=1.1, ls="--", zorder=2)
        away = np.min([np.sqrt(_level(other, x, y)) for label, other in fields.items() if label != name], axis=0)
        for px, py in named:
            away = np.minimum(away, np.hypot((x - px) / 2, y - py))
        best = int(np.argmax(away))
        named.append((x[best], y[best]))
        dx, dy = x[best] - field[0], y[best] - field[1]
        ax.annotate(name, (x[best], y[best]), xytext=(4 * np.sign(dx), 4 * np.sign(dy)), textcoords="offset points",
                    ha="left" if dx > 0 else "right", va="bottom" if dy > 0 else "top",
                    fontsize=8, color=COLORS[name], annotation_clip=False, zorder=6,
                    path_effects=[withStroke(linewidth=2.5, foreground="white")])
    ax.margins(x=0.25, y=0.12)


def _scores(df, pairs):
    return {name: discriminant(df, name) for name in dict.fromkeys(n for pair in pairs for n in pair)}


def _discrimination(df, pairs, title, group_col, figsize):
    df = with_metals(df)
    _require(df, elements_of(*(name for pair in pairs for name in pair)))
    _require_apatite(df)
    scores = _scores(df, pairs)
    if not any((scores[x].notna() & scores[y].notna()).any() for x, y in pairs):
        raise ValueError("Discriminant functions need at least one analysis with every element above zero")
    fig, axes = plt.subplots(1, len(pairs), figsize=figsize or (6.8 * len(pairs), 6), squeeze=False)
    for ax, (x, y) in zip(axes[0], pairs):
        _draw_fields(ax, FIELDS[x, y])
        _scatter_by_group(ax, df, scores[x], scores[y], group_col)
        if ax.get_legend():
            ax.get_legend().remove()
        ax.set_xlabel(x); ax.set_ylabel(y)
    fig.suptitle(title)
    fig.tight_layout()
    shared_legend(fig)
    return fig


def _require_apatite(df):
    if not is_apatite(df):
        raise ValueError("Apatite analyses required: P2O5 near 42 wt%, or Zr well below Y")


def apatite_source(df, group_col=None, figsize=None) -> plt.Figure:
    """
    Apatite of ore deposits, of carbonatites or of unmineralized rocks (figure 7a of Mao
    et al. 2016). Mid-ocean ridge gabbros and many diorites also fall in the ore field.
    """
    return _discrimination(df, [("DP1-1", "DP1-2")], "Apatite source (Mao et al. 2016)", group_col, figsize)


def deposit_pairs(df) -> list:
    """The second plot of apatite_deposit() needs Mg and Pb: only when they are there."""
    second = ("DP2-3-1", "DP2-3-2")
    known = with_metals(df)
    enough = all(e in known.columns and known[e].notna().any() for e in elements_of(*second))
    return [("DP2-1-1", "DP2-1-2"), *([second] if enough else [])]


def apatite_deposit(df, group_col=None, figsize=None) -> plt.Figure:
    """
    Type of deposit (figures 8a and 8c of Mao et al. 2016), for grains that come from one.
    Porphyries and skarns overlap: apatite_porphyry() tells them apart better.
    """
    return _discrimination(df, deposit_pairs(df), "Apatite, type of deposit (Mao et al. 2016)", group_col, figsize)


def apatite_porphyry(df, group_col=None, figsize=None) -> plt.Figure:
    """Porphyries and skarns (figures 10a and 10b of Mao et al. 2016), for grains that come from one."""
    return _discrimination(df, [("DP3-1", "DP3-2"), ("DP3-1", "DP3-3")],
                           "Apatite of porphyries and skarns (Mao et al. 2016)", group_col, figsize)


# ── F, Cl, OH ────────────────────────────────────────────────────────────────────

def halogen_sites(df: pd.DataFrame) -> pd.DataFrame:
    """
    Shares of F, Cl and OH in the halogen site. OH is not measured: it is what F and Cl
    leave. Where they leave nothing (F is often too high by microprobe), it is zero.
    """
    f, cl = df["F"].clip(lower=0) / FULL["F"], df["Cl"].clip(lower=0) / FULL["Cl"]
    total = (f + cl).clip(lower=1)
    return pd.DataFrame({"F": f / total, "Cl": cl / total, "OH": (1 - f - cl).clip(lower=0).where(f.notna() & cl.notna())})


def percent_as_ppm(df) -> bool:
    """True when F and Cl are so low that a table in wt% was read in ppm."""
    return bool((df["F"] + df["Cl"]).median() < 10)


def apatite_halogens(df, group_col=None, figsize=(7, 7)) -> plt.Figure:
    """F-Cl-OH of the apatite, with OH by difference: fluorapatite, chlorapatite, hydroxylapatite."""
    _require(df, ["F", "Cl"])
    _require_apatite(df)
    sites = halogen_sites(df)
    if sites["OH"].isna().all():
        raise ValueError("F and Cl required in the same analysis")
    if percent_as_ppm(df):
        raise ValueError("F and Cl look like wt% read as ppm: the unit is required in their headers")
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_aspect("equal")
    ax.axis("off")
    height = np.sqrt(3) / 2
    ax.add_patch(plt.Polygon([[0, 0], [1, 0], [0.5, height]], fill=False, edgecolor="black", lw=1))
    for share in (0.2, 0.4, 0.6, 0.8):
        rest = 1 - share
        for ends in (([share, share], [rest, 0], [0, rest]), ([rest, 0], [share, share], [0, rest]),
                     ([rest, 0], [0, rest], [share, share])):
            ax.plot(*afm_to_xy(*np.array(ends)), color="0.85", lw=0.6, zorder=1)
    ax.text(0.5, height + 0.02, "F\nfluorapatite", ha="center", va="bottom", fontsize=10)
    ax.text(0, -0.03, "Cl\nchlorapatite", ha="center", va="top", fontsize=10)
    ax.text(1, -0.03, "OH\nhydroxylapatite", ha="center", va="top", fontsize=10)
    x, y = afm_to_xy(sites["Cl"], sites["F"], sites["OH"])
    _scatter_by_group(ax, df, x, y, group_col)
    measured = sites["OH"].notna()
    full = int((df["F"] / FULL["F"] + df["Cl"] / FULL["Cl"] > 1)[measured].sum())
    if full:
        ax.text(0.5, -0.13, f"{full} of {int(measured.sum())}: F + Cl fill the site, no OH left",
                ha="center", va="top", fontsize=8, color="0.4")
    ax.set_xlim(-0.12, 1.12)
    ax.set_ylim(-0.18, height + 0.12)
    ax.set_title("Halogen site of apatite (OH by difference)")
    fig.tight_layout()
    return fig
