"""
Concentrations against published limits.

Sediments  threshold and probable effect concentrations (TEC, PEC) for the animals living in
           freshwater sediments, MacDonald et al. (2000): below the TEC harm is unlikely,
           above the PEC it is likely
Waters     limits for drinking water
"""
from __future__ import annotations
from typing import NamedTuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..style import mark_reference
from .environment import METALS, _ppm
from .patterns import plot_patterns
from .water import LABELS as _IONS, is_water


class Guideline(NamedTuple):
    label: str        # in the list, in French
    name: str         # on the figure
    source: str       # where to find it
    health: dict      # mg/L
    indicator: dict   # mg/L, set for the taste, the color or the pipes, not for health


# {metal: (TEC, PEC)}, ppm of dry sediment: the consensus-based columns of tables 2 and 3 of
# MacDonald et al. (2000), 10.1007/s002440010075. Too few samples to check the PEC of mercury there.
SEDIMENT = {"As": (9.79, 33.0), "Cd": (0.99, 4.98), "Cr": (43.4, 111), "Cu": (31.6, 149), "Pb": (35.8, 128),
            "Hg": (0.18, 1.06), "Ni": (22.7, 48.6), "Zn": (121, 459)}
# Read in the texts themselves: annex I, parts B and C, of the directive; table A3.3 of the WHO
GUIDELINES = {
    "EU_2020": Guideline(
        "UE, directive 2020/2184", "EU 2020/2184", "https://eur-lex.europa.eu/eli/dir/2020/2184/oj",
        # Pb and Cr: what holds until 12 January 2036, then 0.005 and 0.025
        {"NO3": 50, "NO2": 0.5, "F": 1.5, "B": 1.5, "Cr": 0.05, "Ni": 0.02, "Cu": 2, "As": 0.01, "Se": 0.02,
         "Cd": 0.005, "Sb": 0.01, "Hg": 0.001, "Pb": 0.01, "U": 0.03},
        {"Na": 200, "SO4": 250, "Cl": 250, "NH4": 0.5, "Al": 0.2, "Mn": 0.05, "Fe": 0.2}),
    "WHO_2026": Guideline(
        "OMS, édition 2026", "WHO 2026", "https://iris.who.int/handle/10665/385570",
        {"NO3": 50, "NO2": 3, "F": 1.5, "B": 2.4, "Cr": 0.05, "Mn": 0.08, "Ni": 0.07, "Cu": 2, "As": 0.01,
         "Se": 0.04, "Cd": 0.003, "Sb": 0.02, "Ba": 1.3, "Hg": 0.006, "Pb": 0.01, "U": 0.03}, {}),
}

LABELS = {**_IONS, "NO3": "NO$_3^-$", "NO2": "NO$_2^-$", "NH4": "NH$_4^+$", "F": "F$^-$"}


def above(values: pd.Series, limit: float) -> float:
    """Share of the measured values that are over the limit."""
    return float((values.dropna() > limit).mean())


def _percent(share: float) -> str:
    return f"{100 * share:.0f} %" if share in (0, 1) or 0.01 <= share <= 0.99 else "<1 %" if share < 0.5 else ">99 %"


def limited_metals(df: pd.DataFrame) -> list[str]:
    """The metals of the table that have a TEC and a PEC."""
    return [m for m in METALS if m in SEDIMENT and (values := _ppm(df, m)) is not None and values.notna().any()]


def sediment_quality(df: pd.DataFrame, group_col: str = None, elements=None) -> plt.Figure:
    """Each metal between its threshold and its probable effect concentration."""
    if is_water(df):
        raise ValueError("Sediments are required, not water")
    metals = [m for m in limited_metals(df) if not elements or m in elements]
    if not metals:
        raise ValueError(f"At least one of {', '.join(SEDIMENT)} is required")
    values = pd.DataFrame({m: _ppm(df, m) for m in metals})
    tec, pec = np.array([SEDIMENT[m] for m in metals], float).T
    x = np.arange(len(metals))

    fig, ax = plt.subplots(figsize=(min(max(6.5, 0.75 * len(metals) + 2), 14), 5))
    ax.bar(x, pec - tec, bottom=tec, width=0.8, color="0.9", lw=0, zorder=0)
    for limits, style, name in ((tec, "--", "TEC, harm unlikely below"), (pec, "-", "PEC, harm likely above")):
        ax.hlines(limits, x - 0.4, x + 0.4, color="0.25", lw=1.4, ls=style, zorder=1, label=name)
    mark_reference(ax)
    plot_patterns(ax, df.assign(**values), dict.fromkeys(metals, 1), metals, group_col,
                  sample_style={"lw": 0.6, "alpha": 0.4})
    ax.legend(framealpha=0.85, edgecolor="none")
    ax.set_xticklabels([f"{m}\n{_percent(above(_measured(df, m), SEDIMENT[m][1]))}" for m in metals])
    ax.set_xlim(-0.6, len(metals) - 0.4)
    ax.set_ylabel("Concentration (ppm)")
    ax.set_xlabel("Below each metal: share of the samples above the PEC")
    ax.set_title("Freshwater sediment quality")
    fig.tight_layout()
    return fig


def _measured(df, metal) -> pd.Series:
    """In ppm, zeros included."""
    values = _ppm(df, metal)
    return values.fillna(0).where(df[metal].notna()) if metal in df else values


def over_limit(df: pd.DataFrame, guideline: str) -> pd.DataFrame:
    """Concentration / limit, one column per parameter of the table that has a limit."""
    _, _, _, health, indicator = GUIDELINES[guideline]
    limits = {**health, **indicator}
    return pd.DataFrame({p: df[p] / limit for p, limit in limits.items() if p in df and (df[p] > 0).any()}, index=df.index)


def drinking_water(df: pd.DataFrame, group_col: str = None, guideline: str = "EU_2020") -> plt.Figure:
    """Each parameter of a water divided by its limit for drinking water."""
    if not is_water(df):
        raise ValueError("Analyses of water are required")
    over = over_limit(df, guideline)
    if over.empty or over.columns.empty:
        raise ValueError("At least one parameter with a limit is required (NO3, F, As, Pb…)")
    _, name, _, _, indicator = GUIDELINES[guideline]
    columns = list(over.columns)
    drawn = over.where(over > 0)
    low, high = np.nanmin(drawn.to_numpy()), np.nanmax(drawn.to_numpy())
    bottom, top = min(low / 1.5, 0.3), max(high * 1.5, 3)

    fig, ax = plt.subplots(figsize=(min(max(6.5, 0.6 * len(columns) + 2), 14), 5))
    ax.axhspan(1, top, color="0.92", lw=0, zorder=0)
    ax.axhline(1, color="0.25", lw=1.4, zorder=1)
    mark_reference(ax)
    plot_patterns(ax, df.assign(**drawn), dict.fromkeys(columns, 1), columns, group_col,
                  sample_style={"lw": 0.6, "alpha": 0.4})
    ax.legend(framealpha=0.85, edgecolor="none")
    ax.set_xticklabels([f"{LABELS.get(c, c)}{'*' if c in indicator else ''}\n{_percent(above(over[c], 1))}" for c in columns])
    ax.set_xlim(-0.5, len(columns) - 0.5)
    ax.set_ylim(bottom, top)
    ax.set_ylabel("Concentration / limit")
    stars = "\n* not a health limit" if set(columns) & set(indicator) else ""
    ax.set_xlabel(f"Limits: {name}. Below each one: share of the waters above it{stars}")
    ax.set_title("Drinking water limits")
    fig.tight_layout()
    return fig
