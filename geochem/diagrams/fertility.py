"""
Fertility / magma-source discrimination diagrams.

Sr/Y and (La/Yb)N are classic indicators of high-pressure (deep-crustal),
hydrous, "adakite-like" magmas associated with fertile porphyry Cu systems.
High Sr/Y and high (La/Yb)N reflect amphibole ± garnet in the residue and
suppressed plagioclase fractionation.

Thresholds drawn (whole rock): the adakite-like criteria of Richards & Kerrich
(2007), Sr/Y ≥ 20 and La/Yb ≥ 20, with Y ≤ 18 ppm and Yb ≤ 1.9 ppm. La/Yb = 20 is
the raw ratio, i.e. (La/Yb)N = 13.6 on the McDonough & Sun (1995) chondrite. They
describe a magma type; on their own they do not prove a rock is mineralized.

zircon_fertility() is for zircon analyses, with the criteria of Lu et al. (2016).

These follow the uniform  fn(df, group_col=None)  signature.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt

from ..style import log_scale, mark_reference, shared_legend
from .normalization import CHONDRITE_MCDONOUGH1995 as _CH
from .ree import eu_ratio

_ADAKITE_SRY = 20.0
_ADAKITE_LAYB_N = 20.0 / (_CH["La"] / _CH["Yb"])      # La/Yb = 20, normalized

# Zircon from fertile suites: Dy/Yb below, the three others above (Lu et al. 2016,
# SEG Special Publication 19, 329-347)
LU2016 = {"Eu/Eu*": 0.3, "10000*(Eu/Eu*)/Y": 1, "(Ce/Nd)/Y": 0.01, "Dy/Yb": 0.3}

# Zircon holds about 1 % Hf, a rock a few ppm
_ZIRCON_MIN_HF = 1000


def _is_zircon(df):
    return "Hf" in df.columns and df["Hf"].median() >= _ZIRCON_MIN_HF


def is_apatite(df) -> bool:
    """
    True for analyses of apatite: about 42 % P2O5 (or 39 % Ca), next to no SiO2; without
    these, Zr far below Y. Median Zr/Y was 0.12 at most in the apatites and 2.2 at least
    in the rocks of the published tables this was set on.
    """
    def median(*cols):
        return next((float(df[c].median()) for c in cols if c in df.columns and df[c].notna().any()), None)
    if _is_zircon(df) or (median("SiO2") or 0) > 5:
        return False
    if (p2o5 := median("P2O5")) is not None:
        return p2o5 > 30
    if (calcium := median("Ca")) is not None and "HCO3" not in df.columns:
        return calcium > 300_000
    zr, y = median("Zr"), median("Y")
    if y is None:
        return False
    return y > 150 if zr is None else zr < 0.3 * y


def _require_whole_rock(df):
    if _is_zircon(df) or is_apatite(df):
        raise ValueError("This is a whole-rock diagram, and these are analyses of a mineral")


def _rock_threshold(df, given, usual):
    """The one asked for, else the usual one of the rocks, and none for a mineral."""
    return given if given is not None else None if is_apatite(df) else usual


def _refuse_zircon(df):
    if _is_zircon(df):
        raise ValueError("This is a whole-rock diagram, and these are zircon analyses")


def _require_zircon(df):
    if not _is_zircon(df):
        raise ValueError(f"These are not zircon analyses (median Hf below {_ZIRCON_MIN_HF} ppm)")


def _require(df, cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Required columns missing: {missing}")


def _log_limits(values, *thresholds):
    """Limits holding the data and the thresholds, with room for the labels."""
    v = values[np.isfinite(values) & (values > 0)]
    v = [*v, *thresholds]
    return min(v) / 1.5, max(v) * 2.5


def _scatter_by_group(ax, df, x, y, group_col):
    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=str(cat), s=30, zorder=5)
        ax.legend(frameon=False, fontsize=8)
    else:
        ax.scatter(x, y, s=28, zorder=5, color="#0072B2", alpha=0.8)


# ── Sr/Y vs Y ────────────────────────────────────────────────────────────────────

def sr_y(df, group_col=None, threshold=None, show_threshold=True,
         figsize=(7, 6)) -> plt.Figure:
    """
    Sr/Y vs Y — adakite / porphyry-fertility discrimination.

    `threshold` draws a reference line (default 20, Richards & Kerrich 2007).
    NB: it is a *whole-rock* criterion; apatite has much lower Sr/Y, and gets no line
    unless you give your own.
    """
    _require(df, ["Sr", "Y"])
    _refuse_zircon(df)
    threshold = _rock_threshold(df, threshold, _ADAKITE_SRY)
    show_threshold = show_threshold and threshold is not None
    y_val = df["Y"]
    sry = df["Sr"] / df["Y"]

    fig, ax = plt.subplots(figsize=figsize)
    if show_threshold:
        ax.axhspan(threshold, 1e4, color="#41ab5d", alpha=0.07)
        ax.axhline(threshold, color="#41ab5d", lw=1, ls="--")
        ax.text(0.97, threshold * 1.15,
                f"Sr/Y ≥ {threshold:g} (adakite-like, whole rock)",
                transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                fontsize=8, color="#2c7a3f", style="italic")

    _scatter_by_group(ax, df, y_val, sry, group_col)
    log_scale(ax)
    ax.set_ylim(*_log_limits(sry, *([threshold] if show_threshold else [])))
    ax.set_xlabel("Y (ppm)")
    ax.set_ylabel("Sr/Y")
    ax.set_title("Sr/Y vs Y (fertility)")
    fig.tight_layout()
    return fig


# ── (La/Yb)N vs Y ────────────────────────────────────────────────────────────────

def la_yb(df, group_col=None, threshold=None, show_threshold=True,
          figsize=(7, 6)) -> plt.Figure:
    """
    (La/Yb)N vs Y — REE-fractionation fertility indicator.
    Default threshold: La/Yb = 20 before normalization (Richards & Kerrich 2007),
    a whole-rock criterion: apatite gets no line unless you give your own.
    """
    _require(df, ["La", "Yb", "Y"])
    _refuse_zircon(df)
    threshold = _rock_threshold(df, threshold, _ADAKITE_LAYB_N)
    show_threshold = show_threshold and threshold is not None
    layb_n = (df["La"] / _CH["La"]) / (df["Yb"] / _CH["Yb"])
    y_val = df["Y"]

    fig, ax = plt.subplots(figsize=figsize)
    if show_threshold:
        ax.axhspan(threshold, 1e4, color="#41ab5d", alpha=0.07)
        ax.axhline(threshold, color="#41ab5d", lw=1, ls="--")
        ax.text(0.97, threshold * 1.15,
                f"(La/Yb)$_N$ ≥ {threshold:.3g} (adakite-like, whole rock)",
                transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                fontsize=8, color="#2c7a3f", style="italic")

    _scatter_by_group(ax, df, y_val, layb_n, group_col)
    log_scale(ax)
    ax.set_ylim(*_log_limits(layb_n, *([threshold] if show_threshold else [])))
    ax.set_xlabel("Y (ppm)")
    ax.set_ylabel("(La/Yb)$_N$")
    ax.set_title("(La/Yb)$_N$ vs Y (fertility)")
    fig.tight_layout()
    return fig


# ── Sr/Y vs (La/Yb)N cross-plot ──────────────────────────────────────────────────

def fertility_crossplot(df, group_col=None, figsize=(7, 6)) -> plt.Figure:
    """
    Sr/Y vs (La/Yb)N — combined fertility cross-plot.
    Adakite-like magmas plot in the upper-right quadrant (both ratios high).
    """
    _require(df, ["Sr", "Y", "La", "Yb"])
    _require_whole_rock(df)
    sry = df["Sr"] / df["Y"]
    layb_n = (df["La"] / _CH["La"]) / (df["Yb"] / _CH["Yb"])

    fig, ax = plt.subplots(figsize=figsize)
    # adakite-like quadrant
    ax.axvspan(_ADAKITE_LAYB_N, 1e4, ymin=0, ymax=1, color="#41ab5d", alpha=0.05)
    ax.axhspan(_ADAKITE_SRY, 1e4, color="#41ab5d", alpha=0.05)
    ax.axhline(_ADAKITE_SRY, color="0.5", lw=0.8, ls="--")
    ax.axvline(_ADAKITE_LAYB_N, color="0.5", lw=0.8, ls="--")
    ax.text(0.97, 0.97, "adakite-like", transform=ax.transAxes, ha="right", va="top",
            fontsize=9, color="#2c7a3f", style="italic", fontweight="bold")

    _scatter_by_group(ax, df, layb_n, sry, group_col)
    log_scale(ax)
    ax.set_xlim(*_log_limits(layb_n, _ADAKITE_LAYB_N))
    ax.set_ylim(*_log_limits(sry, _ADAKITE_SRY))
    ax.set_xlabel("(La/Yb)$_N$")
    ax.set_ylabel("Sr/Y")
    ax.set_title("Sr/Y vs (La/Yb)$_N$ (fertility)")
    fig.tight_layout()
    return fig


# ── Zircon ───────────────────────────────────────────────────────────────────────

def zircon_fertility(df, group_col=None, figsize=(11, 5)) -> plt.Figure:
    """
    Zircon indicators of fertile (oxidized, hydrous) magmas, Lu et al. (2016):
    10⁴(Eu/Eu*)/Y vs (Ce/Nd)/Y, and Eu/Eu* vs Dy/Yb. The shaded corner meets both
    criteria of the panel. The authors rate the two europium indicators best, the
    two others as moderately useful. A fertile magma is not a deposit.
    """
    _require(df, ["Hf", "Y", "Ce", "Nd", "Sm", "Eu", "Gd", "Dy", "Yb"])
    _require_zircon(df)
    eu = eu_ratio(df)
    panels = [
        (df["Ce"] / df["Nd"] / df["Y"], "(Ce/Nd)/Y", "(Ce/Nd)/Y",
         1e4 * eu / df["Y"], "10000*(Eu/Eu*)/Y", "10$^4$ (Eu/Eu*)/Y"),
        (df["Dy"] / df["Yb"], "Dy/Yb", "Dy/Yb", eu, "Eu/Eu*", "Eu/Eu*"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=figsize)
    for ax, (x, x_key, xlabel, y, y_key, ylabel) in zip(axes, panels):
        x0, y0 = LU2016[x_key], LU2016[y_key]
        log_scale(ax)
        ax.set_xlim(*_log_limits(x, x0)); ax.set_ylim(*_log_limits(y, y0))
        ax.axvline(x0, color="0.5", lw=0.8, ls="--")
        ax.axhline(y0, color="0.5", lw=0.8, ls="--")
        left, right = (ax.get_xlim()[0], x0) if x_key == "Dy/Yb" else (x0, ax.get_xlim()[1])
        top = ax.get_ylim()[1]
        ax.add_patch(plt.Rectangle((left, y0), right - left, top - y0,
                                   color="#41ab5d", alpha=0.08, lw=0))
        ax.text(*((0.03, 0.97) if x_key == "Dy/Yb" else (0.97, 0.97)), "fertile magmas",
                transform=ax.transAxes, ha="left" if x_key == "Dy/Yb" else "right",
                va="top", fontsize=9, color="#2c7a3f", style="italic")
        _scatter_by_group(ax, df, x, y, group_col)
        if ax.get_legend():
            ax.get_legend().remove()
        ax.set_xlabel(xlabel); ax.set_ylabel(ylabel)
    fig.suptitle("Zircon fertility (Lu et al. 2016)")
    fig.tight_layout()
    shared_legend(fig)
    return fig
