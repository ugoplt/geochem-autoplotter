"""
Total iron, whichever way the laboratory reports it.

FeO = 0.8998 × Fe2O3 (molar masses 71.844 and 159.687 g/mol).
"""
from __future__ import annotations

import pandas as pd

FEO_PER_FE2O3 = 0.8998


def _first_available(df: pd.DataFrame, candidates) -> pd.Series | None:
    """Row by row, the first candidate that has a value."""
    out = None
    for s in candidates:
        if s is not None:
            out = s if out is None else out.combine_first(s)
    return out


def _separate(df: pd.DataFrame, fe2o3_factor: float) -> pd.Series | None:
    """Fe2O3 + FeO reported side by side (or only one of the two)."""
    parts = {}
    if "Fe2O3" in df.columns:
        parts["Fe2O3"] = df["Fe2O3"] * fe2o3_factor
    if "FeO" in df.columns:
        parts["FeO"] = df["FeO"]
    return pd.DataFrame(parts).sum(axis=1, min_count=1) if parts else None


def total_feo(df: pd.DataFrame) -> pd.Series | None:
    """
    Total iron as FeO (wt%), or None without any iron column.

    A reported total (FeOT, Fe2O3T) wins over FeO and Fe2O3 measured separately,
    so that ferrous iron is never counted twice. Fe2O3 or FeO alone is taken as
    the total, which is what XRF and microprobe tables mean by it.
    """
    return _first_available(df, [
        df["FeOT"] if "FeOT" in df.columns else None,
        df["Fe2O3T"] * FEO_PER_FE2O3 if "Fe2O3T" in df.columns else None,
        _separate(df, FEO_PER_FE2O3),
    ])


def total_fe2o3(df: pd.DataFrame) -> pd.Series | None:
    """Total iron as Fe2O3 (wt%), or None without any iron column."""
    feo = total_feo(df)
    return None if feo is None else feo / FEO_PER_FE2O3


def iron_in_sum(df: pd.DataFrame) -> pd.Series | None:
    """Iron as reported, counted once, for the sum of the oxides."""
    return _first_available(df, [
        df["Fe2O3T"] if "Fe2O3T" in df.columns else None,
        df["FeOT"] if "FeOT" in df.columns else None,
        _separate(df, 1.0),
    ])
