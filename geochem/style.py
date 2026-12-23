"""
Publication-quality matplotlib style settings.
"""
import matplotlib.pyplot as plt
import matplotlib as mpl

PUBLICATION_RC = {
    # Figure
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.format": "pdf",
    # Font
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 10,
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
    """One legend for all panels, below them, built from the first panel."""
    handles, labels = fig.axes[0].get_legend_handles_labels()
    if handles:
        fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0),
                   **{"ncols": min(len(labels), 6), "frameon": False, **style})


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
