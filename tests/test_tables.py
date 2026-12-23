"""Tables as laboratories and papers deliver them: nothing lost, nothing plotted by mistake."""
import pandas as pd
import pytest

import geochem


@pytest.fixture
def csv(tmp_path):
    def read(text, encoding="utf-8"):
        path = tmp_path / "t.csv"
        path.write_text(text, encoding=encoding)
        return geochem.load(path)
    return read


@pytest.fixture
def excel(tmp_path):
    """Sheets given as lists of rows, title and headers included."""
    def read(**sheets):
        path = tmp_path / "t.xlsx"
        with pd.ExcelWriter(path) as writer:
            for name, rows in sheets.items():
                width = max(map(len, rows))
                rows = [[*row, *[None] * (width - len(row))] for row in rows]
                pd.DataFrame(rows).to_excel(writer, sheet_name=name, header=False, index=False)
        return geochem.load(path)
    return read


ACTLABS = """Analyte Symbol,SiO2,MgO,Sr,Y
Unit Symbol,%,%,ppm,ppm
Detection Limit,0.01,0.01,2,1
Analysis Method,FUS-ICP,FUS-ICP,FUS-ICP,FUS-ICP
R1,55.1,4.2,410,20
R2,61.3,2.1,380,< 1
"""


def test_laboratory_rows_are_not_samples(csv):
    dataset = csv(ACTLABS)
    df = dataset.canonical_df()
    assert df["Sample"].tolist() == ["R1", "R2"]
    assert df["Y"].tolist() == [20, 0.5]
    assert any("Detection Limit" in note for note in dataset.notes)


@pytest.mark.parametrize("label", ["Average", "Mean", "Moyenne", "Std dev", "Std. Dev.", "Écart-type",
                                   "Median", "LOD", "Limite de détection", "D.L.", "Min", "Max", "RSD %"])
def test_summary_rows_are_not_samples(csv, label):
    df = csv(f"Sample,SiO2,MgO,Sr\nA1,55.1,4.2,410\nA2,61.3,2.1,380\n{label},58.2,3.1,395\n").canonical_df()
    assert df["Sample"].tolist() == ["A1", "A2"]


@pytest.mark.parametrize("name", ["MIN-04", "Max 2", "LOD12", "Mean Creek 3", "N1", "Average-A"])
def test_samples_with_similar_names_are_kept(csv, name):
    df = csv(f"Sample,SiO2,MgO,Sr\nA1,55.1,4.2,410\n{name},61.3,2.1,380\n").canonical_df()
    assert df["Sample"].tolist() == ["A1", name]


def test_first_text_column_names_the_samples(csv):
    dataset = csv("DESCRIPTION,SiO2,MgO,Sr\nA1,55.1,4.2,410\nA2,61.3,2.1,380\n")
    assert dataset.canonical_df()["Sample"].tolist() == ["A1", "A2"]


def test_a_repeated_first_column_is_a_group_not_a_name(csv):
    dataset = csv("Pluton,SiO2,MgO,Sr\nP1,55.1,4.2,410\nP1,61.3,2.1,380\n")
    assert "Sample" not in dataset.canonical_df() and dataset.unknown == ["Pluton"]


def test_unicode_text_exported_by_excel(csv):
    df = csv("Sample\tSiO2\tMgO\tSr\nA1\t55,1\t4,2\t410\n", encoding="utf-16").canonical_df()
    assert df.loc[0, ["SiO2", "MgO", "Sr"]].tolist() == [55.1, 4.2, 410]


def test_title_above_an_excel_table(excel):
    df = excel(Data=[["Table 1. Whole-rock data"], [None], ["Sample", "SiO2", "MgO", "Sr"],
                     [None, "wt%", "wt%", "ppb"], ["A1", 55.1, 4.2, 410000]]).canonical_df()
    assert df.iloc[0].tolist() == ["A1", 55.1, 4.2, 410]


@pytest.mark.parametrize("corner", ["Sample", None, "Element"])
def test_title_above_a_transposed_table(excel, corner):
    df = excel(Data=[["Table 2"], [corner, "A1", "A2"], ["Rock type", "Basalt", "Dacite"],
                     ["SiO2", 55.1, 61.3], ["MgO", 4.2, 2.1], ["Trace elements (ppm)"],
                     ["Sr", 410, 380], ["Y", 20, 18]]).canonical_df()
    assert df["Sample"].tolist() == ["A1", "A2"]
    assert df["Rock_type"].tolist() == ["Basalt", "Dacite"]
    assert df["Sr"].tolist() == [410, 380]


def test_transposed_csv_without_a_corner_label(csv):
    df = csv(",A1,A2\nSiO2,55.1,61.3\nMgO,4.2,2.1\nSr,410,380\n").canonical_df()
    assert df["Sample"].tolist() == ["A1", "A2"] and df["SiO2"].tolist() == [55.1, 61.3]


MAJORS = [["Sample", "SiO2", "MgO"], ["A1", 55.1, 4.2], ["A2", 61.3, 2.1], ["A3", 70.2, 0.5]]


def test_majors_and_traces_on_two_sheets(excel):
    """Rows follow the sample names, not their order, and each sheet keeps its units."""
    dataset = excel(Notes=[["x"], ["y"]], Majors=MAJORS,
                    Traces=[["Sample", "Sr (ppb)", "Y", "La", "MgO"], ["A2", 380000, 18, 22, 9],
                            ["A1", 410000, 20, 20, 9]])
    df = dataset.canonical_df().set_index("Sample")
    assert sorted(df.index) == ["A1", "A2", "A3"]
    assert df.loc["A1", ["SiO2", "Sr", "La"]].tolist() == [55.1, 410, 20]
    assert df.loc["A2", ["SiO2", "Sr", "La"]].tolist() == [61.3, 380, 22]
    assert df.loc["A3", "SiO2"] == 70.2 and pd.isna(df.loc["A3", "Sr"])
    assert any("Majors" in n and "Traces" in n for n in dataset.notes)


def test_the_same_remark_is_made_once(excel):
    limit = ["Detection Limit", 0.01, 0.01]
    dataset = excel(Majors=[MAJORS[0], limit, *MAJORS[1:]],
                    Traces=[["Sample", "Sr", "Y"], limit, ["A1", 410, 20], ["A2", 380, 18]])
    assert len(dataset.notes) == len(set(dataset.notes)) == 2


def test_sheets_about_other_samples_are_not_mixed(excel):
    dataset = excel(Rocks=[["Sample", "SiO2", "MgO", "Sr"], ["A1", 55.1, 4.2, 410]],
                    Standards=[["Sample", "Y", "La"], ["BHVO-2", 26, 15.2]])
    assert dataset.canonical_df()["Sample"].tolist() == ["A1"]
    assert "La" not in dataset.canonical_df()
    assert any("Standards" in n for n in dataset.notes)


def test_repeated_names_are_not_joined(excel):
    """Two analyses called A1: nothing says which trace goes with which major."""
    dataset = excel(Majors=[*MAJORS, ["A1", 56, 4]],
                    Traces=[["Sample", "Sr"], ["A1", 410], ["A2", 380]])
    assert "Sr" not in dataset.canonical_df()
    assert any("Traces" in n for n in dataset.notes)


def test_values_below_detection_are_announced(csv):
    dataset = csv("Sample,SiO2,Nb,Ta\nA1,55.1,<0.5,<0.1\nA2,61.3,5,0.4\n")
    assert any(note.startswith("2 ") and "détection" in note for note in dataset.notes)


def test_a_clean_table_has_no_notes(csv):
    assert csv("Sample,SiO2,MgO\nA1,55.1,4.2\nA2,61.3,2.1\n").notes == []


def test_unnamed_first_column_names_the_samples(csv):
    assert csv(",SiO2,MgO,Sr\nA1,55.1,4.2,410\nA2,61.3,2.1,380\n").canonical_df()["Sample"].tolist() == ["A1", "A2"]


def test_spaces_in_the_names_of_a_tabulated_file(csv):
    df = csv("Sample\tSiO2\tMgO\tSr\nMean Creek 3\t55.1\t4.2\t410\nA2\t61.3\t2.1\t380\n").canonical_df()
    assert df["Sample"].tolist() == ["Mean Creek 3", "A2"] and df["SiO2"].tolist() == [55.1, 61.3]


def test_trailing_delimiter_does_not_shift_the_columns(csv):
    df = csv("Sample,SiO2,MgO,Sr\nA1,55.1,4.2,410,\nA2,61.3,2.1,380,\n").canonical_df()
    assert df.iloc[0].tolist() == ["A1", 55.1, 4.2, 410]


def test_a_sheet_holding_only_a_chart_is_skipped(tmp_path):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    book = Workbook()
    for row in MAJORS:
        book.active.append(row)
    chart = BarChart()
    chart.add_data(Reference(book.active, min_col=2, min_row=1, max_row=4), titles_from_data=True)
    book.create_chartsheet("Graphique").add_chart(chart)
    book.save(tmp_path / "t.xlsx")
    assert geochem.load(tmp_path / "t.xlsx").canonical_df()["Sample"].tolist() == ["A1", "A2", "A3"]


def test_the_command_line_says_what_was_left_out(tmp_path, monkeypatch, capsys):
    from geochem import cli
    (tmp_path / "t.csv").write_text(ACTLABS, encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["geochem-autoplotter", str(tmp_path / "t.csv"), "--summary"])
    cli.main()
    assert "Detection Limit" in capsys.readouterr().out
