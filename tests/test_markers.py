"""Symboles : formes, remplissages, couleurs, opacité."""
import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.colors import to_rgba

import geochem
from geochem import customize
from geochem.markers import FILLS, SHAPES, STROKES, marker_path, symbol_chart
from geochem.style import PALETTES, palette_colors

RED = "#d62728"


@pytest.fixture
def rocks():
    geochem.apply_publication_style()
    return geochem.load("examples/sample_data.csv").canonical_df()


def basalt(fig):
    return next(c for c in fig.axes[0].collections if c.get_label() == "Basalt")


def styled(rocks, **style):
    fig = geochem.diagrams.tas(rocks, group_col="Rock_type")
    return customize(fig, group_styles={"Basalt": {"color": RED, **style}},
                     marker_edgecolor="black")


def inside(path, x, y):
    """Règle non nulle, celle des formats PDF et SVG."""
    turns = 0.0
    for poly in path.to_polygons(closed_only=True):
        d = poly - (x, y)
        a = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        turns += (a[-1] - a[0]) / (2 * np.pi)
    return round(turns) != 0


def test_the_panel_is_wide():
    assert len(SHAPES) >= 20 and len(FILLS) >= 7
    assert {"o", "s", "^", "v", "D", "*", "x", "+"} <= set(SHAPES)


@pytest.mark.parametrize("fill", FILLS)
def test_every_symbol_draws(fill):
    fig, ax = plt.subplots()
    for i, shape in enumerate(SHAPES):
        ax.scatter([i], [0], label=shape)
    customize(fig, group_styles={s: {"color": RED, "marker": s, "fill": fill} for s in SHAPES})
    fig.canvas.draw()
    for c in ax.collections:
        colors = {tuple(x) for x in (*c.get_facecolor(), *c.get_edgecolor())}
        assert to_rgba(RED) in colors, c.get_label()


@pytest.mark.parametrize("fill", ["ring", "dot", "half"])
@pytest.mark.parametrize("shape", [s for s in SHAPES if s not in STROKES])
def test_the_outline_is_never_broken(shape, fill):
    path = marker_path(shape, fill)
    [outer] = marker_path(shape).to_polygons() if shape not in "o8" else [path.to_polygons()[0]]
    center = outer[:-1].mean(axis=0)
    for a, b in zip(outer[:-1], outer[1:]):
        if np.hypot(*(b - a)) > 1e-6:
            x, y = (a + b) / 2 + 0.03 * (center - (a + b) / 2)     # juste sous le bord
            assert inside(path, x, y)


def test_open_symbol_has_no_inside(rocks):
    c = basalt(styled(rocks, marker="s", fill="open"))
    assert len(c.get_facecolor()) == 0 or c.get_facecolor()[0][3] == 0
    assert tuple(c.get_edgecolor()[0]) == to_rgba(RED)


def test_white_symbol_hides_what_is_behind(rocks):
    c = basalt(styled(rocks, marker="s", fill="white"))
    assert tuple(c.get_facecolor()[0]) == to_rgba("white")
    assert tuple(c.get_edgecolor()[0]) == to_rgba(RED)


def test_full_symbol_keeps_the_chosen_outline(rocks):
    c = basalt(styled(rocks, marker="s", fill="full"))
    assert tuple(c.get_facecolor()[0]) == to_rgba(RED)
    assert tuple(c.get_edgecolor()[0]) == to_rgba("black")


@pytest.mark.parametrize("shape", [s for s in SHAPES if s not in STROKES])
def test_ring_dot_and_half_have_the_right_holes(shape):
    x, y = np.mean(marker_path(shape).to_polygons()[0][:-1], axis=0)
    assert not inside(marker_path(shape, "ring"), x, y)
    assert inside(marker_path(shape, "dot"), x, y)
    half = marker_path(shape, "half")
    assert inside(half, x - 0.08, y) and not inside(half, x + 0.08, y)


@pytest.mark.parametrize("shape", STROKES)
def test_stroke_symbols_take_the_group_color(rocks, shape):
    # une croix n'a que son trait : le contour noir effaçait la couleur du groupe
    c = basalt(styled(rocks, marker=shape))
    assert tuple(c.get_edgecolor()[0]) == to_rgba(RED)


def test_opacity_by_group(rocks):
    fig = geochem.diagrams.tas(rocks, group_col="Rock_type")
    customize(fig, marker_alpha=0.9, group_styles={"Basalt": {"alpha": 0.3}})
    alphas = {c.get_label(): c.get_alpha() for c in fig.axes[0].collections}
    assert alphas["Basalt"] == 0.3 and alphas["Dacite"] == 0.9


def test_fill_for_everyone(rocks):
    fig = customize(geochem.diagrams.tas(rocks, group_col="Rock_type"), marker_fill="open")
    c = basalt(fig)
    assert tuple(c.get_edgecolor()[0]) == to_rgba("#E69F00")    # sa couleur d'origine


@pytest.mark.parametrize("first", FILLS)
def test_a_second_pass_starts_from_the_same_color(rocks, first):
    fig = geochem.diagrams.tas(rocks, group_col="Rock_type")
    customize(fig, marker_fill=first)
    customize(fig, marker_fill="full")
    assert tuple(basalt(fig).get_facecolor()[0]) == to_rgba("#E69F00")


def test_curves_take_the_opacity(rocks):
    fig = geochem.diagrams.ree_pattern(rocks, group_col="Rock_type")
    customize(fig, marker_alpha=0.4)
    median = next(l for l in fig.axes[0].lines if l.get_label() == "Basalt")
    assert to_rgba(median.get_markerfacecolor())[3] == 0.4
    assert to_rgba(median.get_color())[3] == 1            # la courbe reste nette


def test_curves_take_the_symbols_too(rocks):
    fig = geochem.diagrams.ree_pattern(rocks, group_col="Rock_type")
    customize(fig, group_styles={"Basalt": {"color": RED, "marker": "s", "fill": "open"}})
    median = next(l for l in fig.axes[0].lines if l.get_label() == "Basalt")
    assert to_rgba(median.get_markerfacecolor())[3] == 0
    assert to_rgba(median.get_markeredgecolor()) == to_rgba(RED)
    assert to_rgba(median.get_color()) == to_rgba(RED)


def test_legend_shows_the_symbols(rocks):
    fig = styled(rocks, marker="s", fill="open")
    legend = fig.axes[0].get_legend()
    handle = dict(zip([t.get_text() for t in legend.get_texts()], legend.legend_handles))["Basalt"]
    assert tuple(handle.get_edgecolor()[0]) == to_rgba(RED)


@pytest.mark.parametrize("name", ["boxplot", "violin", "histogram", "scatter_matrix"])
def test_statistics_follow_the_group_colors(rocks, name):
    fig = getattr(geochem.diagrams, name)(rocks, group_col="Rock_type")
    customize(fig, group_styles={g: {"color": RED} for g in rocks["Rock_type"].unique()})
    named = [a for ax in fig.axes for a in (*ax.patches, *ax.collections)
             if (a.get_gid() or "").startswith("group:")]
    assert named
    for a in named:
        assert to_rgba(np.atleast_2d(a.get_facecolor())[0][:3]) == to_rgba(RED)


def test_palettes():
    assert len(PALETTES) >= 8
    for name in PALETTES:
        assert len(palette_colors(name, 5)) == 5
        assert len({to_rgba(c) for c in palette_colors(name, 5)}) == 5
        assert len(palette_colors(name, 25)) == 25


def test_symbol_chart_shows_the_whole_panel():
    fig = symbol_chart()
    assert len(fig.axes[0].collections) >= (len(SHAPES) - len(STROKES)) * len(FILLS) + len(STROKES)
