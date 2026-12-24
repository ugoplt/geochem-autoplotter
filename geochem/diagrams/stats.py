"""
Statistical diagrams: distributions, correlations, multivariate structure.

All follow the uniform signature  fn(df, group_col=None, ...) -> Figure
so they plug into the auto-plotter and the app like any other diagram.
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
from matplotlib.ticker import MaxNLocator, NullFormatter
import pandas as pd

from ..recognizer import COMPANIONS
from ..style import log_scale, no_minor_ticks, shared_legend, spans_orders

_TEXT_META = {"Sample", "Rock_type"}


def _short(name, longest=24) -> str:
    """A name that fits under an axis: some groups are named by a whole sentence."""
    name = str(name)
    return name if len(name) <= longest else name[:longest - 1].rstrip(" ,;:-") + "…"


def _numeric_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns
            if c not in _TEXT_META and c not in COMPANIONS and pd.api.types.is_numeric_dtype(df[c])]


# Numeric columns that are not chemistry: no business in a PCA or a correlation
_NOT_CHEMISTRY = {"Latitude", "Longitude", "Altitude", "Depth", "Height", "Age", "Total", "pH", "EC", "TDS", "87Rb/86Sr", "147Sm/144Nd"}


def _chemistry_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in _numeric_cols(df) if c not in _NOT_CHEMISTRY]


# Shown first when there are no major oxides (minerals)
_USEFUL_TRACES = ("Ti", "Hf", "Th", "U", "Y", "Ce", "Eu", "Yb", "Nb", "Sr", "La", "Zr")


def _pick_elements(df, elements, max_n=9):
    """The elements asked for, or a readable subset for small-multiple plots."""
    cols = _chemistry_cols(df) if elements is None else elements
    cols = [c for c in cols if c in df.columns and df[c].notna().any()]
    if elements is not None:
        return cols
    if "SiO2" not in cols:
        cols = sorted(cols, key=lambda c: (_USEFUL_TRACES.index(c) if c in _USEFUL_TRACES
                                           else len(_USEFUL_TRACES)))
    return cols[:max_n]


def group_colors(df, group_col) -> dict:
    """
    {group: color}, groups in sorted order like the other diagrams. Colors start over
    once the palette is used up.
    """
    palette = [p["color"] for p in plt.rcParams["axes.prop_cycle"]]
    return {g: palette[i % len(palette)]
            for i, (g, _) in enumerate(df.groupby(group_col))}


# ── Box plots ──────────────────────────────────────────────────────────────────

@no_minor_ticks
def boxplot(df, group_col=None, elements=None, log="auto", figsize=None) -> plt.Figure:
    """
    Box plots of each element; split by group if group_col given.

    log : "auto" | True | False — concentrations spanning orders of magnitude
        get a log Y axis ("auto" decides per element; same rule as violin()).
    """
    cols = _pick_elements(df, elements)
    if not cols:
        raise ValueError("No numeric columns for box plots")
    n = len(cols)
    ncols = min(3, n)
    nrows = int(np.ceil(n / ncols))
    figsize = figsize or (4 * ncols, 3 * nrows)
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, squeeze=False)
    axes = axes.flatten()

    groups = None
    if group_col and group_col in df.columns:
        groups = group_colors(df, group_col)
    median = {"color": "black", "lw": 1.4}       # not the second color of the palette
    fliers = {"marker": "o", "ms": 2.5, "mfc": "none", "mec": "0.4", "mew": 0.6,
              "gid": "reference"}            # customize() leaves them small

    for i, col in enumerate(cols):
        ax = axes[i]
        colvals = df[col].dropna().values.astype(float)
        use_log = spans_orders(colvals) if log == "auto" else bool(log)

        def _clean(arr):
            arr = arr[np.isfinite(arr)]
            return arr[arr > 0] if use_log else arr   # log axis needs positives

        if groups:
            data = [_clean(df.loc[df[group_col] == g, col].dropna().values.astype(float))
                    for g in groups]
            bp = ax.boxplot(data, patch_artist=True, showfliers=True, medianprops=median,
                            flierprops=fliers)
            # not the labels= argument: renamed in matplotlib 3.9, then removed
            ax.set_xticks(range(1, len(groups) + 1), [_short(g) for g in groups])
            for patch, (g, c) in zip(bp["boxes"], groups.items()):
                patch.set(facecolor=c, alpha=0.6, gid=f"group:{g}")
            ax.tick_params(axis="x", labelrotation=45, labelsize=7)
        else:
            ax.boxplot(_clean(colvals), patch_artist=True, medianprops=median,
                       flierprops=fliers, boxprops={"facecolor": "#0072B2", "alpha": 0.6})
        if use_log:
            log_scale(ax, "y")
        ax.set_title(col + ("  (log)" if use_log else ""), fontsize=9)
    for j in range(n, len(axes)):
        axes[j].set_visible(False)
    fig.suptitle("Box plots" + (f" by {group_col}" if groups else ""), y=1.01)
    fig.tight_layout()
    return fig


# ── Violin plots ────────────────────────────────────────────────────────────────

@no_minor_ticks
def violin(df, group_col=None, elements=None, show_points=True,
           log="auto", figsize=None) -> plt.Figure:
    """
    Violin plots (distribution shape) per element, split by group.
    Individual data points are overlaid with horizontal jitter (point density)
    when show_points=True.

    log : "auto" | True | False
        Concentrations spanning orders of magnitude are plotted on a log Y axis.
        "auto" (default) logs an element only when its data is all-positive and
        spans > 2 orders of magnitude (the usual case for trace elements).
    """
    from matplotlib.ticker import FuncFormatter, FixedLocator

    cols = _pick_elements(df, elements)
    if not cols:
        raise ValueError("No numeric columns for violin plots")
    n = len(cols)
    ncols = min(3, n)
    nrows = int(np.ceil(n / ncols))
    figsize = figsize or (4 * ncols, 3 * nrows)
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, squeeze=False)
    axes = axes.flatten()
    rng = np.random.default_rng(0)

    groups = None
    if group_col and group_col in df.columns:
        groups = group_colors(df, group_col)

    def _prep(values, use_log):
        """Drop non-finite (and non-positive if log); return transformed array."""
        v = values[np.isfinite(values)]
        if use_log:
            v = v[v > 0]
            v = np.log10(v)
        return v

    def _jitter(ax, pos, values, color, group=""):
        if not show_points or len(values) == 0:
            return
        v = values if len(values) <= 500 else rng.choice(values, 500, replace=False)
        x = pos + rng.uniform(-0.12, 0.12, size=len(v))
        ax.scatter(x, v, s=8, color=color, alpha=0.5, edgecolor="none", zorder=3,
                   gid=f"group:{group}")

    def _format_log_axis(ax):
        """Show real values (10^tick) on a log-transformed axis with decade ticks."""
        lo, hi = ax.get_ylim()
        decades = np.arange(np.floor(lo), np.ceil(hi) + 1)
        ax.yaxis.set_major_locator(FixedLocator(decades))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{10**v:g}"))

    for i, col in enumerate(cols):
        ax = axes[i]
        colvals = df[col].dropna().values.astype(float)
        use_log = spans_orders(colvals) if log == "auto" else bool(log)

        if groups:
            data, present, pal = [], [], []
            for g, c in groups.items():
                d = _prep(df.loc[df[group_col] == g, col].dropna().values.astype(float), use_log)
                if len(d) > 1:                  # KDE needs ≥2 points
                    data.append(d); present.append(g); pal.append(c)
            if not data:
                ax.set_visible(False); continue
            parts = ax.violinplot(data, showmedians=True)
            for k, (pc, d, c, g) in enumerate(zip(parts["bodies"], data, pal, present), start=1):
                pc.set(facecolor=c, alpha=0.45, gid=f"group:{g}")
                _jitter(ax, k, d, c, g)
            ax.set_xticks(range(1, len(present) + 1))
            ax.set_xticklabels([_short(g) for g in present], rotation=45, fontsize=7)
        else:
            d = _prep(colvals, use_log)
            if len(d) > 1:
                ax.violinplot(d, showmedians=True)
                _jitter(ax, 1, d, "#0072B2")

        if use_log:
            _format_log_axis(ax)
        ax.set_title(col + ("  (log)" if use_log else ""), fontsize=9)

    for j in range(n, len(axes)):
        axes[j].set_visible(False)
    fig.suptitle("Violin plots" + (f" by {group_col}" if groups else ""), y=1.01)
    fig.tight_layout()
    return fig


# ── Histograms / KDE ─────────────────────────────────────────────────────────────

@no_minor_ticks
def histogram(df, group_col=None, elements=None, bins=15, log="auto",
              figsize=None) -> plt.Figure:
    """
    Histograms per element; overlaid by group if group_col given.

    log : "auto" | True | False — concentrations spanning orders of magnitude
        use log-spaced bins and a log X axis ("auto" decides per element).
    """
    cols = _pick_elements(df, elements)
    if not cols:
        raise ValueError("No numeric columns for histograms")
    n = len(cols)
    ncols = min(3, n)
    nrows = int(np.ceil(n / ncols))
    figsize = figsize or (4 * ncols, 3 * nrows)
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, squeeze=False)
    axes = axes.flatten()

    groups = None
    if group_col and group_col in df.columns:
        groups = group_colors(df, group_col)

    for i, col in enumerate(cols):
        ax = axes[i]
        colvals = df[col].dropna().values.astype(float)
        use_log = spans_orders(colvals) if log == "auto" else bool(log)

        # build common bin edges (log-spaced when use_log) so groups align
        pos = colvals[colvals > 0] if use_log else colvals[np.isfinite(colvals)]
        if use_log and len(pos) > 1:
            edges = np.logspace(np.log10(pos.min()), np.log10(pos.max()), bins + 1)
        else:
            edges = bins

        if groups:
            for g, c in groups.items():
                d = df.loc[df[group_col] == g, col].dropna().values.astype(float)
                if use_log:
                    d = d[d > 0]
                if len(d):
                    ax.hist(d, bins=edges, alpha=0.5, label=str(g), color=c, gid=f"group:{g}")
        else:
            ax.hist(pos, bins=edges, color="#0072B2", alpha=0.8)
        if use_log:
            log_scale(ax, "x")
        ax.set_title(col + ("  (log)" if use_log else ""), fontsize=9)
    for j in range(n, len(axes)):
        axes[j].set_visible(False)
    fig.suptitle("Histograms" + (f" by {group_col}" if groups else ""), y=1.01)
    fig.tight_layout()
    shared_legend(fig)
    return fig


# ── Point-density scatter (hexbin) ───────────────────────────────────────────────

def _auto_xy(df, x, y):
    """Pick a sensible (x, y) pair if not provided."""
    cols = _numeric_cols(df)
    cols = [c for c in cols if df[c].notna().sum() > 2]
    if x is None or x not in cols:
        x = "SiO2" if "SiO2" in cols else (cols[0] if cols else None)
    if y is None or y not in cols or y == x:
        # pick the column most correlated with x (most informative pair)
        candidates = [c for c in cols if c != x]
        if x is not None and candidates:
            corr = df[[x] + candidates].corr().loc[x, candidates].abs()
            y = corr.idxmax() if corr.notna().any() else candidates[0]
        elif candidates:
            y = candidates[0]
    return x, y


def density_scatter(df, group_col=None, x=None, y=None,
                    gridsize=30, figsize=(7.5, 6)) -> plt.Figure:
    """
    2-D point-density plot (hexbin) of y vs x — reveals where analyses
    concentrate when ordinary scatter points overlap. x/y auto-selected
    if not given.
    """
    x, y = _auto_xy(df, x, y)
    if x is None or y is None:
        raise ValueError("Need at least 2 numeric columns for a density plot")
    data = df[[x, y]].dropna()
    if len(data) < 3:
        raise ValueError("Need at least 3 complete points for a density plot")

    fig, ax = plt.subplots(figsize=figsize)
    hb = ax.hexbin(data[x].values, data[y].values,
                   gridsize=gridsize, cmap="viridis", mincnt=1, linewidths=0.2)
    if hb.get_array().max() == 1:
        hb.set_clim(0, 1)
    fig.colorbar(hb, ax=ax, label="Number of analyses", ticks=MaxNLocator(integer=True))
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    ax.set_title(f"Point density: {y} vs {x}  (n={len(data)})")
    fig.tight_layout()
    return fig


# ── Correlation heatmap ──────────────────────────────────────────────────────────

@no_minor_ticks
def correlation_heatmap(df, group_col=None, method="pearson", figsize=None) -> plt.Figure:
    """Correlation matrix of all analytic elements (Pearson by default)."""
    cols = [c for c in _chemistry_cols(df) if df[c].notna().sum() > 2]
    if len(cols) < 3:
        raise ValueError("Need at least 3 numeric columns for a correlation matrix")
    corr = df[cols].corr(method=method)
    n = len(cols)
    figsize = figsize or (max(6, n * 0.5), max(5, n * 0.5))
    fig, ax = plt.subplots(figsize=figsize)
    im = ax.imshow(corr.values, vmin=-1, vmax=1, cmap="RdBu_r", aspect="auto")
    ax.set_xticks(range(n)); ax.set_xticklabels(cols, rotation=90, fontsize=7)
    ax.set_yticks(range(n)); ax.set_yticklabels(cols, fontsize=7)
    # annotate when small enough
    if n <= 18:
        for i in range(n):
            for j in range(n):
                v = corr.values[i, j]
                ax.text(j, i, f"{v:.2f}", ha="center", va="center",
                        fontsize=5.5, color="white" if abs(v) > 0.6 else "0.2")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label=f"{method.capitalize()} r")
    ax.set_title(f"Correlation matrix ({method})")
    fig.tight_layout()
    return fig


# ── Scatter matrix (pair plot) ───────────────────────────────────────────────────

@no_minor_ticks
def scatter_matrix(df, group_col=None, elements=None, max_n=5, figsize=None) -> plt.Figure:
    """
    Pairwise scatter matrix of a few elements, colored by group. An element that
    spans more than 2 orders of magnitude gets log axes.
    """
    cols = _pick_elements(df, elements, max_n=max_n)
    if len(cols) < 2:
        raise ValueError("Need at least 2 numeric columns for a scatter matrix")
    n = len(cols)
    figsize = figsize or (2.2 * n, 2.2 * n)
    fig, axes = plt.subplots(n, n, figsize=figsize, squeeze=False)

    groups = None
    if group_col and group_col in df.columns:
        groups = group_colors(df, group_col)

    # a zero has no place on a log axis: better a squeezed plot than a missing sample
    wide = [spans_orders(df[c].to_numpy(float)) and not (df[c] <= 0).any() for c in cols]

    for i in range(n):
        for j in range(n):
            ax = axes[i][j]
            if i == j:
                v = df[cols[i]].dropna().to_numpy(float)
                ax.hist(v, bins=np.geomspace(v.min(), v.max(), 13) if wide[i] else 12, color="0.6")
            else:
                if groups:
                    for g, c in groups.items():
                        sub = df[df[group_col] == g]
                        ax.scatter(sub[cols[j]], sub[cols[i]], s=10, color=c, alpha=0.7,
                                   gid=f"group:{g}", label=str(g))
                else:
                    ax.scatter(df[cols[j]], df[cols[i]], s=10, color="#0072B2", alpha=0.7,
                               gid="group:")
            log_scale(ax, ("x" if wide[j] else "") + ("y" if wide[i] and i != j else ""))
            if i == n - 1:
                ax.set_xlabel(cols[j], fontsize=8)
            else:
                ax.xaxis.set_major_formatter(NullFormatter())
                ax.xaxis.set_minor_formatter(NullFormatter())
            if j == 0:
                ax.set_ylabel(cols[i], fontsize=8)
            else:
                ax.yaxis.set_major_formatter(NullFormatter())
                ax.yaxis.set_minor_formatter(NullFormatter())
            ax.tick_params(labelsize=6)
    fig.suptitle("Scatter matrix", y=1.005)
    fig.tight_layout()
    shared_legend(fig)
    return fig


# ── PCA biplot ───────────────────────────────────────────────────────────────────

def _spread_labels(ax, texts):
    """Move overlapping labels apart, up or down, inside the frame."""
    fig = ax.figure
    renderer = fig.canvas.get_renderer()
    frame, to_data = ax.get_window_extent(renderer), ax.transData.inverted()
    placed = []
    for t in texts:
        box = t.get_window_extent(renderer)
        step, x = box.height * 0.25, (box.x0 + box.x1) / 2
        # nearest free place: here, then a little further each time on both sides
        for k in range(400):
            moved = box.translated(0, step * ((k + 1) // 2) * (1 if k % 2 else -1))
            if (frame.y0 <= moved.y0 and moved.y1 <= frame.y1
                    and not any(moved.overlaps(p) for p in placed)):
                break
        placed.append(moved.padded(0.5))
        t.set_position(to_data.transform((x, (moved.y0 + moved.y1) / 2)))


def pca_biplot(df, group_col=None, transform="none", figsize=(8, 7)) -> plt.Figure:
    """
    Principal Component Analysis biplot (PC1 vs PC2) with variable loadings.
    Drops rows with missing data.

    transform : "none" standardizes the concentrations. "clr" takes centered
        log-ratios instead (Aitchison & Greenacre 2002): concentrations sum to 100 %,
        so one rising makes the others fall, and log-ratios are free of that effect,
        of units and of dilution. It leaves out isotope ratios and rows with a zero.
    """
    cols = [c for c in _chemistry_cols(df) if df[c].notna().sum() > 2]
    if transform == "clr":
        cols = [c for c in cols if "/" not in c and c not in ("eNd", "eSr")]
        df = df.assign(**{c: df[c].where(df[c] > 0) for c in cols})
    if len(cols) < 3:
        raise ValueError("Need at least 3 numeric columns for PCA")
    sub = df[cols].dropna(axis=0)
    if sub.shape[0] < 3:
        raise ValueError("Need at least 3 complete samples for PCA")
    cols = [c for c in cols if sub[c].std() > 0]     # a constant column says nothing
    if len(cols) < 3:
        raise ValueError("Need at least 3 varying columns for PCA")
    sub = sub[cols]

    X = sub.values.astype(float)
    if transform == "clr":
        X = np.log(X)
        X = X - X.mean(1, keepdims=True)
        X = X - X.mean(0)
    else:
        X = (X - X.mean(0)) / X.std(0, ddof=1)
    U, S, Vt = np.linalg.svd(X, full_matrices=False)
    scores = U * S
    var = (S ** 2) / np.sum(S ** 2) * 100

    fig, ax = plt.subplots(figsize=figsize)
    # one place per row of the table, empty when incomplete: customize() names them in order
    places = pd.DataFrame(scores[:, :2], index=sub.index).reindex(df.index)
    if group_col and group_col in df.columns:
        for g, c in group_colors(df, group_col).items():
            rows = places[df[group_col] == g]
            ax.scatter(rows[0], rows[1], s=40, color=c, label=str(g), zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(places[0], places[1], s=40, color="#0072B2", zorder=5)

    # variable loadings (arrows)
    load = Vt.T[:, :2]
    scale = np.abs(scores[:, :2]).max() / (np.abs(load).max() + 1e-9) * 0.8
    tips = load * scale
    for x, y in tips:
        ax.add_patch(FancyArrowPatch((0, 0), (x, y), arrowstyle="-|>", mutation_scale=9,
                                     color="0.45", lw=0.8, shrinkA=0, shrinkB=0))
    ax.update_datalim(tips * 1.15)
    ax.autoscale_view()
    # the longest arrows choose their place first
    order = np.argsort(-np.hypot(*tips.T))
    names = [ax.text(*(tips[k] * 1.07), cols[k], fontsize=7, color="0.2",
                     ha="center", va="center", zorder=6) for k in order]

    ax.axhline(0, color="gray", lw=0.5, ls="--")
    ax.axvline(0, color="gray", lw=0.5, ls="--")
    ax.set_xlabel(f"PC1 ({var[0]:.1f} %)")
    ax.set_ylabel(f"PC2 ({var[1]:.1f} %)")
    ax.set_title(f"PCA biplot{', centered log-ratios' if transform == 'clr' else ''}"
                 f" (n = {len(sub)}/{len(df)})")
    fig.tight_layout()
    _spread_labels(ax, names)
    return fig


# ── Hierarchical clustering dendrogram ───────────────────────────────────────────

_MAX_LEAVES = 100


@no_minor_ticks
def dendrogram(df, group_col=None, figsize=(10, 5)) -> plt.Figure:
    """
    Hierarchical clustering of samples (Ward) on standardized elements.
    Beyond 100 samples the lowest branches are merged; "(12)" stands for 12 samples.
    """
    from scipy.cluster.hierarchy import linkage, dendrogram as scipy_dendro
    cols = [c for c in _chemistry_cols(df) if df[c].notna().sum() > 2]
    if len(cols) < 3:
        raise ValueError("Need at least 3 numeric columns for clustering")
    sub = df[cols].dropna(axis=0)
    if sub.shape[0] < 3:
        raise ValueError("Need at least 3 complete samples for clustering")

    X = sub.values.astype(float)
    X = (X - X.mean(0)) / (X.std(0, ddof=1) + 1e-12)
    Z = linkage(X, method="ward")

    if group_col and group_col in df.columns:
        labels = df.loc[sub.index, group_col].astype(str).values
    elif "Sample" in df.columns:
        labels = df.loc[sub.index, "Sample"].astype(str).values
    else:
        labels = [str(i) for i in sub.index]

    fig, ax = plt.subplots(figsize=figsize)
    merged = {"truncate_mode": "lastp", "p": _MAX_LEAVES} if len(sub) > _MAX_LEAVES else {}
    scipy_dendro(Z, labels=[_short(name) for name in labels], ax=ax, leaf_rotation=90, leaf_font_size=7, **merged)
    ax.set_ylabel("Distance (Ward)")
    ax.set_title(f"Hierarchical clustering (n = {len(sub)}/{len(df)})")
    fig.tight_layout()
    return fig
