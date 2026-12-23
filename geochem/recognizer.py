"""
Column recognizer: reads any spreadsheet and classifies columns.
"""
from __future__ import annotations

import io
import re
import numpy as np
import pandas as pd
from pathlib import Path
from dataclasses import dataclass, field

from .aliases import recognize_dataframe, ALIASES, recognize
from .units import factor, parse_unit, split_unit

# Which canonical names belong to which geochemical group
MAJOR_OXIDES = {"SiO2","TiO2","Al2O3","Fe2O3","FeO","Fe2O3T","FeOT","MnO","MgO","CaO","Na2O","K2O","P2O5","Cr2O3","NiO","LOI","Total"}
REE = {"La","Ce","Pr","Nd","Sm","Eu","Gd","Tb","Dy","Ho","Er","Tm","Yb","Lu"}
TRACES = set(ALIASES.keys()) - MAJOR_OXIDES - REE - {"87Sr/86Sr","143Nd/144Nd","206Pb/204Pb","207Pb/204Pb","208Pb/204Pb","eNd","eSr","Sample","Latitude","Longitude","Altitude","Rock_type","Age"}
ISOTOPES = {"87Sr/86Sr","143Nd/144Nd","206Pb/204Pb","207Pb/204Pb","208Pb/204Pb","eNd","eSr"}
METADATA = {"Sample","Latitude","Longitude","Altitude","Rock_type","Age"}


@dataclass
class ColumnInfo:
    raw_name: str
    canonical: str | None
    group: str  # "major", "ree", "trace", "isotope", "metadata", "unknown"
    unit: str   # as written in the file: "wt%", "ppm", "ppb", "ppt", "ratio", ""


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

    def resolve_group(self, name: str | None) -> str | None:
        """
        Name under which canonical_df(keep=[...]) holds the grouping column `name`,
        given as written in the spreadsheet or as a canonical name.
        """
        if name is None:
            return None
        for c in self.columns:
            if name in (c.raw_name, c.canonical):
                return c.canonical or c.raw_name
        raise ValueError(f"No column named '{name}'. Available columns: "
                         + ", ".join(str(c.raw_name) for c in self.columns))

    def canonical_df(self, keep: list[str] = ()) -> pd.DataFrame:
        """
        Return analytic DataFrame with canonical column names.

        keep : unrecognized columns to carry along as text labels (facies, pluton…),
               to color the diagrams by them

        - drops unrecognized columns
        - when several headers map to the same element, keeps the column with
          the MOST data (e.g. a sparse summary 'La' vs the full 'La139_ppm_mean')
        - coerces numeric columns, handling detection-limit markers
          ("<0.5"→0.25, "b.d.l."/"n.d."/"-"→NaN) and decimal commas
        - converts every concentration: oxides in wt%, elements in ppm
        """
        from collections import OrderedDict
        text_meta = {"Sample", "Rock_type"}

        # group the raw columns that share a canonical name (preserve order)
        canon_to_raws: "OrderedDict[str, list[str]]" = OrderedDict()
        for c in self.columns:
            if c.canonical:
                canon_to_raws.setdefault(c.canonical, []).append(c.raw_name)

        units = {c.raw_name: c.unit for c in self.columns}
        file_comma = _file_comma_style(
            self.df[c.raw_name] for c in self.columns
            if c.canonical and c.canonical not in text_meta)

        data = {}
        for canon, raws in canon_to_raws.items():
            best_series, best_count = None, -1
            for r in raws:
                s = self.df[r]
                if canon not in text_meta:
                    s = _coerce_numeric(s, unit=units[r], target=_canonical_unit(canon),
                                        file_comma=file_comma)
                cnt = int(s.notna().sum())
                if cnt > best_count:            # keep the most-populated candidate
                    best_series, best_count = s, cnt
            data[canon] = best_series.reset_index(drop=True)

        labels = [c for c in keep if c in self.unknown]
        for c in labels:
            values = self.df[c].reset_index(drop=True)
            data[c] = values.astype(str).where(values.notna())

        out = pd.DataFrame(data)

        # drop rows with no analytic data at all (stray units row, blank rows)
        numeric_cols = [c for c in out.columns if c not in text_meta and c not in labels]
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


_NUMBER_RE = re.compile(r"[-+]?[\d.,]+(?:e[-+]?\d+)?", re.I)
_GROUPED_RE = re.compile(r"[-+]?\d{1,3}(,\d{3})+")


def _comma_role(num: str) -> str | None:
    """
    What the comma is in this one number: "decimal", "thousands", or None when it
    cannot be told ("1,234"). A decimal point says the comma is not decimal.
    """
    if "," in num and "." in num:
        return "decimal" if num.rfind(",") > num.rfind(".") else "thousands"
    if "." in num:
        return "thousands"
    if "," not in num:
        return None
    if not _GROUPED_RE.fullmatch(num) or num.lstrip("+-").startswith("0"):
        return "decimal"
    return "thousands" if num.count(",") > 1 else None


def _split_cell(cell) -> tuple[str, str | None]:
    """'<250 ppb' → ('<250', 'ppb')"""
    s = re.sub(r"\s", "", str(cell))
    m = re.fullmatch(r"([<>]?[-+]?[\d.,]+(?:e[-+]?\d+)?)(\D+)", s, re.I)
    unit = parse_unit(m.group(2)) if m else None
    return (m.group(1), unit) if unit else (s, None)


def _comma_roles(series: pd.Series) -> set[str]:
    if pd.api.types.is_float_dtype(series):
        return {"thousands"}                     # pandas read "49.2" with a point
    if pd.api.types.is_numeric_dtype(series):
        return set()
    nums = (_split_cell(v)[0].lstrip("<>") for v in series.dropna())
    return {_comma_role(n) for n in nums if _NUMBER_RE.fullmatch(n)} - {None}


def _file_comma_style(columns) -> str:
    """Role of an ambiguous comma ("1,234"), judged on the rest of the file."""
    roles = set().union(*(_comma_roles(s) for s in columns))
    return "decimal" if roles == {"decimal"} else "thousands"


def _to_float(num: str, ambiguous: str) -> float:
    if (_comma_role(num) or ambiguous) == "decimal":
        return float(num.replace(".", "").replace(",", "."))
    return float(num.replace(",", ""))


def _coerce_numeric(series: pd.Series, dl_fraction: float = 0.5, *,
                    unit: str = "", target: str = "",
                    file_comma: str = "thousands") -> pd.Series:
    """
    Convert a possibly-dirty column to numeric, in the `target` unit.

    Handles:
      - already-numeric columns (converted from `unit` only)
      - detection limits "<0.5" → 0.5 * dl_fraction (default half)
      - upper limits ">100" → 100
      - null tokens (n.d., b.d.l., -, ?, n/a…) → NaN
      - decimal commas ("49,2" → 49.2), thousands separators, stray spaces;
        "1,234" follows the rest of the column, then of the file (`file_comma`)
      - units written in the cell ("250 ppb"), which win over `unit`
    """
    if pd.api.types.is_numeric_dtype(series):
        return series * factor(unit, target)

    roles = _comma_roles(series)
    ambiguous = roles.pop() if len(roles) == 1 else file_comma

    def conv(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return np.nan
        if str(v).strip().lower() in _NULL_TOKENS:
            return np.nan
        s, cell_unit = _split_cell(v)
        scale = factor(cell_unit or unit, target)
        if s.startswith("<"):
            scale *= dl_fraction
        s = re.sub(r"^[<>]", "", s)
        try:
            return _to_float(s, ambiguous) * scale
        except ValueError:
            return np.nan

    return series.map(conv).astype(float)


def _canonical_unit(canonical: str | None) -> str:
    """Unit of the values returned by canonical_df()."""
    if canonical is None or canonical in METADATA:
        return ""
    if canonical in MAJOR_OXIDES:
        return "wt%"
    if canonical in ISOTOPES:
        return "ratio"
    return "ppm"


def _detect_unit(canonical: str | None, raw: str) -> str:
    """Unit written in the header, else the canonical one."""
    expected = _canonical_unit(canonical)
    if expected in ("", "ratio"):
        return expected
    return split_unit(raw)[1] or expected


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
    # .xls (before 2007): the default engine depends on the pandas version
    engine = "calamine" if path.suffix.lower() == ".xls" else None
    best = None  # (score, df)
    with pd.ExcelFile(path, engine=engine) as xls:
        for sheet in xls.sheet_names:
            try:
                df = pd.read_excel(xls, sheet_name=sheet)
            except Exception:
                continue
            score = _score_columns(df.columns)
            if best is None or score > best[0]:
                best = (score, df)
    return best[1] if best is not None else pd.read_excel(path, engine=engine)


def _clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Drop fully-empty columns and unnamed/blank-named columns."""
    df = df.dropna(axis=1, how="all")
    keep = [c for c in df.columns
            if not (str(c).strip() == "" or str(c).startswith("Unnamed"))]
    return df[keep]


def _pop_units_row(df: pd.DataFrame, mapping: dict) -> tuple[pd.DataFrame, dict[str, str]]:
    """Split off a row of units ("wt%", "ppb"…) sitting right under the header."""
    if df.empty:
        return df, {}
    cells = {raw: df[raw].iloc[0] for raw, canon in mapping.items()
             if _canonical_unit(canon) in ("wt%", "ppm") and pd.notna(df[raw].iloc[0])}
    units = {raw: parse_unit(v) for raw, v in cells.items()}
    if not units or None in units.values():
        return df, {}
    return df.iloc[1:].reset_index(drop=True), units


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
    df, row_units = _pop_units_row(df, mapping)
    columns = []
    for raw, canonical in mapping.items():
        group = _detect_group(canonical)
        unit = row_units.get(raw) or _detect_unit(canonical, raw)
        columns.append(ColumnInfo(raw_name=raw, canonical=canonical, group=group, unit=unit))

    return RecognizedDataset(df=df, columns=columns)
