"""Colorer par n'importe quelle colonne du tableur, sous son nom d'origine."""
import subprocess
import sys

import pandas as pd
import pytest

import geochem
from geochem import quality


@pytest.fixture
def table(tmp_path):
    path = tmp_path / "massif.csv"
    df = pd.read_csv("examples/sample_data.csv")
    df["Pluton"] = ["Nord", "Sud"] * (len(df) // 2) + ["Nord"] * (len(df) % 2)
    df["Campagne"] = 2024
    df.to_csv(path, index=False)
    return path


def test_original_column_name_is_accepted(table):
    ds = geochem.load(table)
    assert ds.resolve_group("Lithologie") == "Rock_type"
    assert ds.resolve_group("Rock_type") == "Rock_type"
    assert ds.resolve_group(None) is None


def test_unknown_group_column_is_an_error_that_lists_the_columns(table):
    with pytest.raises(ValueError, match="Massif.*Lithologie.*Pluton"):
        geochem.load(table).resolve_group("Massif")


def test_any_column_can_be_kept_for_grouping(table):
    ds = geochem.load(table)
    assert "Pluton" not in ds.canonical_df()
    df = ds.canonical_df(keep=["Pluton", "Campagne"])
    assert df["Pluton"].tolist()[:2] == ["Nord", "Sud"]
    # une étiquette, même chiffrée, n'est pas une teneur
    assert not pd.api.types.is_numeric_dtype(df["Campagne"])
    clean, _ = quality.clean(df, outlier_method="mad")
    assert "Pluton" in clean


def test_kept_column_stays_aligned_when_blank_rows_go(tmp_path):
    path = tmp_path / "trous.csv"
    path.write_text("Sample,SiO2,MgO,K2O,Pluton\nA,50,7,1,Nord\nB,,,,Sud\nC,60,3,2,Est\n")
    df = geochem.load(path).canonical_df(keep=["Pluton"])
    assert df[["Sample", "Pluton"]].values.tolist() == [["A", "Nord"], ["C", "Est"]]


def test_auto_plot_colors_by_the_original_name(table, tmp_path, monkeypatch):
    from geochem.diagrams import auto
    seen = {}
    monkeypatch.setattr(auto, "save_figure", lambda fig, path, formats: seen.update(
        {path.rsplit("/", 1)[-1]: [t.get_text() for t in fig.axes[0].get_legend().get_texts()]
         if fig.axes[0].get_legend() else []}))
    auto.auto_plot_all(geochem.load(table), output_dir=tmp_path, group_col="Pluton")
    assert seen["zr_nb"] == ["Nord", "Sud"]


def cli(*args):
    return subprocess.run([sys.executable, "main.py", *map(str, args)],
                          capture_output=True, text=True)


def test_command_line_reports_mistakes_in_one_line(table):
    for args, word in [((table, "--group", "Massif"), "Massif"),
                       (("absent.csv",), "absent.csv")]:
        done = cli(*args)
        assert done.returncode == 2
        assert word in done.stderr and "Traceback" not in done.stderr
