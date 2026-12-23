"""Fertilité du zircon, et tableurs de données minérales réels."""
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize
from geochem.diagrams import zircon_fertility


@pytest.mark.parametrize("header, expected", [
    ("Age_Ma", "Age"), ("Age (Ma)", "Age"), ("Age", "Age"),
    ("Date", None), ("Timestamp", None), ("Age_2sigma", None), ("Age_Method", None),
    ("206Pb/238U age", None),
    ("La_median_ppm", "La"), ("Mg24_ppm_mean", "Mg"), ("Ta_ppm_median", "Ta"),
    ("La_max_ppm", None), ("La_min_ppm", None),
    ("B_ppm", "B"), ("F_ppm", "F"), ("Cl (wt%)", "Cl"),
])
def test_headers_of_published_mineral_tables(header, expected):
    assert recognize(header) == expected


@pytest.fixture
def zircon():
    # deux grains : le premier remplit les quatre critères, le second aucun
    return pd.DataFrame({
        "Rock_type": ["fertile", "stérile"],
        "Hf": [10000.0, 9000.0], "Y": [500.0, 3000.0],
        "Ce": [20.0, 10.0], "Nd": [1.0, 5.0],
        "Sm": [2.0, 10.0], "Eu": [0.9, 0.3], "Gd": [12.0, 60.0],
        "Dy": [50.0, 300.0], "Yb": [250.0, 700.0],
    })


def test_only_the_fertile_grain_is_in_the_shaded_corners(zircon):
    fig = zircon_fertility(zircon, group_col="Rock_type")
    assert len(fig.axes) == 2
    for ax in fig.axes:
        corner, = ax.patches
        inside = {c.get_label(): corner.get_window_extent().contains(
                      *ax.transData.transform(c.get_offsets()[0]))
                  for c in ax.collections if c.get_zorder() == 5}
        assert inside == {"fertile": True, "stérile": False}


def test_thresholds_are_those_of_lu_2016():
    from geochem.diagrams import fertility
    assert fertility.LU2016 == {"Eu/Eu*": 0.3, "10000*(Eu/Eu*)/Y": 1,
                                "(Ce/Nd)/Y": 0.01, "Dy/Yb": 0.3}


def test_whole_rock_analyses_are_refused():
    rock = geochem.load("examples/sample_data.csv").canonical_df()
    with pytest.raises(ValueError, match="zircon"):
        zircon_fertility(rock.assign(Hf=4.0, Dy=3.0))
    with pytest.raises(ValueError, match="Hf"):
        zircon_fertility(rock)


def test_zircon_data_without_a_group(zircon):
    fig = zircon_fertility(zircon)
    x, y = fig.axes[1].collections[-1].get_offsets()[0]
    assert x == pytest.approx(0.2)                       # Dy/Yb
    assert y == pytest.approx(0.9 / 0.0563 / np.sqrt(2 / 0.148 * 12 / 0.199))


def test_published_example_runs_on_the_untouched_usgs_tables(monkeypatch):
    monkeypatch.syspath_prepend("examples")
    import zircon_alaska
    df = zircon_alaska.load_zircons()
    assert df["Sample"].str.upper().nunique() == 54     # nombre annoncé par l'USGS
    assert df["Période"].notna().all()
    table = zircon_alaska.share_of_fertile_grains(df)
    assert table["grains"].sum() == len(df) == 852
    # calculé à la main depuis le CSV, 1er grain : Eu/Eu* = 0,51/0,0563 / √(2,22/0,148 × 12,04/0,199)
    from geochem.diagrams.ree import eu_ratio
    assert eu_ratio(df).iloc[0] == pytest.approx(0.3007, abs=1e-3)
