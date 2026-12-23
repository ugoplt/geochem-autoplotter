"""
Zircon as a record of the magma: temperature and oxidation state.

Temperature: Ferry & Watson (2007), Contributions to Mineralogy and Petrology 154,
429-437. Oxygen fugacity: Loucks et al. (2020), Journal of Petrology 61, egaa034.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from .fertility import _require, _require_zircon, _scatter_by_group

# Decay constants of 238U and 235U (per Ma), Jaffey et al. (1971), and the mass
# fraction of 235U today (238U/235U = 137.818, Hiess et al. 2012)
_L238, _L235, _F235 = 1.55125e-4, 9.8485e-4, 0.0071136

# Oxybarometer: standard error and calibrated range, in log units (Loucks et al. 2020)
FMQ_ERROR = 0.6
FMQ_RANGE = (-4.9, 2.9)

# Hotter than any granitic melt: Ti from an inclusion or a crack
_MAX_TEMP = 1100


def ti_in_zircon(ti: pd.Series, a_sio2: float = 1.0, a_tio2: float = 0.7) -> pd.Series:
    """
    Crystallization temperature (°C) from Ti in zircon (ppm). a_tio2 is about 0.6-0.7
    in most granitic melts without rutile, and 1 with rutile.
    """
    log_ti = np.log10(ti.where(ti > 0))
    return 4800 / (5.711 - log_ti - np.log10(a_sio2) + np.log10(a_tio2)) - 273.15


def initial_uranium(u: pd.Series, age: pd.Series) -> pd.Series:
    """U (ppm) when the zircon crystallized. Unchanged where the age (Ma) is unknown."""
    t = age.fillna(0).clip(lower=0)
    return u * ((1 - _F235) * np.exp(_L238 * t) + _F235 * np.exp(_L235 * t))


def delta_fmq(df: pd.DataFrame) -> pd.Series:
    """
    Oxygen fugacity of the magma, in log units from the FMQ buffer:
    3.998 log10[Ce / √(Ui × Ti)] + 2.284. Ui is corrected for decay when there is an
    "Age" column. Calibrated on igneous zircon only, over FMQ_RANGE.
    """
    u = initial_uranium(df["U"], df["Age"]) if "Age" in df.columns else df["U"]
    ratio = df["Ce"] / np.sqrt((u * df["Ti"]).where(lambda x: x > 0))
    return 3.998 * np.log10(ratio.where(ratio > 0)) + 2.284


def zircon_redox(df, group_col=None, a_sio2=1.0, a_tio2=0.7, figsize=(7.5, 6)) -> plt.Figure:
    """
    ΔFMQ (Loucks et al. 2020) vs Ti-in-zircon temperature (Ferry & Watson 2007).

    Read it by population, not grain by grain: the oxybarometer has a standard error
    of 0.6 log unit, and direct measurements of U valence find it less accurate than
    that on some zircons. Inclusions (Ti, LREE) shift both axes: remove them first.
    Grey bands: outside the calibration.
    """
    _require(df, ["Hf", "Ce", "U", "Ti"])
    _require_zircon(df)
    fmq, temp = delta_fmq(df), ti_in_zircon(df["Ti"], a_sio2, a_tio2)
    if not (fmq.notna() & temp.notna()).any():
        raise ValueError("No zircon analysis with Ce, U and Ti above zero")
    fig, ax = plt.subplots(figsize=figsize)
    ax.axhline(0, color="0.5", lw=0.8, ls="--", gid="reference")
    ax.annotate("FMQ", (0.99, 0), xycoords=("axes fraction", "data"), xytext=(0, 3),
                textcoords="offset points", ha="right", fontsize=8, color="0.4")
    _scatter_by_group(ax, df, temp, fmq, group_col)
    y0, y1 = ax.get_ylim()
    for low, high in ((min(y0, FMQ_RANGE[0]) - 1, FMQ_RANGE[0]), (FMQ_RANGE[1], max(y1, FMQ_RANGE[1]) + 1)):
        ax.axhspan(low, high, color="0.5", alpha=0.12, lw=0, gid="reference")
    ax.set_ylim(y0, y1)
    n_hot = int((temp > _MAX_TEMP).sum())
    if n_hot and n_hot < len(df):
        ax.set_xlim(right=min(_MAX_TEMP, temp[temp <= _MAX_TEMP].max() + 60))
        ax.text(0.99, 0.02, f"{n_hot} {'analysis' if n_hot == 1 else 'analyses'} above {_MAX_TEMP} °C",
                transform=ax.transAxes, ha="right", fontsize=8, color="0.4")
    # the standard error, to scale, in a corner
    y_bar = y0 + 0.08 * (y1 - y0) + FMQ_ERROR
    bar = ax.errorbar([0.97], [y_bar], yerr=FMQ_ERROR, color="0.4", capsize=3, lw=1,
                      transform=ax.get_yaxis_transform())
    for artist in bar.get_children():
        artist.set_gid("reference")
    ax.annotate("±1 s.e.", (0.955, y_bar), xycoords=("axes fraction", "data"),
                ha="right", va="center", fontsize=8, color="0.4")
    ax.set_xlabel(f"Ti-in-zircon temperature (°C), aTiO$_2$ = {a_tio2:g}, aSiO$_2$ = {a_sio2:g}")
    ax.set_ylabel("ΔFMQ (log units)")
    ax.set_title("Zircon oxybarometry (Loucks et al. 2020)")
    fig.tight_layout()
    return fig
