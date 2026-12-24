"""Analyses of waters: reading the ions, then their diagrams."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from geochem.aliases import recognize
from geochem.recognizer import load

PUBLISHED = Path(__file__).resolve().parent.parent / "examples" / "published"


def write(tmp_path, text):
    path = tmp_path / "water.csv"
    path.write_text(text, encoding="utf-8")
    return load(path)


# ── Reading ──

@pytest.mark.parametrize("header, name", [
    ("HCO3 (mg/L)", "HCO3"), ("HCO3-", "HCO3"), ("HCO₃⁻ (mg/L)", "HCO3"), ("Bicarbonate (HCO3-)", "HCO3"), ("Bicarbonate (mg/L)", "HCO3"),
    ("SO4 mg/L", "SO4"), ("SO42-", "SO4"), ("SO₄²⁻ (mg/L)", "SO4"), ("SO4 2-", "SO4"), ("Sulfate (SO42+)", "SO4"), ("Sulfates (mg/L)", "SO4"),
    ("CO3 (mg/L)", "CO3"), ("NO3- (mg/l)", "NO3"), ("Nitrate (NO3-)", "NO3"), ("Ammonium (NH4+)", "NH4"),
    ("Cl-", "Cl"), ("Cl⁻ (mg/L)", "Cl"), ("Chloride (Cl-)", "Cl"), ("Chlorures (mg/L)", "Cl"), ("CL (mg/L)", "Cl"), ("Fluoride (F-)", "F"),
    ("Ca2+", "Ca"), ("Ca²⁺ (mg/L)", "Ca"), ("Ca++ (mg/L)", "Ca"), ("Calcium (Ca2+)", "Ca"), ("Calcium (mg/L)", "Ca"), ("CA (mg/L)", "Ca"),
    ("Na+ (meq/L)", "Na"), ("Potassium (K+)", "K"), ("Mg_mg/L", "Mg"), ("Arsenic (µg/L)", "As"), ("Pb (ug/L)", "Pb"),
    ("TDS (mg/L)", "TDS"), ("TDS", "TDS"), ("pH", "pH"), ("pH_field", "pH"), ("Conductivity (µS/cm)", "EC"), ("EC (uS/cm)", "EC"),
    # not the ion, or not only it
    ("NO3-N (mg/L)", None), ("Nitrate as N (mg/L)", None), ("CA Mix (meq/L)", None), ("Carbonate (%)", None),
    ("Alkalinity (mg/L)", None), ("Na+K", None), ("SO2", None), ("Cl/Br", None), ("pH error", None)])
def test_ions_are_recognized(header, name):
    assert recognize(header) == name


def test_mg_per_liter_are_ppm_of_the_water(tmp_path):
    data = write(tmp_path, "Sample,Ca (mg/L),As (µg/L),U (ng/L),Na (g/L)\nA,40,12,500,1.5\nB,80,3,100,0.2\n")
    df = data.canonical_df()
    assert df["Ca"].tolist() == [40, 80] and df["As"].tolist() == pytest.approx([0.012, 0.003])
    assert df["U"].tolist() == pytest.approx([5e-4, 1e-4]) and df["Na"].tolist() == [1500, 200]
    assert data.water


def test_equivalents_and_moles_become_masses(tmp_path):
    df = write(tmp_path, "Sample,Ca (meq/L),SO4 (meq/L),Cl (mmol/L),HCO3 (µmol/L)\nA,2,1,2,1000\nB,4,2,1,500\n").canonical_df()
    assert df["Ca"].tolist() == pytest.approx([40.078, 80.156]) and df["SO4"][0] == pytest.approx(48.03, abs=0.01)
    assert df["Cl"][0] == pytest.approx(70.9) and df["HCO3"][0] == pytest.approx(61.016, abs=0.001)


def test_moles_of_what_has_no_known_mass_are_left_out(tmp_path):
    assert "Te" not in write(tmp_path, "Sample,Ca (mmol/L),Te (mmol/L)\nA,2,1\nB,4,2\n").canonical_df()


def test_units_on_their_own_row(tmp_path):
    data = write(tmp_path, "Sample Name,Latitude,Nitrate (NO3-),Sulfate (SO42+),Fluoride (F-),Calcium (Ca2+)\n"
                           ",decimal degrees (DD),mg/L,mg/L,mg/L,mg/L\nP1,-1.93,0.216,1.104,<0.016,1.32\nP2,-1.87,0.178,0.867,0.02,14.785\n")
    df = data.canonical_df()
    assert df["Ca"].tolist() == [1.32, 14.785] and df["F"].tolist() == [0.008, 0.02] and len(df) == 2 and data.water


def test_rocks_are_not_waters():
    assert not load(PUBLISHED / "grand_canyon.csv").water and not load(PUBLISHED / "stockholm_sediments.csv").water


# ── Diagrams ──

@pytest.fixture
def waters():
    # Ca-HCO3, Na-Cl and Na-HCO3 waters, 10 meq/L of each side, then half of each
    ca, na, hco3, cl, so4 = 40.078 / 2, 22.990, 61.016, 35.45, 96.06 / 2
    return pd.DataFrame({
        "Sample": list("ABCD"), "Ca": [10 * ca, 0, 0, 5 * ca], "Mg": 0.0, "Na": [0, 10 * na, 10 * na, 5 * na], "K": 0.0,
        "HCO3": [10 * hco3, 0, 10 * hco3, 5 * hco3], "SO4": [0, 0, 0, 2 * so4], "Cl": [0, 10 * cl, 0, 3 * cl]})


def scatters(ax, gid=None):
    return [c for c in ax.collections if c.get_gid() != "reference" and len(c.get_offsets())]


def test_milliequivalents(waters):
    from geochem.diagrams.water import milliequivalents
    meq = milliequivalents(waters)
    assert meq.loc[0, ["Ca", "HCO3", "Cl"]].tolist() == pytest.approx([10, 10, 0])
    assert meq.loc[3, ["Ca", "Na", "HCO3", "SO4", "Cl"]].tolist() == pytest.approx([5, 5, 5, 2, 3])


def test_corners_of_piper(waters):
    from geochem.diagrams.water import DIAMOND, piper_places
    left, right, diamond = piper_places(waters)
    side = 3 ** 0.5 / 2
    assert left[0] == pytest.approx((0, 0)) and left[1] == pytest.approx((1, 0))              # Ca, Na+K
    assert right[0] == pytest.approx((1.2, 0)) and right[1] == pytest.approx((2.2, 0))        # HCO3, Cl
    assert diamond[0] == pytest.approx((0.6, 0.6 * 2 * side))                                 # Ca-HCO3, on the left
    assert diamond[1] == pytest.approx((1.6, 0.6 * 2 * side))                                 # Na-Cl, on the right
    assert diamond[2] == pytest.approx((1.1, 0.1 * 2 * side))                                 # Na-HCO3, at the bottom
    assert diamond[3] == pytest.approx(np.mean([diamond[0], diamond[1]], axis=0))
    assert all(DIAMOND.contains_point(p, radius=1e-9) or DIAMOND.contains_point(p, radius=-1e-9) for p in diamond)


def test_magnesium_and_sulfate_are_on_top():
    from geochem.diagrams.water import piper_places
    left, right, diamond = piper_places(pd.DataFrame({"Ca": [0.0], "Mg": [24.305], "Na": [0.0], "HCO3": [0.0],
                                                      "SO4": [96.06], "Cl": [0.0]}))
    side = 3 ** 0.5 / 2
    assert left[0] == pytest.approx((0.5, side)) and right[0] == pytest.approx((1.7, side))
    assert diamond[0] == pytest.approx((1.1, 1.1 * 2 * side))


def test_a_point_of_the_diamond_is_on_the_lines_of_its_two_triangles():
    """Projected along the outer sides: 60° up from the cations, 120° up from the anions."""
    from geochem.diagrams.water import piper_places
    rng = np.random.default_rng(3)
    df = pd.DataFrame(rng.uniform(1, 200, (40, 7)), columns=["Ca", "Mg", "Na", "K", "HCO3", "SO4", "Cl"])
    left, right, diamond = piper_places(df)
    up, down = diamond - left, diamond - right
    assert np.arctan2(up[:, 1], up[:, 0]) == pytest.approx(np.full(40, np.pi / 3))
    assert np.arctan2(down[:, 1], down[:, 0]) == pytest.approx(np.full(40, 2 * np.pi / 3))


def test_piper_shows_each_water_three_times(waters):
    from geochem.diagrams import piper
    ax, = piper(waters.assign(kind=list("xxyy")), group_col="kind").axes
    assert len(scatters(ax)) == 6 and [t.get_text() for t in ax.get_legend().get_texts()] == ["x", "y"]


def test_gibbs_ratios(waters):
    from geochem.diagrams import gibbs
    cations, anions = gibbs(waters.assign(TDS=[500, 800, 300, 400.0])).axes
    assert scatters(cations)[0].get_offsets()[[0, 1]].tolist() == [[0, 500], [1, 800]]
    assert scatters(anions)[0].get_offsets()[3].tolist() == pytest.approx([3 * 35.45 / (3 * 35.45 + 5 * 61.016), 400])


def test_dissolved_solids_are_the_sum_of_the_ions(waters):
    from geochem.diagrams.water import dissolved_solids
    assert dissolved_solids(waters)[0] == pytest.approx(10 * 40.078 / 2 + 10 * 61.016)


def test_balance_of_charges(waters):
    from geochem.diagrams.water import charge_balance
    assert charge_balance(waters).tolist() == pytest.approx([0] * 4)
    assert charge_balance(waters.assign(Ca=waters["Ca"] * 1.5))[0] == pytest.approx(20)       # (15 - 10) / 25


def test_schoeller_is_in_milliequivalents(waters):
    from geochem.diagrams import schoeller
    ax, = schoeller(waters).axes
    curve = next(line for line in ax.lines if (line.get_gid() or "").startswith("group:"))
    assert curve.get_ydata()[3 * 7 + 3 - 3:3 * 8].size and 5 in np.round(curve.get_ydata(), 6)


@pytest.mark.parametrize("missing", ["Ca", "Mg", "Na", "HCO3", "SO4", "Cl"])
def test_piper_needs_the_major_ions(waters, missing):
    from geochem.diagrams import piper
    with pytest.raises(ValueError, match="required"):
        piper(waters.drop(columns=missing))


def test_a_rock_is_not_plotted_as_a_water():
    from geochem.diagrams import gibbs, ionic_balance, piper, schoeller
    df = load(PUBLISHED / "grand_canyon.csv").canonical_df()
    for draw in (gibbs, ionic_balance, piper, schoeller):
        with pytest.raises(ValueError, match="required"):
            draw(df)


def test_each_group_once_in_the_legend_after_styling(waters):
    from geochem.customize import customize
    from geochem.diagrams import piper
    fig = customize(piper(waters.assign(kind=list("xxyy")), group_col="kind"), marker_size=40, legend_loc="best")
    assert [t.get_text() for t in fig.axes[0].get_legend().get_texts()] == ["x", "y"]
