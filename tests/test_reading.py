"""Ce qui rend une figure lisible : légendes, graduations, ordre, noms, choix des éléments."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem import customize
from geochem import diagrams as d


@pytest.fixture
def rocks():
    geochem.apply_publication_style()
    return geochem.load("examples/sample_data.csv").canonical_df()


@pytest.fixture
def minerals():
    """Des éléments en trace étalés sur plusieurs ordres de grandeur."""
    rng = np.random.default_rng(1)
    names = ["Li", "B", "F", "Na", "Al", "P", "Y", "La", "Ce", "Sm", "Eu", "Gd", "Yb", "Hf", "Th", "U", "Ti"]
    df = pd.DataFrame({c: 10 ** rng.normal(1, 1, 60) for c in names})
    return df.assign(Rock_type=["b", "a", "c"] * 20)


def ticks(axis):
    axis.axes.figure.canvas.draw()
    return [t for t in (l.get_text() for l in axis.get_ticklabels(which="both")) if t]


def test_log_axes_are_written_in_plain_numbers(rocks):
    ax = d.sr_y(rocks).axes[0]
    for axis in (ax.xaxis, ax.yaxis):
        assert ticks(axis) and all(float(t) > 0 for t in ticks(axis))     # ni 10^1 ni 2×10^1


def test_very_wide_log_axes_keep_powers_of_ten():
    df = pd.DataFrame({"Sr": [1e-3, 1e5], "Y": [1., 1.1]})
    assert any("10^" in t for t in ticks(d.sr_y(df, show_threshold=False).axes[0].yaxis))


@pytest.mark.parametrize("name", ["histogram", "scatter_matrix"])
def test_small_multiples_share_one_legend(rocks, name):
    fig = getattr(d, name)(rocks, group_col="Rock_type")
    customize(fig, legend_loc="best")
    assert len(fig.legends) == 1 and not any(ax.get_legend() for ax in fig.axes)
    assert [t.get_text() for t in fig.legends[0].get_texts()] == \
        ["Andesite", "Basalt", "Dacite", "Rhyolite"]


def test_groups_come_in_the_same_order_everywhere(rocks):
    fig = d.boxplot(rocks, group_col="Rock_type")          # Basalt est le premier du fichier
    assert ticks(fig.axes[0].xaxis) == ["Andesite", "Basalt", "Dacite", "Rhyolite"]


def test_statistics_take_the_elements_asked_for(minerals):
    wanted = ["U", "Th", "Hf", "Ti", "Y", "La", "Ce", "Sm", "Eu", "Yb"]
    for f in (d.boxplot, d.violin, d.histogram):
        shown = [ax.get_title().split()[0] for ax in f(minerals, elements=wanted).axes if ax.get_visible()]
        assert shown == wanted
    assert len(d.scatter_matrix(minerals, elements=wanted[:6]).axes) == 36


def test_trace_elements_only_start_with_the_useful_ones(minerals):
    shown = {ax.get_title().split()[0] for ax in d.boxplot(minerals).axes}
    assert {"Ti", "Hf", "Th", "U", "Y", "Ce", "Eu", "Yb"} <= shown and "Li" not in shown


def test_scatter_matrix_goes_log_when_needed(minerals, rocks):
    assert d.scatter_matrix(minerals).axes[1].get_xscale() == "log"
    assert d.scatter_matrix(rocks).axes[1].get_xscale() == "linear"


def test_eu_anomaly_spreads_minerals_out(minerals, rocks):
    assert d.eu_anomaly(minerals).axes[0].get_xscale() == "log"
    assert d.eu_anomaly(rocks).axes[0].get_xscale() == "linear"


def test_box_medians_do_not_look_like_a_group(rocks):
    ax = d.boxplot(rocks, group_col="Rock_type").axes[0]
    assert "#E69F00" not in {l.get_color() for l in ax.lines} and "C1" not in {l.get_color() for l in ax.lines}


def test_density_counts_whole_analyses(rocks):
    bar = d.density_scatter(rocks).axes[1]
    assert all(float(t).is_integer() for t in ticks(bar.yaxis))


@pytest.mark.parametrize("transform", ["none", "clr"])
def test_pca_names_stay_in_the_frame_without_overlap(minerals, transform):
    fig = d.pca_biplot(minerals, transform=transform)
    ax = fig.axes[0]
    fig.canvas.draw()
    frame = ax.get_window_extent()
    boxes = [t.get_window_extent() for t in ax.texts if t.get_text() in minerals]
    assert len(boxes) == 17
    assert all(frame.x0 <= b.x0 and b.x1 <= frame.x1 and frame.y0 <= b.y0 and b.y1 <= frame.y1
               for b in boxes)
    assert not [1 for i, a in enumerate(boxes) for b in boxes[i + 1:] if a.overlaps(b)]


def scores(fig):
    return np.abs(np.vstack([c.get_offsets() for c in fig.axes[0].collections]))


def test_clr_ignores_units_and_dilution(minerals):
    chem = minerals.drop(columns="Rock_type")
    base = scores(d.pca_biplot(chem, transform="clr"))
    ppb = chem.assign(U=chem["U"] * 1000)                                   # autre unité
    diluted = chem.mul(np.linspace(0.5, 1, len(chem)), axis=0)              # quartz, volatils
    np.testing.assert_allclose(scores(d.pca_biplot(ppb, transform="clr")), base, atol=1e-6)
    np.testing.assert_allclose(scores(d.pca_biplot(diluted, transform="clr")), base, atol=1e-6)


def test_clr_leaves_isotope_ratios_out(rocks):
    names = {t.get_text() for t in d.pca_biplot(rocks, transform="clr").axes[0].texts}
    assert "SiO2" in names and not [n for n in names if "/" in n]


def test_points_can_be_named(rocks):
    names = {g: list(s) for g, s in rocks.groupby("Rock_type")["Sample"]}
    names["Dacite"] = [None, None]
    ax = customize(d.tas(rocks, group_col="Rock_type"), point_names=names).axes[0]
    written = [t for t in ax.texts if t.get_text().startswith("GE-")]
    assert len(written) == 6
    first = next(t for t in written if t.get_text() == rocks["Sample"][0])
    assert first.xy == pytest.approx((49.2, 3.5))


def test_points_without_groups_can_be_named(rocks):
    ax = customize(d.cr_ni(rocks), point_names={"": list(rocks["Sample"])}).axes[0]
    assert sum(t.get_text().startswith("GE-") for t in ax.texts) == 8


def test_names_are_not_written_on_the_wrong_points(rocks):
    # l'ACP écarte les analyses incomplètes : les autres gardent leur nom
    rocks.loc[0, "SiO2"] = np.nan
    names = {g: list(s) for g, s in rocks.groupby("Rock_type")["Sample"]}
    ax = customize(d.pca_biplot(rocks, group_col="Rock_type"), point_names=names).axes[0]
    written = {t.get_text() for t in ax.texts} & set(rocks["Sample"])
    assert written == set(rocks["Sample"][1:])
    # les noms d'une figure qui a perdu des points ne sont pas écrits
    fig, ax = plt.subplots()
    ax.scatter([1, 2], [1, 2], label="a")
    assert not customize(fig, point_names={"a": ["x", "y", "z"]}).axes[0].texts


def test_a_zero_is_never_hidden_by_a_log_axis(minerals):
    minerals.loc[0, ["Ti", "La"]] = 0.0
    assert d.scatter_matrix(minerals, elements=["Ti", "Hf"]).axes[1].get_ylim()[0] < 0
    assert d.eu_anomaly(minerals).axes[0].get_xscale() == "linear"


def test_names_avoid_points_and_each_other(rocks):
    names = {g: list(s) for g, s in rocks.groupby("Rock_type")["Sample"]}
    fig = customize(d.tas(rocks, group_col="Rock_type"), point_names=names, marker_size=50)
    ax = fig.axes[0]
    fig.canvas.draw()
    boxes = [t.get_window_extent() for t in ax.texts if t.get_text().startswith("GE-")]
    points = np.vstack([ax.transData.transform(c.get_offsets()) for c in ax.collections
                        if c.get_label() in names])
    assert len(boxes) == 8
    assert not [1 for i, a in enumerate(boxes) for b in boxes[i + 1:] if a.overlaps(b)]
    assert not [1 for b in boxes for x, y in points if b.contains(x, y)]


def test_density_plot_with_columns_that_never_vary():
    # aucune corrélation à calculer : il faut quand même choisir un axe Y
    df = pd.DataFrame({"SiO2": [55.0, 60, 61], "Na2O": [3.0, 3, 3], "K2O": [2.0, 2, 2]})
    ax = geochem.diagrams.density_scatter(df).axes[0]
    assert "SiO" in ax.get_xlabel() and "Na" in ax.get_ylabel()
