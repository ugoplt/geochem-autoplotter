"""Geological ages of the log: the names and the colors of the international chart."""
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import to_hex, to_rgb
from matplotlib.patches import Rectangle

from geochem.diagrams import strat_log
from geochem.diagrams.ages import RANKS, UNITS, age_columns, chart, match_age, read_ages


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


@pytest.fixture
def core():
    depth = np.arange(10, 20.5, 0.5)
    return pd.DataFrame({"Depth": depth, "Zr": 100 + 50 * np.sin(depth)})


def words(fig):
    return {t.get_text().replace("\n", " ") for t in fig.findobj(plt.Text) if t.get_text()}


def fills(fig):
    return {to_hex(p.get_facecolor()).upper() for p in fig.findobj(Rectangle)}


# ── The chart ──

def test_the_chart_is_whole():
    assert len(UNITS) == 178
    assert all(re.fullmatch("#[0-9A-F]{6}", u.color) and u.rank in RANKS for u in UNITS.values())
    assert all(u.parent in UNITS for u in UNITS.values() if u.parent)
    assert sum(u.rank == "period" for u in UNITS.values()) == 22


@pytest.mark.parametrize("name, color", [("Cretaceous", "#7FC64E"), ("Jurassic", "#34B2C9"), ("Triassic", "#812B92"), ("Cenomanian", "#B3DE53"),
                                         ("Paleocene", "#FDA75F"), ("Devonian", "#CB8C37")])
def test_the_colors_are_those_of_the_chart(name, color):
    assert UNITS[name].color == color


@pytest.mark.parametrize("unit", UNITS.values(), ids=lambda u: u.name)
def test_every_unit_is_read_by_its_two_names(unit):
    assert match_age(unit.name) == match_age(unit.french.upper()) == (unit, True)


@pytest.mark.parametrize("typed, name", [("cenomanien", "Cenomanian"), ("Late Cretaceous", "Upper Cretaceous"), ("Early Jurassic", "Lower Jurassic"),
                                         ("Palaeogene", "Paleogene"), ("Archaean", "Archean"), ("Cénomanien ?", "Cenomanian"), ("Koungourien", "Kungurian"),
                                         ("Maestrichtien", "Maastrichtian"), ("Mid Triassic", "Middle Triassic"), ("Cambrian Stage 2", "Cambrian Stage 2")])
def test_usual_spellings_are_read(typed, name):
    assert match_age(typed)[0].name == name


@pytest.mark.parametrize("typed", ["", "?", "Upper", "supérieur", "Stage 2", "Étage 2", "Formation A", "Wenlock Formation", "Cenomanian marls"])
def test_other_names_are_not_ages(typed):
    assert match_age(typed) == (None, False)


def test_a_part_of_a_unit_keeps_its_color():
    assert match_age("Cénomanien supérieur") == match_age("Upper Cenomanian") == (UNITS["Cenomanian"], False)


# ── The columns ──

def cells(text, ranks=None, **kw):
    return {rank: [c[:3] for c in found] for rank, found in age_columns(read_ages(text), ranks, **kw)}


def test_a_stage_brings_its_series_and_its_system():
    assert cells("10 - 12 : Turonien\n12 - 15 : Cénomanien\n15 - 20 : Albien") == {
        "period": [(10, 20, "Cretaceous")], "epoch": [(10, 15, "Upper Cretaceous"), (15, 20, "Lower Cretaceous")],
        "age": [(10, 12, "Turonian"), (12, 15, "Cenomanian"), (15, 20, "Albian")]}


def test_only_the_ranks_asked_are_shown():
    for ranks in (["period"], ["epoch"], ["age"], ["period", "age"], ["era", "period", "epoch", "age"], []):
        assert list(cells("10 - 12 : Turonien", ranks)) == ranks
    assert cells("10 - 12 : Turonien\n12 - 15 : Albien", ["period"]) == {"period": [(10, 15, "Cretaceous")]}
    assert cells("10 - 12 : Crétacé", ["age"]) == {}


def test_without_a_choice_what_is_typed_is_always_shown():
    assert list(cells("10 - 12 : Mésozoïque")) == ["era"]
    assert list(cells("10 - 12 : Précambrien\n12 - 13 : Turonien")) == ["eon", "period", "epoch", "age"]


def test_what_is_typed_comes_before_what_is_deduced():
    found = cells("0 - 50 : Crétacé\n10 - 20 : Cénomanien\n60 - 70 : Tithonien")
    assert found["period"] == [(0, 50, "Cretaceous"), (60, 70, "Jurassic")]
    assert cells("0 - 15 : Crétacé\n10 - 20 : Cénomanien")["period"] == [(0, 20, "Cretaceous")]
    assert cells("0 - 15 : Jurassique\n10 - 20 : Cénomanien")["period"] == [(0, 15, "Jurassic"), (15, 20, "Cretaceous")]


def test_a_part_of_a_unit_is_written_as_typed():
    assert cells("1 - 2 : Cénomanien supérieur ?")["age"] == [(1, 2, "Cénomanien supérieur ?")]
    assert cells("1 - 2 : Cénomanien terminal")["age"] == [(1, 2, "Cénomanien terminal")]
    assert cells("1 - 2 : Éocène supérieur") == {"period": [(1, 2, "Paleogene")], "epoch": [(1, 2, "Eocene")], "age": [(1, 2, "Upper Eocene")]}


def test_a_name_of_ones_own_stands_among_the_stages():
    assert cells("1 - 2 : Cuisien") == {"age": [(1, 2, "Cuisien")]}


# ── The figure ──

TYPED = "10 - 13 : Turonien\n13 - 17 : Cénomanien\n17 - 20 : Albien"


def test_names_and_colors_are_drawn(core):
    fig = strat_log(core, ages=TYPED)
    assert {"System", "Series", "Stage", "Cretaceous", "Upper Cretaceous", "Lower Cretaceous", "Turonian", "Cenomanian", "Albian"} <= words(fig)
    assert {UNITS[n].color for n in ("Cretaceous", "Upper Cretaceous", "Lower Cretaceous", "Turonian", "Cenomanian", "Albian")} <= fills(fig)


def test_the_ages_can_be_in_french(core):
    assert {"Système", "Série", "Étage", "Crétacé", "Crétacé supérieur", "Cénomanien"} <= words(strat_log(core, ages=TYPED, language="fr"))


def test_a_part_of_a_unit_follows_the_language(core):
    assert "Upper Albian" in words(strat_log(core, ages="10 - 20 : Albien supérieur"))
    assert "Albien supérieur" in words(strat_log(core, ages="10 - 20 : Late Albian", language="fr"))


def test_a_color_of_ones_own_wins(core):
    fig = strat_log(core, ages="10 - 13 : Turonien #112233\n13 - 20 : Cénomanien", key="cénomanien : Ceno. #445566")
    assert {"#112233", "#445566"} <= fills(fig) and UNITS["Turonian"].color not in fills(fig) and "Ceno." in words(fig)


def test_an_age_too_thin_for_its_name_is_in_the_key(core):
    typed = "10 - 10.1 : Coniacien\n10.1 - 20 : Turonien"
    assert "Coniacian" in words(strat_log(core, ages=typed))
    found = [t for t in strat_log(core, ages=typed).findobj(plt.Text) if t.get_text() == "Coniacian"]
    assert len(found) == 1 and found[0].axes is not None
    assert not [t for t in strat_log(core, ages=TYPED).findobj(plt.Text) if t.get_text() == "Turonian" and t.axes is not None]


def test_names_are_white_on_a_dark_color(core):
    fig = strat_log(core, ages="10 - 20 : Norien")
    colors = {t.get_text().replace("\n", " "): t.get_color() for t in fig.findobj(plt.Text)}
    assert colors["Triassic"] == "white" and colors["Norian"] == "black"


def test_ages_that_no_column_shows_are_told(core):
    typed = "10 - 12 : Mésozoïque\n12 - 20 : Turonien"
    assert strat_log(core, ages=typed, shown=["age"])._hidden_ages == ["Mésozoïque"]
    assert strat_log(core, ages=typed)._hidden_ages == strat_log(core, ages=typed, shown=[])._hidden_ages == []


def test_the_columns_typed_by_hand_take_the_colors_too(core):
    fig = strat_log(core, layers="Étage\n10 - 15 : Cénomanien\n15 - 18 : Albien #123456\n18 - 20 : Stage 2")
    assert {UNITS["Cenomanian"].color, "#123456"} <= fills(fig) and "Cénomanien" in words(fig)
    assert UNITS["Albian"].color not in fills(fig) and UNITS["Cambrian Stage 2"].color not in fills(fig)


def test_what_is_not_in_the_chart_is_told(core):
    assert strat_log(core, ages="10 - 12 : Cénomanein\n12 - 14 : Cuisien #AABBCC\n14 - 20 : Yprésien")._not_ages == ["Cénomanein"]
    assert strat_log(core)._not_ages == []


@pytest.mark.parametrize("typed", ["", "10", "10 -", "10 - 12", "10 - 12 :", "10 - 12 : ?", "Cénomanien", "10 - 10 : Albien", "500 - 600 : Albien",
                                   "10 - 12 : #112233", "\n;\n", "12 - 10 : Albien"])
def test_half_typed_ages_are_drawn_all_the_same(core, typed):
    strat_log(core, ages=typed).draw_without_rendering()


def test_the_ages_make_the_section_longer(core):
    scale = next(ax for ax in strat_log(core, ages="8 - 22 : Albien").axes if ax.get_label() == "scale")
    assert min(scale.get_ylim()) <= 8 and max(scale.get_ylim()) >= 22


def test_the_whole_chart_can_be_drawn(core):
    text = "\n".join(f"{10 + i / 20} - {10 + (i + 1) / 20} : {u.french}" for i, u in enumerate(UNITS.values()))
    strat_log(core, ages=text, language="fr").draw_without_rendering()


# ── For the page ──

def test_the_page_receives_each_unit_once():
    units = [u for family in chart() for u in family["units"]]
    assert sorted(u["french"] for u in units) == sorted(u.french for u in UNITS.values())
    assert chart()[0]["french"] == "Quaternaire" and all(to_rgb(u["color"]) for u in units)
