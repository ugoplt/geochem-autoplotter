"""Rapports isotopiques ramenés à l'âge de la roche, comparés à des valeurs publiées."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize
from geochem.diagrams import sr_nd
from geochem.initial import initial_ratios, missing_for_age
from test_tables import csv, excel  # noqa: F401 (fixtures)

EXAMPLES = Path(__file__).parent.parent / "examples" / "published"

# Zhou (2025), doi:10.5281/zenodo.15029797, Table S5: basalts of 2807 Ma (first two rows)
OLD = pd.DataFrame({
    "Rb": [1.0229695, 1.3296600], "Sr": [195.08612, 228.95976],
    "Sm": [5.5573571, 6.7270689], "Nd": [15.978106, 19.765542],
    "87Rb/86Sr": [0.015159873, 0.016789680], "147Sm/144Nd": [0.21025302, 0.20573528],
    "87Sr/86Sr": [0.69994362, 0.69998370], "143Nd/144Nd": [0.51370057, 0.51362611]})
OLD_SR, OLD_END = [0.69932872, 0.69930269], [15.954723, 16.132229]

# Wu (2023), doi:10.5281/zenodo.8163113, Table S6: basalts of 152.2 Ma (first two rows)
YOUNG = pd.DataFrame({
    "Age": [152.2, 152.2], "87Rb/86Sr": [0.54851198, 0.39631927], "147Sm/144Nd": [0.13215341, 0.12621000],
    "87Sr/86Sr": [0.706265, 0.706025], "143Nd/144Nd": [0.512555, 0.512624]})
YOUNG_SR, YOUNG_END = [0.70507825, 0.70516753], [-0.36529221, 1.0967060]


# ── Against published values ──────────────────────────────────────────────────

def test_published_initial_ratios_are_found_again():
    old = initial_ratios(OLD, 2807)
    assert old["87Sr/86Sr"].tolist() == pytest.approx(OLD_SR, abs=2e-5)
    assert old["eNd"].tolist() == pytest.approx(OLD_END, abs=0.01)
    young = initial_ratios(YOUNG, "Age")
    assert young["87Sr/86Sr"].tolist() == pytest.approx(YOUNG_SR, abs=2e-5)
    assert young["eNd"].tolist() == pytest.approx(YOUNG_END, abs=0.01)


def test_concentrations_replace_the_parent_daughter_ratios():
    found = initial_ratios(OLD.drop(columns=["87Rb/86Sr", "147Sm/144Nd"]), 2807)
    assert found["87Sr/86Sr"].tolist() == pytest.approx(OLD_SR, abs=2e-5)
    assert found["eNd"].tolist() == pytest.approx(OLD_END, abs=0.05)


def test_a_missing_parent_daughter_ratio_is_calculated_row_by_row():
    holes = OLD.assign(**{"87Rb/86Sr": [0.015159873, np.nan]})
    assert initial_ratios(holes, 2807)["87Sr/86Sr"].tolist() == pytest.approx(OLD_SR, abs=2e-5)


def test_same_result_as_isoplotr():
    """Three rocks of the Grand Canyon at 1750 Ma, run through IsoplotR 7.2 (Vermeesch 2018)."""
    rocks = geochem.load(EXAMPLES / "grand_canyon.csv").canonical_df().set_index("Sample")
    found = initial_ratios(rocks, 1750).loc[["111.5-21-DF09", "113-21-DF10", "232.1-21-DF25"]]
    assert found["87Sr/86Sr"].tolist() == pytest.approx([0.705621, 0.683460, 0.640121], abs=1.5e-4)
    assert found["143Nd/144Nd"].tolist() == pytest.approx([0.510595, 0.510669, 0.510368], abs=5e-6)


# ── What must not happen ──────────────────────────────────────────────────────

def test_initial_ratios_are_not_corrected_twice():
    given = pd.DataFrame({"Rb": [100.], "Sr": [100.], "Sm": [5.], "Nd": [20.],
                          "87Sr/86Sr": [0.705], "143Nd/144Nd": [0.5110], "eNd": [3.]})
    found = initial_ratios(given, 1000, initial={"87Sr/86Sr", "143Nd/144Nd"})
    assert found["87Sr/86Sr"].tolist() == [0.705] and found["143Nd/144Nd"].tolist() == [0.5110]
    assert found["eNd"][0] == pytest.approx((0.5110 / 0.511350 - 1) * 1e4, abs=0.1)
    kept = initial_ratios(given.drop(columns="143Nd/144Nd"), 1000, initial={"87Sr/86Sr", "eNd"})
    assert kept["eNd"].tolist() == [3.]


def test_uncorrected_rows_are_left_out_of_the_figure():
    """A measured ratio among initial ones would be read as an initial one."""
    holes = YOUNG.assign(Age=[152.2, np.nan])
    found = initial_ratios(holes, "Age")
    assert found["87Sr/86Sr"].isna().tolist() == [False, True] and found["eNd"].isna().tolist() == [False, True]
    assert len(found) == 2 and holes["87Sr/86Sr"].notna().all()        # the table itself is untouched


def test_what_is_missing_is_said():
    rocks = pd.DataFrame({"87Sr/86Sr": [0.71], "143Nd/144Nd": [0.512], "Sr": [100.], "Nd": [10.]})
    assert missing_for_age(rocks, 100) == ["Rb", "Sm"]
    assert missing_for_age(rocks, "Age") == ["Age", "Rb", "Sm"]
    assert missing_for_age(rocks, 100, initial={"87Sr/86Sr"}) == ["Sm"]
    with pytest.raises(ValueError, match="Rb, Sm"):
        initial_ratios(rocks, 100)
    with pytest.raises(ValueError, match="age"):
        initial_ratios(OLD, -5)
    # an epsilon that does not say its age cannot be brought back in time
    assert missing_for_age(pd.DataFrame({"87Sr/86Sr": [0.71], "eNd": [2.]}), 100, {"87Sr/86Sr"}) == ["143Nd/144Nd"]


# ── Reading ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("header, expected", [
    ("87Rb/86Sr", "87Rb/86Sr"), ("Rb87/Sr86", "87Rb/86Sr"), ("147Sm/144Nd", "147Sm/144Nd"),
    ("147Sm/144Nda", "147Sm/144Nd"), ("87Rb/86Sr 2SE", None), ("147Sm/144Nd_2s", None)])
def test_parent_daughter_ratios_are_read(header, expected):
    assert recognize(header) == expected


def test_the_table_knows_which_ratios_are_initial(csv):
    head = "Sample,87Sr/86Sr,(87Sr/86Sr)i,143Nd/144Nd,εNd(t)\n"
    assert csv(head + "A,0.710,0.705,0.5125,1.2\nB,0.711,0.706,0.5126,1.3\n").initial == {"87Sr/86Sr", "eNd"}
    assert csv("Sample,(87Sr/86Sr)0,143Nd/144Nd,εNd(0)\nA,0.710,0.5125,1.2\n").initial == set()


def test_parent_daughter_ratios_are_not_chemistry():
    from geochem.diagrams.stats import _chemistry_cols
    assert _chemistry_cols(OLD) == ["Rb", "Sr", "Sm", "Nd", "87Sr/86Sr", "143Nd/144Nd"]


def test_old_granites_are_not_impossible():
    """Two rocks of the Grand Canyon are at 0.813 and 0.835."""
    rocks = pd.DataFrame({"87Sr/86Sr": [0.835416, 0.812626, 1.4, 0.2]})
    cleaned, _ = geochem.quality.clean(rocks, remove_impossible=True)
    assert cleaned["87Sr/86Sr"].isna().tolist() == [False, False, False, True]


# ── Figure ────────────────────────────────────────────────────────────────────

def test_the_figure_says_it_shows_initial_ratios():
    ax = sr_nd(OLD, age=2807).axes[0]
    assert ax.get_ylabel() == "εNd(t)" and "_i" in ax.get_xlabel() and "2807 Ma" in ax.get_title()
    x, y = np.asarray(ax.collections[-1].get_offsets()).T
    assert x.tolist() == pytest.approx(OLD_SR, abs=2e-5) and y.tolist() == pytest.approx(OLD_END, abs=0.01)
    texts = {t.get_text() for t in ax.texts}
    assert "CHUR" in texts and "Bulk Earth" not in texts               # 0.7045 is a present-day value
    assert "Ma" not in sr_nd(YOUNG, age="Age").axes[0].get_title()
    assert ax.get_title() != sr_nd(OLD).axes[0].get_title()
    plt.close("all")


def test_no_row_to_correct_is_an_error_not_an_empty_figure():
    with pytest.raises(ValueError, match="age"):
        sr_nd(YOUNG.assign(Age=[np.nan, np.nan]), age="Age")


def test_from_the_command_line(tmp_path, monkeypatch, capsys):
    from geochem import cli
    OLD.assign(Sample=["A", "B"]).to_csv(tmp_path / "t.csv", index=False)
    seen = {}
    monkeypatch.setattr(geochem.diagrams.auto, "save_figure",
                        lambda fig, path, formats: seen.update({path: fig.axes[0].get_title()}))
    monkeypatch.setattr("sys.argv", ["geochem-autoplotter", str(tmp_path / "t.csv"), "--age", "2807",
                                     "--out", str(tmp_path)])
    cli.main()
    assert any("2807 Ma" in title for title in seen.values())
