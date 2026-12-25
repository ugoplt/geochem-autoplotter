"""
Stratigraphic log: subdivisions and lithology on the left, then curves side by side on the
same scale of depth or height, with bands, arrows and marks across them.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle
from matplotlib.patheffects import withStroke
from matplotlib.ticker import AutoMinorLocator, MaxNLocator, NullLocator

from ..aliases import ALIASES
from ..recognizer import ISOTOPES, LEVELS, MAJOR_OXIDES
from ..style import log_scale, shared_legend
from .lithology import Bed, draw_bed, read_bed
from .profile import _DELTA_RE, _MARK_RE, _OTHER_RE, _numbers, _settle, _title, _units, profile_columns, read_marks
from .stats import _pick_elements, group_colors

BAND, THIN, ACCENT = "#E6DCCD", "#E8E8E8", "#C4302B"
SERIES = ["#1C1D1A", "#7DC1E3", "#E08A1E", "#3C8D40", "#8A3F78"]
MAX_CURVES = 10

# Inches
_LAYER, _SCALE, _LOG, _SIDE, _CURVE, _NAMES, _BODY = 0.42, 0.62, 0.8, 0.42, 1.65, 0.6, 6.4
_ROW = 0.19

_BIG_DELTA_RE = re.compile(r"[DΔ](\d{2,3})\s*([A-Z][a-z]?)\b")
_IF_RE = re.compile(r"(.+?)\s+(?:si|if|where)\s+(.+?)\s*([<>])=?\s*([-−]?\d+(?:[.,]\d+)?)\s*$", re.I)


@dataclass
class Series:
    title: str
    unit: str
    values: pd.Series


@dataclass
class Column:
    series: list[Series]
    marks: list[tuple] = field(default_factory=list)
    log: bool = False

    @property
    def unit(self) -> str:
        return ", ".join(dict.fromkeys(s.unit for s in self.series if s.unit))


# ── Reading ─────────────────────────────────────────────────────────────────────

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
            color = re.search(r"\s*(#[0-9A-Fa-f]{6})$", name)
            columns[-1][1].append((start, end, name[:color.start()] if color else name, color[1] if color else None))
    return [(name, cells) for name, cells in columns if cells]


def read_beds(text: str) -> list[Bed]:
    """'10 - 12 : sable, glauconie, 80 %' → beds. See lithology.py for the words."""
    return [read_bed(*bed) for bed in _intervals(text)]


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
        limit = float(condition[4].replace(",", ".").replace("−", "-"))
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
    """
    columns, ignored = [], []
    for line in filter(None, map(str.strip, (text or "").splitlines())):
        names, _, marks = line.partition(" :") if " :" in line else line.partition(":")
        log = re.search(r"\s+log\s*$", names, re.I)
        found = []
        for name in filter(None, map(str.strip, re.split(r"\s\+\s", names[:log.start()] if log else names))):
            series = _series(name, df)
            if series is None or not series.values.notna().any():
                ignored.append(name)
            else:
                found.append(series)
        if found:
            columns.append(Column(found, read_marks(marks), bool(log)))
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
              band: str = BAND, accent: str = ACCENT, figsize: tuple[float, float] = None) -> plt.Figure:
    """
    Every text holds one thing per line.

    curves : the columns, as read_curves() reads them; the usual ones when empty
    layers : epochs, formations, units…, as read_layers() reads them
    beds   : the lithology, as read_beds() reads it
    marks  : '11 - 12 : Zone 1' is a band, one without a name is grey, '16 : Level 2' a dashed line;
             'Hg | 13 : Peak' is written on that curve, 'd13C | 15 - 14 : Drop' is an arrow
    unit   : of the levels ("cm", "m"); only : draw this group alone, one core among several
    colors : of the first curve of each column; points : draw the samples too

    Groups one above the other are a column of subdivisions, unless `layers` says otherwise;
    groups that overlap are several cores, one color each.
    """
    level = next((c for c in LEVELS if c in df.columns and df[c].notna().any()), None)
    if level is None:
        raise ValueError("Depth or Height column required")
    if only is not None and group_col in df.columns:
        df = df[df[group_col].astype(str) == str(only)]
    if df[level].nunique() < 2:
        raise ValueError("Logs need at least 2 different levels")
    columns, ignored = read_curves(curves, df)
    if not columns:
        columns, _ = read_curves(usual_curves(df[df[level].notna()]), df)
    if not columns:
        raise ValueError("At least one column of numbers is required")

    grouped = group_col is not None and group_col in df.columns
    units = _units(df, level, group_col) if grouped else []
    several = units is None
    layers, beds = read_layers(layers), read_beds(beds)
    if not layers and units and len(units) > 1:
        layers = [(str(group_col).replace("_", " "), [(a, b, str(name), None) for a, b, name in units])]

    # The section can go farther than its samples, but a slip of the keyboard does not stretch it
    low, high = float(df[level].min()), float(df[level].max())
    span = high - low
    ends = [v for _, cells in layers for a, b, *_ in cells for v in (a, b)] + [v for bed in beds for v in (bed.start, bed.end)]
    ends = [v for v in ends if low - span <= v <= high + span]
    low, high = min([low, *ends]), max([high, *ends])
    pad = 0.015 * (high - low)
    limits = (high + pad, low - pad) if level == "Depth" else (low - pad, high + pad)
    top, bottom = max(limits), min(limits)

    bands = [(max(a, bottom), min(b, top), name) for a, b, name in _intervals(marks) if b > bottom and a < top]
    levels = [(a, name) for a, b, name in read_marks(marks) if b is None and bottom <= a <= top]

    # ── Widths and heights, in inches ──
    side = _SIDE * any(bed.label for bed in beds)
    left = _LAYER * len(layers) + _SCALE + (_LOG + side) * bool(beds) + 0.08
    aside = _NAMES * any(name for *_, name in bands + levels)
    width = left + _CURVE * len(columns) + aside
    rows = max(len(c.series) if len(c.series) > 1 else 0 for c in columns)
    head = max(0.62 + _ROW * rows, 0.95 if layers else 0.7)
    drawn = list(dict.fromkeys(bed.rock for bed in beds if bed.rock)) + \
        list(dict.fromkeys(s for bed in beds for s in bed.symbols))
    per_row = max(int((width - 0.08) // (0.62 + 0.085 * max(map(len, drawn), default=1))), 1)
    foot = 0.12 + (0.16 + 0.29 * -(-len(drawn) // per_row) if drawn else 0)
    height = head + _BODY + foot

    fig = plt.figure(figsize=figsize or (width, height))
    page = fig.add_axes([0, 0, 1, 1], label="page")
    page.set(xlim=(0, width), ylim=(0, height))
    page.axis("off")
    base, roof = foot, foot + _BODY

    def at(value):
        return base + _BODY * (value - limits[0]) / (limits[1] - limits[0])

    def rule(xs, ys, **kw):
        page.plot(xs, ys, **{"color": "black", "lw": 1.0, "gid": "reference", "zorder": 4, "solid_capstyle": "butt", **kw})

    def cell(x0, y0, x1, y1, text, turned=False, **kw):
        """A text that shrinks to stay inside."""
        if not text:
            return
        written = fig.text((x0 + x1) / 2 / width, (y0 + y1) / 2 / height, text, ha="center", va="center",
                           rotation=90 if turned else 0, multialignment="center", **{"fontsize": 10, **kw})
        written._cell = (x0 / width, y0 / height, x1 / width, y1 / height)

    # ── Subdivisions ──
    x = 0.0
    for name, cells in layers:
        cell(x, roof, x + _LAYER, roof + 0.95, name, turned=True)
        for a, b, text, color in cells:
            y0, y1 = sorted((at(max(a, bottom)), at(min(b, top))))
            if y1 <= y0:
                continue
            if color:
                page.add_patch(Rectangle((x, y0), _LAYER, y1 - y0, facecolor=color, lw=0, zorder=1))
            rule([x, x + _LAYER, x + _LAYER, x, x], [y0, y0, y1, y1, y0], lw=0.8)
            if text:
                cell(x, y0, x + _LAYER, y1, text, turned=y1 - y0 > _LAYER)
        rule([x, x], [base, roof])
        x += _LAYER
        rule([x, x], [base, roof])

    # ── Scale ──
    cell(x, roof, x + _SCALE - 0.1, roof + 0.95 if layers else height, f"{level} ({unit})" if unit else level, turned=True)
    scale = fig.add_axes([x / width, base / height, _SCALE / width, _BODY / height], label="scale")
    scale.set(ylim=limits, xticks=[], facecolor="none")
    scale.spines[["top", "bottom", "left"]].set_visible(False)
    scale.yaxis.set_major_locator(MaxNLocator(14, steps=[1, 2, 5, 10]))
    scale.yaxis.set_minor_locator(AutoMinorLocator(5))
    scale.yaxis.tick_right()
    scale.tick_params(axis="y", which="both", direction="in", left=False, right=True, labelright=False, labelleft=False)
    scale.tick_params(axis="y", which="major", length=8, width=1)
    scale.tick_params(axis="y", which="minor", length=4, width=0.7)
    scale.tick_params(axis="y", labelright=True, pad=-12)
    for tick in scale.yaxis.get_major_ticks():
        tick.label2.set_ha("right")
    x += _SCALE

    # ── Lithology ──
    gaps = []
    if beds:
        for bed in beds:
            y0, y1 = sorted((at(max(bed.start, bottom)), at(min(bed.end, top))))
            if y1 <= y0:
                continue
            draw_bed(page, x, y0, x + _LOG * bed.width, y1, bed.rock, bed.symbols)
            if bed.rock == "Gap":
                gaps.append((bed.start, bed.end))
            if bed.label:
                page.text(x + _LOG + 0.05, (y0 + y1) / 2, bed.label, va="center", fontsize=9, fontweight="bold", zorder=5)
        x += _LOG + side
    x = left
    right = left + _CURVE * len(columns)

    # ── Bands and levels, across the curves ──
    for a, b, name in bands:
        y0, y1 = sorted((at(a), at(b)))
        page.add_patch(Rectangle((left, y0), right - left, y1 - y0, facecolor=band if name else THIN, lw=0, zorder=0.5 if name else 0.6))
        if name:
            page.text(right + 0.1, (y0 + y1) / 2, name, color=accent, va="center", fontsize=11, zorder=5)
    for value, name in levels:
        rule([left, right], [at(value)] * 2, color=accent, ls=(0, (6, 3)))
        page.text(right + 0.1, at(value), name, color=accent, va="center", fontsize=11, zorder=5)
    rule([left, right], [roof, roof])
    rule([left, right], [base, base])

    # ── Curves ──
    group_color = group_colors(df, group_col) if several else {}
    asked = _curve_marks(marks)
    for i, column in enumerate(columns):
        x0 = left + i * _CURVE
        rule([x0, x0], [base, roof])
        ax = fig.add_axes([x0 / width, base / height, _CURVE / width, _BODY / height], label=f"curves {i}")
        ax.set(ylim=limits, facecolor="none", yticks=[])
        ax.yaxis.set_minor_locator(NullLocator())
        for spine in ax.spines.values():
            spine.set_visible(False)
        every = pd.concat([s.values for s in column.series])
        _scale(ax, every, column)
        common = _common([s.title for s in column.series])
        cell(x0 + 0.05, roof + 0.3 + _ROW * (len(column.series) if len(column.series) > 1 else 0), x0 + _CURVE - 0.05,
             roof + 0.55 + _ROW * (len(column.series) if len(column.series) > 1 else 0),
             (common or column.series[0].title if len(column.series) == 1 or common else "") + (f" ({column.unit})" if column.unit else ""))

        lines = []
        for j, series in enumerate(column.series):
            color = colors[i % len(colors)] if colors and not j else SERIES[j % len(SERIES)]
            if len(column.series) > 1:
                y = roof + 0.3 + _ROW * (len(column.series) - j - 0.5)
                rule([x0 + 0.12, x0 + 0.38], [y, y], color=color, lw=1.8)
                name = series.title.removeprefix(common).strip() if common else series.title
                page.text(x0 + 0.45, y, name or series.title, va="center", fontsize=9, zorder=5)
            table = pd.DataFrame({"level": df[level], "value": series.values if not column.log else series.values.where(series.values > 0)})
            for group, places in df.groupby(group_col).groups.items() if several else [(None, df.index)]:
                ink = group_color.get(group, color)
                curve = table.loc[places].dropna().groupby("level")["value"].median()
                lines.append((series, curve))
                for piece in _pieces(curve, gaps):
                    ax.plot(piece, piece.index, color=ink, lw=1.4, ls="-" if not several or not j else "--", zorder=2,
                            label="_curve", gid="reference", solid_joinstyle="round")
            for group, rows_ in table.groupby(df[group_col]) if grouped and points else [("_samples", table)] if points else []:
                ax.scatter(rows_["value"], rows_["level"], s=20, zorder=3, lw=0.5, edgecolors="black",
                           color=group_color.get(group, color), gid=f"group:{group}" if grouped else "group:_samples",
                           label=str(group) if several and not i and not j else "_samples")
        if several and not points:
            for group, ink in group_color.items():
                ax.plot([], [], color=ink, lw=1.4, label=str(group) if not i else "_none", gid="reference")

        for a, b, name in column.marks:
            if b is None:
                ax.axvline(a, color="0.35", lw=0.9, ls=(0, (6, 4)), zorder=1, gid="reference")
            else:
                ax.axvspan(a, b, color="0.8", lw=0, zorder=0.8)
            if name:
                ax.annotate(name, (a if b is None else (a + b) / 2, 0), xycoords=("data", "axes fraction"), xytext=(0, 4),
                            textcoords="offset points", ha="center", va="bottom", fontsize=8, annotation_clip=False,
                            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1})
        for name, a, b, text in asked:
            wanted = _series(name, df)
            curve = next((c for s, c in lines if wanted is not None and s.title == wanted.title), None)
            if curve is not None and len(curve):
                _mark(ax, curve, [c for _, c in lines if len(c)], a, b, text, accent, (bottom, top))
    rule([right, right], [base, roof])

    # ── What the patterns mean ──
    for i, name in enumerate(drawn):
        x0, y0 = 0.08 + (i % per_row) * (width - 0.08) / per_row, foot - 0.45 - 0.29 * (i // per_row)
        rock = name if any(bed.rock == name for bed in beds) else None
        draw_bed(page, x0, y0, x0 + 0.36, y0 + 0.21, rock, () if rock else (name,))
        page.text(x0 + 0.44, y0 + 0.105, name, va="center", fontsize=9, zorder=5)

    fig._settle, fig._ignored, fig._own_colors = _settle, ignored, not several
    _settle(fig)
    if several:
        shared_legend(fig)
    return fig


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


def _scale(ax, values, column):
    values = values[np.isfinite(values)]
    if column.log and (values > 0).any():
        values = values[values > 0]
        ax.set_xlim(values.min() / 1.4, values.max() * 1.4)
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
        ax.set_xlim(low - 0.05 * (high - low), high + 0.05 * (high - low))
        ax.xaxis.set_major_locator(MaxNLocator(4, steps=[1, 2, 5, 10]))
        ax.xaxis.set_minor_locator(AutoMinorLocator(2))
    ax.xaxis.tick_top()
    ax.tick_params(axis="x", which="both", direction="out", top=True, bottom=False, labelbottom=False)
    if not column.log:                              # the ends clear of the next column
        low, high = ax.get_xlim()
        ticks = [t for t in ax.get_xticks() if low <= t <= high]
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


def _mark(ax, curve, others, a, b, text, color, limits):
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
        offset = ((near.max() if right else near.min()) - here) * _CURVE * 72 + (7 if right else -7)
        ax.annotate(text, (value, a), xytext=(offset, 0), textcoords="offset points", va="center",
                    ha="left" if right else "right", fontsize=10, color=color, zorder=5, path_effects=halo)
        return
    a, b = (float(np.clip(v, *limits)) for v in (a, b))
    taken = around(min(a, b), max(a, b), others)
    # the name stands on the left of the arrow: together they are 0.15 wide
    x = max(np.linspace(0.17, 0.95, 40), key=lambda x: (min(np.abs(np.clip(taken, x - 0.15, x + 0.03) - taken).min(), 0.12), x))
    where = ax.get_yaxis_transform()
    ax.annotate("", (x, b), (x, a), xycoords=where, textcoords=where, annotation_clip=False, zorder=5,
                arrowprops={"arrowstyle": "->", "color": color, "lw": 1.8, "shrinkA": 0, "shrinkB": 0,
                            "ls": "--" if text.endswith("?") else "-"})
    ax.annotate(text, (x, (a + b) / 2), xycoords=where, xytext=(-4, 0), textcoords="offset points", rotation=90,
                ha="right", va="center", fontsize=10, color=color, zorder=5, path_effects=halo)
