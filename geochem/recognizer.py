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
from dataclasses import dataclass, field, replace

from .aliases import ALIASES, ISOTOPE_RATIOS, recognize, recognize_dataframe, recognize_level
from .units import AMOUNTS, TO_PPM, UNITS, clean_text, factor, parse_unit, split_unit

# Which canonical names belong to which geochemical group
MAJOR_OXIDES = {"SiO2","TiO2","Al2O3","Fe2O3","FeO","Fe2O3T","FeOT","MnO","MgO","CaO","Na2O","K2O","P2O5","Cr2O3","NiO","LOI","Total"}
REE = {"La","Ce","Pr","Nd","Sm","Eu","Gd","Tb","Dy","Ho","Er","Tm","Yb","Lu"}
ISOTOPES = {*ISOTOPE_RATIOS, "eNd", "eSr"}
LEVELS = ("Depth", "Height")
METADATA = {"Sample","Latitude","Longitude","Altitude","Rock_type","Age", "pH", "EC", *LEVELS}
TRACES = set(ALIASES.keys()) - MAJOR_OXIDES - REE - ISOTOPES - METADATA


@dataclass
class ColumnInfo:
    raw_name: str
    canonical: str | None
    group: str  # "major", "ree", "trace", "isotope", "metadata", "unknown"
    unit: str   # as written in the file: "wt%", "ppm", "ppb", "ppt", "ratio", ""
    chosen: bool = field(default=False, repr=False)  # by read_as(): goes before the others


@dataclass
class RecognizedDataset:
    df: pd.DataFrame
    columns: list[ColumnInfo] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)   # what load() changed or left out
    sheet: str = ""                                  # sheet of the workbook that was read
    sheets: list[str] = field(default_factory=list)  # every sheet with chemistry in it
    # where each row of df is in the file: its line as a spreadsheet numbers it, None for a
    # sample that only another sheet has; the number of its column when `across`
    lines: list[int | None] = field(default_factory=list)
    across: bool = False                             # the samples were in columns
    row_units: dict[str, str] = field(default_factory=dict)   # units written under the headers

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

    def read_as(self, changes: dict[str, str | None | tuple[str, str]]) -> RecognizedDataset:
        """
        The same table with some columns read otherwise, by header:

            ds.read_as({"Zirconio": "Zr", "Ba": ("Ba", "wt%"), "Total": None})

        A canonical name, with its unit when the header does not say it, or None to leave
        the column out. A column named here is used rather than any other of the same name.
        """
        columns = {c.raw_name: c for c in self.columns}
        for raw, wanted in changes.items():
            name, unit = wanted if isinstance(wanted, tuple) else (wanted, None)
            if raw not in columns:
                raise ValueError(f"pas de colonne « {raw} » dans ce tableau")
            if name is not None and name not in ALIASES:
                raise ValueError(f"« {name} » n'est pas un nom connu")
            if unit is not None and unit not in UNITS:
                raise ValueError(f"« {unit} » n'est pas une unité connue ({', '.join(UNITS)})")
            if _canonical_unit(name) not in TO_PPM and name not in LEVELS:
                unit = _canonical_unit(name)
            columns[raw] = ColumnInfo(raw, name, _detect_group(name),
                                      unit if unit is not None
                                      else self.row_units.get(raw) or _detect_unit(name, raw),
                                      chosen=name is not None)
        fixed = replace(self, columns=list(columns.values()))
        stale = _isotope_notes(self) + _limit_notes(self)
        fixed.notes = [n for n in self.notes if n not in stale] + _isotope_notes(fixed) + _limit_notes(fixed)
        return fixed

    def _best(self, found: dict[str, pd.Series]) -> str:
        """Which column of the same name to use: the one chosen by read_as(), else _best_column()."""
        chosen = {c.raw_name for c in self.columns if c.chosen}
        return _best_column({raw: v for raw, v in found.items() if raw in chosen} or found)

    @property
    def water(self) -> bool:
        """True for analyses of water: something is given per liter, or there is bicarbonate."""
        return any(c.canonical and (c.unit.endswith("/L") or c.canonical == "HCO3") for c in self.columns)

    @property
    def level_unit(self) -> str:
        """Unit of the Depth, else the Height, of canonical_df(): "cm", "m"… as in the file, or ""."""
        for name in LEVELS:
            columns = {c.raw_name: c for c in self.columns if c.canonical == name}
            if columns:
                return columns[self._best({raw: self._numbers(raw) for raw in columns})].unit
        return ""

    @property
    def used(self) -> set[str]:
        """Headers of the columns that canonical_df() takes: one per name, and the measured ratios."""
        same: dict[str, dict[str, pd.Series]] = {}
        for c in self.columns:
            if c.canonical:
                text = c.canonical in ("Sample", "Rock_type")
                same.setdefault(c.canonical, {})[c.raw_name] = (
                    self.df[c.raw_name] if text else self._numbers(c.raw_name))
        measured = [{r: v for r, v in found.items() if not _INITIAL_RE.search(clean_text(r))}
                    for name, found in same.items() if name in ISOCHRON_RATIOS]
        return {self._best(found) for found in [*same.values(), *measured] if found}

    @property
    def companions(self) -> dict[str, tuple[str, str]]:
        """Headers of the columns beside a ratio that canonical_df() takes too: {header: (ratio, ERROR or CORRELATION)}."""
        found = {}
        for ratio in ISOCHRON_RATIOS:
            raws = [c.raw_name for c in self.columns if c.canonical == ratio]
            found |= {header: (ratio, kind) for kind, header in self._companions(ratio, raws, None, "thousands")[1].items()}
        return found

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

    @property
    def initial(self) -> set[str]:
        """Isotope columns of canonical_df() that already are at the age of the rock."""
        found = set()
        for ratio in {c.canonical for c in self.columns} & {"87Sr/86Sr", "143Nd/144Nd", "eNd"}:
            columns = {c.raw_name: self._numbers(c.raw_name) for c in self.columns if c.canonical == ratio}
            if _INITIAL_RE.search(clean_text(self._best(columns))):
                found.add(ratio)
        return found

    def canonical_df(self, keep: list[str] = (), reset: bool = True) -> pd.DataFrame:
        """
        Return analytic DataFrame with canonical column names.

        keep : unrecognized columns to carry along as text labels (facies, pluton…),
               to color the diagrams by them
        reset : False keeps as index the position of each row in df and lines

        - drops unrecognized columns
        - when several headers map to the same element, keeps the column with
          the MOST data (e.g. a sparse summary 'La' vs the full 'La139_ppm_mean');
          of a measured and an initial isotope ratio, the initial one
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

        file_comma = _file_comma_style(
            self.df[c.raw_name] for c in self.columns
            if c.canonical and c.canonical not in text_meta)

        data = {}
        for canon, raws in canon_to_raws.items():
            found = {r: _clean_labels(self.df[r]) if canon in text_meta else self._numbers(r, file_comma)
                     for r in raws}
            data[canon] = found[self._best(found)].reset_index(drop=True)
            if canon == "Rock_type":
                data[canon] = _in_legend(data[canon])

        for ratio in ISOCHRON_RATIOS:
            if ratio in data:
                data |= self._companions(ratio, canon_to_raws[ratio], data[ratio], file_comma)[0]

        # an unused "Ba" in % must not take the place of the Ba in ppm, nor a "MgO"
        # left out by read_as() be drawn as text
        labels = [c for c in keep if c in self.unknown and c not in data and c not in ALIASES]
        for c in labels:
            values = self.df[c].reset_index(drop=True)
            data[c] = _in_legend(_clean_labels(values.astype(str).where(values.notna())))

        out = pd.DataFrame(data)

        # drop rows with no analytic data at all (stray units row, blank rows)
        numeric_cols = [c for c in out.columns if c not in text_meta and c not in labels]
        if numeric_cols:
            out = out.dropna(axis=0, how="all", subset=numeric_cols)
        if self.water:
            out.attrs["water"] = True              # once in ppm, nothing else tells it from a rock
        return out.reset_index(drop=True) if reset else out

    def _companions(self, ratio, raws, used, file_comma) -> tuple[dict[str, pd.Series], dict[str, str]]:
        """The measured ratio when `used` is the initial one, its error at 2σ and its correlation; and their headers."""
        measured = {r: self._numbers(r, file_comma) for r in raws if not _INITIAL_RE.search(clean_text(r))}
        if not measured:
            return {}, {}
        raw = self._best(measured)
        values, out, headers = measured[raw].reset_index(drop=True), {}, {}
        if not values.equals(used):
            out[ratio + MEASURED] = values

        def beside(name, pattern):
            """The next column, when its header fits."""
            position = self.df.columns.get_loc(name) + 1
            if position >= len(self.df.columns):
                return None, None
            header = self.df.columns[position]
            return header, pattern.search(re.sub(r"\.\d+$", "", clean_text(header)))

        header, found = beside(raw, _ERROR_RE)
        if not found:
            return out, headers
        error = self._numbers(header, file_comma).reset_index(drop=True) * 2 / int(found[1])
        if "%" in header:
            error *= values.abs() / 100
        # "7" for 0.000007: the header does not always say it
        if (error / values).abs().median() < (1 if ratio in ("87Rb/86Sr", "147Sm/144Nd") else 0.05):
            out[ratio + ERROR], headers[ERROR] = error, header
            header, found = beside(header, _CORRELATION_RE)
            if found:
                out[ratio + CORRELATION] = self._numbers(header, file_comma).reset_index(drop=True)
                headers[CORRELATION] = header
        return out, headers

    def _numbers(self, raw_name: str, file_comma: str = "thousands") -> pd.Series:
        column = next(c for c in self.columns if c.raw_name == raw_name)
        if column.canonical in LEVELS:
            return _middles(self.df[raw_name], file_comma)
        target = _canonical_unit(column.canonical)
        if column.unit in AMOUNTS:
            return _coerce_numeric(self.df[raw_name], file_comma=file_comma) * factor(column.unit, target, column.canonical)
        return _coerce_numeric(self.df[raw_name], unit=column.unit, file_comma=file_comma, target=target)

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


_INITIAL_RE = re.compile(r"(?:[)\]_\s(](?:initial|init|i|t)|(?<=sr|nd|pb)(?:initial|i|t))[)\]]?[a-g]?$")


# "0-2", "2 – 4", "4 à 6"
_INTERVAL_RE = re.compile(r"\s*(\d[\d.,]*)\s*(?:-|–|—|à|to)\s*(\d[\d.,]*)\s*(?:mm|cm|m)?\s*$", re.I)


def _middles(levels: pd.Series, file_comma: str) -> pd.Series:
    """Depths as numbers, the middle for an interval."""
    if pd.api.types.is_numeric_dtype(levels):
        return levels
    ends = levels.astype(str).str.extract(_INTERVAL_RE)
    alone = _coerce_numeric(levels.where(ends[0].isna()), file_comma=file_comma)
    ends = [_coerce_numeric(ends[i], file_comma=file_comma) for i in (0, 1)]
    return alone.fillna((ends[0] + ends[1]) / 2)


def _clean_labels(values: pd.Series) -> pd.Series:
    """Tabs, double spaces and full-width brackets would show as squares, or split a group."""
    return values.map(lambda v: " ".join(v.translate(_FULL_WIDTH).split()) if isinstance(v, str) else v)


def _in_legend(groups: pd.Series) -> pd.Series:
    """matplotlib leaves the names that start with "_" out of the legend."""
    return groups.map(lambda v: v.lstrip("_ ") or v if isinstance(v, str) else v)


def _best_column(found: dict[str, pd.Series]) -> str:
    """
    Which of the columns of the same element to use: the fullest, the first when equal.
    Initial isotope ratios go before the measured ones, unless they are mostly missing,
    so that Sr and Nd are not taken at two different times.
    """
    counts = {raw: int(values.notna().sum()) for raw, values in found.items()}
    initial = [raw for raw in counts if _INITIAL_RE.search(clean_text(raw))
               and 2 * counts[raw] >= max(counts.values())]
    return max(initial or counts, key=counts.get)


# Ratios that make isochrons. canonical_df() adds what goes with them, under these names
ISOCHRON_RATIOS = ("87Rb/86Sr", "87Sr/86Sr", "147Sm/144Nd", "143Nd/144Nd")
MEASURED, ERROR, CORRELATION = " measured", " 2σ", " ρ"
COMPANIONS = {ratio + suffix for ratio in ISOCHRON_RATIOS for suffix in (MEASURED, ERROR, CORRELATION)}

# "2SE", "±2σ", "87Sr/86Sr 1s". Without 1 or 2, "error" does not say what it is worth
_ERROR_RE = re.compile(r"(?:^|[\s_(±-])([12])\s?(?:σ|sigma|se|sem|sd|s)(?![a-z])")
_CORRELATION_RE = re.compile(r"[\s(]*(?:ρ|⍴|rho)\b")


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
    if canonical in LEVELS:
        found = recognize_level(raw)
        return found[1] if found else ""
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
    """
    How many headers in this iterable are recognized geochemical columns. "49Ti" is one
    although its unit, which may be on the next row, is needed to read it.
    """
    return sum(1 for c in cols if recognize(str(c)) or recognize(f"{c} (ppm)"))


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
    The index is the line of each row, as a spreadsheet numbers it.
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
    best = plain = None  # (header, not spaces, delimiter); plain: when no name is recognized
    tables = {}
    for delim in (",", ";", "\t", "|", r"\s+"):
        if delim == r"\s+":
            rows = [re.split(delim, line.strip()) for line in text.splitlines()]
        else:
            try:
                rows = list(_csv.reader(io.StringIO(text), delimiter=delim))
            except _csv.Error:
                continue
        tables[delim] = rows
        candidate = (_find_header(rows), delim != r"\s+", delim)
        if candidate[0][0] > 0 and (best is None or candidate > best):
            best = candidate
        if candidate[0][1] > 1 and candidate[1] and (plain is None or candidate > plain):
            plain = candidate

    best = best or plain
    if best is None:
        # nothing recognized in any layout — fall back to a plain read
        df = pd.read_csv(io.StringIO(text), engine="python",
                         sep=None, skip_blank_lines=True, on_bad_lines="skip")
        return df.set_axis(range(-len(df), 0), axis=0)

    (_, _, minus_i), _, sep = best
    width = len(tables[sep][-minus_i])
    df = pd.read_csv(
        io.StringIO(text), sep=sep, skiprows=-minus_i,
        index_col=False,                 # a trailing delimiter must not shift the columns
        engine="python", skip_blank_lines=True,
        on_bad_lines=lambda row: row[:width],              # else recent pandas skips the sample
    )
    lines = [i for i, row in enumerate(tables[sep], 1)
             if i > 1 - minus_i and (len(row) > 1 or _filled(row))]        # as pandas skips them
    df.index = lines if len(lines) == len(df) else range(-len(df), 0)      # negative: not known
    df.attrs["wide"] = [i for i in lines if _filled(tables[sep][i - 1][width:])]
    return df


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
        return t.set_axis(range(2, len(t) + 2), axis=0)      # the first column has the names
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
    table = raw.set_axis(range(1, len(raw) + 1), axis=0).iloc[i + 1:].dropna(how="all").infer_objects()
    table.columns = names
    return table


def _unique_names(df: pd.DataFrame) -> pd.DataFrame:
    """One name per column: "SiO2", " SiO2" → "SiO2", "SiO2.1", as pandas does."""
    given = [str(c).strip() for c in df.columns]
    names = []
    for name in given:
        base = re.sub(r"\.\d+$", "", name)
        if base not in given and recognize(base):
            name = base                          # the first of the two was empty
        free, k = name, 0
        while free in names:
            k += 1
            free = f"{name}.{k}"
        names.append(free)
    return df.set_axis(names, axis=1)


TITLES = "Titre de section"
_FULL_WIDTH = {code: code - 0xFEE0 for code in range(0xFF01, 0xFF5F)}


def _titles_to_column(df: pd.DataFrame) -> pd.DataFrame:
    """
    Papers write "Tonga rear arc" alone on a row above its samples: make it a column.
    Lonely cells that are notes, or samples without analyses, stay as they are.
    """
    lonely = df.notna().sum(axis=1) == 1
    if lonely.sum() < 2 or df.shape[1] < 4:
        return df
    titles = df[lonely].apply(lambda row: str(row.dropna().iloc[0]).strip(), axis=1)

    def shape(name):
        return re.sub(r"\d+", "0", str(name).strip())

    # any text cell of the ordinary rows may be a sample name
    texts = df[~lonely].select_dtypes(exclude="number").iloc[:, :3]
    samples = {shape(v) for column in texts for v in texts[column].dropna()}
    titles = titles[[len(t) <= 60 and re.search(r"[^\W\d]", t) is not None
                     and parse_unit(t) is None and not _is_not_a_sample(t)
                     and shape(t) not in samples for t in titles]]
    if titles.nunique() < 2:
        return df
    column = titles.reindex(df.index).ffill()
    rows = df[~lonely & (df.notna().sum(axis=1) > 0)].index
    if column[rows].nunique() < 2:
        return df
    return df.copy().assign(**{TITLES: column}).drop(index=titles.index)


def _clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Drop fully-empty columns and unnamed/blank-named columns."""
    df = _unique_names(df.dropna(axis=1, how="all"))

    def unnamed(c):
        return c in ("", "nan", "None") or c.startswith("Unnamed")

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


def _pop_units_row(df: pd.DataFrame, mapping: dict) -> tuple[pd.DataFrame, dict[str, str], dict[str, str]]:
    """
    Split off a row of units ("wt%", "ppb"…) sitting right under the header:
    the units of the columns that can be recognized, then those of all.
    """
    if df.empty:
        return df, {}, {}
    cells = {raw: df[raw].iloc[0] for raw, canon in mapping.items()
             if _canonical_unit(canon or recognize(f"{raw} (ppm)")) in ("wt%", "ppm")
             and pd.notna(df[raw].iloc[0])}
    units = {raw: parse_unit(v) for raw, v in cells.items()}
    if not units or None in units.values():
        return df, {}, {}
    every = {raw: unit for raw in mapping if (unit := parse_unit(df[raw].iloc[0]))}
    every |= {raw: level[1] for raw, canon in mapping.items() if canon in LEVELS
              and (level := recognize_level(f"depth ({df[raw].iloc[0]})"))}
    return df.iloc[1:], units, every


def _is_percent_of(first: pd.Series, second: pd.Series) -> bool:
    """Ba 0.06 among the oxides, then Ba 614 among the traces: % and ppm."""
    ratio = (_coerce_numeric(second) / _coerce_numeric(first)).replace(np.inf, np.nan).median()
    return bool(5e3 < ratio < 2e4)


def _recognize_table(df: pd.DataFrame) -> RecognizedDataset:
    """One table: orientation, rows that are not samples, units, meaning of the columns."""
    table, upright = df, _maybe_transpose(df)
    df = _clean_frame(_titles_to_column(df) if upright is df else upright)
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
            df = df[~extra]

    df, row_units, every_unit = _pop_units_row(df, mapping)
    # "49Ti" and "Titanium" need their unit to be understood
    mapping |= {raw: recognize(f"{raw} ({unit})") or mapping[raw] for raw, unit in row_units.items()}
    twice = []
    for raw, canon in mapping.items():
        again = f"{raw}.1"
        canon = canon or (recognize(f"{raw} (ppm)") if again in df else None)
        if _canonical_unit(canon) == "ppm" and raw not in row_units and again in df \
                and _is_percent_of(df[raw], df[again]):
            mapping[raw], mapping[again] = None, canon
            twice.append(raw)
    if twice:
        notes.append("Colonnes données deux fois, en % puis en ppm (celles en ppm sont utilisées) : "
                     + ", ".join(twice))
    masses = [raw for raw, canon in mapping.items() if canon is None
              and recognize(f"{raw} (ppm)") not in (None, *mapping.values())]
    if len(masses) > 1 or masses and not re.search(r"\d", masses[0]):
        notes.append("Colonnes sans unité, laissées de côté : " + ", ".join(masses)
                     + f". Si ce sont des ppm, écris « {masses[0]} ppm » dans l'en-tête")
    if names is not None and mapping[names] is None and _names_samples(df, names) \
            and len(df) == df[names].notna().sum():
        mapping[names] = "Sample"
    for raw, canon in mapping.items():
        unit = row_units.get(raw) or _detect_unit(canon, raw)
        if canon and factor(unit, _canonical_unit(canon), canon) is None:
            mapping[raw] = None
            notes.append(f"« {raw} » laissée de côté : masse molaire inconnue de l'outil, écris-la en mg/L")
    columns = [ColumnInfo(raw_name=raw, canonical=canonical, group=_detect_group(canonical),
                          unit=row_units.get(raw) or (every_unit.get(raw) if canonical in LEVELS else None)
                          or _detect_unit(canonical, raw))
               for raw, canonical in mapping.items()]
    return RecognizedDataset(df=df.reset_index(drop=True), columns=columns, notes=notes,
                             lines=[int(i) if i > 0 else None for i in df.index], across=upright is not table,
                             row_units=every_unit)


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


def _join(base: RecognizedDataset, other: RecognizedDataset) -> bool:
    """Add to `base` the columns it lacks, if both sheets describe the same samples."""
    left, right = _sample_keys(base), _sample_keys(other)
    if left is None or right is None or 2 * right.isin(left).sum() < min(len(left), len(right)):
        return False
    known = {c.canonical for c in base.columns if c.canonical}
    added = [c for c in other.columns
             if c.raw_name not in base.df and c.canonical not in known]
    if not added:
        return False

    joined = base.df.set_axis(left).join(other.df[[c.raw_name for c in added]].set_axis(right),
                                         how="outer")
    joined = joined.loc[[*left, *right[~right.isin(left)]]]
    sample = next(c.raw_name for c in base.columns if c.canonical == "Sample")
    joined[sample] = joined.index
    base.lines += [None] * (len(joined) - len(base.lines))
    base.df = joined.reset_index(drop=True)
    base.columns += added
    base.notes += [note for note in other.notes if note not in base.notes]
    return True


def _load_excel(path: Path, sheet: str | None = None) -> RecognizedDataset:
    """
    The sheet asked for, else the richest one, completed by the sheets that describe
    the same samples.
    """
    # named, because the default engines depend on the pandas version
    engine = "calamine" if path.suffix.lower() == ".xls" else "openpyxl"
    tables = {}
    with pd.ExcelFile(path, engine=engine) as xls:
        for name in xls.sheet_names:
            try:
                raw = pd.read_excel(xls, sheet_name=name, header=None)
            except AttributeError:               # a sheet that is only a chart
                continue
            if not raw.empty:
                tables[name] = _recognize_table(_sheet_table(raw))
    if not tables:
        raise ValueError("classeur vide")
    sheets = [name for name, table in tables.items() if _chemistry(table)]
    if sheet is not None and sheet not in sheets:
        raise ValueError(f"pas de chimie dans une feuille « {sheet} ». Feuilles possibles : "
                         + ", ".join(sheets))
    main = sheet or max(tables, key=lambda n: sum(c.canonical is not None for c in tables[n].columns))
    dataset = tables.pop(main)
    dataset.sheet, dataset.sheets = main, sheets
    joined = [name for name, table in tables.items() if _join(dataset, table)]
    apart = [name for name in sheets if name not in (main, *joined)]
    if joined:
        dataset.notes.insert(0, "Feuilles réunies par nom d'échantillon : " + ", ".join([main, *joined]))
    if apart:
        dataset.notes.append(f"Feuille « {main} » lue. Laissées de côté (autres échantillons, noms "
                             "répétés ou mêmes colonnes) : " + ", ".join(apart))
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


def _isotope_notes(dataset: RecognizedDataset) -> list[str]:
    """Which ratio is used when a table gives the measured and the initial one."""
    notes = []
    for ratio in sorted({c.canonical for c in dataset.columns if c.group == "isotope"}):
        found = {c.raw_name: dataset._numbers(c.raw_name)
                 for c in dataset.columns if c.canonical == ratio}
        found = {raw: values for raw, values in found.items() if values.notna().any()}
        if len(found) > 1:
            used = dataset._best(found)
            notes.append(f"{ratio} : colonne « {used} » utilisée, pas "
                         + ", ".join(f"« {raw} »" for raw in found if raw != used))
    return notes


def load(path: str | Path, sheet: str | None = None) -> RecognizedDataset:
    """Load a CSV or Excel file and recognize all geochemical columns.

    sheet : sheet of the workbook to read; by default the one with the most
            recognized columns. `sheets` lists those that hold chemistry.

    Robust to: wrong/auto delimiters, decimal commas, titles above the table,
    blank or ragged rows, UTF-8 BOM and UTF-16, transposed tables, trailing empty
    columns, rows of detection limits, methods or averages, rows that only name the
    group of the next samples, and Excel files with majors and traces on separate sheets. `notes` says what was changed or left out.
    """
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xls"):
        dataset = _load_excel(path, sheet)
    elif sheet is not None:
        raise ValueError("seul un classeur Excel a des feuilles")
    else:
        table = _read_csv_smart(path)
        dataset = _recognize_table(table)
        if wide := table.attrs.pop("wide", None):
            dataset.notes.append("Cellules laissées de côté, à droite du dernier en-tête, lignes : "
                                 + ", ".join(map(str, wide[:10])) + ("…" if len(wide) > 10 else ""))
    dataset.notes += _isotope_notes(dataset) + _limit_notes(dataset)
    return dataset
