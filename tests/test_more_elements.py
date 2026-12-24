"""As, Sb, Ge, Se, Te, Br, S, I, Hg, Re and the platinum group."""
import pytest

from geochem.aliases import recognize
from test_tables import csv  # noqa: F401 (fixture)


@pytest.mark.parametrize("header, expected", [
    ("As", "As"), ("AS(PPM)", "As"), ("Arsenic", "As"), ("75As ppm", "As"), ("As75_ppm_mean", "As"),
    ("Sb", "Sb"), ("Antimoine (ppm)", "Sb"), ("Ge ppm", "Ge"), ("Germanium", "Ge"),
    ("Se", "Se"), ("se_ppm", "Se"), ("Sélénium", "Se"), ("Te", "Te"), ("Br", "Br"),
    ("S (wt%)", "S"), ("S_ppm", "S"), ("Soufre (%)", "S"), ("34S ppm", "S"), ("I (ppm)", "I"),
    ("Hg_ppm", "Hg"), ("Re_ppb", "Re"), ("Os_ppb", "Os"), ("Ir_ppb", "Ir"), ("Ru ppb", "Ru"),
    ("Rh ppb", "Rh"), ("Pd (ppb)", "Pd"), ("Platine (ppb)", "Pt"), ("195Pt ppb", "Pt"),
])
def test_the_element_is_recognized(header, expected):
    assert recognize(header) == expected


@pytest.mark.parametrize("header", [
    "SE", "se", "SE (ppm)", "2SE", "1s", "Se 2SE",            # a standard error
    "S", "Pt", "Hg", "Re", "Os", "Platine", "I",              # %, ppm or ppb: nothing says which
    "S10 (ppm)", "As12 (ppm)", "187Re (ppb)", "187Os (ppt)", "Re187_ppb",  # samples, one isotope
    "SO3", "δ34S", "Re/Os",
])
def test_what_is_not_the_element_is_left_alone(header):
    assert recognize(header) is None


def test_the_unit_under_the_header_is_enough(csv):
    df = csv("Sample,Cu,S,Pt\n,ppm,wt%,ppb\nA,5,0.2,12\nB,6,1,30\n").canonical_df()
    assert df["S"].tolist() == [2000, 10000] and df["Pt"].tolist() == [0.012, 0.03]


def test_a_missing_unit_is_said_and_can_be_given(csv):
    data = csv("Sample,SiO2,Cu,S,Pt\nA,50,5,0.2,12\nB,60,6,1,30\n")
    assert not {"S", "Pt"} & set(data.canonical_df(keep=data.unknown))
    note, = [n for n in data.notes if "sans unité" in n]
    assert "S, Pt" in note
    assert data.read_as({"S": ("S", "wt%")}).canonical_df()["S"].tolist() == [2000, 10000]


def test_sulfur_given_in_percent_then_in_ppm(csv):
    data = csv("Sample,Cu,Zr,S,S\nA,5,1,0.2,2000\nB,6,2,1,10000\nC,7,3,0.5,5000\n")
    assert data.canonical_df()["S"].tolist() == [2000, 10000, 5000]
    assert not any("sans unité" in n for n in data.notes)


def test_samples_called_S1_are_not_sulfur(csv):
    data = csv("Element,S10,S11,S12,S13\nSiO2,50,51,52,53\nMgO,5,6,7,8\nZr,100,110,120,130\n")
    assert data.canonical_df()["Sample"].tolist() == ["S10", "S11", "S12", "S13"]
