"""
Isotope diagrams.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

from ..initial import CHUR_143ND_144ND, initial_ratios
from ..isochron import SYSTEMS, fit_isochron, isochron_data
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


_MAX_RESULTS = 10     # isochrons written on a figure


def _with_error(value, error) -> str:
    """'45.3 ± 3.5': the error with two digits, the value as precise."""
    digits = max(1 - int(np.floor(np.log10(error))), 0) if error > 0 else 5
    return f"{value:.{digits}f} ± {error:.{digits}f}"


def _describe(found, daughter, name=None) -> str:
    age = "no age, negative slope" if np.isnan(found.age) else _with_error(found.age, found.age_error) + " Ma"
    if found.age > 4567:
        age += ", older than the Earth"
    scatter = ("MSWD < 0.01" if found.mswd < 0.01 else
               f"MSWD = {found.mswd:.2g}" if found.mswd < 100 else f"MSWD = {found.mswd:.0f}")
    scatter += " (excess scatter)" if found.scattered else ""
    if name is not None:
        return f"{name}: {age}, {scatter}, n = {found.n}"
    lines = [f"Age = {age}" if not np.isnan(found.age) else age.capitalize(),
             f"({daughter})$_i$ = {_with_error(found.initial, found.initial_error)}"]
    if found.epsilon is not None:
        lines.append(f"εNd(t) = {found.epsilon:.1f}")
    return "\n".join([*lines, f"{scatter}, n = {found.n}"])


def _isochron(df, system, group_col, by_group, x_error, y_error, initial, figsize):
    parent, daughter = ("$^{87}$Rb/$^{86}$Sr", "$^{87}$Sr/$^{86}$Sr") if system == "Rb-Sr" else \
                       ("$^{147}$Sm/$^{144}$Nd", "$^{143}$Nd/$^{144}$Nd")
    data = isochron_data(df, system, initial, x_error, y_error)
    data.loc[data[["x", "y"]].isna().any(axis=1), ["x", "y"]] = np.nan
    grouped = bool(group_col) and group_col in df.columns
    if grouped:                      # a sample without a group is not drawn: it must not count either
        data = data[df[group_col].notna()]
    groups = list(data.groupby(df[group_col])) if grouped else [(None, data)]
    fits = [(name, fit_isochron(points, system)) for name, points in (groups if by_group else [(None, data)])]
    fits = [(name, found) for name, found in fits if found]
    if not fits:
        raise ValueError("Need at least 3 samples for an isochron, with different "
                         + SYSTEMS[system][0] + (" in a group" if by_group and grouped else ""))

    fig, ax = plt.subplots(figsize=figsize)
    ax.errorbar(data["x"], data["y"], xerr=2 * data["sx"], yerr=2 * data["sy"],
                fmt="none", ecolor="0.65", elinewidth=0.8, zorder=2)
    mark_reference(ax)
    colors = {}
    for name, points in groups:
        style = {"label": name} if grouped else {"color": "#0072B2"}
        dots = ax.scatter(points["x"], points["y"], s=40, zorder=5, **style)
        colors[name] = dots.get_facecolor()[0]
    for name, found in fits:
        x = np.array([0, data["x"].max() if name is None else dict(groups)[name]["x"].max()])
        line, = ax.plot(x, found.line.intercept + found.line.slope * x, lw=1.2, zorder=3,
                        color="black" if name is None else colors[name])
        line.set_gid("reference" if name is None else f"group:{name}")
    results = [_describe(found, daughter, name) for name, found in fits[:_MAX_RESULTS]]
    if len(fits) > _MAX_RESULTS:
        results.append(f"and {len(fits) - _MAX_RESULTS} more")
    text = "\n".join(results)
    ax.text(0.02, 0.98, text, transform=ax.transAxes, va="top", fontsize=9, zorder=6,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1.5})
    # around the points, not their error bars, with room for the text above
    starts = [found.line.intercept for _, found in fits]
    low, high = min(data["y"].min(), *starts), max(data["y"].max(), *starts)
    high = max(high, low + 1e-4)
    share = 0.06 + 0.032 * (text.count("\n") + 1)
    ax.set(xlim=(0, 1.06 * data["x"].max()),
           ylim=(low - 0.05 * (high - low), low + (high - low) / (1 - share)))
    if grouped:
        ax.legend(frameon=False)
    ax.set_xlabel(parent)
    ax.set_ylabel(daughter)
    ax.set_title(f"{system.replace('-', '–')} Isochron" + ("s" if len(fits) > 1 else ""))
    fig.tight_layout()
    return fig


def rb_sr_isochron(df: pd.DataFrame, group_col: str = None, by_group: bool = False,
                   x_error: float = 1.0, y_error: float = 0.003, initial=(),
                   figsize=(8, 6)) -> plt.Figure:
    """
    Rb-Sr isochron: age, initial ⁸⁷Sr/⁸⁶Sr and MSWD, with 95 % intervals.

    by_group : one line per group of group_col, instead of one for all the samples
    x_error, y_error : errors in % at 2σ, for the samples whose table gives none
    initial  : columns that already are initial (RecognizedDataset.initial)
    """
    return _isochron(df, "Rb-Sr", group_col, by_group, x_error, y_error, initial, figsize)


def sm_nd_isochron(df: pd.DataFrame, group_col: str = None, by_group: bool = False,
                   x_error: float = 1.0, y_error: float = 0.003, initial=(),
                   figsize=(8, 6)) -> plt.Figure:
    """Sm-Nd isochron, with εNd(t). Same arguments as rb_sr_isochron()."""
    return _isochron(df, "Sm-Nd", group_col, by_group, x_error, y_error, initial, figsize)


def sr_nd_mantle_array(df: pd.DataFrame, group_col: str = None,
                       figsize=(8, 6)) -> plt.Figure:
    """Same figure as sr_nd(); kept so that existing scripts go on working."""
    return sr_nd(df, group_col=group_col, figsize=figsize)
