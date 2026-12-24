"""
Multi-element spider diagrams.
"""
from __future__ import annotations
import matplotlib.pyplot as plt
import pandas as pd

from .normalization import (
    PRIMITIVE_MANTLE_SUN1989, NMORB_SUN1989, SPIDER_ORDER_PM
)
from .patterns import plot_patterns
from .standards import SPIDER_STANDARDS, standard_of


def _spider(df: pd.DataFrame, norm_values: dict, norm_label: str,
            group_col: str, title: str, figsize: tuple) -> plt.Figure:
    available = [e for e in SPIDER_ORDER_PM if e in df.columns and e in norm_values]
    if len(available) < 3:
        raise ValueError(f"Not enough elements for spider diagram. Found: {available}")

    fig, ax = plt.subplots(figsize=figsize)
    plot_patterns(ax, df, norm_values, available, group_col,
                  sample_style={"lw": 0.6, "alpha": 0.4})
    ax.set_xticklabels(available, rotation=45, ha="right")
    ax.set_ylabel(f"Sample / {norm_label}")
    ax.set_title(title)
    ax.grid(axis="x", lw=0.3, color="gray", alpha=0.5)
    fig.tight_layout()
    return fig


def spider_normalized(df: pd.DataFrame, group_col: str = None,
                      standard: str = "CI_Palme2014", figsize=(11, 5)) -> plt.Figure:
    """Multi-element spider diagram normalized to any of `standards.SPIDER_STANDARDS`."""
    chosen = standard_of(standard, SPIDER_STANDARDS)
    return _spider(df, chosen.values, f"{chosen.name}, {chosen.reference}", group_col,
                   f"{chosen.name}-normalized Spider Diagram", figsize)


def spider_pm(df: pd.DataFrame, group_col: str = None,
              figsize=(11, 5)) -> plt.Figure:
    """Multi-element spider diagram normalized to Primitive Mantle (Sun & McDonough 1989)."""
    return _spider(df, PRIMITIVE_MANTLE_SUN1989,
                   "Primitive Mantle (Sun & McDonough 1989)",
                   group_col,
                   "Primitive Mantle-normalized Spider Diagram",
                   figsize)


def spider_morb(df: pd.DataFrame, group_col: str = None,
                figsize=(11, 5)) -> plt.Figure:
    """Multi-element spider diagram normalized to N-MORB (Sun & McDonough 1989)."""
    return _spider(df, NMORB_SUN1989,
                   "N-MORB (Sun & McDonough 1989)",
                   group_col,
                   "N-MORB-normalized Spider Diagram",
                   figsize)
