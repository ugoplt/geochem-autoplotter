"""
Rb-Sr and Sm-Nd isochrons: age and initial ratio of rocks or minerals formed together.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .initial import LAMBDA_147SM, LAMBDA_87RB, ND, RB_SR, SM_ND, SR, epsilon_nd, rb_sr, sm_nd
from .recognizer import CORRELATION, ERROR, MEASURED

# parent/daughter ratio, daughter ratio, decay constant, 87Rb/86Sr or 147Sm/144Nd from the concentrations
SYSTEMS = {
    "Rb-Sr": (RB_SR, SR, LAMBDA_87RB, ("Rb", "Sr"), lambda df, y: rb_sr(df["Rb"], df["Sr"], y)),
    "Sm-Nd": (SM_ND, ND, LAMBDA_147SM, ("Sm", "Nd"), lambda df, y: sm_nd(df["Sm"], df["Nd"])),
}


@dataclass
class Line:
    slope: float
    intercept: float
    slope_se: float
    intercept_se: float
    mswd: float
    df: int             # degrees of freedom


@dataclass
class Isochron:
    n: int
    age: float          # Ma, NaN when the slope is negative
    age_error: float    # half of the 95 % interval, like initial_error
    initial: float
    initial_error: float
    mswd: float
    scattered: bool     # the points leave the line by more than their errors
    epsilon: float | None
    line: Line


def york(x, sx, y, sy, r=0.0) -> Line:
    """
    Straight line through points with errors on both axes: York et al. (2004),
    doi:10.1119/1.1632486. sx, sy: errors at 1σ; r: their correlation.
    """
    x, sx, y, sy, r = np.broadcast_arrays(*(np.asarray(v, float) for v in (x, sx, y, sy, r)))
    slope = np.polyfit(x, y, 1)[0]
    for _ in range(100):
        # eq. 13: the weights depend on the slope, hence the loop
        weight = 1 / (sy ** 2 + (slope * sx) ** 2 - 2 * slope * r * sx * sy)
        x_mean, y_mean = np.average(x, weights=weight), np.average(y, weights=weight)
        u, v = x - x_mean, y - y_mean
        beta = weight * (u * sy ** 2 + slope * v * sx ** 2 - (slope * u + v) * r * sx * sy)
        before, slope = slope, np.sum(weight * beta * v) / np.sum(weight * beta * u)
        if np.isclose(slope, before, rtol=1e-12, atol=0):
            break
    intercept = y_mean - slope * x_mean
    adjusted = x_mean + beta
    center = np.average(adjusted, weights=weight)
    slope_se = np.sum(weight * (adjusted - center) ** 2) ** -0.5
    intercept_se = (1 / weight.sum() + (center * slope_se) ** 2) ** 0.5
    free = len(x) - 2
    mswd = np.sum(weight * (y - slope * x - intercept) ** 2) / free if free else np.nan
    return Line(slope, intercept, slope_se, intercept_se, mswd, free)


def isochron_data(df: pd.DataFrame, system: str, initial=(), x_error=1.0, y_error=0.003) -> pd.DataFrame:
    """
    The points of an isochron: x, y, their errors at 1σ and correlation (sx, sy, r), and
    whether the table gives both errors. Same rows as df.

    x_error, y_error : in % at 2σ, where the table gives none
    initial          : columns that are already initial (RecognizedDataset.initial)
    """
    parent, daughter, _, elements, from_elements = SYSTEMS[system]
    measured = daughter + MEASURED
    if measured not in df:
        if daughter not in df or daughter in initial:
            raise ValueError(f"The measured {daughter} is required")
        measured = daughter
    y = df[measured]
    x = df[parent] if parent in df else pd.Series(np.nan, index=df.index)
    if set(elements) <= set(df):
        x = x.fillna(from_elements(df, y))
    elif parent not in df:
        raise ValueError(f"{parent}, or {' and '.join(elements)}, is required")

    def error(ratio, values, assumed):
        given = df[ratio + ERROR] if ratio + ERROR in df else pd.Series(np.nan, index=df.index)
        given = given.where(given > 0)
        return given.fillna(values.abs() * assumed / 100) / 2, given.notna()

    (sx, x_given), (sy, y_given) = error(parent, x, x_error), error(daughter, y, y_error)
    r = df[daughter + CORRELATION] if daughter + CORRELATION in df else pd.Series(0.0, index=df.index)
    return pd.DataFrame({"x": x, "sx": sx, "y": y, "sy": sy, "r": r.where(r.abs() < 1, 0.0),
                         "given": x_given & y_given})


def usable_points(data: pd.DataFrame) -> pd.DataFrame | None:
    """The complete points, or None when they cannot make an isochron."""
    # x = 0, a mineral without Rb: its assumed error is 0, and the line has to pass by it
    points = data[(data["sx"] >= 0) & (data["sy"] > 0) & data[["x", "y"]].notna().all(axis=1)]
    return points if len(points) >= 3 and np.ptp(points["x"]) > 0 else None


def fit_isochron(data: pd.DataFrame, system: str) -> Isochron | None:
    """
    Age and initial ratio of the points of isochron_data(), or None with fewer than 3 of them.

    When the points scatter more than their errors allow (χ² test at 5 %), the intervals are
    widened by √MSWD. The error of the decay constant is not included.
    """
    from scipy.stats import chi2, norm, t        # 10 MB that a browser only loads for this

    points = usable_points(data)
    if points is None:
        return None
    line = york(*(points[c] for c in ("x", "sx", "y", "sy", "r")))
    scattered = bool(chi2.sf(line.mswd * line.df, line.df) < 0.05)
    width = t.ppf(0.975, line.df) * line.mswd ** 0.5 if scattered else norm.ppf(0.975)
    decay = SYSTEMS[system][2] * 1e6
    age = np.log1p(line.slope) / decay if line.slope > 0 else np.nan
    return Isochron(
        n=len(points), age=age, age_error=width * line.slope_se / (1 + line.slope) / decay,
        initial=line.intercept, initial_error=width * line.intercept_se,
        mswd=line.mswd, scattered=scattered, line=line,
        epsilon=epsilon_nd(line.intercept, age) if system == "Sm-Nd" and age == age else None)
