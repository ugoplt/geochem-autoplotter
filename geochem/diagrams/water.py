"""
Major ions of waters. Every concentration is in mg/L, the ppm of a water.

The geometry of the Piper diagram is worked out here from its definition (Piper 1944):
each water is a point in the triangle of the cations and one in that of the anions, and
the lines from both, parallel to the outer sides, meet in the diamond.
"""
from __future__ import annotations
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.path import Path

from ..style import log_scale, mark_reference, shared_legend
from ..units import IONS
from .patterns import plot_patterns

CATIONS = ["Ca", "Mg", "Na", "K"]
ANIONS = ["HCO3", "CO3", "SO4", "Cl"]
MAJOR = ["Ca", "Mg", "Na", "HCO3", "SO4", "Cl"]           # K and CO3 count when they are given
_MINOR = ["NH4", "Sr", "Ba", "Li", "NO3", "NO2", "F", "Br"]

LABELS = {"Ca": "Ca$^{2+}$", "Mg": "Mg$^{2+}$", "Na": "Na$^+$", "K": "K$^+$", "HCO3": "HCO$_3^-$",
          "CO3": "CO$_3^{2-}$", "SO4": "SO$_4^{2-}$", "Cl": "Cl$^-$"}

_H = np.sqrt(3) / 2
_GAP = 0.2                 # between the two triangles
DIAMOND = Path([(1 + _GAP / 2, _GAP * _H), (1.5 + _GAP / 2, (1 + _GAP) * _H), (1 + _GAP / 2, (2 + _GAP) * _H),
                (0.5 + _GAP / 2, (1 + _GAP) * _H), (1 + _GAP / 2, _GAP * _H)], closed=True)


def is_water(df: pd.DataFrame) -> bool:
    """True for analyses of water: the file gave them per liter, or there is bicarbonate."""
    return bool(df.attrs.get("water")) or "HCO3" in df


def _require(df, ions):
    gone = [ion for ion in ions if ion not in df or df[ion].isna().all()]
    if gone:
        raise ValueError(f"{', '.join(gone)} required, dissolved in a water")


def milliequivalents(df: pd.DataFrame) -> pd.DataFrame:
    """Every ion of the table in meq/L."""
    return pd.DataFrame({ion: df[ion] * abs(charge) / mass for ion, (mass, charge) in IONS.items() if ion in df},
                        index=df.index)


def _shares(meq, *parts) -> np.ndarray:
    """Three columns summing to 1; what was not measured (K, CO3) counts for nothing."""
    whole = [meq[part[0]] + meq.reindex(columns=part[1:]).fillna(0).sum(axis=1) for part in parts]
    values = np.column_stack(whole)
    total = values.sum(axis=1, keepdims=True)
    return np.divide(values, total, out=np.full_like(values, np.nan), where=total > 0)


def piper_places(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """x, y of each water among the cations, among the anions and in the diamond."""
    meq = milliequivalents(df)
    _, mg, na = _shares(meq, ["Ca"], ["Mg"], ["Na", "K"]).T
    _, so4, cl = _shares(meq, ["HCO3", "CO3"], ["SO4"], ["Cl"]).T
    left = np.column_stack([na + mg / 2, mg * _H])
    right = np.column_stack([1 + _GAP + cl + so4 / 2, so4 * _H])
    # up at 60° from the left, at 120° from the right
    x = (left[:, 0] + right[:, 0] + (right[:, 1] - left[:, 1]) / (2 * _H)) / 2
    return left, right, np.column_stack([x, left[:, 1] + (x - left[:, 0]) * 2 * _H])


def _piper_frame(ax):
    def line(*points, **style):
        ax.plot(*np.transpose(points), **{"color": "0.8", "lw": 0.6, "zorder": 1, **style})

    outline = {"color": "black", "lw": 1.1, "zorder": 2}
    for x0 in (0, 1 + _GAP):
        a, b, c = np.array([x0, 0]), np.array([x0 + 1, 0]), np.array([x0 + 0.5, _H])
        for t in (0.2, 0.4, 0.6, 0.8):
            line(a + t * (b - a), c + t * (b - c)); line(a + t * (c - a), b + t * (c - b)); line(a + t * (c - a), a + t * (b - a))
        line(a, b, c, a, **outline)
    bottom, right, top, left = DIAMOND.vertices[:4]
    for t in (0.2, 0.4, 0.6, 0.8):
        line(bottom + t * (right - bottom), left + t * (top - left))
        line(bottom + t * (left - bottom), right + t * (top - right))
    line(bottom, right, top, left, bottom, **outline)

    # the shares, in %, along the side where each is read
    small = {"fontsize": 7, "color": "0.35", "ha": "center", "va": "center"}
    for t in (0.2, 0.4, 0.6, 0.8):
        n, off, far = f"{100 * t:.0f}", 0.035, 1 + _GAP
        ax.text(1 - t, -off, n, **small)                                             # Ca, to the left
        ax.text(t / 2 - off, t * _H + off / 2, n, **small)                           # Mg, upward
        ax.text(0.5 + t / 2 + off, (1 - t) * _H + off / 2, n, **small)               # Na + K, downward
        ax.text(far + t, -off, n, **small)                                           # Cl, to the right
        ax.text(far + 1 - t / 2 + off, t * _H + off / 2, n, **small)                 # SO4, upward
        ax.text(far + 0.5 - t / 2 - off, (1 - t) * _H + off / 2, n, **small)         # HCO3 + CO3, downward
        ax.text(*(left + t * (top - left) + (-off, off / 2)), n, **small)            # SO4 + Cl
        ax.text(*(right + t * (top - right) + (off, off / 2)), n, **small)           # Ca + Mg

    names = {"fontsize": 10, "ha": "center", "va": "center"}
    far = 1 + _GAP
    ax.text(0.5, -0.11, f"← {LABELS['Ca']}", **names)
    ax.text(0.13, 0.52 * _H, f"{LABELS['Mg']} →", rotation=60, **names)
    ax.text(0.87, 0.52 * _H, f"{LABELS['Na']} + {LABELS['K']} →", rotation=-60, **names)
    ax.text(far + 0.5, -0.11, f"{LABELS['Cl']} →", **names)
    ax.text(far + 0.87, 0.52 * _H, f"← {LABELS['SO4']}", rotation=-60, **names)
    ax.text(far + 0.13, 0.52 * _H, f"← {LABELS['HCO3']} + {LABELS['CO3']}", rotation=60, **names)
    ax.text(*((left + top) / 2 + (-0.13, 0.05)), f"{LABELS['SO4']} + {LABELS['Cl']} →", rotation=60, **names)
    ax.text(*((right + top) / 2 + (0.13, 0.05)), f"← {LABELS['Ca']} + {LABELS['Mg']}", rotation=-60, **names)

    kind = {"fontsize": 8, "color": "0.45", "style": "italic", "ha": "center", "va": "center", "zorder": 3}
    middle = (left + right) / 2
    ax.text(*(left + (0.17, 0)), "Ca-HCO$_3$", **kind)
    ax.text(*(right - (0.17, 0)), "Na-Cl", **kind)
    ax.text(*(middle + (0, 0.62 * _H)), "Ca-Mg-\nSO$_4$-Cl", **kind)
    ax.text(*(middle - (0, 0.66 * _H)), "Na-HCO$_3$", **kind)


def _groups(df, group_col):
    if group_col and group_col in df.columns:
        return [(str(g), rows) for g, rows in df.groupby(group_col).indices.items()]
    return [(None, np.arange(len(df)))]


def piper(df: pd.DataFrame, group_col: str = None, figsize=(8.5, 7.5)) -> plt.Figure:
    """Piper (1944) diagram: major cations, major anions, and both in the diamond."""
    _require(df, MAJOR)
    places = piper_places(df)
    if not np.isfinite(places[2]).any():
        raise ValueError("At least one water with every major ion is required")
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_aspect("equal")
    ax.axis("off")
    _piper_frame(ax)
    mark_reference(ax)
    handles = []
    for name, rows in _groups(df, group_col):
        style = {"label": name} if name is not None else {"color": "#0072B2"}
        for points in places:
            dots = ax.scatter(*points[rows].T, s=30, zorder=5, **style)
            style["color"] = dots.get_facecolor()[0]
        handles.append(dots)
    if group_col and group_col in df.columns:
        ax.legend(handles=handles, frameon=False, loc="upper left")
    ax.set_xlim(-0.12, 2.32 + _GAP / 10)
    ax.set_ylim(-0.17, DIAMOND.vertices[2][1] + 0.05)
    ax.set_title("Piper diagram (% meq/L)")
    fig.tight_layout()
    return fig


def schoeller(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 5)) -> plt.Figure:
    """Schoeller diagram: major ions in meq/L, one curve per water."""
    _require(df, MAJOR)
    meq = milliequivalents(df)
    ions = {"Ca": meq["Ca"], "Mg": meq["Mg"], "Na + K": meq["Na"] + meq.get("K", pd.Series(0.0, df.index)).fillna(0),
            "Cl": meq["Cl"], "SO4": meq["SO4"],
            "HCO3 + CO3": meq["HCO3"] + meq.get("CO3", pd.Series(0.0, df.index)).fillna(0)}
    ions = {name: values.where(values > 0) for name, values in ions.items()}
    fig, ax = plt.subplots(figsize=figsize)
    names = list(ions)
    plot_patterns(ax, df.assign(**ions), dict.fromkeys(names, 1), names, group_col, sample_style={"lw": 0.7, "alpha": 0.45})
    ax.set_xticklabels([LABELS["Ca"], LABELS["Mg"], f"{LABELS['Na']} + {LABELS['K']}", LABELS["Cl"], LABELS["SO4"],
                        f"{LABELS['HCO3']} + {LABELS['CO3']}"])
    ax.grid(axis="x", color="0.85", lw=0.8)
    ax.set_ylabel("Concentration (meq/L)")
    ax.set_title("Schoeller diagram")
    fig.tight_layout()
    return fig


def dissolved_solids(df: pd.DataFrame) -> pd.Series:
    """TDS in mg/L: as measured, else the sum of the ions."""
    total = df[[c for c in (*CATIONS, *ANIONS, *_MINOR) if c in df]].sum(axis=1, min_count=1)
    return df["TDS"].combine_first(total) if "TDS" in df else total


def gibbs(df: pd.DataFrame, group_col: str = None, figsize=(10, 5.5)) -> plt.Figure:
    """
    Gibbs (1970), 10.1126/science.170.3962.1088: salinity against Na/(Na+Ca) and
    Cl/(Cl+HCO3), by weight. Gibbs drew no equation for the limits between his three
    fields: they are named where they are, not outlined.
    """
    _require(df, ["Ca", "Na", "HCO3", "Cl"])
    tds = dissolved_solids(df)
    tds = tds.where(tds > 0)
    if tds.isna().all():
        raise ValueError("Dissolved solids above zero are required")
    fig, axes = plt.subplots(1, 2, figsize=figsize, sharey=True)
    for ax, (one, other) in zip(axes, (("Na", "Ca"), ("Cl", "HCO3"))):
        ratio = df[one] / (df[one] + df[other]).where(lambda total: total > 0)
        for y, x, text in ((3e4, 0.62, "Evaporation"), (180, 0.17, "Rock\nweathering"), (12, 0.75, "Precipitation")):
            ax.text(x, y, text, ha="center", va="center", fontsize=9, color="0.45", style="italic", zorder=1)
        mark_reference(ax)
        for name, rows in _groups(df, group_col):
            style = {"label": name} if name is not None else {"color": "#0072B2"}
            ax.scatter(ratio.iloc[rows], tds.iloc[rows], s=30, zorder=5, **style)
        log_scale(ax, "y")
        ax.set_xlim(-0.03, 1.03)
        ax.set_ylim(min(1, tds.min() / 2), max(1e5, tds.max() * 2))
        ax.set_xlabel(f"{LABELS[one]} / ({LABELS[one]} + {LABELS[other]}), by weight")
    axes[0].set_ylabel("Total dissolved solids (mg/L)")
    axes[0].set_title("Cations")
    axes[1].set_title("Anions")
    if group_col and group_col in df.columns:
        shared_legend(fig)
    fig.tight_layout()
    return fig


def charge_balance(df: pd.DataFrame) -> pd.Series:
    """100 (cations - anions) / (cations + anions), in meq/L."""
    cations, anions = _charges(df)
    return 100 * (cations - anions) / (cations + anions).where(lambda total: total > 0)


def _charges(df):
    meq = milliequivalents(df)
    complete = meq[[ion for ion in MAJOR if ion in meq]].notna().all(axis=1)
    sides = [meq[[c for c in meq if IONS[c][1] * sign > 0]].sum(axis=1).where(complete) for sign in (1, -1)]
    return sides[0], sides[1]


def ionic_balance(df: pd.DataFrame, group_col: str = None, figsize=(6.5, 6)) -> plt.Figure:
    """Cations against anions: a good analysis is neutral, within 5 % in most laboratories."""
    _require(df, MAJOR)
    cations, anions = (side.where(side > 0) for side in _charges(df))
    error = charge_balance(df)
    both = pd.concat([cations, anions]).dropna()
    if both.empty or error.isna().all():
        raise ValueError("At least one water with every major ion is required")
    fig, ax = plt.subplots(figsize=figsize)
    ends = np.array([both.min() / 1.5, both.max() * 1.5])
    for percent, gray in ((10, "0.93"), (5, "0.84")):
        slope = (100 + percent) / (100 - percent)
        ax.fill_between(ends, ends / slope, ends * slope, color=gray, lw=0, zorder=0, label=f"±{percent} %")
    ax.plot(ends, ends, color="0.3", lw=0.9, zorder=1)
    mark_reference(ax)
    for name, rows in _groups(df, group_col):
        style = {"label": name} if name is not None else {"color": "#0072B2"}
        ax.scatter(anions.iloc[rows], cations.iloc[rows], s=30, zorder=5, **style)
    log_scale(ax)
    ax.set_xlim(ends)
    ax.set_ylim(ends)
    ax.set_aspect("equal")
    ax.set_xlabel("Anions (meq/L)")
    ax.set_ylabel("Cations (meq/L)")
    ax.text(0.97, 0.03, f"{(error.abs() <= 5).sum()} of {error.notna().sum()} within ±5 %", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=9)
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("Charge balance")
    fig.tight_layout()
    return fig
