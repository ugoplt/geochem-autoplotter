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


def test_ti_thermometer_gives_back_the_temperatures_published_by_the_usgs():
    from geochem.diagrams.zircon import ti_in_zircon
    raw = pd.read_csv("examples/usgs_yukon_tanana/geochronology_SHRIMP-RG_yukonTananaUpland_kreiner.csv",
                      encoding="latin-1")
    ti, published = (pd.to_numeric(raw[c], errors="coerce") for c in ("Ti_ppm", "T_C"))
    gap = (ti_in_zircon(ti, a_sio2=1.0, a_tio2=0.7) - published).dropna().abs()
    assert len(gap) == 1021
    assert gap.max() < 2                      # Ti n'est publié qu'au centième


def test_oxybarometer_is_loucks_2020():
    from geochem.diagrams.zircon import delta_fmq
    # Ce/√(U·Ti) = 10/√(25·4) = 1, puis 100/√(25·4) = 10
    df = pd.DataFrame({"Ce": [10., 100.], "U": [25., 25.], "Ti": [4., 4.]})
    assert delta_fmq(df).tolist() == pytest.approx([2.284, 2.284 + 3.998])


def test_old_zircons_get_their_initial_uranium_back():
    from geochem.diagrams.zircon import initial_uranium
    u = initial_uranium(pd.Series([100., 100., 100.]), pd.Series([0., 4567., np.nan]))
    # 238U a perdu la moitié de ses atomes (T½ 4468 Ma) et 235U a été divisé par 90
    assert u.iloc[0] == pytest.approx(100)
    assert u.iloc[1] == pytest.approx(266, abs=2)
    assert u.iloc[2] == pytest.approx(100)    # âge inconnu : pas de correction


def test_redox_diagram_refuses_whole_rock(zircon):
    from geochem.diagrams import zircon_redox
    grains = zircon.assign(U=300., Ti=8.)
    assert zircon_redox(grains).axes[0].get_ylabel().startswith("ΔFMQ")
    with pytest.raises(ValueError, match="zircon"):
        zircon_redox(grains.assign(Hf=4.))
    with pytest.raises(ValueError, match="Ti"):
        zircon_redox(grains.drop(columns="Ti"))


def test_redox_diagram_says_what_it_leaves_out(zircon):
    from geochem.diagrams import zircon_redox
    grains = pd.concat([zircon] * 3, ignore_index=True).assign(U=300., Ti=[8., 9., 10., 8., 9., 650.])
    ax = zircon_redox(grains).axes[0]
    assert ax.get_xlim()[1] <= 1100           # 650 ppm de Ti : 1470 °C, une inclusion
    assert "1 analysis above 1100 °C" in {t.get_text() for t in ax.texts}
    ax = zircon_redox(grains.iloc[:3]).axes[0]
    assert not [t for t in ax.texts if "above" in t.get_text()]


def test_redox_diagram_shades_what_is_outside_the_calibration(zircon):
    from geochem.diagrams import zircon_redox
    ax = zircon_redox(zircon.assign(U=[1., 300.], Ti=8.)).axes[0]      # ΔFMQ ≈ 5,7 et -0,5
    low, high = sorted((p.get_y(), p.get_y() + p.get_height()) for p in ax.patches)
    assert low[1] == pytest.approx(-4.9) and high[0] == pytest.approx(2.9)
    assert ax.get_ylim()[0] > -4.9            # pas d'axe étiré pour montrer la limite


@pytest.mark.parametrize("name", ["la_yb", "sr_y", "fertility_crossplot", "th_yb_nb_yb",
                                  "la_yb_nb_yb", "nb_y_zr_y", "zr_ti"])
def test_whole_rock_diagrams_refuse_zircon(name):
    from geochem import diagrams
    rock = geochem.load("examples/sample_data.csv").canonical_df()
    getattr(diagrams, name)(rock)
    with pytest.raises(ValueError, match="whole-rock"):
        getattr(diagrams, name)(rock.assign(Hf=10000.))
