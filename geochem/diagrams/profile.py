"""
Values along a core or a section, drawn like a log: one column per element, side by
side under colored headers, on the same scale of depth or height.
"""
from __future__ import annotations
import re
import textwrap
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import AutoMinorLocator, MaxNLocator

from ..aliases import ALIASES
from ..recognizer import COMPANIONS, ISOTOPES, LEVELS, MAJOR_OXIDES, _coerce_numeric
from ..style import PALETTES, shared_legend
from .stats import _chemistry_cols, _pick_elements, group_colors

BAND = "#FBBA95"          # headers
SIDE = "#FCD3AE"          # units of the section
EVENT_COLORS = ["#F7941D", "#2E3192", "#662D91", "#008C95"]
MAX_COLUMNS = 10

# Inches
_SIDE, _SCALE, _COLUMN, _EVENTS, _BODY = 0.42, 0.85, 1.35, 0.6, 6.0
_HEADER, _NAMES = 0.42, 0.52
_LINE = 1.6

_NUMBER = r"[-−]?\d+(?:[.,]\d+)?"
_MARK_RE = re.compile(rf"\s*({_NUMBER})\s*(?:(?:-|–|—|à|to)\s*({_NUMBER}))?\s*[:=]?\s*(.*?)\s*$")


def read_marks(text: str) -> list[tuple[float, float | None, str]]:
    """
    '2,5 - 3 : Zone 1' and '5 : Level 2', one per line or between ";" → (level, end or None, name).
    Cells pasted from a spreadsheet (start, end, name) are read too.
    """
    text = re.sub(rf"(?m)^\s*({_NUMBER})\t\s*({_NUMBER})\t", r"\1 - \2 : ", text or "")

    def number(s):
        return float(s.replace(",", ".").replace("−", "-"))

    found = [_MARK_RE.match(line) for line in re.split(r"[;\n]", text or "")]
    return [(number(m[1]), number(m[2]) if m[2] else None, m[3]) for m in found if m]


# Minerals usually counted by X-ray diffraction or under the microscope
_MINERAL_RE = re.compile(r"quartz|feldspa|plagioclase|albite|orthoclase|microcline|\w*(?:illite|smectite|chlorite|kaolinite)s?\b"
                         r"|vermiculite|glauconi|muscovite|biotite|\bmicas?\b|calcite|aragonite|dolomite|siderite|ankerite"
                         r"|pyrite|gypsum|gypse|anhydrite|halite|hematite|goethite|magnetite|rutile|anatase|zircon\b|apatite", re.I)
# "d13C", "δ18O", "delta 15N", "d13Corg"
_DELTA_RE = re.compile(r"(?:d|δ|delta)[\s_]*(\d{1,3})\s*([A-Z][A-Za-z]*)")
# "Illite (%)", "d13C [‰ VPDB]"
_OTHER_RE = re.compile(r"(.+?)\s*[(\[]([^()\[\]]+)[)\]]\s*$")


def _numbers(df: pd.DataFrame, name: str) -> pd.Series:
    return df[name] if pd.api.types.is_numeric_dtype(df[name]) else _coerce_numeric(df[name], file_comma="decimal")


def profile_columns(df: pd.DataFrame) -> list[str]:
    """What can be drawn along a section: the chemistry, then the other columns of numbers (minerals, δ13C…)."""
    def measured(name):
        if name in ALIASES or name in COMPANIONS or pd.api.types.is_bool_dtype(df[name]):
            return False
        values, given = _numbers(df, name), df[name].notna().sum()
        return values.nunique() > 2 and values.notna().sum() > 0.5 * given

    chemistry = [c for c in _chemistry_cols(df) if c in ALIASES and df[c].notna().any()]
    return chemistry + [c for c in df.columns if measured(c)]


def _title(name: str) -> str:
    if name not in ALIASES:
        found = _OTHER_RE.match(name)
        name = found[1] if found else name
        return _DELTA_RE.sub(lambda m: "δ" + "".join("⁰¹²³⁴⁵⁶⁷⁸⁹"[int(d)] for d in m[1]) + m[2], name)
    return re.sub(r"\d", lambda d: "₀₁₂₃₄₅₆₇₈₉"[int(d[0])], name) if name in MAJOR_OXIDES else name


def _family(name: str) -> str:
    if name in MAJOR_OXIDES:
        return "Oxides (wt%)"
    if name in ISOTOPES:
        return "Isotopes"
    if name in ALIASES:
        return "Elements (ppm)"
    found = _OTHER_RE.match(name)
    kind = "Isotopes" if _DELTA_RE.match(name) else "Minerals" if _MINERAL_RE.search(name) else "Other data"
    return f"{kind} ({found[2]})" if found else kind


def depth_profile(df: pd.DataFrame, group_col: str = None, elements: list[str] = None,
                  unit: str = "", only: str = None, marks: str = None, colors: list[str] = None,
                  band: str = BAND, figsize: tuple[float, float] = None) -> plt.Figure:
    """
    Groups one above the other are the units of a section, named on its side; groups that
    overlap are several cores, one curve each.

    unit   : of the levels, for the axis ("cm", "m")
    only   : draw this group alone, one core among several
    marks  : events, as read_marks() reads them
    colors : of the columns, one after the other
    """
    level = next((c for c in LEVELS if c in df.columns and df[c].notna().any()), None)
    if level is None:
        raise ValueError("Depth or Height column required")
    if only is not None and group_col in df.columns:
        df = df[df[group_col].astype(str) == str(only)]
    levels = df[level]
    if levels.nunique() < 2:
        raise ValueError("Profiles need at least 2 different levels")
    inside = df[levels.notna()]
    possible = profile_columns(inside)
    if elements:
        found = [c for c in elements if c in possible][:MAX_COLUMNS]
    else:
        found = _pick_elements(inside, None, 6) or possible[:6]
    if not found:
        raise ValueError("At least one element is required")
    families = ["Oxides (wt%)", "Elements (ppm)", "Isotopes", *map(_family, found)]
    found = sorted(found, key=lambda c: families.index(_family(c)))
    df = df.assign(**{c: _numbers(df, c) for c in found})

    grouped = group_col is not None and group_col in df.columns
    units = _units(df, level, group_col) if grouped else []
    several = grouped and units is None
    low, high = float(levels.min()), float(levels.max())
    events = [(a, b, name) for a, b, name in read_marks(marks)
              if low <= a <= high and (b is None or low <= b <= high)]

    # ── Cells, in inches from the left ──
    widths = [_SIDE] * bool(units) + [_SCALE] + [_COLUMN] * len(found) + [_EVENTS] * bool(events)
    head = _HEADER + _NAMES
    fig = plt.figure(figsize=figsize or (sum(widths), head + _BODY))
    lefts = np.concatenate([[0], np.cumsum(widths)]) / sum(widths)
    body = _BODY / (_BODY + head)
    names = body + _NAMES / (_BODY + head)

    def cell(i, j, bottom, top, text="", color=band, **kw):
        """A framed cell over the columns i to j; its text shrinks to stay inside."""
        x0, x1 = lefts[i], lefts[j]
        fig.add_artist(Rectangle((x0, bottom), x1 - x0, top - bottom, transform=fig.transFigure,
                                 facecolor=color, edgecolor="black", lw=_LINE, zorder=0))
        if text:
            written = fig.text((x0 + x1) / 2, (bottom + top) / 2, text, ha="center", va="center",
                               multialignment="center", gid="header", **{"fontweight": "bold", **kw})
            written._cell = (x0, bottom, x1, top)

    span = (high - low) * 0.075
    first = bool(units) + 1
    if units:
        cell(0, 1, body, 1)
    cell(first - 1, first, body, 1, f"{level} ({unit})" if unit else level, rotation=90)
    for family in dict.fromkeys(map(_family, found)):
        inside = [i for i, c in enumerate(found) if _family(c) == family]
        cell(first + inside[0], first + inside[-1] + 1, names, 1, family)
    if events:
        cell(len(widths) - 1, len(widths), body, 1)

    limits = (high + span, low - span) if level == "Depth" else (low - span, high + span)

    # ── Scale, on the right edge of its cell ──
    def axes(i, label="", start=0.0):
        x0 = lefts[i] + start * (lefts[i + 1] - lefts[i])
        ax = fig.add_axes([x0, 0, lefts[i + 1] - x0, body], label=label)
        ax.set_ylim(limits)
        ax.xaxis.set_minor_locator(plt.NullLocator())
        for spine in ax.spines.values():
            spine.set(visible=True, linewidth=_LINE)
        return ax

    cell(first - 1, first, 0, body, color="none")
    scale = axes(first - 1, start=0.97)
    scale.set_xticks([])
    scale.set_facecolor("none")
    for side in ("top", "bottom", "left", "right"):
        scale.spines[side].set_visible(False)
    scale.yaxis.set_major_locator(MaxNLocator(8, steps=[1, 2, 5, 10]))
    scale.yaxis.set_minor_locator(AutoMinorLocator(5))
    scale.tick_params(axis="y", which="major", direction="out", length=9, width=1.1)
    scale.tick_params(axis="y", which="minor", direction="out", length=5, width=0.9)

    def place(value):
        return body * (value - limits[0]) / (limits[1] - limits[0])

    # ── Units of the section ──
    for top, bottom, name in units or []:
        ends = sorted((place(top), place(bottom)))
        ends = [0 if ends[0] < 0.08 * body and _outer(top, bottom, low, high) else ends[0], ends[1]]
        if body - ends[1] < 0.08 * body and _outer(top, bottom, low, high):
            ends[1] = body
        cell(0, 1, *ends, str(name), color=SIDE, rotation=90)

    # ── One column per element ──
    group_color = group_colors(df, group_col) if grouped else {}
    colors = colors or PALETTES["Log"]
    order = np.argsort(levels.to_numpy(float), kind="stable")
    for i, name in enumerate(found):
        cell(first + i, first + i + 1, body, names, _title(name))
        ax = axes(first + i, name)
        values = df[name]
        ticks = _ticks(values)
        start, end = ticks[0], ticks[-1]
        margin = 0.13 * (end - start)
        ax.set_xlim(start - margin, end + margin)
        written = ticks if len(ticks) <= 3 else ticks[[0, -1]]
        ax.set_xticks(written)
        ax.set_yticks([])
        ax.tick_params(axis="x", top=True, labeltop=True, direction="in", length=5, width=1.1, pad=-17)
        for x, tick in zip(written, ax.xaxis.get_major_ticks()):       # clear of the next column
            side = "left" if x == start else "right" if x == end else "center"
            tick.label1.set_ha(side)
            tick.label2.set_ha(side)
        for x in ticks:
            edge = x in (start, end)
            ax.plot([x, x], [low, high], color="black" if edge else "0.6", lw=1.2 if edge else 0.8,
                    ls="-" if edge else (0, (9, 6)), zorder=0.5, gid="reference")
        for x in np.linspace(start, end, 4 * (len(ticks) - 1) + 1):
            if not np.isclose(x, ticks).any():
                ax.plot([x, x], [low, high], color="0.88", lw=0.6, ls=(0, (6, 6)), zorder=0.4, gid="reference")

        if several:
            for group, rows in df.groupby(group_col):
                curve = rows[[level, name]].dropna().groupby(level)[name].median()
                ax.plot(curve, curve.index, color=group_color[group], lw=1.6, gid=f"group:{group}", label="_curve")
        else:
            curve = df[[level, name]].dropna().groupby(level)[name].median()
            color = colors[i % len(colors)]
            if (values.min() < 0) or name in ISOTOPES:
                ax.plot(curve, curve.index, color=color, lw=2, label="_curve", zorder=1.5)
            else:
                ax.fill_betweenx(curve.index, start, curve, color=color, lw=0, zorder=1, gid="reference")

        for group, rows in df.groupby(group_col) if grouped else [("_samples", df)]:
            ax.scatter(rows[name], rows[level], s=20, zorder=3, lw=0.5, edgecolors="black",
                       color=group_color.get(group, "#1C1D1A"),
                       label=str(group) if len(group_color) > 1 else "_samples",
                       gid=f"group:{group}" if grouped else "group:_samples")
        for _, bottom, _ in (units or [])[:-1]:
            ax.axhline(bottom, color="black", lw=1, zorder=0.6, gid="reference")
        for j, (a, b, _) in enumerate(events):
            for y in (a, b) if b is not None else (a,):
                ax.axhline(y, color=EVENT_COLORS[j % 4], lw=1.8, zorder=2, gid="reference",
                           ls="-" if b is not None else (0, (7, 4)))

    # ── Events ──
    if events:
        ax = axes(len(widths) - 1)
        ax.set(xlim=(0, 1), xticks=[], yticks=[])
        for j, (a, b, name) in enumerate(events):
            color = EVENT_COLORS[j % 4]
            for y in (a, b) if b is not None else (a,):
                ax.axhline(y, color=color, lw=1.8, ls="-" if b is not None else (0, (7, 4)), gid="reference")
            if b is not None:
                ax.annotate("", (0.75, max(a, b) if level == "Height" else min(a, b)),
                            (0.75, min(a, b) if level == "Height" else max(a, b)),
                            arrowprops={"arrowstyle": "->", "color": color, "lw": 2.2, "shrinkA": 0, "shrinkB": 0})
            ax.annotate(name, (0.36, a if b is None else (a + b) / 2), xytext=(0, 3 if b is None else 0),
                        textcoords="offset points", ha="center", fontweight="bold", fontsize=12,
                        va="bottom" if b is None else "center", gid="event")

    fig._settle = _settle
    _settle(fig)
    if grouped and len(group_color) > 1:
        shared_legend(fig)
    return fig


def _outer(top, bottom, low, high) -> bool:
    return min(top, bottom) <= low or max(top, bottom) >= high


def _units(df, level, group_col) -> list | None:
    """[(start, end, name)] of groups one above the other, by level; None when they overlap."""
    found = df[[level, group_col]].dropna().groupby(group_col)[level].agg(["min", "max"]).sort_values(["min", "max"])
    starts, ends = found["min"].to_numpy(float), found["max"].to_numpy(float)
    if (starts[1:] < ends[:-1]).any():
        return None
    between = [starts[0], *((starts[1:] + ends[:-1]) / 2), ends[-1]]
    return list(zip(between[:-1], between[1:], found.index)) if len(found) else []


def _ticks(values: pd.Series) -> np.ndarray:
    """Two or three round values around the data; from zero, unless the data are far from it."""
    low, high = float(values.min()), float(values.max())
    if 0 <= low < 0.6 * high:
        low = 0.0
    if low == high:
        low, high = (0.0, high) if high > 0 else (low - 1, high + 1)
    return MaxNLocator(2, steps=[1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]).tick_values(low, high)


def _settle(fig):
    """Every text back inside its cell: on several lines when it is turned, then smaller."""
    renderer = fig.canvas.get_renderer()
    for text in fig.texts:
        if not hasattr(text, "_cell"):
            continue
        x0, y0, x1, y1 = text._cell
        width, height = (x1 - x0) * fig.bbox.width * 0.92, (y1 - y0) * fig.bbox.height * 0.94
        words = text.get_text() if getattr(text, "_lines", False) else " ".join(text.get_text().split())
        text.set_text(words)
        box = text.get_window_extent(renderer)
        if text.get_rotation() and box.height > height and " " in words and "\n" not in words:
            half = textwrap.fill(words, max(len(words) // 2 + 3, max(map(len, words.split()))))
            text.set_text(half)
            box = text.get_window_extent(renderer)
        shrink = min(1, width / box.width, height / box.height)
        text.set_fontsize(text.get_fontsize() * shrink)
