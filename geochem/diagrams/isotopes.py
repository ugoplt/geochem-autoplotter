"""
Isotope diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from ..initial import CHUR_143ND_144ND, initial_ratios
from ..style import mark_reference


def _req(df, *cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Required columns missing: {missing}")


BULK_EARTH_87SR_86SR = 0.7045    # DePaolo & Wasserburg (1976)

# Northern Hemisphere Reference Line (Hart 1984): slope and intercept vs 206Pb/204Pb
NHRL = {"207Pb/204Pb": (0.1084, 13.491), "208Pb/204Pb": (1.209, 15.627)}


def sr_nd(df: pd.DataFrame, group_col: str = None,
          show_reference: bool = True, figsize=(8, 6), age=None, initial=()) -> plt.Figure:
    """
    Sr-Nd isotope diagram (⁸⁷Sr/⁸⁶Sr vs ¹⁴³Nd/¹⁴⁴Nd or εNd).

    age     : draws the initial ratios, at this age in Ma or at the age of each sample
              ("Age", or any column). None: the ratios as given.
    initial : columns that already are initial (RecognizedDataset.initial)
    """
    if age is not None:
        df = initial_ratios(df, age, initial)
        if not df[["87Sr/86Sr", "eNd"]].notna().all(axis=1).any():
            raise ValueError("No sample has all the values and the age that initial ratios need")
    has_sr  = "87Sr/86Sr" in df.columns
    has_nd  = "143Nd/144Nd" in df.columns
    has_end = "eNd" in df.columns

    if not has_sr:
        raise ValueError("87Sr/86Sr column required")
    if not has_nd and not has_end:
        raise ValueError("143Nd/144Nd or eNd required")

    fig, ax = plt.subplots(figsize=figsize)

    y_col  = "eNd" if has_end else "143Nd/144Nd"
    ylabel = "εNd(t)" if age is not None else "εNd" if has_end else "$^{143}$Nd/$^{144}$Nd"

    if show_reference:
        ax.axhline(0 if has_end else CHUR_143ND_144ND, color="0.5", lw=0.8, ls="--")
        ax.annotate("CHUR", (0.99, 0 if has_end else CHUR_143ND_144ND),
                    xycoords=ax.get_yaxis_transform(), textcoords="offset points",
                    xytext=(0, 3), ha="right", fontsize=8, color="0.4")
        if age is None:                          # a present-day value
            ax.axvline(BULK_EARTH_87SR_86SR, color="0.5", lw=0.8, ls="--")
            ax.annotate("Bulk Earth", (BULK_EARTH_87SR_86SR, 0.99),
                        xycoords=ax.get_xaxis_transform(), textcoords="offset points",
                        xytext=(3, 0), va="top", fontsize=8, color="0.4")

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(grp["87Sr/86Sr"], grp[y_col], label=cat, s=40, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(df["87Sr/86Sr"], df[y_col], s=40, zorder=5, color="#0072B2")

    ax.set_xlabel("$^{87}$Sr/$^{86}$Sr" if age is None else "($^{87}$Sr/$^{86}$Sr)$_i$")
    ax.set_ylabel(ylabel)
    ax.set_title("Sr–Nd Isotopic Diagram" if age is None else "Sr–Nd Isotopic Diagram, initial ratios"
                 + ("" if isinstance(age, str) else f" at {age:g} Ma"))
    fig.tight_layout()
    return fig


def pb_pb(df: pd.DataFrame, group_col: str = None,
          figsize=(8, 5)) -> plt.Figure:
    """Pb–Pb isotope diagrams: ²⁰⁶Pb/²⁰⁴Pb vs ²⁰⁷Pb/²⁰⁴Pb and vs ²⁰⁸Pb/²⁰⁴Pb."""
    _req(df, "206Pb/204Pb", "207Pb/204Pb")
    has_208 = "208Pb/204Pb" in df.columns

    ncols = 2 if has_208 else 1
    fig, axes = plt.subplots(1, ncols, figsize=figsize)
    if ncols == 1:
        axes = [axes]

    def _pb_scatter(ax, x_col, y_col, xlabel, ylabel):
        x = np.array([df[x_col].min(), df[x_col].max()])
        slope, intercept = NHRL[y_col]
        ax.plot(x, slope * x + intercept, "k--", lw=0.8)
        ax.annotate("NHRL", (x.mean(), slope * x.mean() + intercept),
                    textcoords="offset points", xytext=(6, -4), va="top",
                    fontsize=8, color="0.4")
        mark_reference(ax)
        if group_col and group_col in df.columns:
            for cat, grp in df.groupby(group_col):
                ax.scatter(grp[x_col], grp[y_col], label=cat, s=35, zorder=5)
            ax.legend(frameon=False)
        else:
            ax.scatter(df[x_col], df[y_col], s=35, zorder=5, color="#0072B2")
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)

    _pb_scatter(axes[0], "206Pb/204Pb", "207Pb/204Pb",
                "$^{206}$Pb/$^{204}$Pb", "$^{207}$Pb/$^{204}$Pb")
    axes[0].set_title("$^{207}$Pb/$^{204}$Pb vs $^{206}$Pb/$^{204}$Pb")

    if has_208:
        _pb_scatter(axes[1], "206Pb/204Pb", "208Pb/204Pb",
                    "$^{206}$Pb/$^{204}$Pb", "$^{208}$Pb/$^{204}$Pb")
        axes[1].set_title("$^{208}$Pb/$^{204}$Pb vs $^{206}$Pb/$^{204}$Pb")

    fig.suptitle("Pb–Pb Isotopic Diagrams")
    fig.tight_layout()
    return fig


def sr_nd_mantle_array(df: pd.DataFrame, group_col: str = None,
                       figsize=(8, 6)) -> plt.Figure:
    """Same figure as sr_nd(); kept so that existing scripts go on working."""
    return sr_nd(df, group_col=group_col, figsize=figsize)
