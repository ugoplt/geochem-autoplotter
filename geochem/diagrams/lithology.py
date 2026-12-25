"""Rocks and fossils of a log: the words that name them, and how each one is drawn."""
from __future__ import annotations
import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle

# {name in the legend: (words, width of the bed)}: hard or coarse beds stick out
ROCKS = {
    "Gap": (r"gaps?|lacunes?|hiatus|no recovery|non recuperee?", 0.55),
    "Black shale": (r"black shales?|schistes? noirs?|argiles? noires?", 0.5),
    "Lignite": (r"lignites?", 0.55), "Coal": (r"coals?|charbons?|houilles?|tourbes?|peats?", 0.55),
    "Clay": (r"clays?|claystones?|argiles?|argilites?|muds?|mudstones?|vases?", 0.55),
    "Shale": (r"shales?|schistes?", 0.55), "Silt": (r"silts?|siltstones?|siltites?|limons?", 0.62),
    "Marl": (r"marls?|marlstones?|marnes?", 0.62), "Sand": (r"sands?|sables?", 0.75),
    "Sandstone": (r"sandstones?|gres", 0.85), "Chalk": (r"chalks?|craies?", 0.8),
    "Limestone": (r"limestones?|calcaires?", 0.9), "Dolostone": (r"dolostones?|dolomites?|dolomies?", 0.9),
    "Conglomerate": (r"conglomerats?|conglomerates?|gravels?|graviers?|galets?|breccias?|breches?", 1.0),
    "Evaporite": (r"evaporites?|gypsum|gypses?|anhydrites?|halite|salt|sel", 0.7),
    "Volcanic ash": (r"ash|ashes|cendres?|tuffs?|tufs?|tephras?|bentonites?", 0.6),
    "Lava": (r"lavas?|laves?|basalts?|basaltes?|andesites?|rhyolites?", 0.95),
    "Granite": (r"granites?|granitoids?|granitoides?|gneiss", 1.0),
}
SYMBOLS = {
    "Laminated deposits": r"lamin\w+", "Cross-bedding": r"cross[- ]?bed\w*|obliques?|entrecroise\w*",
    "Shell debris": r"shell debris|debris (?:de )?coquill\w+|bioclast\w*",
    "Shells": r"shells?|coquill\w+|fossil\w*|lumachell\w*|bivalves?|unio",
    "Roots": r"roots?|rootlets?|racin\w+|radicell\w*|rhizo\w+", "Burrows": r"burrow\w*|terriers?|bioturb\w+",
    "Plant debris": r"plants?|vegeta\w+|debris vegeta\w+", "Glauconite": r"glaucon\w+", "Siderite": r"sider\w+",
    "Pyrite": r"pyrit\w*", "Nodules": r"nodul\w*|concretions?",
}
_BLACK = {"Lignite", "Coal"}
_SHELL_WIDTH = 1.0


@dataclass
class Bed:
    start: float
    end: float
    rock: str | None = None
    symbols: list[str] = field(default_factory=list)
    width: float = 0.55
    label: str = ""
    color: str | None = None


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def read_bed(start: float, end: float, text: str) -> Bed:
    """'sable glauconieux, coquilles, 80 %, level 1 #F4E3B0': what is not a known word is written beside."""
    bed, width, others = Bed(start, end), None, []
    if color := re.search(r"#[0-9A-Fa-f]{6}\b", text):
        bed.color, text = color[0], text.replace(color[0], "")
    for part in filter(None, map(str.strip, text.split(","))):
        if share := re.fullmatch(r"(\d{1,3})\s*%", part):
            width = min(max(int(share[1]) / 100, 0.2), 1)
            continue
        words = _plain(part)
        rocks = [(found.start(), -len(found[0]), name) for name, (pattern, _) in ROCKS.items()
                 if (found := re.search(rf"\b(?:{pattern})\b", words))]
        symbols = [name for name, pattern in SYMBOLS.items() if re.search(rf"\b(?:{pattern})\b", words)]
        if "Shell debris" in symbols and "Shells" in symbols:
            symbols.remove("Shells")
        if rocks and bed.rock is None:
            bed.rock = min(rocks)[2]
        bed.symbols += [name for name in symbols if name not in bed.symbols]
        if not rocks and not symbols:
            others.append(part)
    bed.label = ", ".join(others)
    bed.width = width or (ROCKS[bed.rock][1] if bed.rock else _SHELL_WIDTH if "Shells" in bed.symbols else 0.55)
    return bed


# ── Drawing, in inches ──

def draw_bed(ax, x0, y0, x1, y1, rock=None, symbols=(), color=None, inks=None):
    """One bed on axes graduated in inches. inks : {symbol: its color}."""
    color, inks = color or ("black" if rock in _BLACK else "#5A5A5A" if rock == "Black shale" else "white"), inks or {}
    frame = ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, lw=0.8, edgecolor="black", zorder=3, facecolor=color))
    dark = np.dot(to_rgb(color), (0.299, 0.587, 0.114)) < 0.45
    ink = {"color": "white" if dark else "black", "zorder": 3.1, "gid": "reference"}

    def lines(xs, ys, **kw):
        """Broken lines: one piece per row of xs and ys."""
        xs, ys = np.atleast_2d(xs), np.atleast_2d(ys)
        if not xs.size:
            return
        stop = np.full((len(xs), 1), np.nan)
        drawn, = ax.plot(np.hstack([xs, stop]).ravel(), np.hstack([ys, stop]).ravel(),
                         **{"lw": 0.6, "solid_capstyle": "butt", **ink, **kw})
        drawn.set_clip_path(frame)

    def grid(dx, dy, shift=0.5):
        """Places in staggered rows, counted from the middle of the bed: a thin one keeps a row."""
        rows = max(int(round((y1 - y0) / dy)), 1)
        ys = (y0 + y1) / 2 + (np.arange(rows) - (rows - 1) / 2) * dy
        columns = max(int((x1 - x0) / dx), 1)
        xs = (x0 + x1) / 2 + (np.arange(columns) - (columns - 1) / 2) * dx
        found = [(x + (i % 2) * shift * dx - shift * dx / 2, y) for i, y in enumerate(ys) for x in xs]
        return np.array(found, float).reshape(-1, 2)

    def shapes(places, dx, dy, **kw):
        """The same small line at every place."""
        lines(places[:, :1] + np.asarray(dx), places[:, 1:] + np.asarray(dy), **kw)

    def dots(places, size, **kw):
        drawn, = ax.plot(places[:, 0], places[:, 1], ls="", marker="o", ms=size, **{"mew": 0, **ink, **kw})
        drawn.set_clip_path(frame)

    def rows(step, **kw):
        ys = np.arange(y0 + step, y1 - step / 4, step)
        lines(np.tile([x0, x1], (len(ys), 1)), np.repeat(ys[:, None], 2, axis=1), **kw)
        return ys

    def bricks(step=0.11, length=0.22, lean=0.0):
        ys = [y0, *rows(step)]
        for i, y in enumerate(ys):
            xs = np.arange(x0 + (length / 2 if i % 2 else length), x1, length)
            lines(np.stack([xs, xs + lean], axis=1), np.tile([y, min(y + step, y1)], (len(xs), 1)))

    if rock == "Gap":
        lines([[x0, x1], [x0, x1]], [[y0, y1], [y1, y0]])
    elif rock in ("Sand", "Sandstone"):
        dots(grid(0.075, 0.06), 1.3)
        if rock == "Sandstone":
            rows(0.1)
    elif rock == "Silt":
        dots(grid(0.13, 0.07), 1.1)
        shapes(grid(0.13, 0.07) + [0.065, 0], [-0.02, 0.02], [0, 0])
    elif rock == "Clay":
        shapes(grid(0.13, 0.06), [-0.04, 0.04], [0, 0])
    elif rock == "Shale":
        rows(0.045, lw=0.5)
    elif rock == "Marl":
        shapes(grid(0.2, 0.08), [-0.075, -0.015], [0, 0])
        shapes(grid(0.2, 0.08), [0.02, 0.05, 0.08], [-0.015, 0.015, -0.015])
    elif rock == "Limestone":
        bricks()
    elif rock == "Dolostone":
        bricks(lean=0.05)
    elif rock == "Chalk":
        bricks(0.16, 0.32)
        shapes(grid(0.16, 0.16), [-0.02, 0.02], [0, 0])
    elif rock == "Conglomerate":
        dots(grid(0.15, 0.11), 6, mfc="none", mew=0.7, mec=ink["color"])
    elif rock == "Evaporite":
        shapes(grid(0.12, 0.1), [-0.03, 0, 0.03], [0.03, -0.03, 0.03])
        rows(0.2)
    elif rock == "Volcanic ash":
        shapes(grid(0.11, 0.08), [-0.025, 0, 0.025], [0.025, -0.025, 0.025])
    elif rock == "Lava":
        shapes(grid(0.16, 0.12), [-0.04, 0, 0.04], [0.035, -0.035, 0.035], lw=0.9)
    elif rock == "Granite":
        shapes(grid(0.14, 0.12), [-0.03, 0.03], [0, 0])
        shapes(grid(0.14, 0.12), [0, 0], [-0.03, 0.03])

    # ── What it holds, spread over the bed: one kind after the other along the rows ──
    if "Laminated deposits" in symbols:
        rows(0.035, lw=0.5, color=inks.get("Laminated deposits", ink["color"]))
    if "Cross-bedding" in symbols:
        shapes(grid(0.12, 0.12, shift=0), [-0.06, 0.06], [-0.05, 0.05], color=inks.get("Cross-bedding", ink["color"]))
    spread = [s for s in symbols if s not in ("Laminated deposits", "Cross-bedding")]
    places = grid(0.17, 0.16)
    turn = np.linspace(0, np.pi, 9)
    for i, name in enumerate(spread):
        # as many as there are kinds of things: each one gets its share of the places
        at = places[i::len(spread)] if len(places) >= len(spread) else \
            np.array([[x0 + (i + 0.5) * (x1 - x0) / len(spread), (y0 + y1) / 2]])
        if rock not in (None, "Gap", *_BLACK):       # clear of the pattern of the rock
            dots(at, 9, color=color, zorder=3.15)
        own = inks.get(name) or {"Glauconite": "#2E8B3D", "Siderite": "#A9822F", "Pyrite": "#C9A227"}.get(name, ink["color"])
        kw = {"zorder": 3.2, "lw": 1.0, "color": own}
        if name == "Shells":
            shapes(at, 0.05 * np.cos(turn), 0.05 * np.sin(turn) - 0.02, **kw)
        elif name == "Shell debris":
            shapes(at, 0.03 * np.cos(turn[:6]), 0.03 * np.sin(turn[:6]), **kw)
            shapes(at + [0.05, -0.03], 0.02 * np.cos(turn[3:]), 0.02 * np.sin(turn[3:]), **kw)
        elif name == "Roots":
            shapes(at, [0, 0], [0.055, -0.055], **kw)
            shapes(at, [0, -0.035], [0.01, -0.035], **kw)
            shapes(at, [0, 0.035], [-0.01, -0.05], **kw)
        elif name == "Burrows":
            shapes(at, 0.03 * np.cos(-turn), 0.05 * np.sin(-turn) + 0.02, **kw)
        elif name == "Plant debris":
            shapes(at, [-0.045, 0.045], [-0.015, 0.015], **kw)
            shapes(at, [0, 0.02], [0, 0.04], **kw)
        elif name == "Glauconite":
            shapes(at, [-0.025, 0.005], [-0.035, 0.035], **{**kw, "lw": 1.2})
            shapes(at, [0.015, 0.045], [-0.035, 0.035], **{**kw, "lw": 1.2})
        elif name == "Siderite":
            dots(at, 6, mfc=color, mec=own, mew=0.9, zorder=3.2)
            for sign in (1, -1):
                shapes(at, [-0.028, 0.028], [-0.028 * sign, 0.028 * sign], **{**kw, "lw": 0.8})
        elif name == "Pyrite":
            drawn, = ax.plot(at[:, 0], at[:, 1], ls="", marker="s", ms=4, mfc=own, mec=ink["color"], mew=0.6,
                             zorder=3.2, gid="reference")
            drawn.set_clip_path(frame)
        elif name == "Nodules":
            shapes(at, 0.06 * np.cos(2 * turn), 0.03 * np.sin(2 * turn), **kw)
