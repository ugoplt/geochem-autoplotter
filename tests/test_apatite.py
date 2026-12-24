"""Apatite: discriminant functions and fields of Mao et al. (2016), and F-Cl-OH."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.diagrams import (
    apatite_deposit, apatite_halogens, apatite_porphyry, apatite_source, fertility_crossplot, la_yb, sr_y,
)
from geochem.diagrams.apatite import FIELDS, FUNCTIONS, discriminant, halogen_sites, is_apatite, within
from geochem.recognizer import load
from geochem.reference_materials import MATERIALS

PUBLISHED = Path(__file__).resolve().parent.parent / "examples" / "published"


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


@pytest.fixture
def durango():
    return pd.DataFrame([MATERIALS["Durango"].values] * 3)


@pytest.fixture
def sample():
    return load(PUBLISHED.parent / "sample_data.csv").canonical_df()


@pytest.fixture(scope="module")
def taurus():
    table = load(PUBLISHED / "taurus_apatite.csv")
    return table.canonical_df(keep=table.unknown)


def test_a_function_is_its_equation():
    # 1 ppm partout (log = 0) laisse la constante, 10 ppm ajoute la somme des coefficients
    one = pd.DataFrame({e: [1.0, 10.0] for e in ("Mn", "Sr", "Y", "La", "Ce", "Eu", "Dy", "Yb", "Pb", "Th", "U")})
    assert discriminant(one, "DP1-1").tolist() == pytest.approx([6.58860, 6.58860 - 2.52628], abs=1e-4)


def test_magnesium_goes_in_percent():
    one = pd.DataFrame({e: [1.0] for e in ("Mn", "Sr", "Y", "Ce", "Eu", "Yb", "Pb", "Th", "U")}).assign(Mg=1e4)
    assert discriminant(one, "DP3-1")[0] == pytest.approx(21.06949)


def test_oxides_of_the_microprobe_count():
    ppm = pd.DataFrame({e: [1.0] for e in ("Sr", "Y", "Ce", "Eu", "Yb", "Pb", "Th", "U")})
    metal, oxide = ppm.assign(Mn=774.46, Mg=603.04), ppm.assign(MnO=0.1, MgO=0.1)
    assert discriminant(oxide, "DP3-1")[0] == pytest.approx(discriminant(metal, "DP3-1")[0], abs=1e-3)


def test_nothing_measured_is_no_score():
    one = pd.DataFrame({e: [1.0, 1.0] for e in FUNCTIONS["DP2-1-1"] if e != "constant"}).assign(U=[0.0, np.nan])
    assert discriminant(one, "DP2-1-1").isna().all()


def test_durango_falls_where_the_authors_put_it(durango):
    # figures 7a et 8a : Cerro de Mercado est un gisement, de type Kiruna
    x, y = discriminant(durango, "DP1-1"), discriminant(durango, "DP1-2")
    assert [name for name, field in FIELDS["DP1-1", "DP1-2"].items() if within(field, x, y).all()] == ["Ore deposits"]
    x, y = discriminant(durango, "DP2-1-1"), discriminant(durango, "DP2-1-2")
    assert [name for name, field in FIELDS["DP2-1-1", "DP2-1-2"].items() if within(field, x, y).all()] == ["IOCG, Kiruna"]


def test_a_known_porphyry_is_often_missed(taurus):
    # ce que disent le README et la page : 28 des 94 grains des forages de Taurus
    core = taurus[taurus["Location"] == "Taurus drill core"]
    field = FIELDS["DP2-1-1", "DP2-1-2"]["Porphyry, epithermal"]
    inside = within(field, discriminant(core, "DP2-1-1"), discriminant(core, "DP2-1-2"))
    assert (int(inside.sum()), len(core)) == (28, 94)


def test_apatites_are_told_from_rocks_and_other_minerals(taurus):
    assert is_apatite(taurus)
    for location, grains in taurus.groupby("Description"):
        assert is_apatite(grains), location
    for name in ("arizona_granites", "grand_canyon", "oman_ophiolite", "stockholm_sediments", "yucatan_groundwater", "arizona_micas"):
        assert not is_apatite(load(PUBLISHED / f"{name}.csv").canonical_df()), name
    zircon = pd.DataFrame({"Hf": [1e4], "Y": [990.0], "Zr": [0.0]})
    assert not is_apatite(zircon)
    assert is_apatite(pd.DataFrame({"P2O5": [41.0], "CaO": [54.0], "SiO2": [0.3]}))
    assert not is_apatite(pd.DataFrame({"P2O5": [0.2], "Zr": [1.0], "Y": [400.0]}))


@pytest.mark.parametrize("draw", [apatite_source, apatite_deposit, apatite_porphyry, apatite_halogens])
def test_rocks_are_refused(draw, sample):
    rocks = sample.assign(**{e: 10.0 for e in ("Mg", "Mn", "Sr", "Ce", "Eu", "Dy", "Yb", "Pb", "Th", "U", "F", "Cl")})
    with pytest.raises(ValueError, match="(?i)apatite"):
        draw(rocks)


def test_every_field_of_the_article_is_drawn(durango):
    for draw, count in ((apatite_source, 3), (apatite_deposit, 12), (apatite_porphyry, 12)):
        fig = draw(durango)
        names = [t.get_text() for ax in fig.axes for t in ax.texts]
        assert len(names) == count, draw.__name__
        assert all(line.get_gid() == "reference" for ax in fig.axes for line in ax.lines)


def test_the_second_panel_needs_magnesium_and_lead(taurus, durango):
    assert len(apatite_deposit(taurus, group_col="Description").axes) == 1
    assert len(apatite_deposit(durango).axes) == 2


def test_missing_elements_are_named(durango):
    with pytest.raises(ValueError, match="(?i)required.*Mg"):
        apatite_porphyry(durango.drop(columns="Mg"))


def test_pure_minerals_fill_the_site():
    ends = pd.DataFrame({"F": [37673.0, 0, 0], "Cl": [0, 68080.0, 0]})
    assert halogen_sites(ends).to_numpy() == pytest.approx(np.eye(3), abs=1e-3)


def test_too_much_fluorine_leaves_no_hydroxyl():
    f, cl, oh = halogen_sites(pd.DataFrame({"F": [40000.0], "Cl": [6808.0]})).iloc[0]
    assert oh == 0 and f + cl == pytest.approx(1) and f / cl == pytest.approx(10.62, abs=0.01)


def test_halogens_say_how_many_overflow():
    grains = pd.DataFrame({"P2O5": 41.0, "F": [40000.0, 20000.0], "Cl": [6808.0, 5000.0]})
    assert any("1 of 2" in t.get_text() for t in apatite_halogens(grains).axes[0].texts)


def test_halogens_read_in_the_wrong_unit():
    with pytest.raises(ValueError, match="wt%"):
        apatite_halogens(pd.DataFrame({"P2O5": 41.0, "F": [2.1, 3.0], "Cl": [0.5, 0.6]}))


def test_rock_thresholds_are_not_drawn_on_apatite(taurus, sample):
    for draw in (sr_y, la_yb):
        assert not draw(taurus).axes[0].texts and draw(sample).axes[0].texts
    assert sr_y(taurus, threshold=5).axes[0].texts                       # demandé, donc tracé
    with pytest.raises(ValueError, match="whole-rock"):
        fertility_crossplot(taurus)


def test_the_legend_fits_under_one_panel(taurus):
    from geochem.customize import customize
    fig = customize(apatite_deposit(taurus, group_col="Description"), legend_fontsize=9)
    fig.canvas.draw()
    assert len(fig.legends) == 1 and fig.legends[0].get_window_extent().width <= fig.bbox.width
    assert fig.legends[0]._ncols > 1


def test_a_legend_that_fits_stays_on_one_line(sample):
    from geochem.diagrams import scatter_matrix
    fig = scatter_matrix(sample, group_col="Rock_type")
    assert fig.legends[0]._ncols == len(fig.legends[0].get_texts()) > 2
