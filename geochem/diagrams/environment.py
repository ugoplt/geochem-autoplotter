"""
Pollution of soils and sediments: metals against a natural background.

EF    (M/Al)sample / (M/Al)background; Al, or another element pollution leaves alone,
      corrects for the grain size and the dilution by carbonates
Igeo  log2(M / 1.5 background), Müller (1979)
CF    M / background, Hakanson (1980); PLI = geometric mean of the CF, Tomlinson et al. (1980)

Classes as compiled by Kırat & Erdem (2024), 10.5281/zenodo.13624736.
"""
from __future__ import annotations
from typing import NamedTuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..iron import total_feo
from ..style import mark_reference
from .patterns import plot_patterns
from .water import is_water

# Mass of the element in its oxide
_AL, _TI, _MN, _FE = 0.52925, 0.59934, 0.77446, 0.77731


class Background(NamedTuple):
    label: str        # in the list, in French
    name: str         # on the figure
    source: str       # DOI, or where to find it
    values: dict      # ppm


def _from_oxides(al2o3, feo, tio2, mno, **metals) -> dict:
    return {"Al": al2o3 * 1e4 * _AL, "Fe": feo * 1e4 * _FE, "Ti": tio2 * 1e4 * _TI, "Mn": mno * 1e4 * _MN, **metals}


# Read in pyrolite (CSIRO, MIT). Se of McLennan (2001) is left out: it is given there as
# 50 ppm for 50 ppb.
BACKGROUNDS = {
    "UCC_Rudnick2003": Background(
        "Croûte supérieure, Rudnick & Gao (2003)", "upper crust, Rudnick & Gao 2003", "10.1016/B0-08-043751-6/03016-4",
        _from_oxides(15.4, 5.04, 0.64, 0.1, Sc=14, V=97, Cr=92, Co=17.3, Ni=47, Cu=28, Zn=67, As=4.8, Se=0.09, Mo=1.1,
                     Ag=0.053, Cd=0.09, Sn=2.1, Sb=0.4, Ba=628, Hg=0.05, Tl=0.9, Pb=17, Bi=0.16, U=2.7)),
    "UCC_McLennan2001": Background(
        "Croûte supérieure, McLennan (2001)", "upper crust, McLennan 2001", "10.1029/2000GC000109",
        {"Al": 80400, "Fe": 35000, "Ti": 4100, "Mn": 600, "Sc": 13.6, "V": 107, "Cr": 83, "Co": 17, "Ni": 44, "Cu": 25,
         "Zn": 71, "As": 1.5, "Mo": 1.5, "Ag": 0.05, "Cd": 0.098, "Sn": 5.5, "Sb": 0.2, "Ba": 550, "Tl": 0.75,
         "Pb": 17, "Bi": 0.127, "U": 2.8}),
    "PAAS_Taylor1985": Background(
        "Shale PAAS, Taylor & McLennan (1985)", "shale PAAS, Taylor & McLennan 1985",
        "The Continental Crust: Its Composition and Evolution, Blackwell",
        _from_oxides(18.9, 6.5, 1.0, 0.11, Sc=16, V=140, Cr=100, Co=20, Ni=60, Cu=50, Zn=85, Mo=1, Sn=4, Ba=650,
                     Pb=20, Bi=0.25, U=3.1)),
}
# The bottom of each core, from before the pollution if it goes deep enough
DEEPEST = "deepest"

REFERENCES = ("Al", "Fe", "Ti", "Sc")
METALS = ["V", "Cr", "Mn", "Co", "Ni", "Cu", "Zn", "As", "Se", "Mo", "Ag", "Cd", "Sn", "Sb", "Ba",
          "Hg", "Tl", "Pb", "Bi", "U"]

# {index: (name, lower limit of each class but the first, names of the classes)}
CLASSES = {
    "EF": ("Enrichment factor", (1, 3, 5, 10, 25, 50),
           ("none", "minor", "moderate", "moderately\nsevere", "severe", "very severe", "extremely\nsevere")),
    "Igeo": ("Geoaccumulation index", (0, 1, 2, 3, 4, 5), tuple(f"class {i}" for i in range(7))),
    "CF": ("Contamination factor", (1, 3, 6), ("low", "moderate", "considerable", "very high")),
}
_TINTS = ("1", "0.97", "0.94", "0.91", "0.88", "0.85", "0.82")


def _ppm(df: pd.DataFrame, element: str) -> pd.Series | None:
    """The element in ppm, also from its oxide."""
    found = [df[element]] if element in df else []
    if element == "Fe" and (iron := total_feo(df)) is not None:
        found.append(iron * 1e4 * _FE)
    for name, oxide, share in (("Al", "Al2O3", _AL), ("Ti", "TiO2", _TI), ("Mn", "MnO", _MN)):
        if element == name and oxide in df:
            found.append(df[oxide] * 1e4 * share)
    if not found:
        return None
    values = found[0] if len(found) == 1 else found[0].combine_first(found[1])
    return values.where(values > 0)


def references_of(df: pd.DataFrame) -> list[str]:
    """The elements this table can be normalized to."""
    return [e for e in REFERENCES if (values := _ppm(df, e)) is not None and values.notna().any()]


def metals_of(df: pd.DataFrame, background: str = "UCC_Rudnick2003") -> list[str]:
    """The metals of the table that have a value in the background."""
    known = METALS if background == DEEPEST else BACKGROUNDS[background].values
    return [m for m in METALS if m in known and (values := _ppm(df, m)) is not None and values.notna().any()]


def _bottom(df, values: pd.Series, group_col) -> pd.Series:
    """For each row, the value at the deepest level of its core."""
    level = df["Depth"] if "Depth" in df else -df["Height"] if "Height" in df else None
    if level is None or level.isna().all():
        raise ValueError("A Depth or Height column is required to take the deepest level as background")
    cores = df[group_col] if group_col in df else pd.Series("", index=df.index)
    measured = level.where(values.notna()).dropna()
    deepest = measured.groupby(cores[measured.index]).idxmax()
    return cores.map(deepest).map(values)


def indices(df: pd.DataFrame, index: str, background: str = "UCC_Rudnick2003", reference: str = "Al",
            group_col: str = None, elements=None) -> pd.DataFrame:
    """"EF", "Igeo" or "CF" (with the PLI) of each sample, one column per metal."""
    if is_water(df):
        raise ValueError("Soils or sediments are required, not water")
    metals = [m for m in metals_of(df, background) if not elements or m in elements]
    if index == "EF":
        metals = [m for m in metals if m != reference]
    if not metals:
        raise ValueError("At least one metal with a background value is required")

    def over_background(element):
        values = _ppm(df, element)
        if background == DEEPEST:
            return values / _bottom(df, values, group_col)
        return values / BACKGROUNDS[background].values[element]

    out = pd.DataFrame({m: over_background(m) for m in metals})
    if index == "EF":
        values = _ppm(df, reference)
        if values is None or values.isna().all():
            raise ValueError(f"{reference} is required to correct for the grain size")
        if reference != "Sc" and values.max() < 100:
            raise ValueError(f"{reference} below 100 ppm: the unit (wt%) is required in its header")
        out = out.div(over_background(reference), axis=0)
    elif index == "Igeo":
        out = np.log2(out / 1.5)
    else:
        out["PLI"] = np.exp(np.log(out).mean(axis=1))
    return out


def _draw(index, df, group_col, background, reference, elements) -> plt.Figure:
    table = indices(df, index, background, reference, group_col, elements)
    columns, log = list(table.columns), index != "Igeo"
    name, limits, classes = CLASSES[index]
    values = table.to_numpy(float)
    if not np.isfinite(values).any():
        raise ValueError("Values above zero are required")

    # one more class than the data reach, so that the last limit shows
    low, high = np.nanmin(values), np.nanmax(values)
    bottom = min(low / 1.3, limits[0] / 2) if log else min(low - 0.5, limits[0] - 1)
    top = max(high * 1.5, limits[1] * 1.3) if log else max(high + 0.7, limits[1] + 0.5)

    fig, ax = plt.subplots(figsize=(min(max(6.5, 0.45 * len(columns) + 2.5), 14), 5))
    edges = [bottom, *(v for v in limits if v < top), top]
    for i, (start, end) in enumerate(zip(edges, edges[1:])):
        ax.axhspan(start, end, color=_TINTS[i], lw=0, zorder=0)
        middle, room = ((start * end) ** 0.5, np.log(end / start) / np.log(top / bottom)) if log else \
            ((start + end) / 2, (end - start) / (top - bottom))
        if room > 0.035:
            ax.text(1.01, middle, classes[i] if room > 0.08 else classes[i].replace("\n", " "),
                    transform=ax.get_yaxis_transform(), va="center", fontsize=8, color="0.3")
        if i:
            ax.axhline(start, color="0.45", lw=0.7, ls="--", zorder=1)
    if index == "CF":
        ax.axvline(len(columns) - 1.5, color="0.2", lw=0.8)
    mark_reference(ax)
    plot_patterns(ax, df.assign(**{c: table[c] for c in columns}), dict.fromkeys(columns, 1), columns, group_col,
                  sample_style={"lw": 0.6, "alpha": 0.4}, log=log)
    ax.legend(framealpha=0.85, edgecolor="none")
    ax.set_xticklabels(columns)
    ax.set_xlim(-0.5, len(columns) - 0.5)
    ax.set_ylim(bottom, top)
    ax.set_ylabel({"EF": f"EF = (M/{reference}) / (M/{reference})$_{{background}}$", "Igeo": "I$_{geo}$",
                   "CF": "CF = M / M$_{background}$"}[index])
    where = "deepest level of each core" if background == DEEPEST else BACKGROUNDS[background].name
    ax.set_xlabel(f"Background: {where}")
    ax.set_title(name + (" and pollution load index" if index == "CF" else ""))
    fig.tight_layout()
    return fig


def enrichment_factor(df: pd.DataFrame, group_col: str = None, background: str = "UCC_Rudnick2003",
                      reference: str = None, elements=None) -> plt.Figure:
    """Enrichment factor of each metal, normalized to Al, or to the first of Fe, Ti and Sc there is."""
    return _draw("EF", df, group_col, background, reference or next(iter(references_of(df)), "Al"), elements)


def geoaccumulation(df: pd.DataFrame, group_col: str = None, background: str = "UCC_Rudnick2003",
                    elements=None) -> plt.Figure:
    """Geoaccumulation index of each metal and its seven classes, Müller (1979)."""
    return _draw("Igeo", df, group_col, background, None, elements)


def contamination(df: pd.DataFrame, group_col: str = None, background: str = "UCC_Rudnick2003",
                  elements=None) -> plt.Figure:
    """Contamination factor of each metal, and the pollution load index that sums them up."""
    return _draw("CF", df, group_col, background, None, elements)
