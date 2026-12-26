"""
Publication-quality matplotlib style settings.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
from matplotlib.ticker import LogFormatterSciNotation
from matplotlib.font_manager import fontManager

# Same widths as Calibri, under the SIL Open Font License (fonts/OFL.txt)
for _file in sorted((Path(__file__).parent / "fonts").glob("*.ttf")):
    fontManager.addfont(_file)

PUBLICATION_RC = {
    # whole fonts in the files: journals often refuse Type 3, and Illustrator keeps the text as text
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    # Figure
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.format": "pdf",
    # Font
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 10,
    "mathtext.fontset": "dejavusans",
    "mathtext.default": "it",
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
    # Axes
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    # Ticks
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.major.width": 0.8,
    "ytick.major.width": 0.8,
    "xtick.minor.visible": True,
    "ytick.minor.visible": True,
    # Lines & markers
    "lines.linewidth": 1.0,
    "lines.markersize": 5,
    "errorbar.capsize": 3,
    # Legend
    "legend.frameon": False,
}

# Colorblind-safe palette (Wong 2011)
PALETTE = [
    "#000000",  # black
    "#E69F00",  # orange
    "#56B4E9",  # sky blue
    "#009E73",  # green
    "#F0E442",  # yellow
    "#0072B2",  # blue
    "#D55E00",  # vermillion
    "#CC79A7",  # pink
]

# Ready-made palettes. The first five stay readable with color blindness; the names of
# matplotlib colormaps stand for a gradient, for groups that have an order (age, depth).
PALETTES = {
    "Okabe-Ito": PALETTE,
    # the usual colors of drawn logs: carbon, clays, water, oxides
    "Log": ["#1C1D1A", "#38B44A", "#26ABE2", "#BF202F", "#F7941D", "#662D91", "#2E3192", "#A7A9AC"],
    # Paul Tol, https://sronpersonalpages.nl/~pault/
    "Tol bright": ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"],
    "Tol vibrant": ["#EE7733", "#0077BB", "#33BBEE", "#EE3377", "#CC3311", "#009988", "#BBBBBB"],
    "Tol muted": ["#CC6677", "#332288", "#DDCC77", "#117733", "#88CCEE", "#882255",
                  "#44AA99", "#999933", "#AA4499"],
    "cividis": "cividis",
    "viridis": "viridis",
    "plasma": "plasma",
    "coolwarm": "coolwarm",
    "tab10": "tab10",
    "Set1": "Set1",
    "Dark2": "Dark2",
    "Greys": "Greys",
}


def palette_colors(name: str, n: int) -> list[str]:
    """`n` colors of a palette: spread over a gradient, or repeated once used up."""
    colors = PALETTES[name]
    if isinstance(colors, str):
        cmap = mpl.colormaps[colors]
        if cmap.N > 20:
            # the ends of a gradient are too pale or too dark to print
            low, high = (0.3, 1.0) if name == "Greys" else (0.0, 0.92)
            return [mpl.colors.to_hex(cmap(x)) for x in np.linspace(low, high, n)]
        colors = [mpl.colors.to_hex(c) for c in cmap.colors]
    return [colors[i % len(colors)] for i in range(n)]


def apply_publication_style():
    """Apply publication-ready rcParams globally."""
    mpl.rcParams.update(PUBLICATION_RC)
    plt.rcParams["axes.prop_cycle"] = mpl.cycler(color=PALETTE)


def save_figure(fig, path: str, formats=("pdf", "png"), dpi=300):
    """Save figure in multiple formats for publication and presentation."""
    from pathlib import Path
    base = Path(path).with_suffix("")
    for fmt in formats:
        fig.savefig(f"{base}.{fmt}", dpi=dpi, bbox_inches="tight")
        print(f"Saved: {base}.{fmt}")


def shared_legend(fig, **style):
    """One legend for all panels, below them. A group may be missing from some."""
    entries = {}
    for ax in fig.axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            entries.setdefault(label, handle)
    for ncols in range(min(len(entries), 6), 0, -1):
        legend = fig.legend(entries.values(), entries.keys(), loc="upper center", bbox_to_anchor=(0.5, 0),
                            **{"ncols": ncols, "frameon": False, **style})
        if "ncols" in style or ncols == 1 or legend.get_window_extent().width <= fig.bbox.width:
            return
        legend.remove()


def spans_orders(values, factor=100) -> bool:
    """True if all-positive data spans > ~2 orders of magnitude (log-worthy)."""
    v = values[np.isfinite(values)]
    v = v[v > 0]
    if len(v) < 3:
        return False
    return bool(v.max() / v.min() > factor)


class _PlainLog(LogFormatterSciNotation):
    """0.1, 2, 50 rather than 10^-1, 2×10^0, 5×10^1, unless the axis is very wide."""

    def __call__(self, x, pos=None):
        text = super().__call__(x, pos)
        low, high = sorted(self.axis.get_view_interval())
        return f"{x:g}" if text and low >= 1e-3 and high <= 1e4 else text


def log_scale(ax, axes="xy"):
    """Log axes with readable tick labels."""
    for name in axes:
        getattr(ax, f"set_{name}scale")("log")
        axis = getattr(ax, f"{name}axis")
        axis.set_major_formatter(_PlainLog())
        axis.set_minor_formatter(_PlainLog(minor_thresholds=(1, 0.4)))


def mark_reference(ax):
    """
    Tag what is drawn so far (field boundaries, reference points) as reference, so
    that customize() restyles the samples only. Call it before plotting the data.
    """
    for artist in (*ax.lines, *ax.collections):
        artist.set_gid("reference")


# Decorator for small multiples and category axes: minor ticks clutter the former,
# mean nothing on the latter, and take 40 % of the drawing time.
no_minor_ticks = mpl.rc_context({"xtick.minor.visible": False,
                                 "ytick.minor.visible": False})
