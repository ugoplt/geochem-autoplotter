"""Chaque analyse garde le numéro de sa ligne dans le fichier, tel qu'Excel l'affiche."""
import pytest

import geochem
from test_tables import csv, excel  # noqa: F401 (fixtures)


def lines(dataset):
    """{sample: its line}, for the rows that canonical_df() keeps."""
    df = dataset.canonical_df(reset=False)
    return {name: dataset.lines[i] for i, name in zip(df.index, df["Sample"])}


def test_a_plain_file(csv):
    assert lines(csv("Sample,SiO2,MgO\nA,50,5\nB,60,3\n")) == {"A": 2, "B": 3}


@pytest.mark.parametrize("text", [
    "Table 1. Rocks\n\nSample,SiO2,MgO,Zr\n,wt%,wt%,ppm\nA,50,5,100\n\nB,60,3,200\nMean,55,4,150\nC,70,1,300\n",
    "Table 1. Rocks\n\nSample;SiO2;MgO;Zr\n;wt%;wt%;ppm\nA;50;5;100\n\nB;60;3;200\nMean;55;4;150\nC;70;1;300\n",
    "Table 1. Rocks\n\nSample\tSiO2\tMgO\tZr\n\twt%\twt%\tppm\nA\t50\t5\t100\n\nB\t60\t3\t200\nMean\t55\t4\t150\nC\t70\t1\t300\n",
])
def test_titles_units_blank_lines_and_averages(csv, text):
    assert lines(csv(text)) == {"A": 5, "B": 7, "C": 9}


def test_columns_cut_by_spaces(csv):
    assert lines(csv("Rocks\nSample SiO2 MgO Zr\nA 50 5 100\n\n  B 60 3 200\n")) == {"A": 3, "B": 5}


def test_a_line_break_inside_a_cell_is_one_line_as_in_excel(csv):
    assert lines(csv('Sample,"SiO2\n(wt%)",MgO\nA,50,5\n"B\nbis",60,3\nC,70,1\n')) == {"A": 2, "B bis": 3, "C": 4}


def test_a_line_with_too_many_cells_is_not_lost(csv):
    dataset = csv("Sample,SiO2,MgO\nA,50,5\nB,60,3,,\nC,70,1\n")          # recent pandas skips it
    assert lines(dataset) == {"A": 2, "B": 3, "C": 4} and not dataset.notes


def test_cells_out_of_the_table_are_told(csv):
    dataset = csv("Sample,SiO2,MgO\nA,50,5\nB,60,3,7,8\nC,70,1\n")
    assert lines(dataset) == {"A": 2, "B": 3, "C": 4}
    assert any("à droite du dernier en-tête" in note and note.endswith(" : 3") for note in dataset.notes)


def test_a_row_without_analysis(csv):
    assert lines(csv("Sample,SiO2,MgO\nA,50,5\nB,,\nC,70,1\n")) == {"A": 2, "C": 4}


def test_titles_between_the_samples(csv):
    text = "Sample,SiO2,MgO,Zr\nArc,,,\nA1,50,5,9\nA2,51,5,9\nRift,,,\nB1,60,3,9\nB2,61,3,9\n"
    assert lines(csv(text)) == {"A1": 3, "A2": 4, "B1": 6, "B2": 7}


def test_excel(excel):
    rows = [["Table 1"], [], ["Sample", "SiO2", "MgO", "Zr"], ["", "wt%", "wt%", "ppm"],
            ["A", 50, 5, 9], [], ["B", 60, 3, 9]]
    assert lines(excel(Feuille=rows)) == {"A": 5, "B": 7}


def test_excel_with_empty_lines_first(excel):
    assert lines(excel(F=[[], [], ["Sample", "SiO2", "MgO", "Zr"], ["A", 50, 5, 9]])) == {"A": 4}


def test_joined_sheets_give_the_line_of_the_main_one(excel):
    dataset = excel(Majeurs=[["Sample", "SiO2", "MgO", "CaO"], ["A", 50, 5, 9], ["B", 60, 3, 8]],
                    Traces=[["Sample", "Zr"], ["B", 100], ["A", 200], ["C", 300]])
    assert dataset.sheet == "Majeurs" and lines(dataset) == {"A": 2, "B": 3, "C": None}


def test_samples_in_columns(csv):
    dataset = csv("Oxide,A,B\nSiO2,50,60\nMgO,5,3\nCaO,9,8\nZr (ppm),1,2\n")
    assert dataset.across and lines(dataset) == {"A": 2, "B": 3}         # the columns B and C


def test_a_table_made_by_hand_has_no_lines():
    assert geochem.RecognizedDataset(df=None).lines == []
