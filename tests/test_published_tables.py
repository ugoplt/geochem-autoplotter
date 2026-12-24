"""What published data tables (Zenodo, CC-BY) do that tidy ones do not, in a few lines each."""
import pandas as pd
import pytest

from geochem.aliases import recognize
from test_tables import csv, excel  # noqa: F401 (fixtures)


# ── Chemistry is read, never guessed ──────────────────────────────────────────

@pytest.mark.parametrize("header", [
    "SO2(WT%)", "SO3 (%)", "epsilon Hf (t)", "εHf(t)", "ACaO", "Chlorite", "Fluorite", "Titanite",
    "P2O3", "V2O3", "Slat", "SiO2/Al2O3",
    "31P", "P31", "206Pb", "Pb206", "238U", "Be10",             # a mass without a unit: maybe counts
])
def test_a_close_name_is_not_an_element(header):
    assert recognize(header) is None


@pytest.mark.parametrize("header, expected", [
    ("SiO[2]", "SiO2"), ("Al[2]O[3]", "Al2O3"), ("Na_2O", "Na2O"), ("SiO2b", "SiO2"), ("K2O*", "K2O"),
    ("SR87_SR86", "87Sr/86Sr"), ("Nd143_Nd144", "143Nd/144Nd"), ("PB206_PB204", "206Pb/204Pb"),
    ("87Sr/86Sra", "87Sr/86Sr"), ("143Nd/144Nd(i)d", "143Nd/144Nd"), ("ƐNdc", "eNd"), ("ɛNd(t)", "eNd"),
    ("Sample/Descrip/Ref", "Sample"), ("epsilon_Nd_t", "eNd"), ("εNd(0)", "eNd"),
    ("49Ti (ppm)", "Ti"), ("La139 ppm", "La"), ("238U [ppm]", "U"), ("177Hf (ppm)", "Hf"),
    ("Totoal", "Total"), ("SUM", "Total"), ("Lattitude", "Latitude"), ("Lithos Type", "Rock_type"),
    ("Loss on ignition (wt. %)", "LOI"), ("LOIb", "LOI"), ("[U]", "U"), ("Al2O3_wt_percent", "Al2O3"),
])
def test_real_spellings(header, expected):
    assert recognize(header) == expected


def test_a_minor_isotope_is_not_the_content():
    assert recognize("235U (ppm)") is None and recognize("206Pb (ppm)") is None and recognize("208Pb (ppm)") == "Pb"


def test_masses_with_their_units_on_the_next_row(csv):
    df = csv("Analysis No.,49Ti,89Y,140Ce,177Hf,238U\n,ppm,ppm,ppm,ppm,ppm\n"
             "Z1,7.8,975,40.5,7743,189\nZ2,3.9,306,6.4,7728,286\n").canonical_df()
    assert df[["Ti", "Y", "Ce", "Hf", "U"]].iloc[0].tolist() == [7.8, 975, 40.5, 7743, 189]


def test_masses_without_any_unit_are_pointed_out(csv):
    dataset = csv("Sample,SiO2,49Ti,89Y\nZ1,32,7.8,975\nZ2,32,3.9,306\n")
    assert "Ti" not in dataset.canonical_df()
    assert any("49Ti, 89Y" in n and "ppm" in n for n in dataset.notes)


# ── Same name twice ───────────────────────────────────────────────────────────

def test_tables_side_by_side_are_not_mixed(csv):
    """Olivine on the left, pyroxene on the right: the second Al2O3 has more values."""
    df = csv("Sample,SiO2,Al2O3,MgO,SiO2,Al2O3,MgO\n"
             "A1,40.1,,48,53.1,4.2,32\nA2,40.3,0.01,47,53.4,4.4,31\n").canonical_df()
    assert df["Al2O3"].isna().tolist() == [True, False]
    assert df["SiO2"].tolist() == [40.1, 40.3]


def test_same_name_with_spaces_around(csv):
    df = csv("Sample,SiO2,MgO, SiO2,MgO \nA1,40.1,,53.1,32\nA2,40.3,47,53.4,31\n").canonical_df()
    assert df["MgO"].tolist()[1] == 47 and df["SiO2"].tolist() == [40.1, 40.3]


def test_percent_then_ppm_without_units(csv):
    """Ba and Sr come with the oxides in %, then with the traces in ppm."""
    dataset = csv("Sample,SiO2,Ba,Sr,Ba,Sr,Y\nA1,60.7,0.06,0.067,614,635.1,14.9\n"
                  "A2,66.8,0.09,0.046,832,405.4,13.3\n")
    df = dataset.canonical_df()
    assert df["Ba"].tolist() == [614, 832] and df["Sr"].tolist() == [635.1, 405.4]
    assert len(dataset.notes) == 1 and "Ba, Sr" in dataset.notes[0] and "ppm" in dataset.notes[0]


def test_rows_with_the_same_name_in_a_transposed_table(csv):
    """Section titles and repeated ratios used to stop the reading."""
    df = csv("Sample,A1,A2\nSiO2,55.1,61.3\nMgO,4.2,2.1\nSr,410,380\n2s,0.1,0.1\nRb,20,30\n2s,0.2,0.2\n"
             "Sr,411,381\nRb,21,31\n").canonical_df()
    assert df["Sr"].tolist() == [410, 380] and df["Rb"].tolist() == [20, 30]


def test_initial_ratios_go_together(csv):
    dataset = csv("Sample,87Sr/86Sr,(87Sr/86Sr)i,143Nd/144Nd,(143Nd/144Nd)i,εNd(0),εNd(t)\n"
                  "A1,0.7201,0.7052,0.51241,0.51221,-4.4,-1.2\nA2,0.7312,0.7055,0.51244,0.51223,-3.9,-0.8\n")
    df = dataset.canonical_df()
    assert df.iloc[0][["87Sr/86Sr", "143Nd/144Nd", "eNd"]].tolist() == [0.7052, 0.51221, -1.2]
    assert any("(87Sr/86Sr)i" in n for n in dataset.notes)


def test_measured_ratios_when_initial_ones_are_missing(csv):
    df = csv("Sample,87Sr/86Sr,(87Sr/86Sr)i\nA1,0.7201,\nA2,0.7312,\nA3,0.7100,0.7055\n").canonical_df()
    assert df["87Sr/86Sr"].tolist() == [0.7201, 0.7312, 0.71]


# ── Title rows inside the table are its groups ────────────────────────────────

SUITES = [["Table 1"], ["Sample", "SiO2", "MgO", "Sr"], ["Tonga rear arc"], ["A1", 55.1, 4.2, 410],
          ["A2", 61.3, 2.1, 380], ["Mariana arc"], ["B1", 50.2, 7.1, 300], ["B2", 51.3, 6.9, 310]]


def test_title_rows_name_the_groups(excel):
    dataset = excel(Data=[*SUITES, ["Note: major elements by XRF, trace elements by ICP-MS."]])
    df = dataset.canonical_df(keep=dataset.unknown)
    assert df["Sample"].tolist() == ["A1", "A2", "B1", "B2"]
    assert df["Titre de section"].tolist() == ["Tonga rear arc"] * 2 + ["Mariana arc"] * 2


def test_samples_before_the_first_title_have_no_group(excel):
    dataset = excel(Data=[*SUITES[:2], ["Z9", 48, 9, 200], *SUITES[2:]])
    df = dataset.canonical_df(keep=dataset.unknown)
    assert df["Titre de section"].isna().tolist() == [True, False, False, False, False]


@pytest.mark.parametrize("rows", [
    [["Tonga arc"], ["A1", 55.1, 4.2, 410], ["A2", 61.3, 2.1, 380]],                # a single title
    [["A1", 55.1, 4.2, 410], ["Average"], ["References"], ["Tan, J., 2012. Lithos."]],   # nothing under
    [["A1", 55.1, 4.2, 410], ["A2"], ["A3", 61.3, 2.1, 380], ["A4"], ["A5", 60, 2, 300]],  # not analysed
])
def test_other_lonely_cells_are_not_groups(excel, rows):
    assert "Titre de section" not in excel(Data=[["Sample", "SiO2", "MgO", "Sr"], *rows]).df


# ── Choosing the sheet ────────────────────────────────────────────────────────

WORKBOOK = {
    "Lisez-moi": [["Some words"], ["Other words"]],
    "Roches": [["Sample", "SiO2", "MgO", "Sr"], ["A1", 55.1, 4.2, 410]],
    "Olivine": [["Sample", "SiO2", "MgO"], ["ol-1", 40.1, 48], ["ol-2", 40.3, 47]],
}


def test_the_sheets_with_chemistry_are_listed(excel):
    dataset = excel(**WORKBOOK)
    assert dataset.sheet == "Roches" and dataset.sheets == ["Roches", "Olivine"]
    assert any("Olivine" in n for n in dataset.notes)


def test_another_sheet_can_be_read(excel, tmp_path):
    import geochem
    excel(**WORKBOOK)
    dataset = geochem.load(tmp_path / "t.xlsx", sheet="Olivine")
    assert dataset.canonical_df()["Sample"].tolist() == ["ol-1", "ol-2"]
    assert dataset.sheet == "Olivine" and dataset.sheets == ["Roches", "Olivine"]


def test_unknown_sheet_is_an_error(excel, tmp_path):
    import geochem
    excel(**WORKBOOK)
    with pytest.raises(ValueError, match="Zircon.*Roches, Olivine"):
        geochem.load(tmp_path / "t.xlsx", sheet="Zircon")


def test_csv_files_have_no_sheets(csv):
    assert csv("Sample,SiO2,MgO\nA1,55.1,4.2\n").sheets == []


def test_many_other_sheets_make_one_remark(excel):
    others = {f"T{i}": [["Sample", "Y", "La"], [f"x{i}", 26, 15.2]] for i in range(6)}
    dataset = excel(Rocks=[["Sample", "SiO2", "MgO", "Sr"], ["A1", 55.1, 4.2, 410]], **others)
    assert len(dataset.notes) == 1 and all(name in dataset.notes[0] for name in others)


# ── Which columns can color the points ────────────────────────────────────────

def test_only_real_categories_color_the_points(csv):
    from geochem.catalog import group_columns
    dataset = csv("Sample,Pluton,Year,Station,SiO2,Sr err,Sb\n" + "".join(
        f"A{i},P{i % 2},{2020 + i % 3},{i},{50 + i}.5,0.0{i % 2 + 1},{'<0.5' if i % 2 else 1.5}\n" for i in range(9)))
    assert group_columns(dataset.canonical_df(keep=dataset.unknown)) == ["Sample", "Pluton", "Year"]


def test_a_column_left_aside_never_replaces_the_one_used(csv):
    dataset = csv("Sample,SiO2,Ba,Sr,Yb,Ba,Sr\n"
                  "A1,55,0.06,0.067,2,600,670\nA2,56,0.09,0.046,2,900,460\nA3,57,0.08,0.05,2,800,500\n")
    assert dataset.canonical_df(keep=dataset.unknown)["Ba"].tolist() == [600, 900, 800]


def test_the_command_line_reads_the_sheet_asked_for(tmp_path, monkeypatch, capsys):
    from geochem import cli
    book = tmp_path / "t.xlsx"
    with pd.ExcelWriter(book) as writer:
        pd.DataFrame({"Sample": ["A1", "A2"], "SiO2": [55, 56], "MgO": [5, 4]}).to_excel(writer, sheet_name="Roches", index=False)
        pd.DataFrame({"Sample": ["o1"], "NiO": [0.3]}).to_excel(writer, sheet_name="Olivine", index=False)
    monkeypatch.setattr("sys.argv", ["geochem-autoplotter", str(book), "--summary", "--sheet", "Olivine"])
    cli.main()
    out = capsys.readouterr().out
    assert "NiO" in out and "SiO2" not in out
    monkeypatch.setattr("sys.argv", ["geochem-autoplotter", str(book), "--sheet", "Absente"])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 2


def test_labels_are_clean_enough_for_a_legend(csv):
    dataset = csv('Sample,Rock type,Pluton,SiO2\n"A\t1",Basalt ,Nord（a）,50\nA2,Basalt,"Nord  (a)",51\n')
    df = dataset.canonical_df(keep=dataset.unknown)
    assert df["Sample"].tolist() == ["A 1", "A2"] and set(df["Rock_type"]) == {"Basalt"}
    assert df["Pluton"].tolist() == ["Nord(a)", "Nord (a)"]
