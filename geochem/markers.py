"""
Symbols: every shape in SHAPES comes in every fill in FILLS.

"ring", "dot" and "half" are cut into the shape itself, so they export as one clean
path and look the same in the figure and in the legend.
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgba
from matplotlib.markers import MarkerStyle
from matplotlib.path import Path
from matplotlib.transforms import Bbox

# Marker code → matplotlib marker. Codes are matplotlib's own, plus a few names.
SHAPES = {
    "o": "o", "s": "s", "D": "D", "^": "^", "v": "v", "*": "*", "P": "P", "X": "X",
    "p": "p", "h": "h", "<": "<", ">": ">", "d": "d", "H": "H", "8": "8",
    "star4": (4, 1, 0), "star6": (6, 1, 0), "star8": (8, 1, 0),
    "dome": None, "bowl": None,
    "x": "x", "+": "+", "asterisk": (6, 2, 0), "1": "1", "2": "2",
}

# Lines only, nothing to fill: they are drawn in the group color whatever the fill
STROKES = ("x", "+", "asterisk", "1", "2")

FILLS = ("full", "open", "ring", "dot", "half", "light", "white")

# Outline of open symbols and strokes when none is asked for (points)
_LINE = 1.2


def _half_disc(up):
    a = np.linspace(0, np.pi, 40)
    xy = np.column_stack([np.cos(a), np.sin(a) - 0.5]) * 0.55
    return Path(np.vstack([xy, xy[:1]]) * (1, 1 if up else -1), closed=True)


def _outline(shape):
    if shape in ("dome", "bowl"):
        return _half_disc(shape == "dome")
    m = MarkerStyle(SHAPES.get(shape, shape))
    return m.get_path().transformed(m.get_transform())


def _polygon(path):
    """Vertices of a closed shape, counter-clockwise."""
    # flattened at a large scale, so that curves stay smooth in print
    xy = max(Path(path.vertices * 200, path.codes).to_polygons(), key=len) / 200
    x, y = xy[:-1].T
    area = np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
    return xy if area > 0 else xy[::-1]


def _inset(xy, share, most):
    """The same shape inside itself, at a constant distance from its outline."""
    p = xy[:-1]
    p = p[np.hypot(*(p - np.roll(p, 1, axis=0)).T) > 1e-6]
    edge = np.roll(p, -1, axis=0) - p
    normal = np.column_stack([-edge[:, 1], edge[:, 0]]) / np.hypot(*edge.T)[:, None]
    # from the center to the nearest edge line: further than that, nothing is left
    depth = np.min(np.sum((_center(xy) - p) * normal, axis=1))
    before = np.roll(normal, 1, axis=0)
    corner = (normal + before) / (1 + np.sum(normal * before, axis=1))[:, None]
    q = p + min(share * depth, most) * corner
    return np.vstack([q, q[:1]]), depth


def _center(xy):
    """Centroid of the surface."""
    (x, y), (x1, y1) = xy[:-1].T, xy[1:].T
    cross = x * y1 - x1 * y
    return np.array([np.sum((x + x1) * cross), np.sum((y + y1) * cross)]) / (3 * np.sum(cross))


def marker_path(shape: str, fill: str = "full") -> Path:
    """The symbol as one path, to be filled with the nonzero rule."""
    path = _outline(shape)
    if shape in STROKES or fill not in ("ring", "dot", "half"):
        return path
    outer = _polygon(path)
    center = _center(outer)
    hole, depth = _inset(outer, *((0.5, 0.2) if fill == "ring" else (0.35, 0.08)))
    parts = [outer, hole[::-1]]                       # the other way round: a hole
    if fill == "dot":
        a = np.linspace(0, 2 * np.pi, 33)
        parts.append(center + min(0.5 * depth, 0.17) * np.column_stack([np.cos(a), np.sin(a)]))
    if fill == "half":
        left = Path(outer, closed=True).clip_to_bbox(Bbox([[-9, -9], [center[0], 9]]))
        parts.append(_polygon(left))
    return Path.make_compound_path(*(Path(p, closed=True) for p in parts))


def marker_colors(color, shape: str, fill: str, edgecolor=None, edgewidth=None):
    """(inside, outline, outline width) of a symbol of that color."""
    if shape in STROKES:
        return color, color, edgewidth or _LINE
    if fill == "full":
        return color, edgecolor or color, edgewidth
    if fill in ("ring", "dot", "half"):
        return color, "none", 0
    inside = {"open": "none", "white": "white",
              "light": tuple(0.7 + 0.3 * c for c in to_rgba(color)[:3])}[fill]
    return inside, color, edgewidth or _LINE


def symbol_chart(color="#0072B2", names=None, fill_names=None) -> plt.Figure:
    """Every shape in every fill: the panel to choose from."""
    fig, ax = plt.subplots(figsize=(6.5, 0.3 * len(SHAPES) + 0.6))
    for row, shape in enumerate(SHAPES):
        for col, fill in enumerate(FILLS if shape not in STROKES else FILLS[:1]):
            inside, line, width = marker_colors(color, shape, fill, "black", None)
            ax.scatter([col], [row], s=110, marker=marker_path(shape, fill),
                       facecolor=inside, edgecolor=line, linewidth=0.8 if width is None else width)
    ax.set_yticks(range(len(SHAPES)), [(names or {}).get(s, s) for s in SHAPES])
    ax.set_xticks(range(len(FILLS)), [(fill_names or {}).get(f, f) for f in FILLS])
    ax.xaxis.tick_top()
    ax.tick_params(length=0, which="both")
    ax.spines[:].set_visible(False)
    ax.set_xlim(-0.5, len(FILLS) - 0.5)
    ax.set_ylim(len(SHAPES) - 0.5, -0.6)
    fig.tight_layout()
    return fig
