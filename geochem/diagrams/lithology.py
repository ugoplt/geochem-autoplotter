"""Rocks and fossils of a log: the words that name them, and how each one is drawn."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import NamedTuple

import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle

from .pictos import PICTOS, WORDS, draw_picto, found_words, plain


class Rock(NamedTuple):
    french: str
    words: str                      # what names it, besides its two names
    width: float                    # of the bed: hard or coarse ones stick out


ROCKS = {
    "Gap": Rock("Lacune", r"gaps?|lacunes?|hiatus|no recovery|non recuperee?", 0.55),
    "Black shale": Rock("Argile noire", r"black shales?|schistes? noirs?|argiles? noires?", 0.5),
    "Lignite": Rock("Lignite", r"lignites?", 0.55), "Coal": Rock("Charbon", r"coals?|charbons?|houilles?|tourbes?|peats?", 0.55),
    "Clay": Rock("Argile", r"clays?|claystones?|argiles?|argilites?|muds?|mudstones?|vases?", 0.55),
    "Shale": Rock("Schiste argileux", r"shales?|schistes?", 0.55), "Silt": Rock("Silt", r"silts?|siltstones?|siltites?|limons?", 0.62),
    "Marl": Rock("Marne", r"marls?|marlstones?|marnes?", 0.62), "Sand": Rock("Sable", r"sands?|sables?", 0.75),
    "Sandstone": Rock("Grès", r"sandstones?|gres", 0.85), "Chalk": Rock("Craie", r"chalks?|craies?", 0.8),
    "Limestone": Rock("Calcaire", r"limestones?|calcaires?", 0.9), "Dolostone": Rock("Dolomie", r"dolostones?|dolomites?|dolomies?", 0.9),
    # Textures of limestones: Dunham (1962), with Embry & Klovan (1971)
    "Lime mudstone": Rock("Mudstone calcaire", r"(?:lime|carbonate) mudstones?|mudstones? (?:calcaires?|carbonates?)|micrites?", 0.7),
    "Wackestone": Rock("Wackestone", r"wackestones?", 0.75), "Packstone": Rock("Packstone", r"packstones?", 0.85),
    "Grainstone": Rock("Grainstone", r"grainstones?", 0.95),
    "Rudstone": Rock("Rudstone", r"rudstones?|floatstones?", 1.0),
    "Boundstone": Rock("Boundstone", r"boundstones?|framestones?|bindstones?|bafflestones?", 1.0),
    "Conglomerate": Rock("Conglomérat", r"conglomerats?|conglomerates?|gravels?|graviers?|galets?|breccias?|breches?", 1.0),
    "Diamictite": Rock("Diamictite", r"diamict\w*|tills?|tillites?", 0.95),
    "Chert": Rock("Radiolarite", r"cherts?|radiolarites?|diatomites?|jaspes?|jaspers?", 0.85),
    "Evaporite": Rock("Évaporite", r"evaporites?|gypsum|gypses?|anhydrites?|halite|salt|sel", 0.7),
    "Volcanic ash": Rock("Cendre volcanique", r"(?:volcanic )?ash(?:es)?|cendres?(?: volcaniques?)?|tuffs?|tufs?|tephras?|bentonites?", 0.6),
    "Lava": Rock("Lave", r"lavas?|laves?|basalts?|basaltes?|andesites?|rhyolites?", 0.95),
    "Granite": Rock("Granite", r"granites?|granitoids?|granitoides?|gneiss", 1.0),
}
_ROCK_WORDS = {name: rf"\b(?:{rock.words}|{re.escape(plain(rock.french))})\b" for name, rock in ROCKS.items()}
_BLACK = {"Lignite", "Coal"}
_SHELL_WIDTH = 1.0
_TEXTURES = {"Lime mudstone": (0.1, 0), "Wackestone": (0.17, 1.6), "Packstone": (0.1, 2), "Grainstone": (0.075, 2.6), "Rudstone": (0.15, 5)}  # grains: spacing, size


@dataclass
class Bed:
    start: float
    end: float
    rock: str | None = None
    symbols: list[str] = field(default_factory=list)
    width: float = 0.55
    label: str = ""
    color: str | None = None


def read_bed(start: float, end: float, text: str) -> Bed:
    """'sable glauconieux, coquilles, 80 %, level 1 #F4E3B0': what is not a known word is written beside."""
    bed, width, others = Bed(start, end), None, []
    if color := re.search(r"#[0-9A-Fa-f]{6}\b", text):
        bed.color, text = color[0], text.replace(color[0], "")
    for part in filter(None, map(str.strip, text.split(","))):
        if share := re.fullmatch(r"(\d{1,3})\s*%", part):
            width = min(max(int(share[1]) / 100, 0.2), 1)
            continue
        found = found_words(plain(part), {**_ROCK_WORDS, **WORDS})      # 'galets mous' is not a conglomerate
        rocks = [name for name in found if name in ROCKS]
        symbols = [name for name in found if name in PICTOS]
        if rocks and bed.rock is None:
            bed.rock = rocks[0]
        bed.symbols += [name for name in symbols if name not in bed.symbols]
        if not rocks and not symbols:
            others.append(part)
    bed.label = ", ".join(others)
    bed.width = width or (ROCKS[bed.rock].width if bed.rock else _SHELL_WIDTH if "Shells" in bed.symbols else 0.55)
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
    elif rock in _TEXTURES:
        step, size = _TEXTURES[rock]
        bricks(0.16, 0.32)
        if size:
            dots(grid(step, 0.8 * step), size, **({"mfc": color, "mec": ink["color"], "mew": 0.6} if size > 3 else {}))
    elif rock == "Boundstone":
        bricks(0.16, 0.32)
        shapes(grid(0.16, 0.16), 0.03 * np.cos(np.linspace(0, np.pi, 9)), 0.045 * np.sin(np.linspace(0, np.pi, 9)) - 0.02)
        shapes(grid(0.16, 0.16), [0, 0], [-0.02, 0.02])
    elif rock == "Diamictite":
        shapes(grid(0.1, 0.07), [-0.02, 0.02], [0, 0])
        places = grid(0.2, 0.15)
        shapes(places, [-0.03, 0.01, 0.035, -0.01, -0.03], [-0.01, 0.03, 0.0, -0.03, -0.01], lw=0.8)
    elif rock == "Chert":
        rows(0.09)
        shapes(grid(0.15, 0.09), [-0.03, 0, 0.03, 0, -0.03], [0, 0.018, 0, -0.018, 0])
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
    for i, name in enumerate(spread):
        # as many as there are kinds of things: each one gets its share of the places
        at = places[i::len(spread)] if len(places) >= len(spread) else \
            np.array([[x0 + (i + 0.5) * (x1 - x0) / len(spread), (y0 + y1) / 2]])
        if rock not in (None, "Gap", *_BLACK):       # clear of the pattern of the rock
            dots(at, 9, color=color, zorder=3.15)
        draw_picto(ax, name, at, inks.get(name) or PICTOS[name].color or ink["color"], color, clip=frame)
