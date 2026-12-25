"""Le site (web/) : ce que la page demande à Python, sans le navigateur."""
import csv
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import to_rgb

import geochem
from geochem.aliases import ALIASES
from geochem.catalog import DIAGRAMS, FILL_LABELS, SHAPE_LABELS
from geochem.diagrams.normalization import CHONDRITE_MCDONOUGH1995
from geochem.diagrams.standards import REE_STANDARDS, SPIDER_STANDARDS, STANDARDS
from geochem.markers import FILLS, SHAPES
from stress_test import _load, gen_datasets

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
import accueil                                                            # noqa: E402
from studio import EXAMPLES, OPTIONS, Studio, clean_settings, rocks as rock_patterns, symbols            # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def rocks():
    data = geochem.load(ROOT / "examples" / "sample_data.csv")
    return Studio(data, data.canonical_df(keep=data.unknown))


@pytest.fixture(scope="module")
def zircons():
    return Studio.example("zircons")


def table(text, name="t.csv"):
    return Studio.read(name, text.encode())


def drawn(studio, name, **settings):
    """The customized figure, instead of its file."""
    kept = []
    with patch("studio.plt.close", kept.append):
        studio.draw(name, {**studio.settings, **settings}, "png", 50)
    return kept[0]


# ── Ouverture d'un tableau ────────────────────────────────────────────────────

def test_every_shape_and_fill_has_a_french_name():
    assert set(SHAPE_LABELS.values()) == set(SHAPES) and set(FILL_LABELS.values()) == set(FILLS)


def test_the_page_gets_plain_json(rocks, zircons):
    for studio in (rocks, zircons):
        assert json.loads(json.dumps(studio.describe())) == studio.describe()


def test_the_example_opens_on_a_figure_it_can_draw(rocks, zircons):
    assert rocks.describe()["first"] == "TAS" and rocks.settings["group"] == "Rock_type"
    assert "oxydation" in zircons.describe()["first"] and zircons.settings["group"] == "Période"


def test_the_reading_is_reported():
    d = table("Analyte Symbol,SiO2,Na2O,K2O,Truc\nDetection Limit,0.01,0.01,0.01,\n"
              "R1,55.1,3.2,<0.01,a\nR2,61.3,3.5,2.1,b\n").describe()
    assert d["rows"] == 2 and any("Detection Limit" in n for n in d["notes"])
    assert [c["name"] for c in d["columns"]] == ["Sample", "SiO2", "Na2O", "K2O", None]


@pytest.mark.parametrize("name, text", [("t.csv", "nom,lieu\nx,y\n"), ("t.xlsx", "pas un classeur")])
def test_an_unreadable_file_is_explained(name, text):
    with pytest.raises(ValueError, match="^(Aucune colonne|Impossible)"):
        table(text, name)


@pytest.mark.parametrize("name, rows, group, families", [
    ("grand_canyon", 31, "Group", {"Majeurs", "Terres rares", "Multi-éléments", "Traces", "Isotopes"}),
    ("arizona", 526, "Rock_type", {"Majeurs", "Traces"}),
    ("oman", 66, "Rock_type", {"Majeurs", "Terres rares", "Traces"}),
])
def test_published_examples(name, rows, group, families):
    studio = Studio.example(name)
    d = studio.describe()
    assert d["rows"] == rows and d["settings"]["group"] == group and d["first"] == "TAS"
    assert families <= {x["family"] for x in d["diagrams"] if not x["why"]}
    assert all(x["why"] is None for x in d["diagrams"] if x["family"] in families)
    assert studio.why_not("Sr/Y vs (La/Yb)N", studio.settings) is None
    assert studio.draw("TAS", {}, "png", 50).startswith(b"\x89PNG")


def test_a_sample_without_a_name_does_not_stop_the_page():
    """The page reads strict JSON: a single NaN and the table never opened."""
    studio = table("Sample,Pluton,SiO2,Na2O,K2O\nA,X,50,2,1\n,X,55,3,1\nC,,60,3,-2\n")
    d = studio.describe({"impossible": True})
    json.dumps(d, allow_nan=False)
    assert d["samples"] == ["A", "C"] and d["cleaning"]["cells"] == 1
    figure = drawn(studio, "TAS", names=True)
    assert "nan" not in {t.get_text() for ax in figure.axes for t in ax.texts}


@pytest.mark.parametrize("name", ["grand_canyon", "arizona", "oman", "zircons", "taurus"])
def test_examples_are_strict_json(name):
    json.dumps(Studio.example(name).describe(), allow_nan=False)


def test_initial_ratios_on_the_site():
    canyon = Studio.example("grand_canyon")
    assert canyon.describe()["initial"] == {"value": None, "column": "Il manque Age", "given": [], "report": None}
    d = canyon.describe({"age": 1750})
    assert d["settings"]["age"] == 1750
    assert d["initial"]["report"] == {"done": 25, "total": 25, "low": 6}
    assert "1750 Ma" in drawn(canyon, "Sr-Nd", age=1750).axes[0].get_title()
    assert canyon.describe({"age": -3})["settings"]["age"] is None
    json.dumps(d, allow_nan=False)


def test_initial_ratios_with_the_ages_of_the_table():
    dated = table("Sample,Age (Ma),87Sr/86Sr,143Nd/144Nd,Rb,Sr,Sm,Nd\nA,100,0.71,0.5125,50,300,5,20\nB,,0.72,0.5126,60,300,5,20\n")
    d = dated.describe({"age_column": True, "age": 300})
    assert d["initial"]["column"] is None and d["initial"]["report"] == {"done": 1, "total": 2, "low": 0}
    assert "300" not in drawn(dated, "Sr-Nd", age_column=True, age=300).axes[0].get_title()
    without = table("Sample,87Sr/86Sr,143Nd/144Nd,Sr\nA,0.71,0.5125,300\nB,0.72,0.5126,300\n")
    d = without.describe({"age": 300, "age_column": True})
    assert d["initial"]["value"] == "Il manque Rb, Sm, Nd"
    assert d["settings"]["age"] is None and d["settings"]["age_column"] is False
    assert without.why_not("Sr-Nd", without.usable({"age": 300})) is None      # the measured figure stays
    already = table("Sample,(87Sr/86Sr)i,εNd(t)\nA,0.704,2\nB,0.705,3\n").describe()
    assert already["initial"]["given"] == ["87Sr/86Sr", "eNd"]


def test_an_age_that_reaches_no_sample_is_explained():
    rocks = table("Sample,Age,87Sr/86Sr,143Nd/144Nd,Rb,Sr,Sm,Nd\nA,100,0.71,0.5125,,300,5,20\nB,,0.72,0.5126,60,300,5,20\n")
    settings = rocks.usable({"age_column": True})
    assert "initiaux" in rocks.why_not("Sr-Nd", settings)
    assert rocks.why_not("Sr-Nd", rocks.usable({})) is None


def test_isochrons_on_the_site():
    micas = Studio.example("arizona_micas")
    d = micas.describe()
    assert d["settings"]["group"] == "Sample" and d["settings"]["iso_by_group"] is True
    assert d["first"] == "Isochrone Rb-Sr" and d["errors_given"] == {"Isochrone Rb-Sr": True}
    assert "TLAZ87: 45.3" in drawn(micas, "Isochrone Rb-Sr").axes[0].texts[0].get_text()
    assert "Sm" in micas.why_not("Isochrone Sm-Nd", micas.usable({}))
    canyon = Studio.example("grand_canyon")
    assert canyon.describe()["errors_given"] == {"Isochrone Rb-Sr": False, "Isochrone Sm-Nd": False}
    wide = drawn(canyon, "Isochrone Rb-Sr", iso_x=20).axes[0].texts[0].get_text()
    assert wide != drawn(canyon, "Isochrone Rb-Sr", iso_x=1).axes[0].texts[0].get_text()


def test_why_there_is_no_isochron():
    initial = table("Sample,87Rb/86Sr,(87Sr/86Sr)i\nA,1,0.705\nB,2,0.705\nC,3,0.705\n")
    assert "mesuré" in initial.why_not("Isochrone Rb-Sr", initial.usable({}))
    few = table("Sample,Unit,87Rb/86Sr,87Sr/86Sr\nA,X,1,0.705\nB,X,2,0.706\nC,Y,3,0.707\n")
    assert few.why_not("Isochrone Rb-Sr", few.usable({"group": "Unit"})) is None
    assert "3 analyses" in few.why_not("Isochrone Rb-Sr", few.usable({"group": "Unit", "iso_by_group": True}))
    hidden = table("Sample,Unit,87Rb/86Sr,87Sr/86Sr\nA,X,1,0.705\nB,X,2,0.706\nC,,3,0.707\n")
    assert "3 analyses" in hidden.why_not("Isochrone Rb-Sr", hidden.usable({"group": "Unit"}))


def test_a_group_column_colors_the_points_at_once():
    assert table("Sample,Group,SiO2,MgO\nA,X,50,5\nB,Y,60,3\n").settings["group"] == "Group"
    assert table("Sample,Année,SiO2,MgO\nA,X,50,5\nB,Y,60,3\n").settings["group"] is None


def test_every_example_is_credited():
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    credits = (ROOT / "examples" / "published" / "README.md").read_text(encoding="utf-8")
    dois = re.findall(r"https://doi.org/(10\.\S+)", credits)
    assert len(dois) == 7 and all(f"https://doi.org/{doi}" in page for doi in dois)
    assert set(accueil.SHOWN) == {
        "grand_canyon", "arizona", "oman", "arizona_micas", "zircons", "stockholm", "yucatan", "taurus"}
    for name in ("grand_canyon", "arizona", "oman", "arizona_micas", "zircons", "stockholm", "yucatan", "taurus"):
        assert name in (ROOT / "web" / "site.js").read_text(encoding="utf-8")


# ── Feuilles d'un classeur ────────────────────────────────────────────────────

@pytest.fixture
def workbook():
    out = io.BytesIO()
    with pd.ExcelWriter(out) as writer:
        for name, rows in {
            "Roches": {"Sample": ["A1", "A2"], "SiO2": [55.1, 61.3], "Na2O": [3.2, 3.5], "K2O": [1.1, 2.1]},
            "Olivine": {"Sample": ["o1", "o2", "o3"], "SiO2": [40.1, 40.3, 40.2], "MgO": [48, 47, 46]},
            "Plomb": {"Sample": ["z1"], "Pb": ["n.d."]},
        }.items():
            pd.DataFrame(rows).to_excel(writer, sheet_name=name, index=False)
    return Studio.read("t.xlsx", out.getvalue())


def test_the_sheet_can_be_changed(workbook):
    d = workbook.describe()
    assert d["sheet"] == "Roches" and d["sheets"] == ["Roches", "Olivine", "Plomb"] and d["first"] == "TAS"
    olivine = workbook.on_sheet("Olivine")
    assert olivine.describe()["rows"] == 3 and olivine.describe()["sheet"] == "Olivine"
    assert olivine.on_sheet("Roches").describe()["rows"] == 2


def test_a_sheet_without_any_diagram_is_refused(workbook):
    with pytest.raises(ValueError, match="Plomb.*aucun diagramme"):
        workbook.on_sheet("Plomb")


def test_a_csv_has_no_sheet_to_choose(rocks):
    assert rocks.describe()["sheets"] == []


# ── Liste des diagrammes ──────────────────────────────────────────────────────

def test_the_list_says_what_is_missing(zircons):
    missing = {d["name"]: d["why"] for d in zircons.describe()["diagrams"] if d["why"]}
    assert missing["TAS"] == "Il manque SiO2, Na2O, K2O"
    assert missing["Sr/Y vs Y"] == "Il manque Sr"
    assert missing["Th/Yb vs Nb/Yb (Pearce)"] == "Réservé aux roches totales"
    assert missing["AFM"] == "Il manque Na2O, K2O, MgO, fer total"
    assert not [w for w in missing.values() if "required" in w.lower()]


@pytest.mark.parametrize("name, payload, options", gen_datasets(), ids=lambda v: v if isinstance(v, str) else "")
def test_the_list_agrees_with_the_drawing(name, payload, options):
    """The list is made without drawing: it must not promise a figure that fails, nor hide one."""
    df = _load(payload, options)
    studio = Studio(geochem.RecognizedDataset(df=df), df)
    for diagram in DIAGRAMS:
        try:
            with patch("matplotlib.figure.Figure.savefig"):       # the slow part, tested elsewhere
                studio.draw(diagram, studio.settings)
            possible = True
        except ValueError:
            possible = False
        assert (studio.why_not(diagram, studio.settings) is None) == possible, diagram


# ── Réglages ──────────────────────────────────────────────────────────────────

def test_group_settings_reach_the_figure(rocks):
    fig = drawn(rocks, "TAS", groups={"Basalt": {"color": "#123456", "alpha": 0.5}}, fill="ring")
    basalt = next(c for c in fig.axes[0].collections if c.get_label() == "Basalt")
    assert plt.matplotlib.colors.to_hex(basalt.get_facecolor()[0]) == "#123456"


def test_default_colors_are_announced(rocks):
    groups = {g["name"]: g for g in rocks.describe()["groups"]}
    assert list(groups) == sorted(groups)
    assert groups["Andesite"]["color"] == "#000000" and groups["Basalt"]["shape"] == "s"


def test_palette_changes_the_default_colors(rocks):
    groups = rocks.groups({**rocks.settings, "palette": "Tol bright"})
    assert groups[0]["color"] == "#4477AA"


def test_a_title_belongs_to_one_diagram(rocks):
    titles = {"titles": {"TAS": "Mon titre"}}
    assert drawn(rocks, "TAS", **titles).axes[0].get_title() == "Mon titre"
    assert drawn(rocks, "AFM", **titles).axes[0].get_title() != "Mon titre"


def test_names_on_the_points(rocks):
    texts = lambda **s: [t.get_text() for t in drawn(rocks, "TAS", **s).axes[0].texts]
    assert "GE-01" not in texts()
    assert {"GE-01", "GE-08"} <= set(texts(names=True))
    some = texts(names=True, named=["GE-03"])
    assert "GE-03" in some and "GE-01" not in some


def test_a_crowd_is_not_named_all_at_once(zircons):
    name = zircons.describe()["first"]
    few, all_ = (len(drawn(zircons, name, names=on).axes[0].texts) for on in (False, True))
    assert few == all_


def test_elements_and_axes_of_the_statistics(rocks):
    fig = drawn(rocks, "Boîtes à moustaches", elements=["Sr", "Y"])
    assert sum(ax.get_visible() and bool(ax.get_title()) for ax in fig.axes) == 2
    ax = drawn(rocks, "Densité de points (2D)", density_x="Zr", density_y="Nb").axes[0]
    assert "Zr" in ax.get_xlabel() and "Nb" in ax.get_ylabel()


def test_cleaning_changes_the_list():
    text = "Sample,SiO2,Na2O,K2O\nA,55,-3,2\nB,60,3,2\nC,61,3,2\n"
    studio = table(text)
    cleaning = {**studio.settings, "impossible": True}
    assert studio.describe(cleaning)["cleaning"]["cells"] == 1
    assert studio.describe()["cleaning"] is None


def test_odd_values_are_named_in_french():
    text = "Sample,SiO2,Na2O,K2O,MgO\nA,55,-3,2,1\nB,60,3,2,1\nC,61,3,2,1\n"
    studio = table(text)
    cleaning = {**studio.settings, "impossible": True, "totals": True}
    flags = studio.describe(cleaning)["cleaning"]["flags"]
    assert ["A", 2, "Na2O", "-3.0", "valeur impossible"] in flags
    assert ["B", 3, "Total", "66.0", "total des oxydes hors de 95 à 105 %"] in flags


def test_a_file_that_is_not_a_workbook_is_said_in_french():
    with pytest.raises(ValueError, match="n'est pas un vrai classeur Excel"):
        table("pas un classeur", "t.xlsx")


def test_a_damaged_settings_file_keeps_what_is_valid(rocks):
    kept = clean_settings({"size": 90, "alpha": "beaucoup", "fill": "rayé", "palette": [], "inconnu": 1,
                           "groups": {"Basalt": {"color": "rouge", "shape": "s"}, "Dacite": 3},
                           "group": "absent", "titles": {"TAS": 4}, "elements": ["Sr", "Xx"]}, rocks.settings, rocks.df)
    assert kept == {**rocks.settings, "size": 90, "groups": {"Basalt": {"shape": "s"}}, "elements": ["Sr"]}
    assert clean_settings(["pas", "un", "dict"], rocks.settings, rocks.df) == rocks.settings


def test_the_figure_ignores_unusable_settings(rocks):
    assert rocks.draw("TAS", {"size": "x"}, "png", 30).startswith(b"\x89PNG")


# ── Fichiers ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("fmt, start", [("pdf", b"%PDF"), ("svg", b"<?xml"), ("eps", b"%!PS")])
def test_file_formats(rocks, fmt, start):
    assert rocks.draw("TAS", rocks.settings, fmt, 72).startswith(start)


def test_all_figures_in_one_zip(rocks):
    seen = []
    data = rocks.archive({**rocks.settings, "formats": ["png"], "dpi": 72}, lambda i, n: seen.append((i, n)))
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert len(names) == 38 == len(set(names)) and "Majeurs/TAS.png" in names
    assert all(n.isascii() for n in names) and seen[-1] == (38, 38)


def test_the_symbols_can_be_seen():
    assert symbols().startswith(b"\x89PNG")


def test_scipy_is_only_needed_by_the_dendrogram_and_the_isochrons(rocks):
    """The page loads scipy (the heaviest package) for these diagrams alone."""
    with patch.dict(sys.modules, {"scipy": None, "scipy.cluster.hierarchy": None}):
        for name in DIAGRAMS:
            if rocks.why_not(name, rocks.settings) is None and name != "Dendrogramme" and not name.startswith("Isochrone"):
                with patch("matplotlib.figure.Figure.savefig"):
                    rocks.draw(name, rocks.settings)


# ── Première page ─────────────────────────────────────────────────────────────

def test_the_first_page_shows_the_tables_as_they_are():
    """After a change in an example: python web/accueil.py"""
    assert (ROOT / "web/exemples.js").read_text(encoding="utf-8") == accueil.script()


@pytest.mark.parametrize("name", accueil.SHOWN)
def test_each_example_of_the_first_page(name):
    """Its figure can be drawn, and the columns in yellow are recognized."""
    example = Studio.example(name)
    assert example.why_not(accueil.SHOWN[name][1], example.settings) is None
    assert set(accueil.SHOWN[name][3]) <= {c["raw"] for c in example.describe()["columns"] if c["used"]}


# ── Mise en ligne ─────────────────────────────────────────────────────────────

@pytest.mark.skipif(sys.platform == "win32", reason="needs sh and tar")
def test_the_build_publishes_every_file_the_page_needs(tmp_path):
    command = json.loads((ROOT / "vercel.json").read_text())["buildCommand"]
    assert command == "sh web/build.sh public"            # Vercel refuses more than 256 characters
    subprocess.run(["sh", "web/build.sh", str(tmp_path)], cwd=ROOT, check=True)
    pages = "".join((tmp_path / f).read_text(encoding="utf-8")
                    for f in ("index.html", "site.css", "site.js", "exemples.js", "worker.js"))
    needed = set(re.findall(r"""["'(](?:\./)?([\w-]+\.(?:css|js|svg|png|woff2|tar\.gz))["')]""", pages))
    assert needed == {"site.css", "site.js", "exemples.js", "work.js", "worker.js", "logo.svg", "logo.png",
                      "archivo.woff2", "app.tar.gz"}
    assert needed | {"partage.png"} <= {f.name for f in tmp_path.iterdir()}      # the last one is asked by other sites
    assert {f.stem for f in (tmp_path / "vues").iterdir()} == set(accueil.SHOWN)


@pytest.mark.skipif(sys.platform == "win32", reason="needs sh and tar")
def test_the_published_python_runs_on_its_own(tmp_path):
    subprocess.run(["sh", "web/build.sh", str(tmp_path)], cwd=ROOT, check=True)
    subprocess.run(["tar", "xzf", "app.tar.gz"], cwd=tmp_path, check=True)
    code = ("import sys; sys.path.insert(0, 'web'); import studio;"
            "print([studio.Studio.example(e).describe()['first'] for e in ('grand_canyon', 'arizona', 'oman', 'zircons')], studio.ROOT)")
    run = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", code], cwd=tmp_path, capture_output=True,
                         text=True, encoding="utf-8")
    assert run.stdout.count("TAS") == 3 and str(tmp_path) in run.stdout, run.stderr


# ── What is under the mouse ─────────────────────────────────────────────────────

def pixels(png):
    return plt.imread(io.BytesIO(png))[..., :3]


@pytest.mark.parametrize("name", ["TAS", "AFM", "Pb-Pb", "Harker (oxydes vs SiO₂)", "Matrice de nuages",
                                  "Isochrone Rb-Sr"])
def test_each_sample_is_where_the_page_says(name):
    """The color of its group is under each announced place."""
    rocks = Studio.example("grand_canyon")
    settings = {**rocks.settings, "outline_width": 0, "legend_loc": "upper right"}
    png, places = rocks.show(name, settings, 110)
    picture, groups = pixels(png), {g["name"]: g["color"] for g in rocks.groups(settings)}
    height, width = picture.shape[:2]
    group_of = rocks.describe(settings)["group_of"]
    seen = [np.abs(picture[int(y * height), int(x * width)] - to_rgb(groups[group_of[row]])).max() < 0.02
            for x, y, row, *_ in places["points"]]
    assert len(seen) > 20 and np.mean(seen) > 0.75          # the others are under another point


def test_the_page_can_say_who_is_a_point(rocks):
    _, places = rocks.show("TAS", rocks.settings, 80)
    assert places["panels"] == [["SiO₂ (wt%)", "Na₂O + K₂O (wt%)"]]
    df = rocks.df
    assert rocks.describe()["names"] == list(df["Sample"].astype(str))
    for x, y, row, panel, vx, vy in places["points"]:
        assert vx == pytest.approx(df["SiO2"].iloc[row]) and 0 < x < 1 and 0 < y < 1 and panel == 0
    harker = rocks.show("Harker (oxydes vs SiO₂)", rocks.settings, 80)[1]["panels"]
    used = {p[3] for p in rocks.show("Harker (oxydes vs SiO₂)", rocks.settings, 80)[1]["points"]}
    assert {harker[i][0] for i in used} == {"SiO₂ (wt%)"}            # written under the last row only
    assert rocks.show("AFM", rocks.settings, 80)[1]["panels"] == [None]      # no axes to read there
    assert rocks.show("Violons", rocks.settings, 80)[1]["points"] == []


def test_the_curves_of_a_spider_can_be_pointed_at(rocks):
    places = rocks.show("Spectre, chondrite (McDonough & Sun)", rocks.settings, 80)[1]
    elements = places["panels"][0][2]
    assert elements[0] == "La"
    row, x, value = next((p[2], p[4], p[5]) for p in places["points"] if p[2] == 3 and p[4] == 0)
    assert value == pytest.approx(rocks.df["La"].iloc[3] / CHONDRITE_MCDONOUGH1995["La"], rel=1e-3)


def test_the_normalization_can_be_chosen(rocks):
    ree, spider = "Spectre, autre normalisation", "Spider, autre normalisation"
    for name, key, standard in [(ree, "norm_ree", "NASC_Gromet1984"), (spider, "norm_spider", "OIB_Sun1989")]:
        s = rocks.settings | {key: standard}
        assert rocks.why_not(name, s) is None
        places = rocks.show(name, s, 80)[1]
        row, value = next((p[2], p[5]) for p in places["points"] if p[4] == 0)
        first = places["panels"][0][2][0]
        assert value == pytest.approx(rocks.df[first].iloc[row] / STANDARDS[standard].values[first], rel=1e-3)
    assert rocks.why_not(ree, rocks.settings | {"norm_ree": "PAAS_McLennan1989"}) is None


def test_a_file_cannot_ask_for_an_unknown_normalization(rocks):
    s = clean_settings({"norm_ree": "MORB_Pearce1983", "norm_spider": "nothing"}, rocks.settings, rocks.df)
    assert (s["norm_ree"], s["norm_spider"]) == ("PAAS_McLennan1989", "CI_Palme2014")


def test_every_normalization_is_offered_with_its_source():
    for key, usable in [("norm_ree", REE_STANDARDS), ("norm_spider", SPIDER_STANDARDS)]:
        offered = OPTIONS["standards"][key]
        assert [k for _, sets in offered for k, *_ in sets] == usable
        assert all(len(s) == 3 and s[2] for _, sets in offered for s in sets)


def test_a_spider_says_when_the_chosen_set_misses_the_elements():
    given = table("Sample,La,Eu,Gd\nA,1,2,3\nB,2,3,4\n")
    name = "Spider, autre normalisation"
    assert given.why_not(name, given.settings) is None
    assert "éléments" in given.why_not(name, given.settings | {"norm_spider": "MORB_Pearce1983"})


FOUR = "Sample,SiO2,MgO\nA,-5,1\nB,50,5\nC,60,3\nD,55,4\n"


def shown_rows(studio, settings, name="Harker (oxydes vs SiO₂)"):
    return {p[2] for p in studio.show(name, settings, 80)[1]["points"]}


def test_the_places_give_the_rows_of_the_opened_table():
    dirty = table(FOUR)
    assert shown_rows(dirty, {}) == {0, 1, 2, 3}
    assert shown_rows(dirty, {"impossible": True, "drop": True}) == {1, 2, 3}
    assert shown_rows(dirty, {"impossible": True, "drop": True, "points": {"2": {"removed": True}}}) == {1, 3}


# ── One sample chosen on the figure ─────────────────────────────────────────────

def test_a_sample_is_found_back_in_its_file():
    studio = table("Essai 1\n\nSample,Unité,SiO2,MgO,Zr\nA,Dyke,50,5,<2\nMean,,55,4,3\nB,Sill,60,,7\n")
    about = studio.describe()
    assert about["names"] == ["A", "B"] and about["lines"] == [4, 6] and not about["across"]
    assert studio.sample(0) == [["Sample", "A", ""], ["Unité", "Dyke", ""], ["SiO2", "50", "wt%"],
                                ["MgO", "5", "wt%"], ["Zr", "<2", "ppm"]]
    assert ["MgO", "", "wt%"] not in studio.sample(1)                     # nothing to read there


@pytest.mark.parametrize("name", [*EXAMPLES, "zircons"])
def test_the_lines_of_the_examples_lead_to_the_sample(name):
    studio = Studio.example(name)
    about = studio.describe()
    assert len(about["lines"]) == len(studio.df) and None not in about["lines"]
    for row in (0, len(studio.df) // 2, len(studio.df) - 1):
        assert about["names"][row] in [value for _, value, _ in studio.sample(row)]
    folder = ROOT / "examples"
    path = (folder / "usgs_yukon_tanana" / "geochronology_SHRIMP-RG_yukonTananaUpland_kreiner.csv"
            if name == "zircons" else folder / "published" / EXAMPLES[name])
    with open(path, encoding="latin-1" if name == "zircons" else "utf-8-sig", newline="") as f:
        written = list(csv.reader(f))
    assert all(who in map(str.strip, written[line - 1]) for who, line in zip(about["names"], about["lines"]))


def test_one_point_changes_alone(rocks):
    red = {**rocks.settings, "points": {"0": {"color": "#ff0000", "shape": "s", "size": 150}}}
    places = rocks.show("TAS", red, 110)
    x, y = next(p[:2] for p in places[1]["points"] if p[2] == 0)
    picture = pixels(places[0])
    assert picture[int(y * len(picture)), int(x * len(picture[0]))] == pytest.approx([1, 0, 0], abs=0.02)
    assert shown_rows(rocks, red, "TAS") == shown_rows(rocks, {}, "TAS")


def written(studio, settings):
    with studio._figure("TAS", settings) as (fig, *_):
        return {t.get_text() for t in fig.axes[0].texts} & set(studio.df["Sample"])


def test_the_name_of_one_point(rocks):
    names = list(rocks.df["Sample"])
    assert written(rocks, {"points": {"1": {"label": True}}}) == {names[1]}
    assert written(rocks, {"names": True, "points": {"1": {"label": False}}}) == {*names} - {names[1]}


def test_a_removed_point_leaves_every_calculation(rocks):
    s = rocks.usable({"points": {"0": {"removed": True}, "2": {"color": "#ff0000"}}})
    assert list(rocks.table(s)[0]["Sample"]) == list(rocks.df["Sample"][1:])
    assert shown_rows(rocks, s, "TAS") == set(range(1, len(rocks.df)))
    # the others keep their own style, although their place in the table has moved
    config = rocks._config("TAS", *rocks.table(s)[::2], s)
    group = str(rocks.df[s["group"]].iloc[2])
    place, = config.point_styles[group]
    assert rocks.df[rocks.df[s["group"]] == group].drop(index=0, errors="ignore")["Sample"].iloc[place] \
        == rocks.df["Sample"].iloc[2]


def test_the_archive_says_what_was_removed(rocks):
    content = rocks.archive({"formats": ["svg"], "points": {"0": {"removed": True}}})
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        assert z.read("analyses_retirees.txt").decode() == f"{rocks.df['Sample'].iloc[0]} (ligne 2)"


def test_only_usable_choices_are_kept_for_a_point(rocks):
    given = {"0": {"color": "red", "size": 9000, "shape": "s"}, "99": {"size": 50}, "-1": {"size": 50},
             "x": {"size": 50}, "1": "s", "2": {"removed": "yes", "label": False}}
    assert rocks.usable({"points": given})["points"] == {"0": {"shape": "s"}, "2": {"label": False}}


def test_everything_removed_is_a_reason_and_not_a_crash(rocks):
    s = {"points": {str(i): {"removed": True} for i in range(len(rocks.df))}}
    about = rocks.describe(s)
    assert about["first"] is None and all(d["why"] for d in about["diagrams"])


def test_the_figure_of_the_page_is_the_downloaded_one(rocks):
    shown = pixels(rocks.show("TAS", rocks.settings, 80)[0])
    saved = pixels(rocks.draw("TAS", rocks.settings, "png", 80))
    assert np.abs(np.subtract(shown.shape, saved.shape)).max() <= 2


def test_samples_without_names_are_called_by_their_line():
    studio = table("SiO2;Na2O;K2O\n50;2;1\n\n60;3;2\n70;4;3\n")
    assert studio.describe()["names"] == ["2", "4", "5"]
    s = {"names": True, "points": {"0": {"removed": True}}}
    with studio._figure("TAS", s) as (fig, *_):
        assert {"4", "5"} <= {t.get_text() for t in fig.axes[0].texts}


# ── Columns read otherwise ──────────────────────────────────────────────────────

SPANISH = "Muestra,Tipo,SiO2,Sodio,Potasio,Zr\nA,x,50,2,1,9\nB,x,60,3,2,8\nC,y,70,4,3,7\nD,y,,,,\n"


def column(studio, raw):
    return next(c for c in studio.describe()["columns"] if c["raw"] == raw)


def test_the_errors_beside_a_ratio_are_said_to_be_read():
    studio = table("Sample,87Rb/86Sr,2SE,87Sr/86Sr,±1σ,ρ,Note\nA,1,0.01,0.710,0.0001,0.1,x\nB,2,0.02,0.715,0.0001,0.2,y\n")
    said = {c["raw"]: (c.get("beside"), c["used"]) for c in studio.describe()["columns"]}
    assert said == {"Sample": (None, True), "87Rb/86Sr": (None, True), "2SE": ("Incertitude de 87Rb/86Sr", True),
                    "87Sr/86Sr": (None, True), "±1σ": ("Incertitude de 87Sr/86Sr", True),
                    "ρ": ("Corrélation des incertitudes", True), "Note": (None, False)}


@pytest.mark.parametrize("content", [b"", b"\n \n"])
def test_an_empty_file_is_said_to_be_empty(content):
    with pytest.raises(ValueError, match="^Ce fichier est vide"):
        Studio.read("a.csv", content)


def test_a_group_that_starts_with_an_underscore_is_in_the_legend():
    """matplotlib leaves the names that start with "_" out of the legend."""
    studio = table("Sample,Group,SiO2,Na2O,K2O\nA,_a,50,3,1\nB,b,60,4,2\nC,_a,55,4,2\n")
    settings = {**studio.settings, "group": "Group", "names": True}
    with studio._figure("TAS", settings) as (fig, *_):
        ax = fig.axes[0]
        assert {"a", "b"} <= {t.get_text() for t in ax.get_legend().get_texts()}
        assert {"A", "B", "C"} <= {t.get_text() for t in ax.texts}


@pytest.mark.parametrize("fmt", ["pdf", "eps"])
def test_the_letters_stay_letters_for_the_journals(rocks, fmt):
    """Many journals refuse the "Type 3" fonts matplotlib writes by default, and Illustrator cuts them."""
    figure = rocks.draw("TAS", rocks.settings, fmt)
    assert not re.search(rb"/(Subtype|FontType) ?/?(Type)?3\b", figure)
    assert (b"/FontFile2" if fmt == "pdf" else b"/FontType 42") in figure


def test_the_page_can_correct_a_column():
    studio = table(SPANISH)
    assert studio.why_not("TAS", studio.settings) == "Il manque Na2O, K2O"
    assert column(studio, "Sodio") == {"raw": "Sodio", "name": None, "unit": "", "used": False,
                                       "changed": False, "examples": ["2", "3", "4"]}
    fixed, settings = studio.read_as({"Sodio": {"name": "Na2O"}, "Potasio": {"name": "K2O", "unit": "ppm"}}, {})
    assert fixed.why_not("TAS", settings) is None
    assert column(fixed, "Potasio") == {"raw": "Potasio", "name": "K2O", "unit": "ppm", "used": True,
                                        "changed": True, "examples": ["1", "2", "3"]}
    # a second correction starts again from the automatic reading
    again, _ = fixed.read_as({"Sodio": {"name": "Na2O"}}, {})
    assert column(again, "Potasio")["name"] is None and column(again, "Sodio")["name"] == "Na2O"


def test_the_settings_and_the_points_survive_a_correction():
    studio = table("Sample,Zircono,SiO2,MgO,CaO\nA,9,,,\nB,8,50,5,9\nC,7,60,3,8\nD,6,70,2,7\n")
    assert studio.describe()["names"] == ["B", "C", "D"]
    mine = {"title_size": 20, "points": {"1": {"color": "#ff0000"}}}
    fixed, settings = studio.read_as({"Zircono": {"name": "Zr"}}, mine)
    assert fixed.describe()["names"] == ["A", "B", "C", "D"]
    assert settings["title_size"] == 20 and settings["points"] == {"2": {"color": "#ff0000"}}


def test_a_table_that_nobody_recognizes_can_be_opened():
    studio = table("Uno;Dos;Tres\n50;2;1\n60;3;2\n70;4;3\n")
    about = studio.describe()
    assert about["first"] is None and not any(c["name"] for c in about["columns"])
    fixed, _ = studio.read_as({"Uno": {"name": "SiO2"}, "Dos": {"name": "Na2O"}, "Tres": {"name": "K2O"}}, {})
    assert fixed.describe()["first"] and fixed.describe()["names"] == ["2", "3", "4"]


def test_a_reading_without_any_diagram_is_refused():
    studio = table(SPANISH)
    with pytest.raises(ValueError, match="aucun diagramme"):
        studio.read_as({raw: {"name": None} for raw in ("SiO2", "Zr")}, {})


def test_every_example_can_be_corrected():
    for name in [*EXAMPLES, "zircons"]:
        studio = Studio.example(name)
        raw = next(c["raw"] for c in studio.describe()["columns"] if c["name"] not in (None, "Sample", "Age"))
        fixed, _ = studio.read_as({raw: {"name": None}}, studio.settings)
        assert column(fixed, raw)["name"] is None
        assert len(fixed.describe()["names"]) == len(studio.describe()["names"])
        assert fixed.settings["iso_by_group"] == studio.settings["iso_by_group"]


def test_the_archive_says_how_the_columns_were_read():
    fixed, _ = table(SPANISH).read_as({"Sodio": {"name": "Na2O"}, "Zr": {"name": None}}, {})
    with zipfile.ZipFile(io.BytesIO(fixed.archive({"formats": ["svg"]}))) as z:
        assert z.read("lecture_corrigee.txt").decode().splitlines() == [
            "« Sodio » : lue comme Na2O, en wt%", "« Zr » : pas lue"]


def test_the_page_offers_every_name_once():
    names = [code for _, choices in OPTIONS["names"] for _, code in choices]
    assert len(names) == len(set(names)) and set(names) == set(ALIASES)


def test_a_reloaded_page_finds_the_same_state():
    """What web/site.js does: open, correct the columns, then give back the settings."""
    text = "Sample,Zircono,SiO2,MgO,CaO\nA,9,,,\nB,8,50,5,9\nC,7,60,3,8\nD,6,70,2,7\n"
    studio, settings = table(text).read_as({"Zircono": {"name": "Zr"}}, {"title_size": 20})
    settings["points"] = {"2": {"color": "#ff0000"}}
    before = studio.describe(settings)
    changes = {c["raw"]: {"name": c["name"], "unit": c["unit"]} for c in before["columns"] if c["changed"]}
    again, _ = table(text).read_as(changes, {})
    assert again.describe(json.loads(json.dumps(before["settings"]))) == before


# ── Reference materials ──

MATERIALS_CSV = ("Sample,Rock_type,La,Ce,Nd,Sr,Yb\nNIST612_1,,39.6,42.2,39,86,43\nG1,Granite,30,60,25,300,2\n"
                 "NIST612_2,,36,38.4,35.5,78.4,39.2\nG2,Granite,33,66,27,310,2.2\nG3,Granite,35,70,30,320,2.1\n")
COMPARISON = "Matériaux de référence"


def test_the_reference_materials_of_a_table_are_told():
    lab = table(MATERIALS_CSV)
    told = lab.describe()["materials"]
    assert [(m["name"], m["count"]) for m in told] == [("NIST SRM 612", 2)]
    assert told[0]["sources"] == [["Jochum et al. (2011)", "10.1111/j.1751-908X.2011.00120.x"]]
    assert lab.why_not(COMPARISON, lab.settings) is None
    assert "matériau de référence" in table("Sample,La,Ce,Nd\nA,1,2,3\nB,2,3,4\n").why_not(COMPARISON, lab.settings)


def test_the_comparison_leads_back_to_the_rows():
    lab = table(MATERIALS_CSV)
    places = lab.show(COMPARISON, lab.settings | {"group": None}, 80)[1]
    assert {p[2] for p in places["points"]} == {0, 2}
    assert min(p[5] for p in places["points"]) == pytest.approx(1)


def test_the_materials_can_leave_the_other_figures():
    lab = table(MATERIALS_CSV)
    assert lab.settings["hide_materials"] is False                 # never without being asked
    s = lab.settings | {"hide_materials": True, "group": None}
    name = "Spectre, chondrite (Boynton)"
    assert {p[2] for p in lab.show(name, s, 80)[1]["points"]} == {1, 3, 4}
    assert {p[2] for p in lab.show(COMPARISON, s, 80)[1]["points"]} == {0, 2}
    assert lab.describe(s)["materials"][0]["count"] == 2
    assert next(d for d in lab.describe(s)["diagrams"] if d["name"] == COMPARISON)["why"] is None


def test_the_names_can_come_from_another_column():
    lab = table(MATERIALS_CSV.replace("Rock_type", "Note").replace(",,", ",BHVO-2G,"))
    assert [m["name"] for m in lab.describe()["materials"]] == ["NIST SRM 612"]
    assert [m["name"] for m in lab.describe(lab.settings | {"names_col": "Note"})["materials"]] == ["BHVO-2G"]


def test_the_archive_has_the_accuracy_table():
    lab = table(MATERIALS_CSV)
    s = lab.settings | {"hide_materials": True, "formats": ["png"], "dpi": 72}
    with zipfile.ZipFile(io.BytesIO(lab.archive(s))) as z:
        written = pd.read_csv(z.open("materiaux_de_reference.csv"), sep=";", decimal=",", encoding="utf-8-sig")
        assert "NIST612_1" in z.read("analyses_retirees.txt").decode()
    la = written[written["Élément"] == "La"].iloc[0]
    assert la["Matériau"] == "NIST SRM 612" and la["Analyses"] == 2
    assert la["Écart (%)"] == pytest.approx(5)
    assert lab.accuracy(s)[1][:3] == ["NIST SRM 612", "Sr", "2"]


def test_large_values_of_the_accuracy_table_are_written_in_full():
    lab = table("Sample,Mn,Ni,Fe\nR632_1,12,5,32200\nR632_2,12,5,32200\n")
    assert ["R632", "Fe", "2", "32200", "0", "3220", "900"] in lab.accuracy(lab.settings)


def test_the_accuracy_table_gives_percentages_to_one_decimal():
    lab = table(MATERIALS_CSV)
    for *_, spread, _, difference in lab.accuracy(lab.settings)[1:]:
        assert all(len(v.partition(",")[2]) <= 1 for v in (spread, difference)), (spread, difference)


# ── Coupes et carottes ────────────────────────────────────────────────────────

PROFILE = "Profil en profondeur"


@pytest.fixture(scope="module")
def cores():
    return Studio.example("stockholm")


def test_the_example_of_cores_opens_on_one_of_them(cores):
    info = cores.describe()
    assert info["first"] == PROFILE and len(info["groups"]) == 9 and info["rows"] == 201
    fig = drawn(cores, PROFILE)
    assert {"Skurusundet (St. 7)", "Pb", "Depth (cm)"} <= {t.get_text().replace("\n", " ") for t in fig.texts}


def test_every_core_can_be_drawn_together_and_clicked(cores):
    _, places = cores.show(PROFILE, {**cores.settings, "core": ""})
    assert {p[2] for p in places["points"]} == set(range(201))
    _, places = cores.show(PROFILE, cores.settings)
    rows = {p[2] for p in places["points"]}
    assert len(rows) == 25 and {cores.describe()["group_of"][r] for r in rows} == {"Skurusundet (St. 7)"}


def test_one_point_of_a_profile_has_its_own_color(cores):
    row = cores.describe()["group_of"].index("Skurusundet (St. 7)")
    fig = drawn(cores, PROFILE, points={str(row): {"color": "#ff00ff"}})
    points = [c for ax in fig.axes for c in ax.collections if c.get_gid() == "point"]
    assert points and all(to_rgb(c.get_facecolor()[0][:3]) == (1, 0, 1) for c in points)


def test_a_core_unknown_or_without_groups_is_ignored(cores):
    for change in ({"core": "Atlantis"}, {"group": None}):
        assert cores.why_not(PROFILE, cores.usable({**cores.settings, **change})) is None
        assert drawn(cores, PROFILE, **change)


def test_what_a_profile_lacks_is_said(rocks):
    assert "Profondeur" in rocks.why_not(PROFILE, rocks.settings)
    flat = table("Depth,Pb\n1,2\n1,3\n1,4\n")
    assert "2 profondeurs" in flat.why_not(PROFILE, flat.settings)


def test_minerals_along_a_section():
    clays = table("Côte (m);Membre;Illite (%);Smectite (%)\n0,1;A;5,5;80\n0,5;A;7,5;85\n1;B;9;82\n2;B;4;90\n")
    info = clays.describe()
    assert info["columns_of_profile"] == ["Illite (%)", "Smectite (%)"] and info["first"] == PROFILE
    assert info["level_range"] == [0.1, 2] and info["level_unit"] == "m"
    fig = drawn(clays, PROFILE, columns=["Smectite (%)"], group="Membre", marks="0,5-1 : F")
    written = {t.get_text() for t in fig.texts}
    assert {"Smectite", "A", "B"} <= written and "Illite" not in written


@pytest.mark.parametrize("name", ["TAS", "Harker (oxydes vs SiO₂)", "AFM", "Spider, manteau primitif", "Matrice de corrélation"])
def test_the_titles_go_in_a_band_on_demand(rocks, name):
    bands = lambda fig: [a for a in fig.findobj(plt.Rectangle) if a.get_gid() == "band"]
    assert not bands(drawn(rocks, name))
    assert bands(drawn(rocks, name, look="band", band_color="#aabbcc"))


# ── Environnement ─────────────────────────────────────────────────────────────

POLLUTION = ["Facteur d'enrichissement", "Géoaccumulation (Igeo)", "Contamination (CF, PLI)"]
WATER = ["Piper", "Schoeller", "Gibbs", "Balance ionique"]


@pytest.fixture(scope="module")
def waters():
    return Studio.example("yucatan")


def test_the_waters_open_on_piper(waters):
    info = waters.describe()
    assert info["first"] == "Piper" and info["settings"]["group"] == "Zone" and info["rows"] == 359
    why = {d["name"]: d["why"] for d in info["diagrams"]}
    assert not any(why[name] for name in WATER) and all("sols" in why[name] for name in [*POLLUTION, "Seuils écologiques (TEC, PEC)"])
    for name in WATER:
        assert waters.draw(name, waters.settings)[:4] == b"\x89PNG"


def test_a_water_is_clicked_in_piper(waters):
    _, places = waters.show("Piper", waters.settings)
    assert {p[2] for p in places["points"]} == set(range(359)) and len(places["points"]) == 3 * 359


def test_the_pollution_of_cores(cores):
    for name in POLLUTION:
        for change in ({}, {"background": "deepest"}, {"metals": ["Pb", "Zn"]}, {"reference": "Fe"}, {"look": "simple"}):
            settings = cores.usable({**cores.settings, **change})
            assert cores.why_not(name, settings) is None
            _, places = cores.show(name, settings)
            assert {p[2] for p in places["points"]} == set(range(201))
    info = cores.describe()
    assert info["references"] == ["Al", "Fe"] and "Pb" in info["metals"] and info["levels"]
    assert "ions" not in str(info["diagrams"]) and "HCO3" in cores.why_not("Piper", cores.settings)


@pytest.mark.parametrize("table, settings, expected", [
    ("Sample,Pb,Zn\nA,12,50\nB,30,80\n", {}, "taille des grains"),
    ("Sample,Pb,Al\nA,12,7.5\nB,30,8.1\n", {}, "unité"),
    ("Sample,Pb (ppm),Al (wt%)\nA,12,7.5\nB,30,8.1\n", {"background": "deepest"}, "profondeur"),
    ("Sample,SiO2,Al2O3\nA,52,15\nB,60,16\n", {}, "métal"),
    ("Sample,Pb (ppm),Al (wt%)\nA,12,7.5\nB,30,8.1\n", {"reference": "Fe"}, "Fe"),
    ("Sample,Pb (ppm),Al (wt%)\nA,0,7.5\nB,0,8.1\n", {}, "métal")])
def test_why_no_enrichment(table, settings, expected):
    studio = Studio.read("t.csv", table.encode())
    settings = studio.usable({**studio.settings, **settings})
    assert expected in studio.why_not(POLLUTION[0], settings)
    with pytest.raises(ValueError):
        studio.draw(POLLUTION[0], settings)


def test_piper_with_an_empty_ion():
    studio = Studio.read("t.csv", b"Sample,Ca (mg/L),Mg (mg/L),Na (mg/L),HCO3 (mg/L),SO4 (mg/L),Cl (mg/L)\nA,40,5,9,120,,8\nB,50,6,3,130,,4\n")
    assert "SO4" in studio.why_not("Piper", studio.settings) and studio.why_not("Gibbs", studio.settings) is None


SEUILS = "Seuils écologiques (TEC, PEC)"


def test_the_ecological_limits_of_cores(cores):
    for change in ({}, {"metals": ["Pb", "Zn"]}, {"look": "band"}):
        settings = cores.usable({**cores.settings, **change})
        assert cores.why_not(SEUILS, settings) is None
        _, places = cores.show(SEUILS, settings)
        assert {p[2] for p in places["points"]} == set(range(201))
    assert cores.describe()["limited"] == ["Ni", "Cu", "Zn", "As", "Cd", "Pb"]


@pytest.mark.parametrize("table, settings, expected", [
    ("Sample,Pb (µg/L),Zn (µg/L)\nA,12,50\nB,30,80\n", {}, "sols"),
    ("Sample,Tl (ppm),U (ppm)\nA,1,2\nB,3,4\n", {}, "As"),
    ("Sample,Pb (ppm),Tl (ppm)\nA,12,1\nB,30,2\n", {"metals": ["Tl"]}, "As")])
def test_why_no_ecological_limits(table, settings, expected):
    studio = Studio.read("t.csv", table.encode())
    settings = studio.usable({**studio.settings, **settings})
    assert expected in studio.why_not(SEUILS, settings)
    with pytest.raises(ValueError):
        studio.draw(SEUILS, settings)


POTABLE = "Eau potable (UE, OMS)"


def test_waters_against_the_drinking_limits(waters):
    for guideline in ("EU_2020", "WHO_2026"):
        settings = waters.usable({**waters.settings, "guideline": guideline})
        assert settings["guideline"] == guideline and waters.why_not(POTABLE, settings) is None
        _, places = waters.show(POTABLE, settings)
        assert {p[2] for p in places["points"]} <= set(range(359)) and len(places["points"]) > 300


def test_a_water_with_traces_only():
    studio = Studio.read("t.csv", "Sample,Pb (µg/L),As (µg/L)\nA,12,3\nB,4,18\n".encode())
    assert studio.why_not(POTABLE, studio.settings) is None and "sols" in studio.why_not(POLLUTION[2], studio.settings)
    assert studio.draw(POTABLE, studio.settings)[:4] == b"\x89PNG"


@pytest.mark.parametrize("table, expected", [
    ("Sample,Pb (ppm),As (ppm)\nA,12,3\nB,4,18\n", "eau"), ("Sample,Ca (mg/L),Mg (mg/L)\nA,12,3\nB,4,18\n", "NO3"),
    ("Sample,Pb (µg/L)\nA,0\nB,0\n", "NO3")])
def test_why_no_drinking_limits(table, expected):
    studio = Studio.read("t.csv", table.encode())
    assert expected in studio.why_not(POTABLE, studio.settings)
    with pytest.raises(ValueError):
        studio.draw(POTABLE, studio.settings)


# ── Apatites ──────────────────────────────────────────────────────────────────

TRACES_OF_DP3 = "Mg (ppm),Mn (ppm),Sr (ppm),Y (ppm),Ce (ppm),Eu (ppm),Yb (ppm),Pb (ppm),Th (ppm),U (ppm),Zr (ppm)"


def test_the_apatites_open_on_the_type_of_deposit():
    studio = Studio.example("taurus")
    about = studio.describe()
    assert about["first"] == "Apatite : type de gisement" and studio.settings["group"] == "Description"
    why = {d["name"]: d["why"] for d in about["diagrams"]}
    assert why["Apatite : roche ou gisement"] is None
    assert "Mg" in why["Apatite : porphyres et skarns"] and "F, Cl" in why["Apatite : F, Cl, OH"]
    assert why["Sr/Y vs Y"] is None and "roches totales" in why["Sr/Y vs (La/Yb)N"]


def test_rocks_get_no_apatite_diagram(rocks):
    assert all(rocks.why_not(name, rocks.settings) for name in DIAGRAMS if name.startswith("Apatite"))


@pytest.mark.parametrize("name, text", [
    ("traces", f"Sample,{TRACES_OF_DP3}\na,117,97,515,802,5100,18.6,48,0.7,290,13,0.9\nb,117,97,515,802,5100,18.6,48,,290,13,0.9\n"),
    ("jamais au complet", f"Sample,{TRACES_OF_DP3}\na,,97,515,802,5100,18.6,48,0.7,290,13,0.9\nb,117,97,515,802,5100,18.6,48,,290,13,0.9\n"),
    ("roche", f"Sample,{TRACES_OF_DP3}\na,117,97,515,20,51,1.6,2,7,2,1,200\n"),
    ("oxydes", "Sample,P2O5 (wt%),CaO (wt%),MgO (wt%),MnO (wt%),F (wt%),Cl (wt%)\na,41,54,0.1,0.1,2.1,0.5\nb,41,54,0.1,0.1,3.9,0.5\n"),
    ("mauvaise unité", "Sample,P2O5 (wt%),CaO (wt%),F (ppm),Cl (ppm)\na,41,54,2.1,0.5\n"),
    ("F et Cl séparés", "Sample,P2O5 (wt%),CaO (wt%),F (wt%),Cl (wt%)\na,41,54,2.1,\nb,41,54,,0.5\n"),
])
def test_the_list_agrees_with_the_figures_for_apatites(name, text):
    studio = table(text)
    for diagram in (d for d in DIAGRAMS if d.startswith("Apatite")):
        why = studio.why_not(diagram, studio.settings)
        try:
            studio.draw(diagram, {}, "png", 40)
        except ValueError:
            assert why, diagram
        else:
            assert why is None, diagram


def test_an_apatite_point_gives_its_scores():
    studio = Studio.example("taurus")
    _, places = studio.show("Apatite : type de gisement", {}, 60)
    assert len(places["points"]) > 400


def test_apatites_of_the_microprobe_do_not_open_on_the_tas():
    studio = table("Sample,P2O5 (wt%),CaO (wt%),SiO2 (wt%),Na2O (wt%),K2O (wt%),F (wt%),Cl (wt%)\n"
                   "a,41,54,0.2,0.1,0.01,2.1,0.5\nb,41,54,0.3,0.1,0.02,2.9,0.5\n")
    assert studio.describe()["first"] == "Apatite : F, Cl, OH"


# ── Log stratigraphique ───────────────────────────────────────────────────────

LOG = "Log stratigraphique"
SECTION = ("Sample,Unit,Profondeur (m),Hg (ppb),TOC (%),d13C bulk (‰),d13C n-C27 (‰)\n"
           + "".join(f"S{i},{'haut' if i < 6 else 'bas'},{10 + i / 2},{20 + i},{0.5 + i % 3},{-26 - i % 4},{-30 + i % 5}\n" for i in range(12)))


def test_the_log_takes_what_is_typed():
    studio = table(SECTION)
    typed = {"curves": "d13C bulk + d13C n-C27\nHg/TOC\nNb", "beds": "10 - 12 : sable\n12 - 16 : argile", "layers": "Étage\n10 - 16 : Yprésien",
             "marks": "11 - 12 : F\nHg/TOC | 13 : I"}
    figure = drawn(studio, LOG, **typed)
    words = {t.get_text() for t in figure.findobj(plt.Text)}
    assert {"Étage", "Yprésien", "Sand", "Clay", "F", "I", "Hg/TOC (ppb/%)", "Depth (m)"} <= words
    _, places = studio.show(LOG, typed, 60)
    assert places["ignored"] == ["Nb"] and len(places["points"]) == 36
    x, y, row, panel, value, level = places["points"][0]
    assert level == pytest.approx(10 + row / 2)


def test_the_log_needs_a_level(rocks):
    assert "Profondeur" in rocks.why_not(LOG, rocks.settings)
    assert table(SECTION).why_not(LOG, table(SECTION).settings) is None


def test_the_texts_of_the_log_stay_short():
    studio = table(SECTION)
    assert studio.describe({"curves": "x" * 9000, "beds": 3})["settings"]["curves"] == ""


def test_every_setting_of_the_log_changes_the_figure():
    studio = table(SECTION)
    typed = {"ages": "10 - 13 : Turonien\n13 - 16 : Cénomanien", "facies": "10 - 11 : prodelta, terriers\n11 - 16 : barre de méandre", "curves": "d13C bulk + d13C n-C27\nHg", "beds": "10 - 12 : sable, coquilles\n12 - 16 : argile", "layers": "Stage\n10 - 16 : One",
             "marks": "11 - 12 : F\nHg | 13 : I", "group": None}

    def picture(**more):
        return studio.draw(LOG, {**studio.settings, **typed, **more}, "png", 50)

    usual = picture()
    assert usual == picture()
    for change in ({"font_size": 14}, {"label_size": 7}, {"legend_size": 14}, {"tick_size": 14}, {"look": "band"}, {"names": True},
                   {"log_key": "coquilles : Unio shells"}, {"log_key_place": "right"}, {"log_window": "11 - 13"}, {"log_scale": "Level"},
                   {"log_step": 2}, {"log_height": 10}, {"log_curve_width": 6}, {"log_bed_width": 4}, {"log_layer_width": 2},
                   {"log_band": "#00FF00"}, {"log_accent": "#0000FF"}, {"log_line": 4}, {"facies": ""},
                   {"log_facies_text": "code"}, {"log_columns": ["period"]}, {"log_columns": ["facies", "beds"]}, {"log_columns": []}, {"log_facies_width": 3}, {"log_picto_size": 2}, {"log_language": "fr"}, {"ages": ""}):
        assert picture(**change) != usual, change


def test_the_page_knows_when_the_groups_color_the_log():
    studio = table(SECTION)
    assert studio.show(LOG, {"group": None}, 50)[1]["own_colors"] is True
    both = table(SECTION + SECTION.split("\n", 1)[1].replace("haut", "x").replace("bas", "x"))
    assert both.show(LOG, {"group": "Unit"}, 50)[1]["own_colors"] is False


def test_the_page_is_told_what_was_not_understood_in_the_facies():
    studio = table(SECTION)
    assert studio.show(LOG, {"facies": "10 - 12 : prodelta, blabla"}, 50)[1]["unread"] == ["blabla"]


def test_the_page_is_told_which_ages_are_not_in_the_chart():
    studio = table(SECTION)
    assert studio.show(LOG, {"ages": "10 - 12 : Cénomanein"}, 50)[1]["not_ages"] == ["Cénomanein"]


def test_the_columns_of_the_log_are_checked():
    studio = table(SECTION)
    assert studio.describe({})["settings"]["log_columns"] is None
    assert studio.describe({"log_columns": ["age", "beds"]})["settings"]["log_columns"] == ["age", "beds"]
    for wrong in (["stage"], "age", [1], {"age": 1}):
        assert studio.describe({"log_columns": wrong})["settings"]["log_columns"] is None


def test_a_click_on_the_log_finds_its_column_and_its_level():
    studio = table(SECTION)
    typed = {"beds": "10 - 12 : sable", "facies": "10 - 12 : prodelta, terriers", "ages": "10 - 14 : Cénomanien",
             "layers": "Formation\n10 - 12 : A\nUnité\n10 - 12 : B"}
    log = studio.show(LOG, typed, 60)[1]["log"]
    kinds = [kind for kind, *_ in log["zones"]]
    assert kinds == ["ages"] * 3 + ["layers:0", "layers:1", "facies", "facies", "scale", "beds", "pictos", "curves"]
    edges = [x for _, *ends in log["zones"] for x in ends]
    assert edges == sorted(edges) and 0 <= edges[0] and edges[-1] <= 1
    # a sample is at the level that its place gives
    places = studio.show(LOG, typed, 60)[1]
    (first, last), top, bottom = log["limits"], log["top"], log["bottom"]
    assert first < last and log["ends"][0] == 10
    for _, y, _, _, _, level in places["points"]:
        assert first + (last - first) * (y - top) / (bottom - top) == pytest.approx(level, abs=0.01 * (last - first))
    assert studio.show("Profil en profondeur", studio.settings, 60)[1]["log"] is None


def test_the_log_tells_the_curves_it_chose():
    studio = table(SECTION)
    chosen = studio.show(LOG, {}, 60)[1]["log"]["curves"]
    assert chosen.split("\n")[0]
    drawn = studio.show(LOG, {}, 60)[0]
    assert studio.show(LOG, {"curves": chosen}, 60)[0] == drawn          # typed, they give the same figure
    assert studio.show(LOG, {"curves": "Hg : 50"}, 60)[1]["log"]["curves"] == "Hg : 50"


def test_the_patterns_of_the_rocks_are_drawn_for_the_list():
    from PIL import Image
    count = len(OPTIONS["facies"]["rocks"])
    picture = Image.open(io.BytesIO(rock_patterns()))
    assert picture.height == count * picture.width * 24 // 40
