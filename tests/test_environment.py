"""Pollution indices of soils and sediments, against values worked out by hand."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from geochem.diagrams import contamination, enrichment_factor, geoaccumulation
from geochem.diagrams.environment import BACKGROUNDS, DEEPEST, indices, metals_of
from geochem.recognizer import load

PUBLISHED = Path(__file__).resolve().parent.parent / "examples" / "published"
UCC = "UCC_Rudnick2003"


@pytest.fixture
def soil():
    # the crust itself, then three times its lead
    return pd.DataFrame({"Al2O3": [15.4, 15.4], "FeOT": [5.04, 10.08], "Pb": [17.0, 51.0], "Zn": [67.0, 67.0]})


@pytest.fixture(scope="module")
def cores():
    data = load(PUBLISHED / "stockholm_sediments.csv")
    core = data.resolve_group(next(c.raw_name for c in data.columns if "site" in c.raw_name.lower() or "core" in c.raw_name.lower()))
    return data.canonical_df(keep=[core]), core


def test_enrichment_is_one_in_the_background(soil):
    ef = indices(soil, "EF", UCC, reference="Al")
    assert ef["Pb"].tolist() == pytest.approx([1, 3]) and ef["Zn"].tolist() == pytest.approx([1, 1])


def test_iron_as_the_reference(soil):
    assert indices(soil, "EF", UCC, reference="Fe")["Pb"].tolist() == pytest.approx([1, 1.5])


def test_reference_as_an_element_or_an_oxide():
    element = indices(pd.DataFrame({"Al": [154000 * 0.52925], "Pb": [34.0]}), "EF", UCC, reference="Al")
    assert element["Pb"][0] == pytest.approx(2, rel=1e-4)


def test_contamination_factor_and_load(soil):
    cf = indices(soil, "CF", UCC)
    assert cf["Pb"].tolist() == pytest.approx([1, 3])
    assert cf["PLI"].tolist() == pytest.approx([1, 3 ** 0.5])            # of lead and zinc


def test_geoaccumulation(soil):
    igeo = indices(soil.assign(Pb=[17 * 1.5, 17 * 12]), "Igeo", UCC)
    assert igeo["Pb"].tolist() == pytest.approx([0, 3])


def test_nothing_from_a_value_of_zero(soil):
    assert np.isnan(indices(soil.assign(Pb=[0, 51]), "Igeo", UCC)["Pb"][0])


def test_the_deepest_level_as_the_background():
    df = pd.DataFrame({"Depth": [1, 5, 9, 2, 8], "core": list("AAABB"), "Al2O3": 15.0,
                       "Pb": [40, 30, 10, 60, 20.0], "Cd": [4, 2, np.nan, 3, 1]})
    cf = indices(df, "CF", DEEPEST, group_col="core")
    assert cf["Pb"].tolist() == [4, 3, 1, 3, 1]
    assert cf["Cd"].tolist()[:2] == [2, 1]                               # the deepest where it was measured


def test_the_lowest_height_is_the_deepest():
    df = pd.DataFrame({"Height": [0, 1, 2], "Pb": [10, 20, 30.0]})
    assert indices(df, "CF", DEEPEST)["Pb"].tolist() == [1, 2, 3]


def test_backgrounds_have_every_reference_in_ppm():
    for background in BACKGROUNDS.values():
        assert {"Al", "Fe", "Ti", "Sc"} <= set(background.values)
        assert 50_000 < background.values["Al"] < 120_000 and 30_000 < background.values["Fe"] < 60_000
        assert background.source


@pytest.mark.parametrize("draw, title", [(enrichment_factor, "Enrichment factor"), (geoaccumulation, "Geoaccumulation index"),
                                         (contamination, "Contamination factor")])
def test_figures_of_a_published_table(cores, draw, title):
    df, core = cores
    for background in (*BACKGROUNDS, DEEPEST):
        fig = draw(df, group_col=core, background=background)
        ax, = fig.axes
        assert title in ax.get_title()
        assert "Pb" in [t.get_text() for t in ax.get_xticklabels()]
        curves = [line for line in ax.lines if (line.get_gid() or "").startswith("group:")]
        assert len(curves) == df[core].nunique()


def test_known_pollution_of_stockholm(cores):
    df, core = cores
    ef = indices(df, "EF", UCC, reference="Al")
    inner = df[core].str.contains("Skurusundet")
    assert ef.loc[inner, "Pb"].max() > 25 and ef.loc[inner, "Cd"].max() > 25


def test_chosen_metals(cores):
    df, core = cores
    ax, = contamination(df, elements=["Zn", "Pb"]).axes
    assert [t.get_text() for t in ax.get_xticklabels()] == ["Zn", "Pb", "PLI"]


@pytest.mark.parametrize("table, message", [
    ({"SiO2": [50, 60]}, "metal"), ({"Pb": [10, 20]}, "Al"), ({"Pb": [10, 20], "Al": [7.5, 8.0]}, "wt%"),
    ({"Pb": [10, 20], "Al": [75000, 80000.0], "HCO3": [100, 200]}, "water")])
def test_refusals(table, message):
    with pytest.raises(ValueError, match=message):
        enrichment_factor(pd.DataFrame(table))


def test_deepest_needs_levels():
    with pytest.raises(ValueError, match="Depth"):
        contamination(pd.DataFrame({"Pb": [1, 2.0]}), background=DEEPEST)


def test_metals_of_a_background(soil):
    assert metals_of(soil.assign(Cd=1.0), "PAAS_Taylor1985") == ["Zn", "Pb"]    # no cadmium there
