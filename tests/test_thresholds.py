"""Concentrations against published limits: sediments and drinking water."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from geochem.diagrams import drinking_water, sediment_quality
from geochem.diagrams import thresholds
from geochem.diagrams.thresholds import Guideline, above, over_limit
from geochem.recognizer import load

PUBLISHED = Path(__file__).resolve().parent.parent / "examples" / "published"


@pytest.fixture
def made_up(monkeypatch):
    """Limits that belong to no text, to test the arithmetic."""
    monkeypatch.setattr(thresholds, "SEDIMENT", {"Pb": (10, 100), "Zn": (50, 200)})
    monkeypatch.setitem(thresholds.GUIDELINES, "made_up", Guideline("À la main", "made up", "", {"NO3": 50, "Pb": 0.01}, {"Cl": 200}))


@pytest.fixture
def sediment():
    return pd.DataFrame({"Pb": [5, 50, 150, 0.0], "Zn": [100, np.nan, 100, 100], "Tl": 1.0, "core": list("aabb")})


@pytest.fixture
def water():
    return pd.DataFrame({"HCO3": 100.0, "NO3": [25, 100.0], "Cl": [100, 100.0], "Pb": [0.02, np.nan]})


def ticks(fig):
    return [t.get_text() for t in fig.axes[0].get_xticklabels()]


def test_share_above_a_limit_counts_what_was_measured(made_up, sediment):
    assert above(sediment["Pb"], 100) == 0.25 and above(sediment["Zn"], 50) == 1      # zero is below, a gap is not counted


def test_a_value_equal_to_the_limit_is_not_above():
    assert above(pd.Series([10.0, 11.0]), 10) == 0.5


def test_sediments_against_both_limits(made_up, sediment):
    fig = sediment_quality(sediment, group_col="core")
    assert ticks(fig) == ["Zn\n0 %", "Pb\n25 %"]                                      # no limit for Tl
    levels = sorted({round(float(y), 6) for bars in fig.axes[0].collections if hasattr(bars, "get_segments") and bars.get_gid() == "reference"
                     for path in bars.get_segments() for y in path[:, 1]})
    assert levels == [10, 50, 100, 200]


def test_water_over_its_limit(made_up, water):
    over = over_limit(water, "made_up")
    assert list(over) == ["NO3", "Pb", "Cl"]
    assert over["NO3"].tolist() == [0.5, 2] and over["Pb"][0] == pytest.approx(2)


def test_water_figure_marks_the_indicators(made_up, water):
    fig = drinking_water(water, guideline="made_up")
    assert ticks(fig) == ["NO$_3^-$\n50 %", "Pb\n100 %", "Cl$^-$*\n0 %"]
    assert "made up" in fig.axes[0].get_xlabel()


def test_waters_with_traces_only(tmp_path):
    (tmp_path / "w.csv").write_text("Sample,Pb (µg/L),As (µg/L)\na,12,3\nb,4,8\n", encoding="utf-8")
    df = load(tmp_path / "w.csv").canonical_df()
    assert thresholds.is_water(df) and thresholds.is_water(df[df["Pb"] > 5].copy())
    with pytest.raises(ValueError, match="water"):
        sediment_quality(df)


def test_a_rock_is_not_drunk(made_up, sediment):
    with pytest.raises(ValueError, match="water"):
        drinking_water(sediment, guideline="made_up")


def test_nothing_to_compare(made_up):
    with pytest.raises(ValueError, match="required"):
        sediment_quality(pd.DataFrame({"SiO2": [50, 60]}))
    with pytest.raises(ValueError, match="required"):
        drinking_water(pd.DataFrame({"HCO3": [50, 60]}), guideline="made_up")


def test_known_pollution_of_stockholm():
    data = load(PUBLISHED / "stockholm_sediments.csv")
    df = data.canonical_df(keep=["Site"])
    inner = df[df["Site"].str.contains("Skurusundet")]
    assert above(inner["Pb"], thresholds.SEDIMENT["Pb"][1]) > 0.5
    assert len(thresholds.SEDIMENT) == 8 and all(tec < pec for tec, pec in thresholds.SEDIMENT.values())


def test_the_limits_in_force():
    eu, who = thresholds.GUIDELINES["EU_2020"], thresholds.GUIDELINES["WHO_2026"]
    assert eu.health["Pb"] == 0.01 and eu.health["Cr"] == 0.05          # 0.005 and 0.025 from 2036 on
    assert eu.health["NO2"] == 0.5 and who.health["NO2"] == 3
    assert "Cl" in eu.indicator and not who.indicator


def test_nitrates_of_yucatan():
    df = load(PUBLISHED / "yucatan_groundwater.csv").canonical_df()
    over = over_limit(df, "EU_2020")
    assert list(over) == ["NO3", "Na", "SO4", "Cl"]
    assert above(over["NO3"], 1) == (df["NO3"] > 50).sum() / df["NO3"].notna().sum() > 0
