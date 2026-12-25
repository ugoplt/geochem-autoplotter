"""
Stratigraphic log: subdivisions and lithology on the left, then curves side by side on the
same scale of depth or height, with bands, arrows and marks across them.
"""
from __future__ import annotations
import re
import textwrap
from dataclasses import dataclass, field, replace

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle
from matplotlib.patheffects import withStroke
from matplotlib.ticker import AutoMinorLocator, MaxNLocator, MultipleLocator, NullLocator

from ..aliases import ALIASES
from ..recognizer import ISOTOPES, LEVELS, MAJOR_OXIDES
from ..style import log_scale, shared_legend
from .ages import RANKS, age_columns, hidden_ages, in_french, match_age, read_ages
from .facies import FRENCH, FaciesBed, color_of, environment_color, match_facies, read_facies
from .lithology import Bed, draw_bed, read_bed
from .pictos import PICTOS, draw_picto
from .profile import _DELTA_RE, _MARK_RE, _NUMBER, _OTHER_RE, _numbers, _settle, _title, _units, profile_columns, read_marks
from .stats import _pick_elements, group_colors

BAND, THIN, ACCENT = "#E6DCCD", "#E8E8E8", "#C4302B"
SERIES = ["#1C1D1A", "#7DC1E3", "#E08A1E", "#3C8D40", "#8A3F78"]
MAX_CURVES = 10
COLUMNS = [*RANKS, "layers", "environment", "facies", "beds", "pictos"]      # beside the curves, each can be hidden

# Inches
_SCALE, _SIDE, _NAMES, _ROW, _PICTO = 0.62, 0.42, 0.6, 0.19, 0.17

_BIG_DELTA_RE = re.compile(r"[DΔ](\d{2,3})\s*([A-Z][a-z]?)\b")
_IF_RE = re.compile(r"(.+?)\s+(?:si|if|where)\s+(.+?)\s*([<>])=?\s*([-−]?\d+(?:[.,]\d+)?)\s*$", re.I)
_TINT_RE = re.compile(r"\s*(#[0-9A-Fa-f]{6})\s*$")
_ENDS_RE = re.compile(rf"\[\s*({_NUMBER})\s*(?:-|–|à|to|,)\s*({_NUMBER})\s*\]")
_QUOTED_RE = re.compile(r"[\"“«]\s*(.*?)\s*[\"”»]")
_DASHES = {"--": r"tirets?|dashed", ":": r"pointilles?|pointillés?|dotted"}


@dataclass
class Series:
    title: str
    unit: str
    values: pd.Series
    name: str = ""                  # written instead of the title and the unit
    color: str | None = None
    style: str = "-"


@dataclass
class Column:
    series: list[Series]
    marks: list[tuple] = field(default_factory=list)
    log: bool = False
    limits: tuple[float, float] | None = None

    @property
    def unit(self) -> str:
        return ", ".join(dict.fromkeys(s.unit for s in self.series if s.unit))


# ── Reading ─────────────────────────────────────────────────────────────────────

def _tint(text: str) -> tuple[str, str | None]:
    """A color ends what is typed: 'Zone 1 #F4C27A' → ('Zone 1', '#F4C27A')."""
    color = _TINT_RE.search(text)
    return (text[:color.start()], color[1]) if color else (text, None)


def _value(number: str) -> float:
    return float(number.replace(",", ".").replace("−", "-"))


def _intervals(text: str) -> list[tuple[float, float, str]]:
    return [(min(a, b), max(a, b), name) for a, b, name in read_marks(text) if b is not None and a != b]


def read_layers(text: str) -> list[tuple[str, list]]:
    """
    'Epoch', then '10 - 20 : Stage 1' under it, one column per heading → [(heading,
    [(start, end, name, color or None)])]. A color ends the line: '10 - 20 : Stage 1 #F4C27A'.
    """
    columns = []
    for line in filter(None, map(str.strip, re.split(r"[;\n]", text or ""))):
        if not _MARK_RE.match(line):
            columns.append((line, []))
            continue
        if not columns:
            columns.append(("", []))
        for start, end, name in _intervals(line):
            columns[-1][1].append((start, end, *_tint(name)))
    return [(name, cells) for name, cells in columns if cells]


def read_beds(text: str) -> list[Bed]:
    """'10 - 12 : sable, glauconie, 80 %' → beds. See lithology.py for the words."""
    return [read_bed(*bed) for bed in _intervals(text)]


def read_key(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """
    'coquilles : Unio shells #AA0000' → ({pattern: its name in the key}, {pattern: its color}).
    Nothing after ':' takes the pattern out of the key.
    """
    names, colors = {}, {}
    for line in filter(None, map(str.strip, re.split(r"[;\n]", text or ""))):
        typed, colon, name = line.partition(":")
        typed, first = _tint(typed)
        name, last = _tint(name.strip())
        bed = read_bed(0, 1, typed)
        pattern = bed.rock or next(iter(bed.symbols), None)
        facies = next(iter(read_facies(f"0 - 1 : {typed}")), None)
        if facies and (facies.environment or facies.code) and (pattern is None or match_facies(typed, [])[1]):
            pattern = facies.name or facies.environment
        age, whole = match_age(typed)
        if pattern is None and whole:
            pattern = age.name
        if pattern is None:
            continue
        if colon and (name or not last):
            names[pattern] = name
        if first or last:
            colors[pattern] = last or first
    return names, colors


def _key(name: str) -> str:
    return re.sub(r"[\s_()\[\]]", "", name.replace("δ", "d").replace("Δ", "D"))


def _find(name: str, df: pd.DataFrame) -> str | None:
    """The column someone means: its whole name, then without its unit, then its start; capitals count first."""
    possible = {c: found[1] if (found := _OTHER_RE.match(c)) else c for c in profile_columns(df)}
    for same in (_key, lambda s: _key(s).lower()):
        wanted = same(name)
        for test in (lambda c: same(c) == wanted, lambda c: same(possible[c]) == wanted):
            if found := next(filter(test, possible), None):
                return found
        started = [c for c in possible if wanted and same(c).startswith(wanted)]
        if len(started) == 1 and len(wanted) > 2:
            return started[0]
    return None


def _shown(df: pd.DataFrame, column: str) -> Series:
    """The values with their unit; elements below 1 ppm are in ppb."""
    values = _numbers(df, column)
    title = _BIG_DELTA_RE.sub(lambda m: "Δ" + "".join("⁰¹²³⁴⁵⁶⁷⁸⁹"[int(d)] for d in m[1]) + m[2], _title(column))
    if column not in ALIASES:
        found = _OTHER_RE.match(column)
        return Series(title, found[2] if found else "", values)
    if column in MAJOR_OXIDES or column in ISOTOPES:
        return Series(title, "wt%" if column in MAJOR_OXIDES else "", values)
    return Series(title, "ppb", values * 1000) if values.max() < 1 else Series(title, "ppm", values)


def _series(text: str, df: pd.DataFrame) -> Series | None:
    """'Hg', 'Hg/TOC', 'Hg/TOC si TOC > 0.5'."""
    if condition := _IF_RE.match(text):
        series, test = _series(condition[1], df), _series(condition[2], df)
        if series is None or test is None:
            return None
        limit = _value(condition[4])
        return Series(series.title, series.unit,
                      series.values.where(test.values > limit if condition[3] == ">" else test.values < limit))
    if column := _find(text, df):
        return _shown(df, column)
    over, slash, under = text.partition("/")
    if not slash or (top := _find(over, df)) is None or (low := _find(under, df)) is None:
        return None
    top, low = _shown(df, top), _shown(df, low)
    units = f"{top.unit}/{low.unit}" if top.unit != low.unit and top.unit and low.unit else ""
    return Series(f"{top.title}/{low.title}", units, top.values / low.values.where(low.values != 0))


def read_curves(text: str, df: pd.DataFrame) -> tuple[list[Column], list[str]]:
    """
    One column per line: 'd13C bulk + d13C n-C27', 'Hg : 50', 'Hg/TOC si TOC > 0.5',
    'D199Hg : -0.1 à 0.1 background', 'TOC log'. After ':', a value to draw as a dashed line
    or an interval as a grey band, in the unit of the axis. → (columns, names not found).
    'Hg "Mercury (ppb)" #AA0000 tirets [0 - 60]' : its name, its color, its dashes and the ends of the axis.
    """
    columns, ignored = [], []
    for line in filter(None, map(str.strip, (text or "").splitlines())):
        own = []                                    # what is between quotes can hold ':' and '+'
        line = _QUOTED_RE.sub(lambda m: own.append(m[1]) or f"\0{len(own) - 1}\0", line)
        names, _, marks = line.partition(" :") if " :" in line else line.partition(":")
        ends = _ENDS_RE.search(names)
        names = _ENDS_RE.sub("", names)
        names, log = re.subn(r"\s+log\b(?=[^+]*$)", "", names, count=1, flags=re.I)
        found = []
        for typed in filter(None, map(str.strip, re.split(r"\s\+\s", names))):
            name, color, style, title = typed, None, "-", ""
            if given := re.search(r"\0(\d+)\0", name):
                name, title = name.replace(given[0], " ").strip(), own[int(given[1])]
            while True:                             # the color and the dashes, in any order
                name, tint = _tint(name)
                dashes = next((s for s, words in _DASHES.items() if re.search(rf"\s(?:{words})$", name, re.I)), None)
                if not tint and not dashes:
                    break
                color = color or tint
                if dashes:
                    name, style = re.sub(r"\s+\S+$", "", name), dashes
            series = _series(name, df)
            if series is None or not series.values.notna().any():
                ignored.append(name)
            else:
                found.append(replace(series, name=title, color=color, style=style))
        if found:
            limits = (_value(ends[1]), _value(ends[2])) if ends else None
            columns.append(Column(found, read_marks(re.sub(r"\0(\d+)\0", lambda m: own[int(m[1])], marks)), bool(log),
                                  limits if limits and limits[0] != limits[1] else None))
    return columns[:MAX_CURVES], ignored


def usual_curves(df: pd.DataFrame) -> str:
    """What is drawn when nothing is asked: the same δ together, other measurements, then elements."""
    deltas, others = {}, []
    for name in profile_columns(df):
        if name in ALIASES:
            continue
        if found := _DELTA_RE.match(name) or _BIG_DELTA_RE.match(name):
            deltas.setdefault(found[0], []).append(name)
        else:
            others.append(name)
    lines = [" + ".join(names[:3]) for names in deltas.values()][:3] + others[:2]
    elements = [c for c in _pick_elements(df, None, 8) if c in ALIASES]
    return "\n".join(lines + elements[:6 - len(lines)])


def _curve_marks(text: str) -> list[tuple]:
    """'Hg | 13 : Peak' → [(name of the curve, start, end or None, text)], as typed: the arrow goes to the second level."""
    found = []
    for line in re.split(r"[;\n]", text or ""):
        name, bar, mark = line.partition("|")
        if bar and name.strip():
            found += [(name.strip(), *m) for m in read_marks(mark) if m[2]]
    return found


# ── Drawing ─────────────────────────────────────────────────────────────────────

def strat_log(df: pd.DataFrame, group_col: str = None, curves: str = "", layers: str = "", beds: str = "",
              marks: str = "", unit: str = "", only: str = None, colors: list[str] = None, points: bool = True,
              key: str = "", key_place: str = "bottom", window: str = "", scale: str = "", step: float = None,
              names: list = None, height: float = 6.4, curve_width: float = 1.65, log_width: float = 0.8,
              layer_width: float = 0.42, line_width: float = 1.4, text: float = 10, heading: float = 10,
              key_size: float = 9, tick_size: float = 9, names_size: float = 7,
              band: str = BAND, accent: str = ACCENT, header: str = None,
              facies: str = "", facies_text: str = "auto", facies_width: float = 0.55,
              picto_size: float = 1.0, language: str = "en",
              ages: str = "", shown: list[str] = None,
              figsize: tuple[float, float] = None) -> plt.Figure:
    """
    Every text holds one thing per line.

    curves : the columns, as read_curves() reads them; the usual ones when empty
    layers : epochs, formations, units…, as read_layers() reads them
    ages   : '10 - 18 : Cenomanian', as read_ages() reads them: columns with the names and the colors of the
             International Chronostratigraphic Chart, with the series and the system of each stage
    beds   : the lithology, as read_beds() reads it
    facies : '10 - 12 : point bar, trough cross-bedding, roots', as read_facies() reads it: a column for the
             environments, one for the facies, and their pictos beside the log
    facies_text : "name", "code" (F1, F2… or the one typed in brackets), or "auto": the code when it was typed or when the name is too long
    facies_width in inches, picto_size : 1 for the usual size; language : "en" or "fr", of the names it writes
    shown  : these columns alone, among COLUMNS: ["period"], ["facies", "pictos"]…; None: all that is typed
    marks  : '11 - 12 : Zone 1' is a band, one without a name is grey, '16 : Level 2' a dashed line;
             'Hg | 13 : Peak' is written on that curve, 'd13C | 15 - 14 : Drop' is an arrow
    unit   : of the levels ("cm", "m"); only : draw this group alone, one core among several
    colors : of the first curve of each column; points : draw the samples too
    key    : other names and colors for the patterns, as read_key() reads them; key_place : "bottom", "right" or "none"
    window : '12 - 14' draws this part alone; scale, step : name of the scale and what separates its graduations
    names  : one per row, written beside the curves (None: not written)
    height, curve_width, log_width, layer_width : in inches, of the section and of its columns
    text, heading, key_size, tick_size, names_size : of the letters, in points
    band, accent : colors of the bands and of the marks; header : color behind the headings, with thicker frames

    A color can end each line: 'Zone 1 #F4C27A'.

    Groups one above the other are a column of subdivisions, unless `layers` says otherwise;
    groups that overlap are several cores, one color each.
    """
    level = next((c for c in LEVELS if c in df.columns and df[c].notna().any()), None)
    if level is None:
        raise ValueError("Depth or Height column required")
    if wrong := [name for name in shown or [] if name not in COLUMNS]:
        raise ValueError(f"The columns need to be among {', '.join(COLUMNS)}, not {', '.join(map(str, wrong))}")
    if names is not None:
        names = pd.Series(list(names), index=df.index, dtype=object)
    if only is not None and group_col in df.columns:
        df = df[df[group_col].astype(str) == str(only)]
    if df[level].nunique() < 2:
        raise ValueError("Logs need at least 2 different levels")
    columns, ignored = read_curves(curves, df)
    if not columns:
        curves = usual_curves(df[df[level].notna()])
        columns, _ = read_curves(curves, df)
    if not columns:
        raise ValueError("At least one column of numbers is required")

    grouped = group_col is not None and group_col in df.columns
    units = _units(df, level, group_col) if grouped else []
    several = units is None
    layers, beds, facies, ages = read_layers(layers), read_beds(beds), read_facies(facies), read_ages(ages)
    typed_layers = bool(layers)
    if not layers and units and len(units) > 1:
        layers = [(str(group_col).replace("_", " "), [(a, b, str(name), None) for a, b, name in units])]

    # The section can go farther than its samples, but a slip of the keyboard does not stretch it
    low, high = float(df[level].min()), float(df[level].max())
    span = high - low
    ends = [v for _, cells in layers for a, b, *_ in cells for v in (a, b)] + [v for bed in [*beds, *facies, *ages] for v in (bed.start, bed.end)]
    layers, beds = (some if shown is None or name in shown else [] for some, name in ((layers, "layers"), (beds, "beds")))
    if shown is not None and "pictos" not in shown:
        facies = [replace(bed, pictos=[]) for bed in facies]
    ends = [v for v in ends if low - span <= v <= high + span]
    low, high = min([low, *ends]), max([high, *ends])
    pad = 0.015 * (high - low)
    limits = (high + pad, low - pad) if level == "Depth" else (low - pad, high + pad)
    seen = df[level].notna()
    if part := next(iter(_intervals(window)), None):
        inside = df[level].between(*part[:2])
        if inside.any():
            limits, seen = (part[1::-1] if level == "Depth" else part[:2]), inside
        else:
            ignored = [*ignored, window.strip()]
    top, bottom = max(limits), min(limits)
    layers = [(name, [c for c in cells if c[1] > bottom and c[0] < top]) for name, cells in layers]
    beds, facies, ages = ([bed for bed in some if bed.end > bottom and bed.start < top] for some in (beds, facies, ages))

    bands = [(max(a, bottom), min(b, top), *_tint(name)) for a, b, name in _intervals(marks) if b > bottom and a < top]
    levels = [(a, *_tint(name)) for a, b, name in read_marks(marks) if b is None and bottom <= a <= top]
    called, tints = read_key(key)
    french = language == "fr"

    def called_(name):
        return called.get(name, FRENCH.get(name) or in_french(name) or name if french else name)

    # ── Ages: their columns, and in the key those too thin for their name ──
    def tall_of(a, b):
        return height * (min(b, top) - max(a, bottom)) / (top - bottom)

    not_ages = list(dict.fromkeys(age.typed for age in ages if age.unit is None and not age.color))
    columns_of_ages, too_thin = [], {}
    for rank, cells in age_columns(ages, shown, tints):
        written = []
        for a, b, name, color in cells:
            fits = _name_that_fits(called_(name) or name, layer_width, tall_of(a, b), 0 if key_place == "none" else 5)
            written.append((a, b, fits, color))
            if not fits:
                too_thin[name] = color or "#FFFFFF"
        columns_of_ages.append((RANKS[rank][french], layer_width, written))
    layers = [(name, [(a, b, words, color or _age_color(words, tints)) for a, b, words, color in cells]) for name, cells in layers]

    # ── Facies: two more columns, and the pictos beside the section ──
    codes, unread = _codes(facies), list(dict.fromkeys(word for bed in facies for word in bed.unread))
    environments = _merged(facies) if shown is None or "environment" in shown else []
    columns_of_facies = []
    if environments:
        columns_of_facies.append(("Milieu" if french else "Environment", layer_width,
                                  [(a, b, _name_that_fits(called_(name), layer_width, tall_of(a, b),
                                                          0 if key_place == "none" else 5), environment_color(name, tints))
                                   for a, b, name in environments]))
    if (shown is None or "facies" in shown) and any(bed.name for bed in facies):
        written = {id(bed): _facies_words(bed, called_(bed.name), codes, facies_text, facies_width,
                                          tall_of(bed.start, bed.end), text)
                   for bed in facies if bed.name}
        columns_of_facies.append(("Faciès" if french else "Facies", facies_width,
                                  [(bed.start, bed.end, written[id(bed)], color_of(bed, tints)) for bed in facies if bed.name]))
        coded = any(w == codes[bed.name] for bed in facies if bed.name for w in [written[id(bed)]])
    else:
        coded = False
    of_layers = [f"layers:{i}" if typed_layers else "units" for i in range(len(layers))]
    zones = ["ages"] * len(columns_of_ages) + of_layers + ["facies"] * len(columns_of_facies)      # what each column holds
    layers = columns_of_ages + [(name, layer_width, cells) for name, cells in layers] + columns_of_facies
    beside_log = _PICTO * picto_size * min(max((len(bed.pictos) for bed in facies), default=0), 3)
    beside_log += 0.08 * bool(beside_log)

    # ── Widths and heights, in inches ──
    side = _SIDE * any(bed.label for bed in beds)
    tags = names[seen & names.notna()] if names is not None else pd.Series(dtype=object)
    named = min(0.3 + 0.6 * names_size / 72 * max(map(len, map(str, tags))), 2) if len(tags) else 0
    left = sum(wide for _, wide, _ in layers) + _SCALE + (log_width + side) * bool(beds) + beside_log + named + 0.08
    longest = max((len(name) for _, *_, name, _ in bands + levels), default=0)
    aside = max(_NAMES, 0.2 + 0.6 * 1.1 * text / 72 * longest) if longest else 0
    row = _ROW * max(key_size / 9, 1)
    rows = max(len(c.series) if len(c.series) > 1 else 0 for c in columns)
    ticks, line = 0.3 * max(tick_size / 9, 1), 0.25 * max(heading / 10, 1)
    said = {"Depth": "Profondeur", "Height": "Hauteur"}[level] if french else level
    named_scale = scale or (f"{said} ({unit})" if unit else said)
    tall = 0.15 + 0.6 * heading / 72 * max(map(len, [named_scale, *(name for name, _, _ in layers)]))
    head = max(ticks + line + 0.07 + row * rows, 0.95 if layers else 0.7, min(tall, 1.8))
    drawn = list(dict.fromkeys(bed.rock for bed in beds if bed.rock)) + \
        list(dict.fromkeys([s for bed in beds for s in bed.symbols] + [s for bed in facies for s in bed.pictos]))
    entries = _key_entries(drawn, too_thin, facies, called_) if key_place != "none" else []
    entries = [entry for entry in entries if shown is None or entry[1] not in ("environment", "facies") or entry[1] in shown]
    wide = [0.56 + 0.072 * key_size / 9 * len(called_(name)) for name, *_ in entries]
    line_of_key = 0.29 * max(key_size / 9, 1)
    width = left + curve_width * len(columns) + aside
    if beside := key_place == "right" and bool(entries):
        tall_key = max(int((head + height) // line_of_key), 1)
        spots = [divmod(i, tall_key)[::-1] for i in range(len(entries))]
        columns_of_key = _columns_of_key(spots, wide)
        key_lefts, foot = width + 0.15 + np.cumsum([0, *columns_of_key]), 0.12
        width = key_lefts[-1]
    else:
        width = max([width, *(w + 0.08 for w in wide)])
        for per_row in range(max(len(entries), 1), 0, -1):          # as many columns as the names allow
            spots = _spots(entries, per_row)
            columns_of_key = _columns_of_key(spots, wide)
            if sum(columns_of_key) <= width - 0.08:
                break
        spare = min((width - 0.08 - sum(columns_of_key)) / max(len(columns_of_key), 1), 0.5)
        key_lefts = 0.08 + np.cumsum([0, *(w + spare for w in columns_of_key)])
        foot = 0.12 + (0.16 + line_of_key * (spots[-1][0] + 1) if entries else 0)
    whole = head + height + foot

    fig = plt.figure(figsize=figsize or (width, whole))
    page = fig.add_axes([0, 0, 1, 1], label="page")
    page.set(xlim=(0, width), ylim=(0, whole))
    page.axis("off")
    base, roof = foot, foot + height
    frame = 1.6 if header else 1.0

    def at(value):
        return base + height * (value - limits[0]) / (limits[1] - limits[0])

    def behind(x0, y0, x1, y1):
        """The heading of a column, in the look of a poster."""
        if header:
            page.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=header, edgecolor="black", lw=frame, zorder=0.4))

    def rule(xs, ys, **kw):
        page.plot(xs, ys, **{"color": "black", "lw": frame, "gid": "reference", "zorder": 4, "solid_capstyle": "butt", **kw})

    def cell(x0, y0, x1, y1, words, turned=False, **kw):
        """A text that shrinks to stay inside."""
        if not words:
            return
        written = fig.text((x0 + x1) / 2 / width, (y0 + y1) / 2 / whole, words, ha="center", va="center",
                           rotation=90 if turned else 0, multialignment="center", **{"fontsize": heading, **kw})
        written._lines = "\n" in words          # already cut to fit
        written._cell = (x0 / width, y0 / whole, x1 / width, y1 / whole)

    # ── Subdivisions ──
    x, held = 0.0, []
    for zone, (name, wide, cells) in zip(zones, layers):
        held.append((zone, x, x + wide))
        behind(x, roof, x + wide, roof + head)
        cell(x, roof, x + wide, roof + head, name, turned=True)
        for a, b, words, color in cells:
            y0, y1 = sorted((at(max(a, bottom)), at(min(b, top))))
            if y1 <= y0:
                continue
            if color:
                page.add_patch(Rectangle((x, y0), wide, y1 - y0, facecolor=color, lw=0, zorder=1))
            rule([x, x + wide, x + wide, x, x], [y0, y0, y1, y1, y0], lw=0.8)
            cell(x, y0, x + wide, y1, words, turned=y1 - y0 > wide and len(words) > 3, fontsize=text, color=_readable_on(color))
        rule([x, x], [base, roof])
        x += wide
        rule([x, x], [base, roof])

    # ── Scale ──
    cell(x, roof, x + _SCALE - 0.1, roof + head, named_scale, turned=True)
    scale = fig.add_axes([x / width, base / whole, _SCALE / width, height / whole], label="scale")
    scale.set(ylim=limits, xticks=[], facecolor="none")
    scale.spines[["top", "bottom", "left"]].set_visible(False)
    if step and step > 0 and (top - bottom) / step <= 80:
        scale.yaxis.set_major_locator(MultipleLocator(step))
    else:
        scale.yaxis.set_major_locator(MaxNLocator(max(round(2.2 * height), 3), steps=[1, 2, 5, 10]))
    scale.yaxis.set_minor_locator(AutoMinorLocator(5))
    scale.yaxis.tick_right()
    scale.tick_params(axis="y", which="both", direction="in", left=False, right=True, labelright=False, labelleft=False)
    scale.tick_params(axis="y", which="major", length=8, width=1)
    scale.tick_params(axis="y", which="minor", length=4, width=0.7)
    scale.tick_params(axis="y", labelright=True, pad=-12)
    for tick in scale.yaxis.get_major_ticks():
        tick.label2.set_ha("right")
    held.append(("scale", x, x + _SCALE))
    x += _SCALE

    # ── Lithology ──
    gaps = []
    if beds:
        for bed in beds:
            y0, y1 = sorted((at(max(bed.start, bottom)), at(min(bed.end, top))))
            if y1 <= y0:
                continue
            draw_bed(page, x, y0, x + log_width * bed.width, y1, bed.rock, bed.symbols, bed.color or tints.get(bed.rock), tints)
            if bed.rock == "Gap":
                gaps.append((bed.start, bed.end))
            if bed.label:
                page.text(x + log_width + 0.05, (y0 + y1) / 2, bed.label, va="center", fontsize=0.9 * text, fontweight="bold", zorder=5)
        held.append(("beds", x, x + log_width + side))
        x += log_width + side
    if beside_log:
        held.append(("pictos", x, x + beside_log))
    for bed in facies:
        if bed.pictos:
            y0, y1 = sorted((at(max(bed.start, bottom)), at(min(bed.end, top))))
            for name, (px, py, size) in zip(bed.pictos, _places_of_pictos(len(bed.pictos), beside_log - 0.08, y1 - y0, picto_size)):
                draw_picto(page, name, [(x + 0.08 + px, y0 + py)], tints.get(name) or PICTOS[name].color or "black", size=size)
    x = left
    right = left + curve_width * len(columns)

    # ── Names of the samples ──
    if len(tags):
        order = df[level][tags.index].map(at).to_numpy(float).argsort(kind="stable")
        places = np.asarray([at(v) for v in df[level][tags.index]])[order]
        size = min(names_size, height * 72 / 1.2 / len(tags))
        for name, y, free in zip(tags.to_numpy()[order], places, _apart(places, 1.2 * size / 72, base, roof)):
            page.text(left - 0.2, free, str(name), ha="right", va="center", fontsize=size, zorder=5)
            rule([left - 0.18, left - 0.04, left], [free, y, y], lw=0.4, color="0.4")

    # ── Bands and levels, across the curves ──
    for a, b, name, color in bands:
        y0, y1 = sorted((at(a), at(b)))
        page.add_patch(Rectangle((left, y0), right - left, y1 - y0, facecolor=color or (band if name else THIN), lw=0,
                                 zorder=0.5 if name else 0.6))
        if name:
            page.text(right + 0.1, (y0 + y1) / 2, name, color=accent, va="center", fontsize=1.1 * text, zorder=5)
    for value, name, color in levels:
        rule([left, right], [at(value)] * 2, color=color or accent, ls=(0, (6, 3)), lw=1.0)
        page.text(right + 0.1, at(value), name, color=color or accent, va="center", fontsize=1.1 * text, zorder=5)
    rule([left, right], [roof, roof])
    rule([left, right], [base, base])

    # ── Curves ──
    group_color = group_colors(df, group_col) if several else {}
    asked = _curve_marks(marks)
    for i, column in enumerate(columns):
        x0 = left + i * curve_width
        rule([x0, x0], [base, roof])
        ax = fig.add_axes([x0 / width, base / whole, curve_width / width, height / whole], label=f"curves {i}")
        ax.set(ylim=limits, facecolor="none", yticks=[])
        ax.yaxis.set_minor_locator(NullLocator())
        for spine in ax.spines.values():
            spine.set_visible(False)
        every = pd.concat([s.values[seen] for s in column.series])
        _scale(ax, every if every.notna().any() else pd.concat([s.values for s in column.series]), column, curve_width)
        common = _common([s.title for s in column.series])
        under = roof + ticks + row * (len(column.series) if len(column.series) > 1 else 0)
        behind(x0, roof + ticks - 0.04, x0 + curve_width, roof + head)
        alone = column.series[0] if len(column.series) == 1 else None
        cell(x0 + 0.05, under, x0 + curve_width - 0.05, under + line, alone.name if alone and alone.name else
             (alone.title if alone else common) + (f" ({column.unit})" if column.unit else ""))

        lines = []
        for j, series in enumerate(column.series):
            color = series.color or (colors[i % len(colors)] if colors and not j else SERIES[j % len(SERIES)])
            if len(column.series) > 1:
                y = roof + ticks + row * (len(column.series) - j - 0.5)
                rule([x0 + 0.12, x0 + 0.38], [y, y], color=color, lw=1.8, ls=series.style)
                name = series.name or (series.title.removeprefix(common).strip() if common else series.title)
                page.text(x0 + 0.45, y, name or series.title, va="center", fontsize=key_size, zorder=5)
            table = pd.DataFrame({"level": df[level], "value": series.values if not column.log else series.values.where(series.values > 0)})
            for group, places in df.groupby(group_col).groups.items() if several else [(None, df.index)]:
                ink = group_color.get(group, color)
                curve = table.loc[places].dropna().groupby("level")["value"].median()
                lines.append((series, curve))
                for piece in _pieces(curve, gaps):
                    ax.plot(piece, piece.index, color=ink, lw=line_width, zorder=2,
                            ls="--" if several and j and series.style == "-" else series.style,
                            label="_curve", gid="reference", solid_joinstyle="round")
            for group, rows_ in table.groupby(df[group_col]) if grouped and points else [("_samples", table)] if points else []:
                ax.scatter(rows_["value"], rows_["level"], s=20, zorder=3, lw=0.5, edgecolors="black",
                           color=group_color.get(group, color), gid=f"group:{group}" if grouped else "group:_samples",
                           label=str(group) if several and not i and not j else "_samples")
        if several and not points:
            for group, ink in group_color.items():
                ax.plot([], [], color=ink, lw=line_width, label=str(group) if not i else "_none", gid="reference")

        for a, b, name in column.marks:
            name, color = _tint(name)
            if b is None:
                ax.axvline(a, color=color or "0.35", lw=0.9, ls=(0, (6, 4)), zorder=1, gid="reference")
            else:
                ax.axvspan(a, b, color=color or "0.8", lw=0, zorder=0.8)
            if name:
                ax.annotate(name, (a if b is None else (a + b) / 2, 0), xycoords=("data", "axes fraction"), xytext=(0, 4),
                            textcoords="offset points", ha="center", va="bottom", fontsize=0.8 * text, annotation_clip=False,
                            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1})
        for name, a, b, words in asked:
            wanted, (words, color) = _series(name, df), _tint(words)
            curve = next((c for s, c in lines if wanted is not None and s.title == wanted.title), None)
            if curve is not None and len(curve):
                _mark(ax, curve, [c for _, c in lines if len(c)], a, b, words, color or accent, (bottom, top), text, curve_width)
    rule([right, right], [base, roof])

    # ── What the patterns mean ──
    for (name, kind, bed), (i, j) in zip(entries, spots):
        x0 = key_lefts[j]
        y0 = (whole if beside else foot - 0.16) - line_of_key * (i + 1)
        if kind != "pattern":
            page.add_patch(Rectangle((x0, y0), 0.36, 0.21, lw=0.8, edgecolor="black", zorder=3,
                                     facecolor=bed if kind == "age" else environment_color(name, tints) if kind == "environment" else color_of(bed, tints)))
            if kind == "facies" and coded:
                page.text(x0 + 0.18, y0 + 0.105, codes[name], va="center", ha="center", zorder=5,
                          fontsize=min(0.85 * key_size, 0.32 * 72 / 0.65 / len(codes[name])))
            page.text(x0 + 0.44, y0 + 0.105, called_(name), va="center", fontsize=key_size, zorder=5,
                      fontweight="bold" if kind == "environment" else "normal")
            continue
        if name in PICTOS:
            page.add_patch(Rectangle((x0, y0), 0.36, 0.21, lw=0.8, edgecolor="black", zorder=3, facecolor="white"))
            draw_picto(page, name, [(x0 + 0.18, y0 + 0.105)], tints.get(name) or PICTOS[name].color or "black", size=1.4)
            page.text(x0 + 0.44, y0 + 0.105, called_(name), va="center", fontsize=key_size, zorder=5)
            continue
        found = next((bed for bed in beds if bed.rock == name), None)
        draw_bed(page, x0, y0, x0 + 0.36, y0 + 0.21, name, color=tints.get(name) or found.color, inks=tints)
        page.text(x0 + 0.44, y0 + 0.105, called_(name), va="center", fontsize=key_size, zorder=5)

    fig._settle, fig._ignored, fig._own_colors, fig._unread, fig._not_ages = _settle_log, ignored, not several, unread, not_ages
    fig._hidden_ages = hidden_ages(ages, shown)
    fig._zones = {"ends": (low, high) if part is None or not inside.any() else (bottom, top),
                  "columns": [*held, ("curves", left, right)], "curves": curves}
    _settle_log(fig)
    if several:
        shared_legend(fig)
    return fig


def _age_color(name: str, tints: dict[str, str]) -> str | None:
    """The color of the chart for a subdivision typed by hand, when its name is one of an age."""
    age, _ = match_age(name)
    return tints.get(age.name, age.color) if age else None


def _readable_on(color: str | None) -> str:
    """Black letters, or white ones on a dark color."""
    light = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in to_rgb(color or "white")]
    return "white" if np.dot([0.2126, 0.7152, 0.0722], light) < 0.12 else "black"


def _codes(facies: list[FaciesBed]) -> dict[str, str]:
    """{facies: its code}: published, typed in brackets, or F1, F2… from the top of what is typed."""
    codes = {bed.name: bed.code for bed in reversed(facies) if bed.name and bed.code}
    free = (f"F{i}" for i in range(1, 2 * len(facies) + 2) if f"F{i}" not in codes.values())
    for bed in facies:
        if bed.name and bed.name not in codes:
            codes[bed.name] = next(free)
    return codes


def _merged(facies: list[FaciesBed]) -> list[tuple[float, float, str]]:
    """The environments, those that touch in one piece."""
    merged = []
    for bed in sorted((bed for bed in facies if bed.environment), key=lambda bed: bed.start):
        if merged and merged[-1][2] == bed.environment and bed.start <= merged[-1][1] + 1e-9:
            merged[-1][1] = max(merged[-1][1], bed.end)
        else:
            merged.append([bed.start, bed.end, bed.environment])
    return [tuple(m) for m in merged]


def _facies_words(bed, name, codes, wanted, width, tall, size) -> str:
    """What is written in a cell: the name on lines that fit, or its code when the letters would be too small."""
    if wanted == "code" or wanted == "auto" and bed.code or not name:
        return codes[bed.name]
    return _name_that_fits(name, width, tall, 0 if wanted == "name" else min(6, size)) or codes[bed.name]


def _name_that_fits(name, width, tall, smallest) -> str:
    """The name on lines that let it be the largest, or nothing when its letters would be too small."""
    if not name:
        return ""
    best = (0, name)
    long, short = max(width, tall), min(width, tall)
    for lines in range(1, 5):
        cut = textwrap.wrap(name, max(-(-len(name) // lines), max(map(len, name.split()))), break_long_words=False)
        best = max(best, (72 * min(0.92 * long / (0.6 * max(map(len, cut))), 0.94 * short / (1.25 * len(cut))), "\n".join(cut)))
    return best[1] if best[0] >= smallest else ""


def _places_of_pictos(count, width, tall, size) -> list[tuple[float, float, float]]:
    """[(x, y, size)] in a cell, in rows from its middle, smaller when the bed is thin."""
    room = _PICTO * size
    per_row = max(int(width / room + 0.01), 1)
    rows = -(-count // per_row)
    if rows * room > tall:                          # one row, then as small as needed
        shrink = max(min(tall / (rows * room), 1), 0.35)
        room, size = room * shrink, size * shrink
        per_row = max(int(width / room + 0.01), 1)
        rows = -(-count // per_row)
    return [((i % per_row + 0.5) * room, tall / 2 + ((rows - 1) / 2 - i // per_row) * room, size) for i in range(count)]


def _key_entries(patterns, ages, facies, called) -> list[tuple]:
    """[(name, "pattern", "age", "environment" or "facies", its color or its bed)]: the facies stand after their environment."""
    entries = [(name, "pattern", None) for name in patterns] + [(name, "age", color) for name, color in ages.items()]
    for environment in dict.fromkeys(bed.environment for bed in facies):
        if environment:
            entries.append((environment, "environment", None))
        kept = {bed.name: bed for bed in reversed(facies) if bed.environment == environment and bed.name}
        entries += [(name, "facies", kept[name]) for name in dict.fromkeys(bed.name for bed in facies) if name in kept]
    return [entry for entry in entries if called(entry[0])]


def _spots(entries, per_row) -> list[tuple[int, int]]:
    """(row, column) of each entry: an environment begins a row and keeps its facies on its right."""
    spots, row, column, first, before = [], 0, 0, 0, None
    for _, kind, _ in entries:
        starts = kind == "environment" or kind == "facies" and before in ("pattern", "age")
        if column == per_row or spots and starts:
            row, column = row + 1, 0 if starts else first
        first = 1 if kind == "environment" and per_row > 1 else 0 if starts else first
        spots.append((row, column))
        column, before = column + 1, kind
    return spots


def _columns_of_key(spots, widths) -> list[float]:
    """How wide each column of the key is."""
    return [max(w for (_, j), w in zip(spots, widths) if j == column) for column in range(max((j for _, j in spots), default=-1) + 1)]


def _settle_log(fig):
    """The texts in their cells, then no graduation written over another."""
    _settle(fig)
    renderer, kept = fig.canvas.get_renderer(), []
    axes = [ax.xaxis for ax in fig.axes if ax.get_label().startswith("curves")]
    for axis, ticks in [(axis, axis.get_major_ticks()) for axis in axes] + [(axis, axis.get_minor_ticks()) for axis in axes]:
        for tick in ticks:
            tick.label2.set_visible(True)
        axis.get_tightbbox(renderer)                # puts every graduation in its place
        low, high = sorted(axis.get_view_interval())
        for tick in ticks:
            box = tick.label2.get_window_extent(renderer)
            if low <= tick.get_loc() <= high and tick.label2.get_text():
                if any(box.overlaps(other) for other in kept):
                    tick.label2.set_visible(False)
                else:
                    kept.append(box.padded(0.03 * fig.dpi))


def _apart(places: np.ndarray, gap: float, low: float, high: float) -> np.ndarray:
    """Sorted places moved as little as possible to be `gap` apart, between two ends."""
    steps = gap * np.arange(len(places))
    blocks = []                                     # [mean, count]: what touches moves together
    for value in places - steps:
        blocks.append([value, 1])
        while len(blocks) > 1 and blocks[-2][0] >= blocks[-1][0]:
            (a, n), (b, m) = blocks[-2:]
            blocks[-2:] = [[(a * n + b * m) / (n + m), n + m]]
    moved = np.repeat([mean for mean, _ in blocks], [count for _, count in blocks])
    return np.clip(moved, low, max(high - steps[-1], low)) + steps


def _common(titles: list[str]) -> str:
    """What several names start with, whole words only: 'δ¹³C' for 'δ¹³C bulk' and 'δ¹³C n-C27'."""
    if len(titles) < 2:
        return ""
    words = [t.split() for t in titles]
    same = [w[0] for w in zip(*words) if len(set(w)) == 1]
    kept = []
    for word, pair in zip(same, zip(*words)):
        if len(set(pair)) > 1:
            break
        kept.append(word)
    return " ".join(kept)


def _scale(ax, values, column, width):
    values = values[np.isfinite(values)]
    if column.log and (values > 0).any():
        values = values[values > 0]
        low, high = values.min() / 1.4, values.max() * 1.4
        if column.limits:
            ends = [v if v > 0 else min(low, max(column.limits) / 10) for v in column.limits]
            low, high = ends if max(column.limits) > 0 and ends[0] != ends[1] else (low, high)
        ax.set_xlim(low, high)
        log_scale(ax, "x")
    else:
        given = [v for a, b, _ in column.marks for v in (a, b) if v is not None]
        low, high = float(values.min()), float(values.max())
        reach = high - low or abs(high) or 1
        given = [v for v in given if low - reach <= v <= high + reach]
        low, high = min([low, *given]), max([high, *given])
        if 0 <= low < 0.6 * high:
            low = 0.0
        elif low == high:
            low, high = low - reach / 2, high + reach / 2
        ax.set_xlim(column.limits or (low - 0.05 * (high - low), high + 0.05 * (high - low)))
        ax.xaxis.set_major_locator(MaxNLocator(max(round(2.4 * width), 2), steps=[1, 2, 5, 10]))
        ax.xaxis.set_minor_locator(AutoMinorLocator(2))
    ax.xaxis.tick_top()
    ax.tick_params(axis="x", which="both", direction="out", top=True, bottom=False, labelbottom=False)
    if not column.log:                              # the ends clear of the next column
        low, high = ax.get_xlim()
        ticks = [t for t in ax.get_xticks() if min(low, high) <= t <= max(low, high)]
        ax.set_xticks(ticks)
        for value, tick in zip(ticks, ax.xaxis.get_major_ticks()):
            place = (value - low) / (high - low)
            tick.label2.set_ha("left" if place < 0.1 else "right" if place > 0.9 else "center")


def _pieces(curve: pd.Series, gaps: list) -> list[pd.Series]:
    """The curve, cut where nothing was recovered."""
    middle = curve.index.to_numpy(float)
    inside = np.zeros(len(curve), bool)
    part = np.zeros(len(curve), int)
    for a, b in gaps:
        inside |= (middle > a) & (middle < b)
        part += middle >= b
    return [piece for _, piece in curve[~inside].groupby(part[~inside])]


def _mark(ax, curve, others, a, b, words, color, limits, size, width):
    """A name at a level of the curve, or an arrow from a level to another, where the curves leave room."""
    def share(values):
        places = np.column_stack([values, np.full(len(values), limits[0])])
        return ax.transAxes.inverted().transform(ax.transData.transform(places))[:, 0]

    def around(low, high, curves):
        """Places of the curves between two levels, from 0 to 1 across the column."""
        levels = np.linspace(low, high, 25)
        return share(np.concatenate([np.interp(levels, c.index.to_numpy(float), c.to_numpy(float)) for c in curves]))

    halo = [withStroke(linewidth=2.5, foreground="white")]
    if b is None:
        if not limits[0] <= a <= limits[1]:
            return
        value = float(np.interp(a, curve.index.to_numpy(float), curve.to_numpy(float)))
        reach = 0.013 * (limits[1] - limits[0])
        near, here = around(a - reach, a + reach, [curve]), share([value])[0]
        right = near.max() < 0.8
        offset = ((near.max() if right else near.min()) - here) * width * 72 + (7 if right else -7)
        ax.annotate(words, (value, a), xytext=(offset, 0), textcoords="offset points", va="center",
                    ha="left" if right else "right", fontsize=size, color=color, zorder=5, path_effects=halo)
        return
    if max(a, b) <= limits[0] or min(a, b) >= limits[1]:
        return
    a, b = (float(np.clip(v, *limits)) for v in (a, b))
    taken = around(min(a, b), max(a, b), others)
    # the name stands on the left of the arrow: together they are 0.15 wide
    x = max(np.linspace(0.17, 0.95, 40), key=lambda x: (min(np.abs(np.clip(taken, x - 0.15, x + 0.03) - taken).min(), 0.12), x))
    where = ax.get_yaxis_transform()
    ax.annotate("", (x, b), (x, a), xycoords=where, textcoords=where, annotation_clip=False, zorder=5,
                arrowprops={"arrowstyle": "->", "color": color, "lw": 1.8, "shrinkA": 0, "shrinkB": 0,
                            "ls": "--" if words.endswith("?") else "-"})
    ax.annotate(words, (x, (a + b) / 2), xycoords=where, xytext=(-4, 0), textcoords="offset points", rotation=90,
                ha="right", va="center", fontsize=size, color=color, zorder=5, path_effects=halo)
