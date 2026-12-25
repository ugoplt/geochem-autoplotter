"""Ce qui entoure le code : langue des figures, paquet, numéro de version."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from matplotlib.text import Text

import geochem
from stress_test import ALL_DIAGRAMS, _load, gen_datasets

FRENCH = re.compile(r"[éèêàçùôî]|\b(par|fertiles|roches?|matrice|densité|nombre|histogrammes|acp|dendrogramme)\b", re.I)


@pytest.mark.parametrize("name", ALL_DIAGRAMS)
def test_figures_are_written_in_english(name):
    fn, kw = ALL_DIAGRAMS[name]
    if "zircon" in name:
        df = next(d for n, d, _ in gen_datasets() if n == "45_zircon")
    elif "apatite" in name:
        df = _load(next(d for n, d, _ in gen_datasets() if n == "48_apatite"), {"group": "Rock_type"})
    else:
        df = geochem.load("examples/sample_data.csv").canonical_df()
    if name == "pb_pb":               # pas de Pb dans l'exemple
        df = df.assign(**{"206Pb/204Pb": 18.5, "207Pb/204Pb": 15.6, "208Pb/204Pb": 38.5})
    if name in ("depth_profile", "strat_log"):
        df = df.assign(Depth=range(len(df)))
    if name in ("piper", "schoeller", "gibbs", "ionic_balance", "drinking_water"):
        df = geochem.load("examples/published/yucatan_groundwater.csv").canonical_df(keep=["Zone"]).rename(columns={"Zone": "Rock_type"})
    if name == "reference_materials":
        df = df.assign(Sample="NIST612")
    fig = fn(df, group_col="Rock_type", **kw)
    texts = {t.get_text() for t in fig.findobj(Text)}
    assert not [t for t in texts if FRENCH.search(t)]


def test_one_version_number():
    cff = re.search(r"^version: (\S+)$", open("CITATION.cff", encoding="utf-8").read(), re.M)[1]
    toml = re.search(r'^version = "(.+)"$', open("pyproject.toml", encoding="utf-8").read(), re.M)[1]
    assert cff == toml


def test_command_line_runs_as_a_module():
    run = subprocess.run([sys.executable, "-m", "geochem", "examples/sample_data.csv", "--summary"],
                         capture_output=True, text=True, encoding="utf-8",
                         env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert run.returncode == 0, run.stderr
    assert "SiO2" in run.stdout


def test_no_author_name_on_the_page():
    page = Path("web/index.html").read_text(encoding="utf-8")
    author = re.search(r"family-names: (\S+)", Path("CITATION.cff").read_text(encoding="utf-8")).group(1)
    assert author not in page
