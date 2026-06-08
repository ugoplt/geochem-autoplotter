"""
Column recognizer: reads any spreadsheet and classifies columns.
"""
from __future__ import annotations

import io
import numpy as np
import pandas as pd
from pathlib import Path
from dataclasses import dataclass, field

from .aliases import recognize_dataframe, ALIASES, recognize

# Which canonical names belong to which geochemical group
MAJOR_OXIDES = {"SiO2","TiO2","Al2O3","Fe2O3","FeO","MnO","MgO","CaO","Na2O","K2O","P2O5","Cr2O3","NiO","LOI","Total"}
REE = {"La","Ce","Pr","Nd","Sm","Eu","Gd","Tb","Dy","Ho","Er","Tm","Yb","Lu"}
TRACES = set(ALIASES.keys()) - MAJOR_OXIDES - REE - {"87Sr/86Sr","143Nd/144Nd","206Pb/204Pb","207Pb/204Pb","208Pb/204Pb","eNd","eSr","Sample","Latitude","Longitude","Altitude","Rock_type","Age"}
ISOTOPES = {"87Sr/86Sr","143Nd/144Nd","206Pb/204Pb","207Pb/204Pb","208Pb/204Pb","eNd","eSr"}
METADATA = {"Sample","Latitude","Longitude","Altitude","Rock_type","Age"}


@dataclass
class ColumnInfo:
    raw_name: str
    canonical: str | None
    group: str  # "major", "ree", "trace", "isotope", "metadata", "unknown"
    unit: str   # "wt%", "ppm", "ppb", "ratio", ""


@dataclass
class RecognizedDataset:
    df: pd.DataFrame
    columns: list[ColumnInfo] = field(default_factory=list)

    @property
    def majors(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "major"]

    @property
    def ree_cols(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "ree"]

    @property
    def traces(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "trace"]

    @property
    def isotopes(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "isotope"]

    @property
    def metadata(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "metadata"]

    @property
    def unknown(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "unknown"]

    def canonical_df(self) -> pd.DataFrame:
        """
        Return analytic DataFrame with canonical column names.

        - drops unrecognized columns
        - when several headers map to the same element, keeps the column with
          the MOST data (e.g. a sparse summary 'La' vs the full 'La139_ppm_mean')
        - coerces numeric columns, handling detection-limit markers
          ("<0.5"→0.25, "b.d.l."/"n.d."/"-"→NaN) and decimal commas
        """
        from collections import OrderedDict
        text_meta = {"Sample", "Rock_type"}

        # group the raw columns that share a canonical name (preserve order)
        canon_to_raws: "OrderedDict[str, list[str]]" = OrderedDict()
        for c in self.columns:
            if c.canonical:
                canon_to_raws.setdefault(c.canonical, []).append(c.raw_name)

        data = {}
        for canon, raws in canon_to_raws.items():
            best_series, best_count = None, -1
            for r in raws:
                s = self.df[r]
                if canon not in text_meta:
                    s = _coerce_numeric(s)
                cnt = int(s.notna().sum())
                if cnt > best_count:            # keep the most-populated candidate
                    best_series, best_count = s, cnt
            data[canon] = best_series.reset_index(drop=True)

        out = pd.DataFrame(data)

        # drop rows with no analytic data at all (stray units row, blank rows)
        numeric_cols = [c for c in out.columns if c not in text_meta]
        if numeric_cols:
            out = out.dropna(axis=0, how="all", subset=numeric_cols).reset_index(drop=True)
        return out

    def summary(self) -> str:
        lines = ["=== Column recognition summary ==="]
        for group in ("major", "ree", "trace", "isotope", "metadata", "unknown"):
            cols = [c for c in self.columns if c.group == group]
            if cols:
                lines.append(f"\n[{group.upper()}]")
                for c in cols:
                    tag = f"→ {c.canonical} ({c.unit})" if c.canonical else "→ NOT RECOGNIZED"
                    lines.append(f"  {c.raw_name:30s} {tag}")
        return "\n".join(lines)


# Tokens meaning "no value" → NaN
_NULL_TOKENS = {
    "", "-", "--", "n.d.", "nd", "n/a", "na", "b.d.l.", "bdl", "<dl",
    "below detection", "?", "nan", "none", "null", "lod", "<lod",
}


def _coerce_numeric(series: pd.Series, dl_fraction: float = 0.5) -> pd.Series:
    """
    Convert a possibly-dirty column to numeric.

    Handles:
      - already-numeric columns (returned as-is)
      - detection limits "<0.5" → 0.5 * dl_fraction (default half)
      - upper limits ">100" → 100
      - null tokens (n.d., b.d.l., -, ?, n/a…) → NaN
      - decimal commas ("49,2" → 49.2) and stray spaces
    """
    if pd.api.types.is_numeric_dtype(series):
        return series

    import re

    def _to_float(num: str):
        """Parse a number that may use decimal comma or thousands separators."""
        s = num.strip()
        if "," in s and "." in s:
            s = s.replace(",", "")                  # comma = thousands sep
        elif "," in s:
            if re.fullmatch(r"\d{1,3}(,\d{3})+", s):  # pure 1,234,567 grouping
                s = s.replace(",", "")
            else:
                s = s.replace(",", ".")             # decimal comma
        return float(s)

    def conv(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return np.nan
        s = str(v).strip()
        if s.lower() in _NULL_TOKENS:
            return np.nan
        s = s.replace(" ", "")
        # strip a trailing unit suffix: wt%, ppm, ppb, ppt, %
        s = re.sub(r"(?i)(wt\.?%|ppm|ppb|ppt|%)$", "", s).strip()
        if s == "" or s.lower() in _NULL_TOKENS:
            return np.nan
        # detection limit "<x"
        m = re.match(r"^<\s*([0-9][0-9.,]*)$", s)
        if m:
            try:    return _to_float(m.group(1)) * dl_fraction
            except ValueError: return np.nan
        # upper limit ">x"
        m = re.match(r"^>\s*([0-9][0-9.,]*)$", s)
        if m:
            try:    return _to_float(m.group(1))
            except ValueError: return np.nan
        try:
            return _to_float(s)
        except ValueError:
            return np.nan

    return series.map(conv)


def _detect_unit(canonical: str | None, raw: str) -> str:
    if canonical is None:
        return ""
    if canonical in MAJOR_OXIDES:
        return "wt%"
    if canonical in ISOTOPES:
        return "ratio"
    if canonical in METADATA:
        return ""
    raw_l = raw.lower()
    if "ppb" in raw_l:
        return "ppb"
    return "ppm"


def _detect_group(canonical: str | None) -> str:
    if canonical is None:
        return "unknown"
    if canonical in MAJOR_OXIDES:
        return "major"
    if canonical in REE:
        return "ree"
    if canonical in ISOTOPES:
        return "isotope"
    if canonical in METADATA:
        return "metadata"
    return "trace"


def _score_columns(cols) -> int:
    """How many headers in this iterable are recognized geochemical columns."""
    return sum(1 for c in cols if recognize(str(c)) is not None)


def _read_csv_smart(path: Path) -> pd.DataFrame:
    """
    Robust CSV reader: auto-detects encoding, delimiter, and header row
    (skipping preamble/comment lines), and tolerates blank/ragged rows.
    """
    import csv as _csv

    # decode (handle UTF-8 BOM, fall back to latin-1)
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")

    # choose (delimiter, header-row index) that maximizes recognized headers.
    # whitespace ("\s+") is handled specially via regex split.
    best = None  # (score, ncols, -header_idx, delim, header_idx)
    for delim in (",", ";", "\t", "|", "WS"):
        try:
            if delim == "WS":
                import re as _re
                rows = [_re.split(r"\s+", ln.strip()) for ln in text.splitlines()]
            else:
                rows = list(_csv.reader(io.StringIO(text), delimiter=delim))
        except Exception:
            continue
        for i, row in enumerate(rows[:20]):
            if not any(cell.strip() for cell in row):
                continue
            score = _score_columns(row)
            ncols = sum(1 for c in row if c.strip())
            cand = (score, ncols, -i, delim, i)
            if score > 0 and (best is None or cand > best):
                best = cand

    if best is None:
        # nothing recognized in any layout — fall back to a plain read
        return pd.read_csv(io.StringIO(text), engine="python",
                           sep=None, skip_blank_lines=True, on_bad_lines="skip")

    _, _, _, delim, header_idx = best
    sep = r"\s+" if delim == "WS" else delim
    return pd.read_csv(
        io.StringIO(text), sep=sep, skiprows=header_idx,
        engine="python", skip_blank_lines=True, on_bad_lines="skip",
    )


def _maybe_transpose(df: pd.DataFrame) -> pd.DataFrame:
    """
    Detect a transposed table (elements as ROWS, samples as columns) and
    transpose it back to the standard one-sample-per-row layout.
    """
    n_col_rec = _score_columns(df.columns)
    if n_col_rec >= 3 or df.shape[1] < 2:
        return df
    first = df.iloc[:, 0].astype(str)
    n_row_rec = sum(1 for v in first if recognize(v) is not None)
    if n_row_rec >= 3 and n_row_rec > n_col_rec:
        t = df.set_index(df.columns[0]).T
        t.insert(0, "Sample", t.index.astype(str))
        return t.reset_index(drop=True)
    return df


def _read_excel_best(path: Path) -> pd.DataFrame:
    """Read the Excel sheet with the most recognizable geochemical columns."""
    xls = pd.ExcelFile(path)
    best = None  # (score, df)
    for sheet in xls.sheet_names:
        try:
            df = xls.parse(sheet)
        except Exception:
            continue
        score = _score_columns(df.columns)
        if best is None or score > best[0]:
            best = (score, df)
    return best[1] if best is not None else pd.read_excel(path)


def _clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Drop fully-empty columns and unnamed/blank-named columns."""
    df = df.dropna(axis=1, how="all")
    keep = [c for c in df.columns
            if not (str(c).strip() == "" or str(c).startswith("Unnamed"))]
    return df[keep]


def load(path: str | Path) -> RecognizedDataset:
    """Load a CSV or Excel file and recognize all geochemical columns.

    Robust to: wrong/auto delimiters, decimal commas, preamble/comment lines,
    blank or ragged rows, UTF-8 BOM, multi-sheet Excel (picks the data sheet),
    and trailing empty columns.
    """
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xls"):
        df = _read_excel_best(path)
    else:
        df = _read_csv_smart(path)

    df = _maybe_transpose(df)
    df = _clean_frame(df)

    mapping = recognize_dataframe(df)
    columns = []
    for raw, canonical in mapping.items():
        group = _detect_group(canonical)
        unit = _detect_unit(canonical, raw)
        columns.append(ColumnInfo(raw_name=raw, canonical=canonical, group=group, unit=unit))

    return RecognizedDataset(df=df, columns=columns)
