"""Isochrones : régression, âges comparés à des valeurs publiées et à IsoplotR."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.collections import PathCollection
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.diagrams import rb_sr_isochron, sm_nd_isochron
from geochem.isochron import fit_isochron, isochron_data, york
from test_tables import csv, excel  # noqa: F401 (fixtures)

PUBLISHED = Path(__file__).parent.parent / "examples" / "published"

# Lamont (2024), doi:10.5281/zenodo.13763104, Table S6: age, 95 %, 87Sr/86Sr initial, 95 %, MSWD
ARIZONA = {"TLAZ87": (45.33, 3.47, 0.72463, 0.00031, 1.4), "TLAZ22-08": (20.48, 2.16, 0.71252, 0.00039, 0.85),
           "TLAZ22-167": (71.64, 12.92, 0.72042, 0.00116, 5.3), "TLAZ22-03": (64, 45.0, 0.7103, 0.0024, 2.2),
           "TLCR-09": (25.95, 3.15, 0.70957, 0.00071, 2.2)}


@pytest.fixture(scope="module")
def micas():
    return geochem.load(PUBLISHED / "arizona_micas.csv").canonical_df(keep=["Mineral"])


# ── Regression ────────────────────────────────────────────────────────────────

def test_the_data_of_pearson_with_the_weights_of_york():
    """The reference case of York et al. (2004), Table II."""
    x = [0, 0.9, 1.8, 2.6, 3.3, 4.4, 5.2, 6.1, 6.5, 7.4]
    y = [5.9, 5.4, 4.4, 4.6, 3.5, 3.7, 2.8, 2.8, 2.4, 1.5]
    wx = np.array([1000, 1000, 500, 800, 200, 80, 60, 20, 1.8, 1])
    wy = np.array([1, 1.8, 4, 8, 20, 20, 70, 70, 100, 500])
    line = york(x, wx ** -0.5, y, wy ** -0.5)
    assert line.slope == pytest.approx(-0.480533, abs=1e-6)
    assert line.intercept == pytest.approx(5.479910, abs=1e-6)
    assert line.slope_se == pytest.approx(0.0579850, abs=1e-6)
    assert line.intercept_se == pytest.approx(0.294971, abs=1e-5)
    assert line.mswd == pytest.approx(11.866353 / 8, abs=1e-6)


@pytest.mark.parametrize("sample", ARIZONA)
def test_published_ages_are_found_again(micas, sample):
    age, age_error, start, start_error, mswd = ARIZONA[sample]
    found = fit_isochron(isochron_data(micas[micas.Sample == sample], "Rb-Sr"), "Rb-Sr")
    assert found.age == pytest.approx(age, abs=0.1)
    assert found.initial == pytest.approx(start, abs=3e-5)
    assert found.mswd == pytest.approx(mswd, abs=0.06)
    assert found.age_error == pytest.approx(age_error, rel=0.01)
    assert found.initial_error == pytest.approx(start_error, rel=0.03)


def test_same_line_as_isoplotr_without_errors_in_the_table():
    """Group 1 of the Grand Canyon, 1 % and 0.003 % assumed, run through IsoplotR 7.2."""
    rocks = geochem.load(PUBLISHED / "grand_canyon.csv").canonical_df(keep=["Group"])
    rocks = rocks[rocks.Group == "Group 1"]
    strontium = fit_isochron(isochron_data(rocks, "Rb-Sr"), "Rb-Sr")
    assert strontium.n == 7 and strontium.age == pytest.approx(1512.7, rel=2e-3)
    assert strontium.scattered
    neodymium = fit_isochron(isochron_data(rocks, "Sm-Nd"), "Sm-Nd")
    assert neodymium.age == pytest.approx(1846.4, rel=3e-3)
    assert neodymium.initial == pytest.approx(0.510465, abs=2e-6)


def test_a_line_without_age():
    down = pd.DataFrame({"87Rb/86Sr": [1., 2, 3], "87Sr/86Sr": [0.73, 0.72, 0.71]})
    found = fit_isochron(isochron_data(down, "Rb-Sr"), "Rb-Sr")
    assert np.isnan(found.age)
    steep = pd.DataFrame({"87Rb/86Sr": [1., 2, 3], "87Sr/86Sr": [0.8, 0.9, 1.0]})
    assert fit_isochron(isochron_data(steep, "Rb-Sr"), "Rb-Sr").age > 4567


@pytest.mark.parametrize("x", [[1., 2], [2., 2, 2], [1., 2, np.nan]])
def test_what_cannot_make_a_line(x):
    rocks = pd.DataFrame({"87Rb/86Sr": x, "87Sr/86Sr": np.linspace(0.71, 0.72, len(x))})
    assert fit_isochron(isochron_data(rocks, "Rb-Sr"), "Rb-Sr") is None
    with pytest.raises(ValueError, match="3 samples"):
        rb_sr_isochron(rocks)


# ── Reading ───────────────────────────────────────────────────────────────────

def test_errors_are_read_beside_their_ratio(csv):
    head = "Sample,87Rb/86Sr,2SE,87Sr/86Sr,±1σ,ρ,147Sm/144Nd,143Nd/144Nd,2σ\n"
    df = csv(head + "A,1,0.02,0.71,0.0001,0.5,0.12,0.5121,7\nB,2,0.04,0.72,,0.4,0.13,0.5122,9\n").canonical_df()
    data = isochron_data(df, "Rb-Sr", x_error=5, y_error=1)
    assert data.sx.tolist() == pytest.approx([0.01, 0.02])                # 2σ → 1σ
    assert data.sy.tolist() == pytest.approx([0.0001, 0.0036])            # the hole takes the assumed 1 %
    assert data.r.tolist() == [0.5, 0.4] and data.given.tolist() == [True, False]
    # 7 means 0.000007 and nothing says so: left out, not read as 7
    assert isochron_data(df, "Sm-Nd", y_error=0.002).sy.tolist() == pytest.approx([0.5121e-5, 0.5122e-5])


def test_errors_in_percent(csv):
    df = csv("Sample,87Rb/86Sr,2σ (%),87Sr/86Sr,2s\nA,1,2,0.71,0.0001\nB,3,2,0.72,0.0002\n").canonical_df()
    data = isochron_data(df, "Rb-Sr")
    assert data.sx.tolist() == pytest.approx([0.01, 0.03]) and data.sy.tolist() == pytest.approx([5e-5, 1e-4])


def test_the_measured_ratio_is_used_even_beside_the_initial_one(csv):
    table = csv("Sample,87Rb/86Sr,87Sr/86Sr,2SE,(87Sr/86Sr)i\nA,1,0.710,0.0001,0.705\nB,2,0.715,0.0001,0.705\n")
    df = table.canonical_df()
    assert df["87Sr/86Sr"].tolist() == [0.705, 0.705]                     # the other figures keep the initial one
    data = isochron_data(df, "Rb-Sr", table.initial)
    assert data.y.tolist() == [0.710, 0.715] and data.sy.tolist() == pytest.approx([5e-5, 5e-5])


def test_an_initial_ratio_alone_makes_no_isochron():
    rocks = pd.DataFrame({"87Rb/86Sr": [1., 2, 3], "87Sr/86Sr": [0.705] * 3})
    with pytest.raises(ValueError, match="measured 87Sr/86Sr"):
        isochron_data(rocks, "Rb-Sr", initial={"87Sr/86Sr"})
    with pytest.raises(ValueError, match="87Rb/86Sr"):
        isochron_data(rocks[["87Sr/86Sr"]], "Rb-Sr")


def test_errors_are_neither_chemistry_nor_axes(micas):
    from geochem.diagrams.stats import _chemistry_cols, _numeric_cols
    assert _chemistry_cols(micas) == ["87Sr/86Sr"] and _numeric_cols(micas) == ["87Rb/86Sr", "87Sr/86Sr"]


# ── Figure ────────────────────────────────────────────────────────────────────

def words(fig):
    return "\n".join(t.get_text() for t in fig.axes[0].texts)


def test_the_figure_gives_the_age(micas):
    one = words(rb_sr_isochron(micas[micas.Sample == "TLAZ87"]))
    assert "45.3 ± 3.5 Ma" in one and "0.72460 ± 0.00030" in one and "n = 80" in one
    canyon = geochem.load(PUBLISHED / "grand_canyon.csv").canonical_df(keep=["Group"])
    assert "εNd(t)" in words(sm_nd_isochron(canyon))
    plt.close("all")


def test_one_isochron_per_group(micas):
    fig = rb_sr_isochron(micas, group_col="Sample", by_group=True)
    text = words(fig)
    assert text.count("Ma") == 5 and "TLAZ22-08: 20.5 ± 2.2 Ma" in text
    colors = {c.get_label(): c.get_facecolor()[0].tolist() for c in fig.axes[0].collections if c.get_label() in ARIZONA}
    lines = {line.get_gid(): line for line in fig.axes[0].lines if "group:" in (line.get_gid() or "")}
    assert len(lines) == 5
    for name, color in colors.items():
        assert list(plt.matplotlib.colors.to_rgba(lines[f"group:{name}"].get_color())) == pytest.approx(color)
    plt.close("all")


def test_groups_too_small_are_left_out(micas):
    few = pd.concat([micas[micas.Sample == "TLAZ87"], micas[micas.Sample == "TLCR-09"].head(2)])
    text = words(rb_sr_isochron(few, group_col="Sample", by_group=True))
    assert "TLAZ87" in text and "TLCR-09" not in text
    plt.close("all")


def test_points_and_text_have_room(micas):
    fig = rb_sr_isochron(micas, group_col="Sample", by_group=True)
    ax = fig.axes[0]
    points = np.vstack([c.get_offsets() for c in ax.collections if c.get_label() in ARIZONA])
    assert ax.get_xlim()[0] == 0 and ax.get_xlim()[1] < 1.2 * points[:, 0].max()     # not the error bars
    bottom = ax.transAxes.inverted().transform(ax.texts[0].get_window_extent())[0, 1]
    assert ax.transAxes.inverted().transform(ax.transData.transform(points))[:, 1].max() < bottom
    many = pd.concat([micas.assign(Unit=f"U{i:02}") for i in range(15)])
    text = words(rb_sr_isochron(many, group_col="Unit", by_group=True))
    assert text.count("Ma") == 10 and text.endswith("and 5 more")
    plt.close("all")


def test_a_mineral_without_rubidium_counts():
    df = pd.DataFrame({"87Rb/86Sr": [0, 1, 2, 3], "87Sr/86Sr": [0.7050, 0.71925, 0.7335, 0.74775]})
    found = fit_isochron(isochron_data(df, "Rb-Sr"), "Rb-Sr")
    assert found.n == 4 and found.initial == pytest.approx(0.7050, abs=1e-6)


@pytest.mark.filterwarnings("error")
def test_a_constant_ratio_draws_without_an_age():
    df = pd.DataFrame({"87Rb/86Sr": [1, 2, 3, 5], "87Sr/86Sr": [0.71] * 4})
    assert "No age" in words(rb_sr_isochron(df))
    plt.close("all")


def test_every_sample_of_the_line_is_drawn():
    df = pd.DataFrame({"87Rb/86Sr": [1, 2, 3, 5], "87Sr/86Sr": [0.71925, 0.7335, 0.74775, 0.77625],
                       "Unit": ["A", "A", "B", None]})
    fig = rb_sr_isochron(df, group_col="Unit")
    drawn = sum(len(c.get_offsets()) for c in fig.axes[0].collections if isinstance(c, PathCollection))
    assert f"n = {drawn}" in words(fig)
    plt.close("all")
