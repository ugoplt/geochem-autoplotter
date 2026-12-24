"""
Data quality filtering — detect and remove "weird" values.

Three independent checks (each optional):
  1. Impossible values   — physically out-of-range (negative conc., oxide >100%…)
  2. Oxide closure       — major-element total far from 100 wt%
  3. Statistical outliers— robust per-element (MAD or IQR), optionally per group

Removal granularity:
  - action="nan"  → set the offending CELL to NaN (keeps the rest of the row)
  - action="drop" → drop the whole sample ROW

Usage:
    clean_df, report = quality.clean(df, remove_impossible=True,
                                     outlier_method="mad", outlier_threshold=3.5)
    print(report.summary())
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import pandas as pd

from .iron import iron_in_sum


# Physically plausible ranges. Oxides in wt%, isotopes as ratios, traces ppm.
# Upper bounds are generous; statistical outlier detection catches the rest.
PLAUSIBLE_RANGES: dict[str, tuple[float, float]] = {
    # major oxides (wt%)
    "SiO2": (0, 100), "TiO2": (0, 15), "Al2O3": (0, 60), "Fe2O3": (0, 50),
    "FeO": (0, 50), "Fe2O3T": (0, 50), "FeOT": (0, 50), "MnO": (0, 5), "MgO": (0, 55), "CaO": (0, 60),
    "Na2O": (0, 20), "K2O": (0, 20), "P2O5": (0, 8), "Cr2O3": (0, 10),
    "NiO": (0, 5), "LOI": (-5, 35), "Total": (0, 110),
    # isotope ratios. An old granite rich in Rb goes far above 0.76
    "87Sr/86Sr": (0.690, 5), "143Nd/144Nd": (0.5100, 0.5150),
    "206Pb/204Pb": (10, 30), "207Pb/204Pb": (10, 20), "208Pb/204Pb": (30, 50),
    "eNd": (-50, 20), "eSr": (-50, 200),
}

# Iron is added separately: see iron_in_sum()
MAJOR_OXIDES_FOR_TOTAL = ["SiO2","TiO2","Al2O3","MnO","MgO",
                          "CaO","Na2O","K2O","P2O5","Cr2O3","NiO","LOI"]

# Trace/REE elements: only physical constraint is non-negativity.
_NONNEG_DEFAULT_MIN = 0.0


@dataclass
class QualityReport:
    n_rows_in: int = 0
    n_rows_out: int = 0
    n_rows_dropped: int = 0
    n_cells_nulled: int = 0
    flags: list[dict] = field(default_factory=list)   # {row, column, value, reason}
    action: str = "nan"
    kept: list = field(default_factory=list)          # rows of the given table still there, in order

    def by_reason(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for f in self.flags:
            out[f["reason"]] = out.get(f["reason"], 0) + 1
        return out

    def by_column(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for f in self.flags:
            out[f["column"]] = out.get(f["column"], 0) + 1
        return out

    def as_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.flags, columns=["row", "column", "value", "reason"])

    def summary(self) -> str:
        lines = ["=== Quality filtering report ==="]
        lines.append(f"Rows: {self.n_rows_in} → {self.n_rows_out} "
                     f"({self.n_rows_dropped} dropped)")
        if self.action == "nan":
            lines.append(f"Cells set to NaN: {self.n_cells_nulled}")
        if self.flags:
            lines.append("By reason:")
            for r, n in sorted(self.by_reason().items(), key=lambda x: -x[1]):
                lines.append(f"  {r:22s} {n}")
            lines.append("By column:")
            for c, n in sorted(self.by_column().items(), key=lambda x: -x[1]):
                lines.append(f"  {c:22s} {n}")
        else:
            lines.append("No anomalous values found.")
        return "\n".join(lines)


def _numeric_cols(df: pd.DataFrame) -> list[str]:
    text_meta = {"Sample", "Rock_type"}
    return [c for c in df.columns
            if c not in text_meta and pd.api.types.is_numeric_dtype(df[c])]


def _flag_impossible(df, cols, flags):
    for col in cols:
        lo, hi = PLAUSIBLE_RANGES.get(col, (_NONNEG_DEFAULT_MIN, np.inf))
        s = df[col]
        mask = s.notna() & ((s < lo) | (s > hi))
        for idx in df.index[mask]:
            flags.append({"row": idx, "column": col, "value": df.at[idx, col],
                          "reason": "impossible value"})
        yield col, mask


def _flag_total(df, total_range, flags):
    have = [c for c in MAJOR_OXIDES_FOR_TOTAL if c in df.columns]
    if len(have) < 4:                       # not really a major-element analysis
        return pd.Series(False, index=df.index)
    total = df[have].sum(axis=1, min_count=1)
    iron = iron_in_sum(df)
    if iron is not None:
        total = total.add(iron, fill_value=0)
    lo, hi = total_range
    mask = total.notna() & ((total < lo) | (total > hi))
    for idx in df.index[mask]:
        flags.append({"row": idx, "column": "Σmajors",
                      "value": round(float(total[idx]), 2),
                      "reason": f"oxide total outside {lo}-{hi}%"})
    return mask


def _outlier_mask_series(s: pd.Series, method: str, thr: float) -> pd.Series:
    v = s.dropna()
    if len(v) < 4:
        return pd.Series(False, index=s.index)
    if method == "mad":
        med = v.median()
        mad = (v - med).abs().median()
        if mad == 0:
            return pd.Series(False, index=s.index)
        z = 0.6745 * (s - med) / mad        # robust z-score
        return z.abs() > thr
    elif method == "iqr":
        q1, q3 = v.quantile(0.25), v.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            return pd.Series(False, index=s.index)
        lo, hi = q1 - thr * iqr, q3 + thr * iqr
        return (s < lo) | (s > hi)
    return pd.Series(False, index=s.index)


def _flag_outliers(df, cols, method, thr, by, flags):
    groups = [(None, df.index)]
    if by and by in df.columns:
        groups = [(g, idx) for g, idx in df.groupby(by).groups.items()]
    for col in cols:
        full = pd.Series(False, index=df.index)
        for _, idx in groups:
            sub = df.loc[idx, col]
            m = _outlier_mask_series(sub, method, thr)
            full.loc[idx] = m.reindex(idx, fill_value=False)
        full &= df[col].notna()
        for idx in df.index[full]:
            flags.append({"row": idx, "column": col, "value": df.at[idx, col],
                          "reason": f"{method.upper()} outlier"})
        yield col, full


def clean(df: pd.DataFrame, *,
          remove_impossible: bool = True,
          check_totals: bool = False,
          total_range: tuple[float, float] = (95, 105),
          outlier_method: str | None = None,      # None | "mad" | "iqr"
          outlier_threshold: float = 3.5,
          outlier_by: str | None = None,
          action: str = "nan") -> tuple[pd.DataFrame, QualityReport]:
    """
    Return (cleaned_df, report).

    action="nan"  → offending cells become NaN (row kept)
    action="drop" → any row with an offending value is dropped
                    (total-closure failures always drop the row)
    """
    out = df.copy()
    rep = QualityReport(n_rows_in=len(df), action=action)
    cols = _numeric_cols(out)

    # mask of cells to null, and set of rows to drop
    cell_mask = pd.DataFrame(False, index=out.index, columns=cols)
    drop_rows = pd.Series(False, index=out.index)

    if remove_impossible:
        for col, m in _flag_impossible(out, cols, rep.flags):
            cell_mask[col] = cell_mask[col] | m

    if outlier_method:
        for col, m in _flag_outliers(out, cols, outlier_method,
                                     outlier_threshold, outlier_by, rep.flags):
            cell_mask[col] = cell_mask[col] | m

    if check_totals:
        tmask = _flag_total(out, total_range, rep.flags)
        drop_rows = drop_rows | tmask          # closure failure → drop the sample

    if action == "drop":
        drop_rows = drop_rows | cell_mask.any(axis=1)
        kept = ~drop_rows
        out = out.loc[kept]
        rep.n_rows_dropped = int(drop_rows.sum())
    else:  # nan
        for col in cols:
            out.loc[cell_mask[col], col] = np.nan
            rep.n_cells_nulled += int(cell_mask[col].sum())
        if drop_rows.any():                    # totals always drop
            out = out.loc[~drop_rows]
            rep.n_rows_dropped = int(drop_rows.sum())

    rep.kept = list(out.index)
    if len(rep.kept) < len(df):
        out = out.reset_index(drop=True)
    rep.n_rows_out = len(out)
    return out, rep
