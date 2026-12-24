"""
Fine-grained plot customization layer.

Two ways to use:
  1. Build a PlotConfig and pass it to customize(fig, config)
  2. Pass keyword overrides directly: customize(fig, title="My title", xlabel="...")

Works on any Figure returned by the diagram functions.
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from typing import Any
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_rgba
from matplotlib.collections import QuadMesh
from matplotlib.figure import Figure
from matplotlib.font_manager import fontManager
from matplotlib.patches import Rectangle
from matplotlib.text import Text

from .markers import SHAPES, marker_colors, marker_path
from .style import log_scale, shared_legend
from matplotlib.axes import Axes


# ── Configuration dataclass ─────────────────────────────────────────────────────

@dataclass
class AxisConfig:
    """Per-axis (x or y) configuration."""
    label: str | None = None
    label_fontsize: float | None = None
    label_fontweight: str | None = None       # 'normal','bold','light'
    label_color: str | None = None
    label_fontstyle: str | None = None         # 'normal','italic'
    lim: tuple[float, float] | None = None     # (min, max)
    scale: str | None = None                   # 'linear','log','symlog'
    invert: bool = False
    ticks: list[float] | None = None           # explicit major tick positions
    ticklabels: list[str] | None = None        # explicit tick labels
    tick_fontsize: float | None = None
    tick_color: str | None = None
    tick_rotation: float | None = None
    tick_direction: str | None = None          # 'in','out','inout'
    minor_ticks: bool | None = None
    grid: bool | None = None
    grid_which: str = "major"                  # 'major','minor','both'
    grid_color: str | None = None
    grid_alpha: float | None = None
    grid_linestyle: str | None = None


@dataclass
class TitleConfig:
    text: str | None = None
    fontsize: float | None = None
    fontweight: str | None = None
    color: str | None = None
    fontstyle: str | None = None
    loc: str | None = None                     # 'left','center','right'
    pad: float | None = None


@dataclass
class LegendConfig:
    show: bool | None = None
    title: str | None = None
    loc: str | None = None                     # 'best','upper right', etc.
    fontsize: float | None = None
    title_fontsize: float | None = None
    frameon: bool | None = None
    ncol: int | None = None
    bbox_to_anchor: tuple | None = None
    markerscale: float | None = None
    labelspacing: float | None = None


@dataclass
class SpinesConfig:
    top: bool | None = None
    right: bool | None = None
    left: bool | None = None
    bottom: bool | None = None
    linewidth: float | None = None
    color: str | None = None


@dataclass
class FontConfig:
    family: str | None = None                  # 'serif','sans-serif','Arial'...
    base_size: float | None = None             # scales everything if set


@dataclass
class PlotConfig:
    """Master configuration object. All fields optional — only set ones apply."""
    title: TitleConfig = field(default_factory=TitleConfig)
    x: AxisConfig = field(default_factory=AxisConfig)
    y: AxisConfig = field(default_factory=AxisConfig)
    legend: LegendConfig = field(default_factory=LegendConfig)
    spines: SpinesConfig = field(default_factory=SpinesConfig)
    font: FontConfig = field(default_factory=FontConfig)

    # figure-level
    figsize: tuple[float, float] | None = None
    facecolor: str | None = None
    dpi: int | None = None

    # marker/line styling applied to all data artists
    marker_size: float | None = None
    marker_shape: str | None = None           # a key of markers.SHAPES: 'o','s','^','star4'...
    marker_fill: str | None = None            # one of markers.FILLS: 'full','open','ring'...
    marker_color: str | None = None           # single color (no grouping)
    marker_edgecolor: str | None = None
    marker_edgewidth: float | None = None
    marker_alpha: float | None = None
    line_width: float | None = None

    # titles in a band of this color, thick frames and dashed grid, as on a poster
    band_color: str | None = None

    # per-group overrides: {group_label: {"color","marker","fill","size",
    #                                             "alpha","edgecolor"}}
    group_styles: dict[str, dict] = field(default_factory=dict)

    # samples drawn their own way: {group_label: {place in the group: {"color","marker",
    # "fill","size","alpha"}}}; "" as below
    point_styles: dict[str, dict[int, dict]] = field(default_factory=dict)

    # names written next to the points: {group_label: [name or None, ...]}, in the order
    # of the table; "" stands for the points of a figure without groups
    point_names: dict[str, list] = field(default_factory=dict)
    point_names_fontsize: float = 7

    # annotations to add: list of dicts {text,xy,xytext,...}
    annotations: list[dict] = field(default_factory=list)

    # arbitrary extra text labels: list of dicts {x,y,s,...}
    texts: list[dict] = field(default_factory=list)


# ── Application logic ───────────────────────────────────────────────────────────

def _apply_axis(ax: Axes, axis: str, cfg: AxisConfig):
    is_x = axis == "x"
    set_label = ax.set_xlabel if is_x else ax.set_ylabel
    axis_obj = ax.xaxis if is_x else ax.yaxis

    label_kw = {}
    if cfg.label_fontsize is not None: label_kw["fontsize"] = cfg.label_fontsize
    if cfg.label_fontweight is not None: label_kw["fontweight"] = cfg.label_fontweight
    if cfg.label_color is not None: label_kw["color"] = cfg.label_color
    if cfg.label_fontstyle is not None: label_kw["fontstyle"] = cfg.label_fontstyle
    if cfg.label is not None or label_kw:
        text = cfg.label if cfg.label is not None else axis_obj.get_label().get_text()
        set_label(text, **label_kw)

    if cfg.scale is not None:
        if cfg.scale == "log":
            log_scale(ax, axis)
        else:
            ax.set_xscale(cfg.scale) if is_x else ax.set_yscale(cfg.scale)
    if cfg.lim is not None:
        ax.set_xlim(cfg.lim) if is_x else ax.set_ylim(cfg.lim)
    if cfg.invert:
        ax.invert_xaxis() if is_x else ax.invert_yaxis()
    if cfg.ticks is not None:
        ax.set_xticks(cfg.ticks) if is_x else ax.set_yticks(cfg.ticks)
    if cfg.ticklabels is not None:
        ax.set_xticklabels(cfg.ticklabels) if is_x else ax.set_yticklabels(cfg.ticklabels)

    tick_kw = {"axis": axis}
    if cfg.tick_fontsize is not None: tick_kw["labelsize"] = cfg.tick_fontsize
    if cfg.tick_color is not None: tick_kw["colors"] = cfg.tick_color
    if cfg.tick_rotation is not None: tick_kw["labelrotation"] = cfg.tick_rotation
    if cfg.tick_direction is not None: tick_kw["direction"] = cfg.tick_direction
    if len(tick_kw) > 1:
        ax.tick_params(**tick_kw)

    if cfg.minor_ticks is not None:
        if cfg.minor_ticks:
            ax.minorticks_on()
        else:
            ax.minorticks_off()

    if cfg.grid is not None:
        grid_kw = {"which": cfg.grid_which, "axis": axis}
        if cfg.grid_color is not None: grid_kw["color"] = cfg.grid_color
        if cfg.grid_alpha is not None: grid_kw["alpha"] = cfg.grid_alpha
        if cfg.grid_linestyle is not None: grid_kw["linestyle"] = cfg.grid_linestyle
        ax.grid(cfg.grid, **grid_kw)


def _apply_title(ax: Axes, cfg: TitleConfig):
    kw = {}
    if cfg.fontsize is not None: kw["fontsize"] = cfg.fontsize
    if cfg.fontweight is not None: kw["fontweight"] = cfg.fontweight
    if cfg.color is not None: kw["color"] = cfg.color
    if cfg.fontstyle is not None: kw["fontstyle"] = cfg.fontstyle
    if cfg.loc is not None: kw["loc"] = cfg.loc
    if cfg.pad is not None: kw["pad"] = cfg.pad
    if cfg.text is not None or kw:
        # If relocating the title, clear the existing (default-centered) one
        # so the new title doesn't overlap with it.
        if cfg.loc is not None and cfg.loc != "center":
            ax.set_title("", loc="center")
        text = cfg.text if cfg.text is not None else ax.get_title(loc=cfg.loc or "center")
        ax.set_title(text, **kw)


def _legend_style(cfg: LegendConfig) -> dict:
    kw = {}
    if cfg.fontsize is not None: kw["fontsize"] = cfg.fontsize
    if cfg.title is not None: kw["title"] = cfg.title
    if cfg.title_fontsize is not None: kw["title_fontsize"] = cfg.title_fontsize
    if cfg.frameon is not None: kw["frameon"] = cfg.frameon
    if cfg.ncol is not None: kw["ncol"] = cfg.ncol
    if cfg.markerscale is not None: kw["markerscale"] = cfg.markerscale
    if cfg.labelspacing is not None: kw["labelspacing"] = cfg.labelspacing
    return kw


def _apply_legend(ax: Axes, cfg: LegendConfig):
    if cfg.show is False:
        leg = ax.get_legend()
        if leg:
            leg.remove()
        return
    entries = {}
    for handle, label in zip(*ax.get_legend_handles_labels()):
        entries.setdefault(label, handle)               # a group can be drawn in several places
    if not entries:
        return
    kw = _legend_style(cfg)
    if cfg.loc is not None: kw["loc"] = cfg.loc
    if cfg.bbox_to_anchor is not None: kw["bbox_to_anchor"] = cfg.bbox_to_anchor
    ax.legend(entries.values(), entries.keys(), **kw)


def _apply_figure_legend(fig: Figure, cfg: LegendConfig):
    """Legend shared by all panels: restyled in place, whatever `loc` says."""
    fig.legends[0].remove()
    if cfg.show is False:
        return
    kw = _legend_style(cfg)
    if "ncol" in kw:
        kw["ncols"] = kw.pop("ncol")
    shared_legend(fig, **kw)


def _apply_spines(ax: Axes, cfg: SpinesConfig):
    for side in ("top", "right", "left", "bottom"):
        visible = getattr(cfg, side)
        if visible is not None:
            ax.spines[side].set_visible(visible)
        if cfg.linewidth is not None:
            ax.spines[side].set_linewidth(cfg.linewidth)
        if cfg.color is not None:
            ax.spines[side].set_color(cfg.color)


def _is_data_label(label: str) -> bool:
    """True if an artist label looks like real data (not an internal/_nolegend_)."""
    return bool(label) and not label.startswith("_")


# Points of small panels (scatter matrix, violins) are this much smaller than the others
_SMALL = 0.4


def _group(artist) -> str:
    """The group an artist draws: small multiples carry it as gid "group:<name>"."""
    gid = artist.get_gid() or ""
    return gid.removeprefix("group:") if gid.startswith("group:") else str(artist.get_label())


def all_offsets(points) -> np.ndarray:
    """One place per sample of the group, those drawn apart by point_styles included."""
    return getattr(points, "_all_offsets", np.ma.filled(points.get_offsets(), np.nan))


def _point_apart(ax: Axes, group, i: int, style: dict, cfg: PlotConfig, looks: dict):
    """Take one point out of its group and draw it with its own style."""
    from matplotlib.collections import PathCollection
    from matplotlib.transforms import IdentityTransform

    place = group._all_offsets[i]
    if not np.isfinite(place).all():
        return
    looks = {**looks, **style}
    shape, fill = looks["marker"], looks["fill"]
    if shape or fill:
        path = marker_path(shape or "o", fill or "full")
    else:
        path = group.get_paths()[0]
    color = looks["color"] or getattr(group, "_group_color", group.get_facecolor()[0])
    inside, line, width = marker_colors(color, shape or "o", fill or "full",
                                        looks["edgecolor"], cfg.marker_edgewidth)
    size = style["size"] * looks["small"] if "size" in style else group.get_sizes()[0]
    point = PathCollection([path], [size], offsets=[place], offset_transform=ax.transData,
                           facecolors=[inside], edgecolors=[line], alpha=looks["alpha"],
                           linewidths=group.get_linewidths() if width is None else [width],
                           zorder=group.get_zorder() + 0.05, gid="point", label="_point")
    point.set_transform(IdentityTransform())
    ax.add_collection(point, autolim=False)
    hidden = np.ma.getmaskarray(group.get_offsets()).copy()
    hidden[i] = True
    group.set_offsets(np.ma.array(group._all_offsets, mask=hidden))


def _curve_apart(ax: Axes, line, i: int, style: dict):
    """One of the curves that a group draws as a single line, broken between two samples."""
    x, y = (np.asarray(v, float) for v in line.get_data())
    ends = np.flatnonzero(np.isnan(x))
    if i >= len(ends):
        return
    curve = slice(ends[i - 1] + 1 if i else 0, ends[i])
    color = style.get("color") or line.get_color()
    size = style.get("size", 25) ** 0.5
    shape = "o" if style.get("marker") is None else style["marker"]
    inside, edge, width = marker_colors(color, shape, style.get("fill") or "full", color, None)
    ax.plot(x[curve], y[curve], color=color, lw=2.2, alpha=style.get("alpha"), zorder=6, gid="point",
            label="_point", marker=marker_path(shape, style.get("fill") or "full"), ms=size, mfc=inside,
            mec=edge, **({} if width is None else {"mew": width}), scalex=False, scaley=False)


def _apply_markers(ax: Axes, cfg: PlotConfig):
    from matplotlib.collections import PathCollection

    def pick(artist, key, default):
        """Per-group value, else the one for all."""
        label = _group(artist)
        own = cfg.group_styles.get(label, {}) if _is_data_label(label) else {}
        return own.get(key, default)

    # ── Scatter points ──────────────────────────────────────────────────────────
    for coll in list(ax.collections):
        if not isinstance(coll, PathCollection) or coll.get_gid() == "reference":
            continue
        size = pick(coll, "size", cfg.marker_size)
        small = _SMALL if (coll.get_gid() or "").startswith("group:") else 1
        if size is not None:
            coll.set_sizes([size * small])

        shape = pick(coll, "marker", cfg.marker_shape)
        fill = pick(coll, "fill", cfg.marker_fill)
        color = pick(coll, "color", cfg.marker_color)
        edge = pick(coll, "edgecolor", cfg.marker_edgecolor)
        if shape or fill:
            coll.set_paths([marker_path(shape or "o", fill or "full")])
        if shape or fill or color is not None or edge is not None:
            if color is None:       # an open symbol no longer holds its color inside
                color = getattr(coll, "_group_color", None)
            own = color if color is not None else coll.get_facecolor()[0]
            coll._group_color = own
            inside, line, width = marker_colors(own, shape or "o", fill or "full",
                                                edge, cfg.marker_edgewidth)
            coll.set_facecolor(inside)
            coll.set_edgecolor(line)
            if width is not None:
                coll.set_linewidth(width)
        elif cfg.marker_edgewidth is not None:
            coll.set_linewidth(cfg.marker_edgewidth)

        alpha = pick(coll, "alpha", cfg.marker_alpha)
        if alpha is not None:
            coll.set_alpha(alpha)

        label = _group(coll)
        for i, style in cfg.point_styles.get(label if _is_data_label(label) else "", {}).items():
            if not hasattr(coll, "_all_offsets"):
                coll._all_offsets = all_offsets(coll)
            if i < len(coll._all_offsets):
                _point_apart(ax, coll, i, style, cfg, {"marker": shape, "fill": fill, "color": color,
                                                       "edgecolor": edge, "alpha": alpha, "small": small})

    # ── Boxes, violins, bars: the group color only ──────────────────────────────
    for artist in (*ax.patches, *ax.collections):
        if (isinstance(artist, PathCollection)
                or not (artist.get_gid() or "").startswith("group:")):
            continue
        color = pick(artist, "color", None)
        if color is not None:
            artist.set_facecolor(color)

    # ── Line-based series (REE / spider patterns) ───────────────────────────────
    curves = {gid.removeprefix("group:"): line for line in ax.lines
              if (gid := line.get_gid() or "").startswith("group:")}
    for line in ax.lines:
        if line.get_gid() == "reference":
            continue
        if cfg.line_width is not None:
            line.set_linewidth(cfg.line_width)
        color = pick(line, "color", cfg.marker_color)
        if color is not None:
            line.set_color(color)

        if line.get_marker() in (None, "None", ""):
            continue
        size = pick(line, "size", cfg.marker_size)
        if size is not None:
            # scatter 'size' is area (pts²); line markersize is diameter (pts)
            line.set_markersize(size ** 0.5 if size > 20 else size)
        shape = pick(line, "marker", cfg.marker_shape)
        fill = pick(line, "fill", cfg.marker_fill)
        alpha = pick(line, "alpha", cfg.marker_alpha)
        if not (shape or fill or color is not None or alpha is not None):
            continue
        inside, edge, width = marker_colors(line.get_color(), shape or "o", fill or "full",
                                            None, cfg.marker_edgewidth)
        if fill in ("ring", "dot", "half"):
            line.set_marker(marker_path(shape or "o", fill))
        elif shape:
            line.set_marker(SHAPES.get(shape, shape) or marker_path(shape))
        if alpha is not None and line.get_alpha() is None:
            inside, edge = to_rgba(inside, alpha), to_rgba(edge, alpha)
        line.set_markerfacecolor(inside)
        line.set_markeredgecolor(edge)
        if width is not None:
            line.set_markeredgewidth(width)

    alone = set(curves) == {"All samples"}
    for label, line in curves.items():
        for i, style in cfg.point_styles.get("" if alone else label, {}).items():
            _curve_apart(ax, line, i, style)


def _name_points(ax: Axes, cfg: PlotConfig):
    """Each name goes to the freest place around its point."""
    from matplotlib.collections import PathCollection

    renderer = ax.figure.canvas.get_renderer()
    samples = [c for c in ax.collections if isinstance(c, PathCollection)
               and c.get_gid() != "reference" and len(c.get_offsets())]
    if not samples:
        return
    on_screen = np.vstack([ax.transData.transform(np.ma.filled(c.get_offsets(), np.nan))
                           for c in samples])
    radius = max(c.get_sizes()[0] for c in samples) ** 0.5 / 2 * ax.figure.dpi / 72
    frame, taken = ax.get_window_extent(renderer), []

    def crowding(box):
        near = box.padded(radius)
        inside = np.all((on_screen > near.min) & (on_screen < near.max), axis=1).sum()
        out = box.x0 < frame.x0 or box.x1 > frame.x1 or box.y0 < frame.y0 or box.y1 > frame.y1
        return inside + 3 * sum(box.overlaps(b) for b in taken) + out

    for coll in ax.collections:
        if not isinstance(coll, PathCollection) or coll.get_gid():
            continue                         # reference points, panels too small for names
        label = coll.get_label()
        names = cfg.point_names.get(label if _is_data_label(label) else "", [])
        points = all_offsets(coll)
        if len(names) != len(points):
            continue                         # rows were left out: who is who is lost
        for name, (x, y) in zip(names, points):
            if name is not None and np.isfinite(x) and np.isfinite(y):
                text = ax.annotate(str(name), (x, y), xytext=(0, 0), textcoords="offset points",
                                   fontsize=cfg.point_names_fontsize, color="0.15", zorder=7,
                                   annotation_clip=True)
                gap = 1 + coll.get_sizes()[0] ** 0.5 / 2          # clear of the symbol

                def place(side):
                    dx, dy = side
                    text.set(ha={1: "left", 0: "center", -1: "right"}[dx],
                             va={1: "bottom", 0: "center", -1: "top"}[dy],
                             position=(gap * dx, gap * dy))
                    return text.get_window_extent(renderer)

                sides = [(1, 1), (-1, 1), (1, -1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1)]
                taken.append(place(min(sides, key=lambda side: crowding(place(side)))))


_FRAME = 1.6         # thickness, in points
_BAND_PAD = 6        # above and under a title in its band, in points


def _poster_frames(axes):
    """Thick frames and a dashed grid behind the data."""
    for ax in axes:
        title = ax.title
        ax.set_title(title.get_text(), pad=_BAND_PAD + 1, fontsize=title.get_fontsize(),
                     fontweight=title.get_fontweight(), color=title.get_color())
        if not ax.axison:
            continue
        for spine in ax.spines.values():
            spine.set(visible=True, linewidth=_FRAME)
        if ax.images or any(isinstance(c, QuadMesh) for c in ax.collections):
            continue
        ax.set_axisbelow(True)
        ax.grid(True, which="major", color="0.65", lw=0.7, ls=(0, (9, 6)))
        ax.grid(True, which="minor", color="0.9", lw=0.5, ls=(0, (6, 6)))
        if legend := ax.get_legend():
            legend.set_frame_on(True)
            legend.get_frame().set(facecolor="white", edgecolor="black", linewidth=1, alpha=1, boxstyle="square")


def _bands(fig: Figure, axes, color: str):
    """The titles on colored bands as wide as their axes, smaller if they do not fit."""
    renderer = fig.canvas.get_renderer()
    pad = _BAND_PAD * fig.dpi / 72

    def fit(text, width):
        box = text.get_window_extent(renderer)
        if box.width > 0.96 * width:
            text.set_fontsize(text.get_fontsize() * 0.96 * width / box.width)
        return text.get_window_extent(renderer)

    for ax in axes:
        if not ax.get_title():
            continue
        frame = ax.get_window_extent(renderer)
        title = fit(ax.title, frame.width)
        top = (title.y1 + pad - frame.y0) / frame.height
        ax.add_patch(Rectangle((0, 1), 1, top - 1, transform=ax.transAxes, facecolor=color, edgecolor="black",
                               lw=_FRAME, clip_on=False, zorder=2.5, gid="band"))
        ax.title.set_zorder(3)
    if fig._suptitle is not None and fig._suptitle.get_text():
        boxes = [ax.get_window_extent(renderer) for ax in axes]
        left, right = min(b.x0 for b in boxes), max(b.x1 for b in boxes)
        title = fit(fig._suptitle, right - left)
        width, height = fig.bbox.width, fig.bbox.height
        fig.add_artist(Rectangle((left / width, (title.y0 - pad) / height), (right - left) / width,
                                 (title.height + 2 * pad) / height, transform=fig.transFigure, facecolor=color,
                                 edgecolor="black", lw=_FRAME, zorder=0.5, gid="band"))


def customize(fig: Figure, config: PlotConfig | None = None,
              ax_index: int | None = None, **overrides) -> Figure:
    """
    Apply a PlotConfig (and/or keyword overrides) to a figure.

    Parameters
    ----------
    fig       : the Figure to modify (returned by any diagram function)
    config    : a PlotConfig object (optional)
    ax_index  : if the figure has multiple subplots, restrict to this axis
                (None = apply to all axes)
    **overrides : quick shortcuts, e.g.
                  title="...", xlabel="...", ylabel="...",
                  xlim=(0,10), ylim=(0,5), xscale="log",
                  title_fontsize=14, font_family="serif", legend_loc="upper left"

    Returns the same Figure (modified in place).
    """
    if config is None:
        config = PlotConfig()

    # merge quick overrides into config
    _merge_overrides(config, overrides)

    if getattr(fig, "_own_colors", False):       # its colors tell curves apart, not groups
        config = replace(config, marker_color=None, group_styles={
            g: {k: v for k, v in style.items() if k in ("size", "alpha")} for g, style in config.group_styles.items()})

    # figure-level
    if config.figsize is not None:
        fig.set_size_inches(*config.figsize)
    if config.facecolor is not None:
        fig.set_facecolor(config.facecolor)
    if config.dpi is not None:
        fig.set_dpi(config.dpi)
    if config.font.family is not None:
        plt.rcParams["font.family"] = config.font.family
        if config.font.family in fontManager.get_font_names():       # not "serif", a family of them
            name = config.font.family
            plt.rcParams.update({"mathtext.fontset": "custom", "mathtext.rm": name, "mathtext.default": "rm",
                                 "mathtext.it": name, "mathtext.bf": f"{name}:bold"})
        for text in fig.findobj(Text):
            text.set_fontfamily(config.font.family)
    for text in fig.texts:
        if text.get_gid() == "header" and config.x.label_fontsize is not None:
            text.set_fontsize(config.x.label_fontsize)

    axes = fig.axes
    if ax_index is not None:
        axes = [fig.axes[ax_index]]

    for ax in axes:
        if not hasattr(fig, "_settle"):
            _apply_title(ax, config.title)
        _apply_axis(ax, "x", config.x)
        _apply_axis(ax, "y", config.y)
        _apply_spines(ax, config.spines)
        _apply_markers(ax, config)
        if not fig.legends:
            _apply_legend(ax, config.legend)   # after markers, so swatches match new styles

        for ann in config.annotations:
            ax.annotate(**ann)
        for txt in config.texts:
            ax.text(**txt)

    if fig.legends:
        _apply_figure_legend(fig, config.legend)
    if hasattr(fig, "_settle"):              # its cells have fixed places
        fig._settle(fig)
        if config.title.text:
            fig.suptitle(config.title.text, y=1.02, va="bottom", fontsize=config.title.fontsize,
                         fontweight=config.title.fontweight)
    else:
        if config.band_color:
            _poster_frames(axes)
        fig.tight_layout()
        if config.band_color:
            _bands(fig, axes, config.band_color)
    if config.point_names:
        for ax in axes:
            _name_points(ax, config)         # last: the places depend on the final layout
    return fig


def _merge_overrides(config: PlotConfig, ov: dict[str, Any]):
    """Map flat keyword shortcuts onto the nested config structure."""
    mapping = {
        # title
        "title": ("title", "text"),
        "title_fontsize": ("title", "fontsize"),
        "title_color": ("title", "color"),
        "title_weight": ("title", "fontweight"),
        "title_loc": ("title", "loc"),
        # x axis
        "xlabel": ("x", "label"),
        "xlim": ("x", "lim"),
        "xscale": ("x", "scale"),
        "xticks": ("x", "ticks"),
        "xticklabels": ("x", "ticklabels"),
        "xlabel_fontsize": ("x", "label_fontsize"),
        "xtick_fontsize": ("x", "tick_fontsize"),
        "xtick_rotation": ("x", "tick_rotation"),
        "invert_x": ("x", "invert"),
        # y axis
        "ylabel": ("y", "label"),
        "ylim": ("y", "lim"),
        "yscale": ("y", "scale"),
        "yticks": ("y", "ticks"),
        "yticklabels": ("y", "ticklabels"),
        "ylabel_fontsize": ("y", "label_fontsize"),
        "ytick_fontsize": ("y", "tick_fontsize"),
        "invert_y": ("y", "invert"),
        # legend
        "legend_loc": ("legend", "loc"),
        "legend_fontsize": ("legend", "fontsize"),
        "legend_title": ("legend", "title"),
        "legend_ncol": ("legend", "ncol"),
        "show_legend": ("legend", "show"),
        # font
        "font_family": ("font", "family"),
        "font_size": ("font", "base_size"),
    }
    direct = {"figsize", "facecolor", "dpi", "marker_size", "marker_shape", "marker_fill",
              "marker_color", "marker_edgecolor", "marker_edgewidth",
              "marker_alpha", "line_width", "band_color", "group_styles",
              "point_styles", "point_names", "point_names_fontsize"}

    for key, val in ov.items():
        if key in mapping:
            section, attr = mapping[key]
            setattr(getattr(config, section), attr, val)
        elif key in direct:
            setattr(config, key, val)
        else:
            raise KeyError(f"Unknown customization override: '{key}'")
