"""Lecture des colonnes : le bon élément, dans la bonne unité."""
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize


def read(tmp_path, text, name="t.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return geochem.load(path)


# ── Quel élément ? ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("header, expected", [
    # chrome : l'élément, pas l'oxyde
    ("Chrome", "Cr"), ("Chromium", "Cr"), ("Chrome (ppm)", "Cr"),
    ("Cr2O3", "Cr2O3"), ("Cr2O3 (wt%)", "Cr2O3"), ("chromium oxide", "Cr2O3"),
    # rapports isotopiques
    ("87Sr/86Sr", "87Sr/86Sr"), ("Sr87/Sr86", "87Sr/86Sr"),
    ("⁸⁷Sr/⁸⁶Sr", "87Sr/86Sr"), ("(87Sr/86Sr)i", "87Sr/86Sr"),
    ("143Nd/144Nd", "143Nd/144Nd"), ("143Nd/144Nd initial", "143Nd/144Nd"),
    ("206Pb/204Pb", "206Pb/204Pb"), ("207Pb/204Pb", "207Pb/204Pb"),
    ("208Pb/204Pb", "208Pb/204Pb"),
    # epsilon Nd n'est pas un rapport
    ("εNd", "eNd"), ("εNd(t)", "eNd"), ("epsilon Nd", "eNd"),
    # fer total et fer dosé séparément
    ("Fe2O3T", "Fe2O3T"), ("Fe2O3(t)", "Fe2O3T"), ("Fe2O3 tot", "Fe2O3T"),
    ("FeOT", "FeOT"), ("FeO*", "FeOT"), ("FeO(T)", "FeOT"), ("FeO tot (wt%)", "FeOT"),
    ("Fe2O3", "Fe2O3"), ("FeO", "FeO"),
    # « wt. % » avec une espace : TiO2 était lu SiO2
    ("TiO2(wt. %)", "TiO2"), ("Al2O3 (wt. %)", "Al2O3"),
    # unités écrites avec une barre
    ("Sr (mg/kg)", "Sr"), ("Au (µg/kg)", "Au"), ("La [ug/g]", "La"),
    # nom d'élément en ppm : l'élément ; sans unité : l'oxyde, comme avant
    ("Titanium (ppm)", "Ti"), ("Potassium_ppm", "K"), ("Titanium", "TiO2"),
])
def test_header_is_recognized(header, expected):
    assert recognize(header) == expected


@pytest.mark.parametrize("header", [
    "206Pb/238U", "207Pb/235U", "147Sm/144Nd", "87Rb/86Sr", "La/Yb", "Sr/Y",
    "87Sr/86Sr 2SE", "143Nd/144Nd_2s", "Sr_2SE",
    # « fer total » ne dit pas s'il est exprimé en FeO ou en Fe2O3 (11 % d'écart)
    "FeT", "Total iron", "Fer total",
])
def test_header_is_left_out(header):
    assert recognize(header) is None


# ── Quelle unité ? ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("header, canonical, cell, expected", [
    ("Au (ppb)", "Au", "250", 0.25),
    ("Au_ppb", "Au", "250", 0.25),
    ("Au (ng/g)", "Au", "250", 0.25),
    ("Sr (mg/kg)", "Sr", "320", 320),
    ("Cu (%)", "Cu", "0.5", 5000),
    ("TiO2 (ppm)", "TiO2", "9000", 0.9),
    ("Ti (wt%)", "Ti", "0.6", 6000),
    ("SiO2 (wt.%)", "SiO2", "49.2", 49.2),
])
def test_values_are_converted(tmp_path, header, canonical, cell, expected):
    df = read(tmp_path, f"Sample,{header},Rb\nA,{cell},10\n").canonical_df()
    assert df[canonical].iloc[0] == pytest.approx(expected)


def test_unit_written_in_the_cell_wins(tmp_path):
    df = read(tmp_path, "Sample,Au,Cu\nA,250 ppb,12 ppm\nB,1.5 ppm,0.5%\n").canonical_df()
    assert df["Au"].tolist() == pytest.approx([0.25, 1.5])
    assert df["Cu"].tolist() == pytest.approx([12, 5000])


def test_units_row_under_the_header(tmp_path):
    ds = read(tmp_path, "Sample,SiO2,Au,Sr\n,wt%,ppb,ppm\nA,49.2,250,320\nB,50.1,100,335\n")
    df = ds.canonical_df()
    assert len(df) == 2
    assert df["Au"].tolist() == pytest.approx([0.25, 0.1])
    assert {c.raw_name: c.unit for c in ds.columns}["Au"] == "ppb"


# ── Virgule décimale ou séparateur de milliers ? ──────────────────────────────

def test_three_decimals_after_a_comma(tmp_path):
    df = read(tmp_path, "Sample;SiO2;Lu;Sr\nA;49,2;0,440;1,234\nB;50,1;0,470;2,345\n").canonical_df()
    assert df["Lu"].tolist() == pytest.approx([0.44, 0.47])
    assert df["Sr"].tolist() == pytest.approx([1.234, 2.345])


def test_thousands_separator(tmp_path):
    df = read(tmp_path, 'Sample,SiO2,Ba,Sr\nA,49.2,"12,345.6","1,234"\nB,50.1,"1,020.0","2,345"\n').canonical_df()
    assert df["Ba"].tolist() == pytest.approx([12345.6, 1020])
    assert df["Sr"].tolist() == pytest.approx([1234, 2345])


def test_european_thousands_and_decimal(tmp_path):
    df = read(tmp_path, "Sample;SiO2;Ba\nA;49,2;1.234,5\n").canonical_df()
    assert df["Ba"].iloc[0] == pytest.approx(1234.5)


# ── Fer total ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("row, feo_total", [
    ({"FeOT": 10.0}, 10.0),
    ({"Fe2O3T": 10.0}, 8.998),
    ({"Fe2O3": 10.0}, 8.998),
    ({"FeO": 10.0}, 10.0),
    ({"Fe2O3": 2.0, "FeO": 8.0}, 8.0 + 2 * 0.8998),
    # le total mesuré l'emporte : ne pas compter le FeO deux fois
    ({"Fe2O3T": 10.0, "FeO": 6.0}, 8.998),
    ({"FeOT": 10.0, "Fe2O3": 2.0, "FeO": 8.2}, 10.0),
])
def test_total_iron(row, feo_total):
    from geochem.iron import total_fe2o3, total_feo
    df = pd.DataFrame([row])
    assert total_feo(df).iloc[0] == pytest.approx(feo_total)
    assert total_fe2o3(df).iloc[0] == pytest.approx(feo_total / 0.8998)


def test_sample_file_is_fully_recognized():
    ds = geochem.load("examples/sample_data.csv")
    assert ds.unknown == []


def test_old_excel_files_are_read(tmp_path):
    xlwt = pytest.importorskip("xlwt")
    book = xlwt.Workbook()
    sheet = book.add_sheet("Data")
    for i, row in enumerate([["Sample", "SiO2 (wt%)", "Chrome"], ["A", 50.5, 210], ["B", 61, 33]]):
        for j, value in enumerate(row):
            sheet.write(i, j, value)
    book.save(str(tmp_path / "ancien.xls"))
    df = geochem.load(tmp_path / "ancien.xls").canonical_df()
    assert df["SiO2"].tolist() == [50.5, 61]
    assert df["Cr"].tolist() == [210, 33]
