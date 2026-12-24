"""read_as(): the reader's own reading of the columns, over the automatic one."""
import pytest

from geochem.recognizer import ColumnInfo
from test_tables import csv  # noqa: F401 (fixture)


def test_an_unknown_column_becomes_an_element(csv):
    data = csv("Sample,SiO2,Zirconio,Faciès\nA,50,120,x\nB,60,<10,y\n")
    assert "Zr" not in data.canonical_df()
    fixed = data.read_as({"Zirconio": "Zr"})
    assert fixed.canonical_df()["Zr"].tolist() == [120, 5]
    assert "Zr" not in data.canonical_df()                       # the first reading is untouched
    assert fixed.lines == data.lines


def test_the_unit_is_corrected_too(csv):
    data = csv("Sample,SiO2,Ba,TiO2\nA,50,0.05,9000\nB,60,0.06,8000\n")
    fixed = data.read_as({"Ba": ("Ba", "wt%"), "TiO2": ("TiO2", "ppm")}).canonical_df()
    assert fixed["Ba"].tolist() == pytest.approx([500, 600])
    assert fixed["TiO2"].tolist() == pytest.approx([0.9, 0.8])


def test_the_unit_already_read_is_kept(csv):
    data = csv("Sample,SiO2,Zr (ppb),Or ppb\nA,50,2000,3000\nB,60,1000,1000\n")
    assert data.read_as({"Zr (ppb)": "Hf"}).canonical_df()["Hf"].tolist() == [2, 1]
    assert data.read_as({"Or ppb": "Nb"}).canonical_df()["Nb"].tolist() == [3, 1]


def test_the_unit_of_an_unknown_column_is_read_under_the_header(csv):
    data = csv("Sample,SiO2,MgO,Zirconio\n,wt%,wt%,ppb\nA,50,5,2000\nB,60,3,1000\n")
    assert data.read_as({"Zirconio": "Zr"}).canonical_df()["Zr"].tolist() == [2, 1]


def test_a_column_can_be_left_out(csv):
    data = csv("Sample,SiO2,MgO,Zr\nA,50,5,1\nB,60,3,2\n")
    fixed = data.read_as({"MgO": None})
    assert "MgO" not in fixed.canonical_df() and "MgO" in fixed.unknown


def test_the_chosen_column_wins_over_a_fuller_one(csv):
    data = csv("Sample,SiO2,Sr,Sr bis\nA,50,100,1\nB,60,200,\n")
    fixed = data.read_as({"Sr bis": "Sr"})
    assert fixed.canonical_df()["Sr"].iloc[0] == 1
    assert fixed.used == {"Sample", "SiO2", "Sr bis"}
    # and among isotopes over the initial ratio, preferred otherwise
    data = csv("Sample,87Sr/86Sr,87Sr/86Sr(i),Autre\nA,0.710,0.705,0.720\nB,0.711,0.706,0.721\n")
    fixed = data.read_as({"Autre": "87Sr/86Sr"})
    assert fixed.canonical_df()["87Sr/86Sr"].tolist() == [0.720, 0.721] and not fixed.initial
    assert any("« Autre » utilisée" in note for note in fixed.notes)
    assert not any("« 87Sr/86Sr(i) » utilisée" in note for note in fixed.notes)


def test_a_column_of_names_and_one_of_ages(csv):
    data = csv("Ident,SiO2,MgO,Crist\nA,50,5,320\nA,60,3,310\n")
    df = data.read_as({"Ident": "Sample", "Crist": "Age"}).canonical_df()
    assert df["Sample"].tolist() == ["A", "A"] and df["Age"].tolist() == [320, 310]


@pytest.mark.parametrize("wrong, told", [({"Zz": "Zr"}, "Zz"), ({"MgO": "Zz"}, "Zz"), ({"MgO": ("MgO", "kg")}, "kg")])
def test_what_does_not_exist_is_refused(csv, wrong, told):
    with pytest.raises(ValueError, match=told):
        csv("Sample,SiO2,MgO\nA,50,5\nB,60,3\n").read_as(wrong)


def test_a_dataset_made_by_hand_still_works():
    assert ColumnInfo("Ba", "Ba", "trace", "ppm") == ColumnInfo("Ba", "Ba", "trace", "ppm")


def test_a_column_left_out_is_not_drawn_through_its_header(csv):
    """keep=unknown carries text columns under their header: "MgO" would pass for the values."""
    fixed = csv("Sample,Secteur,SiO2,MgO,Autre\nA,x,50,5,1\nB,y,60,3,2\n").read_as({"MgO": None})
    assert {"Secteur", "Autre"} <= set(fixed.canonical_df(keep=fixed.unknown))
    assert "MgO" not in fixed.canonical_df(keep=fixed.unknown)
    # another column took the name: its values, not the text of the first
    other = fixed.read_as({"Autre": "MgO"})
    assert other.canonical_df(keep=other.unknown)["MgO"].tolist() == [1, 2]
