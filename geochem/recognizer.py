"""
Column recognizer: reads any spreadsheet and classifies columns.
"""
from __future__ import annotations

import io
import re
import unicodedata
import numpy as np
import pandas as pd
from pathlib import Path
from dataclasses import dataclass, field

from .aliases import recognize_dataframe, ALIASES, recognize
from .units import clean_text, factor, parse_unit, split_unit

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
    notes: list[str] = field(default_factory=list)   # what load() changed or left out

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


def _filled(row) -> list[str]:
    return [str(c).strip() for c in row if pd.notna(c) and str(c).strip()]


def _find_header(rows: list) -> tuple[int, int, int]:
    """
    (score, filled cells, -index) of the header row: the one with the most recognized
    names. In a transposed table the names are in the first column instead, and the
    header is the first row with several cells (a title has only one).
    """
    best = (0, 0, 0)
    for i, row in enumerate(rows[:20]):
        cells = _filled(row)
        best = max(best, (_score_columns(cells), len(cells), -i))
    if best[0] < 3:
        firsts = [row[0] for row in rows[:200] if len(row) > 1 and _filled(row[:1])]
        score = _score_columns(firsts)
        if score >= 3:
            i, row = next((i, r) for i, r in enumerate(rows) if len(_filled(r)) > 1)
            best = max(best, (score, len(_filled(row)), -i))
    return best


def _read_csv_smart(path: Path) -> pd.DataFrame:
    """
    Robust CSV reader: auto-detects encoding, delimiter, and header row
    (skipping preamble/comment lines), and tolerates blank/ragged rows.
    """
    import csv as _csv

    # UTF-16 is the "Unicode text" of Excel; any bytes are valid latin-1
    raw = Path(path).read_bytes()
    utf16 = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    for enc in ("utf-16",) if utf16 else ("utf-8-sig", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")

    # the delimiter whose header is best recognized; at equality, spaces come last
    # because they also cut the names ("Mean Creek 3")
    best = None  # (header, not spaces, delimiter)
    for delim in (",", ";", "\t", "|", r"\s+"):
        if delim == r"\s+":
            rows = [re.split(delim, line.strip()) for line in text.splitlines()]
        else:
            try:
                rows = list(_csv.reader(io.StringIO(text), delimiter=delim))
            except _csv.Error:
                continue
        candidate = (_find_header(rows), delim != r"\s+", delim)
        if candidate[0][0] > 0 and (best is None or candidate > best):
            best = candidate

    if best is None:
        # nothing recognized in any layout — fall back to a plain read
        return pd.read_csv(io.StringIO(text), engine="python",
                           sep=None, skip_blank_lines=True, on_bad_lines="skip")

    (_, _, minus_i), _, sep = best
    return pd.read_csv(
        io.StringIO(text), sep=sep, skiprows=-minus_i,
        index_col=False,                 # a trailing delimiter must not shift the columns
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
        if not any(recognize(c) == "Sample" for c in t.columns):
            t.insert(0, "Sample", t.index.astype(str))
        return t.reset_index(drop=True)
    return df


def _sheet_table(raw: pd.DataFrame) -> pd.DataFrame:
    """The table of a sheet read without header: titles above it are left out."""
    if raw.empty:
        return raw
    i = -_find_header(raw.values.tolist())[2]
    names, seen = [], {}
    for k, cell in enumerate(raw.iloc[i]):
        if isinstance(cell, float) and cell.is_integer():
            cell = int(cell)                               # a sample named 12
        name = f"Unnamed: {k}" if pd.isna(cell) else str(cell)
        seen[name] = seen.get(name, -1) + 1
        names.append(f"{name}.{seen[name]}" if seen[name] else name)
    table = raw.iloc[i + 1:].dropna(how="all").reset_index(drop=True).infer_objects()
    table.columns = names
    return table


def _clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Drop fully-empty columns and unnamed/blank-named columns."""
    df = df.dropna(axis=1, how="all")

    def unnamed(c):
        return str(c).strip() == "" or str(c).startswith("Unnamed")

    if df.shape[1] and unnamed(df.columns[0]) and _names_samples(df, df.columns[0]) \
            and not any(recognize(c) == "Sample" for c in df.columns):
        df = df.rename(columns={df.columns[0]: "Sample"})
    return df[[c for c in df.columns if not unnamed(c)]]


def _names_samples(df: pd.DataFrame, column) -> bool:
    """A text column where every row has its own name."""
    values = df[column].dropna()
    return (len(values) > 1 and values.is_unique
            and not pd.api.types.is_numeric_dtype(values)
            and _coerce_numeric(values.astype(str)).isna().mean() > 0.5)


# First cell of the rows that laboratories and papers add around the samples
_NOT_SAMPLES = {
    "detectionlimit", "detectionlimits", "limitofdetection", "lowerdetectionlimit",
    "limitededetection", "limitesdedetection", "lod", "loq", "lld", "mdl", "dl", "ldd",
    "analysismethod", "analyticalmethod", "method", "methode", "methodedanalyse",
    "average", "avg", "mean", "moyenne", "median", "mediane", "min", "minimum", "max", "maximum",
    "stddev", "stdev", "std", "sd", "standarddeviation", "ecarttype", "rsd", "count",
}


def _is_not_a_sample(label) -> bool:
    text = unicodedata.normalize("NFKD", re.sub(r"\(.*?\)", "", clean_text(label)))
    return re.sub(r"[^a-z0-9]", "", text) in _NOT_SAMPLES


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


def _recognize_table(df: pd.DataFrame) -> RecognizedDataset:
    """One table: orientation, rows that are not samples, units, meaning of the columns."""
    df = _clean_frame(_maybe_transpose(df))
    mapping, notes = recognize_dataframe(df), []

    names = next((raw for raw, canon in mapping.items() if canon == "Sample"), None)
    first = df.columns[0] if df.shape[1] else None
    if names is None and first is not None and mapping[first] is None:
        names = first
    if names is not None:
        extra = df[names].map(lambda v: pd.notna(v) and _is_not_a_sample(v)).astype(bool)
        if extra.any():
            notes.append("Lignes retirées, ce ne sont pas des échantillons : "
                         + ", ".join(df.loc[extra, names].astype(str)))
            df = df[~extra].reset_index(drop=True)

    df, row_units = _pop_units_row(df, mapping)
    if names is not None and mapping[names] is None and _names_samples(df, names) \
            and len(df) == df[names].notna().sum():
        mapping[names] = "Sample"
    columns = [ColumnInfo(raw_name=raw, canonical=canonical, group=_detect_group(canonical),
                          unit=row_units.get(raw) or _detect_unit(canonical, raw))
               for raw, canonical in mapping.items()]
    return RecognizedDataset(df=df, columns=columns, notes=notes)


def _chemistry(dataset: RecognizedDataset) -> list[str]:
    return [c.canonical for c in dataset.columns if c.group not in ("metadata", "unknown")]


def _sample_keys(dataset: RecognizedDataset) -> pd.Series | None:
    """The sample names as text, or None when they cannot identify the rows."""
    raw = next((c.raw_name for c in dataset.columns if c.canonical == "Sample"), None)
    if raw is None:
        return None
    keys = dataset.df[raw].map(lambda v: int(v) if isinstance(v, float) and v.is_integer() else v)
    if keys.isna().any() or not keys.astype(str).str.strip().is_unique:
        return None
    return keys.astype(str).str.strip()


def _join(base: RecognizedDataset, other: RecognizedDataset) -> str | None:
    """Add to `base` the columns it lacks; the reason when nothing can be added."""
    left, right = _sample_keys(base), _sample_keys(other)
    if left is None or right is None:
        return "noms d'échantillons absents ou répétés"
    if 2 * right.isin(left).sum() < min(len(left), len(right)):
        return "autres échantillons"
    known = {c.canonical for c in base.columns if c.canonical}
    added = [c for c in other.columns
             if c.raw_name not in base.df and c.canonical not in known]
    if not added:
        return "mêmes colonnes"

    joined = base.df.set_axis(left).join(other.df[[c.raw_name for c in added]].set_axis(right),
                                         how="outer")
    joined = joined.loc[[*left, *right[~right.isin(left)]]]
    sample = next(c.raw_name for c in base.columns if c.canonical == "Sample")
    joined[sample] = joined.index
    base.df = joined.reset_index(drop=True)
    base.columns += added
    base.notes += [note for note in other.notes if note not in base.notes]
    return None


def _load_excel(path: Path) -> RecognizedDataset:
    """The richest sheet, completed by the sheets that describe the same samples."""
    # named, because the default engines depend on the pandas version
    engine = "calamine" if path.suffix.lower() == ".xls" else "openpyxl"
    sheets = {}
    with pd.ExcelFile(path, engine=engine) as xls:
        for name in xls.sheet_names:
            try:
                raw = pd.read_excel(xls, sheet_name=name, header=None)
            except AttributeError:               # a sheet that is only a chart
                continue
            if not raw.empty:
                sheets[name] = _recognize_table(_sheet_table(raw))
    if not sheets:
        raise ValueError("classeur vide")
    main = max(sheets, key=lambda n: sum(c.canonical is not None for c in sheets[n].columns))
    dataset, joined = sheets.pop(main), [main]
    for name, other in sheets.items():
        problem = _join(dataset, other)
        if problem is None:
            joined.append(name)
        elif _chemistry(other):
            dataset.notes.append(f"Feuille « {name} » non lue : {problem}")
    if len(joined) > 1:
        dataset.notes.insert(0, "Feuilles réunies par nom d'échantillon : " + ", ".join(joined))
    return dataset


def _limit_notes(dataset: RecognizedDataset) -> list[str]:
    cells = [str(v).strip() for c in dataset.columns if c.group not in ("metadata", "unknown")
             for v in dataset.df[c.raw_name] if isinstance(v, str)]
    cells = [v for v in cells if re.match(r"[<>]\s*[\d.,]", v)]
    below = sum(v[0] == "<" for v in cells)
    above = len(cells) - below
    notes = []
    if below:
        notes.append(f"{below} valeur{'s' * (below > 1)} sous la limite de détection, "
                     "comptée" + "s" * (below > 1) + " à la moitié de cette limite")
    if above:
        notes.append(f"{above} valeur{'s' * (above > 1)} au-dessus de la limite de mesure, "
                     "comptée" + "s" * (above > 1) + " à cette limite")
    return notes


def load(path: str | Path) -> RecognizedDataset:
    """Load a CSV or Excel file and recognize all geochemical columns.

    Robust to: wrong/auto delimiters, decimal commas, titles above the table,
    blank or ragged rows, UTF-8 BOM and UTF-16, transposed tables, trailing empty
    columns, rows of detection limits, methods or averages, and Excel files with
    majors and traces on separate sheets. `notes` says what was changed or left out.
    """
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xls"):
        dataset = _load_excel(path)
    else:
        dataset = _recognize_table(_read_csv_smart(path))
    dataset.notes += _limit_notes(dataset)
    return dataset
