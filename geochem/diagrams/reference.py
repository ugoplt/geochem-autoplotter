"""
Analyses of reference materials against their recommended values.
"""
from __future__ import annotations
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..reference_materials import MATERIALS, materials_of, shared_elements
from ..style import mark_reference, spans_orders
from .patterns import plot_patterns

_LEAST = 3            # elements for a curve


def comparable_materials(df: pd.DataFrame, names_col: str = "Sample") -> dict[str, list[str]]:
    """{material analyzed in this table: its elements to compare}, the most analyzed first."""
    found = materials_of(df, names_col)
    shared = {key: shared_elements(df[found == key], key) for key in found.value_counts().index}
    return {key: elements for key, elements in shared.items() if len(elements) >= _LEAST}


def _expected(material, element) -> tuple[float, float]:
    """Where measured / recommended should fall."""
    value = material.values[element]
    low, high = material.spread.get(element, (value, value))
    return min(low / value, 0.9), max(high / value, 1.1)


def measured_vs_recommended(df: pd.DataFrame, group_col: str = None,
                            names_col: str = "Sample") -> plt.Figure:
    """
    Measured / recommended, one panel per reference material found in `names_col`, with
    the ±10 % band, or the published range of a natural mineral where it is wider. The
    groups are left aside where the analyses of a material have none.
    """
    found = materials_of(df, names_col)
    if found.isna().all():
        raise ValueError("Analyses of a reference material (NIST 612, BHVO-2G…) are required")
    panels = comparable_materials(df, names_col)
    if not panels:
        raise ValueError(f"Need at least {_LEAST} elements with a recommended value")

    widest = max(map(len, panels.values()))
    fig, axes = plt.subplots(len(panels), squeeze=False,
                             figsize=(min(max(7, 0.28 * widest + 1.5), 18), 3.3 * len(panels) + 0.4))
    for ax, (key, elements) in zip(axes.flat, panels.items()):
        mine, material = found == key, MATERIALS[key]
        low, high = zip(*(_expected(material, e) for e in elements))
        ax.fill_between(range(len(elements)), low, high, color="0.9", lw=0, zorder=0)
        ax.axhline(1, color="0.4", lw=0.8, zorder=1)
        mark_reference(ax)
        grouped = group_col if group_col in df and df.loc[mine, group_col].notna().all() else None
        # every row stays, empty, so that a curve can be traced back to its row
        ratios = df[elements].where(mine) / pd.Series(material.values)[elements]
        plot_patterns(ax, df.assign(**ratios), dict.fromkeys(elements, 1), elements, grouped,
                      sample_style={"lw": 0.6, "alpha": 0.4},
                      log=spans_orders(ratios.to_numpy(float), 4))
        ax.set_xticklabels(elements, rotation=60, ha="right", rotation_mode="anchor")
        ax.set_ylabel(f"Measured / {'published' if material.spread else 'recommended'}")
        count = int(df.loc[mine, elements].notna().any(axis=1).sum())
        ax.set_title(f"{material.name}, {count} {'analysis' if count == 1 else 'analyses'}, {material.reference}")
        ax.grid(axis="x", lw=0.3, color="gray", alpha=0.5)
        if ax.get_yscale() == "linear":
            bottom, top = ax.get_ylim()
            ax.set_ylim(min(bottom, 0.8), max(top, 1.2))
    fig.tight_layout()
    return fig
