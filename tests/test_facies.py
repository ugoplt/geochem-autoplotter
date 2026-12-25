"""Facies of a log: the library by environment, what is typed, and what is drawn."""
import numpy as np
import pandas as pd
import pytest
from matplotlib import pyplot as plt

from geochem.diagrams import strat_log
from geochem.diagrams.facies import CODES, ENVIRONMENTS, library, read_facies
from geochem.diagrams.lithology import ROCKS, read_bed
from geochem.diagrams.pictos import KINDS, PICTOS

FACIES = [(e, f) for e in ENVIRONMENTS for f in e.facies]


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


# ── The library ──

def test_every_large_family_of_environments_is_there():
    names = " ".join(e.name for e in ENVIRONMENTS).lower()
    for family in ("alluvial", "fluvial", "lacustrine", "eolian", "glacial", "volcanic", "deltaic", "estuar", "tidal", "lagoon",
                   "shoreface", "carbonate", "reef", "evaporit", "slope", "submarine fan", "pelagic", "soil"):
        assert family in names, family
    assert len(FACIES) > 90 and len(PICTOS) > 65


def test_a_name_means_one_thing_only():
    names = [n for e in ENVIRONMENTS for n in (e.name, *(f.name for f in e.facies))] + [*PICTOS, *ROCKS]
    assert len(names) == len(set(names))
    french = [f.french for _, f in FACIES]
    assert len(french) == len(set(french))


def test_pictos_of_the_facies_exist_and_are_drawn():
    assert not {p for _, f in FACIES for p in f.pictos} - set(PICTOS)
    for name, picto in PICTOS.items():
        assert picto.kind in KINDS and picto.strokes, name
        for _, xs, ys in picto.strokes:
            assert len(xs) == len(ys) > 1 and max(map(abs, xs)) <= 0.075 and max(map(abs, ys)) <= 0.07, name


def test_no_two_pictos_are_drawn_alike():
    drawn = [repr(p.strokes) for p in PICTOS.values()]
    assert len(drawn) == len(set(drawn))


@pytest.mark.parametrize("environment, facies", FACIES, ids=[f.name for _, f in FACIES])
def test_every_facies_is_read_by_both_its_names(environment, facies):
    for typed in (facies.name, facies.french):
        for pictos in ([], [PICTOS[p].french for p in facies.pictos], list(facies.pictos)):
            found, = read_facies("10 - 12 : " + ", ".join([typed, *pictos]))
            assert (found.name, found.environment, found.unread) == (facies.name, environment.name, [])
            assert found.pictos == (list(facies.pictos) if pictos else [])


@pytest.mark.parametrize("environment", ENVIRONMENTS, ids=lambda e: e.name)
def test_every_environment_is_read_by_both_its_names(environment):
    for typed in (environment.name, environment.french):
        found, = read_facies(f"10 - 12 : {typed}")
        assert (found.name, found.environment) == (None, environment.name)


@pytest.mark.parametrize("name", PICTOS)
def test_every_picto_is_read_by_both_its_names(name):
    for typed in (name, PICTOS[name].french):
        bed = read_bed(0, 1, typed)
        assert (bed.symbols, bed.rock, bed.label) == ([name], None, "")


@pytest.mark.parametrize("name", ROCKS)
def test_every_rock_is_read_by_both_its_names(name):
    for typed in (name, ROCKS[name].french):
        bed = read_bed(0, 1, typed)
        assert (bed.rock, bed.symbols, bed.label) == (name, [], "")


# ── What is typed ──

def test_an_unclear_word_follows_the_environment():
    found = read_facies("10 - 11 : chenal, deltaïque\n11 - 12 : chenal, fluviatile\n12 - 13 : chenal, plaine de marée")
    assert [f.name for f in found] == ["Distributary channel", "River channel", "Tidal channel"]
    above = read_facies("10 - 11 : prodelta\n11 - 12 : chenal")
    assert above[1].name == "Distributary channel"


def test_published_codes_are_read_with_their_capitals():
    st, dmm, tb, other = read_facies("1 - 2 : St\n2 - 3 : Dmm, glaciaire\n3 - 4 : Tb\n4 - 5 : ST")
    assert (st.code, st.name, st.environment) == ("St", CODES["St"].name, None)
    assert (dmm.code, dmm.environment) == ("Dmm", "Glacial")
    assert tb.code == "Tb" and "laminated" in tb.name.lower()
    assert (other.name, other.code) == ("ST", None)


def test_a_facies_of_ones_own():
    a, b = read_facies("1 - 2 : Mon faciès (X2) #AABBCC, racines\n2 - 3 : barre de méandre (PB)")
    assert (a.name, a.code, a.color, a.pictos, a.environment) == ("Mon faciès", "X2", "#AABBCC", ["Roots"], None)
    assert (b.name, b.code) == ("Point bar", "PB")


def test_pictos_alone_and_words_that_mean_nothing():
    a, b = read_facies("1 - 2 : rides de courant, ammonites\n2 - 3 : prodelta, blabla")
    assert (a.name, a.pictos) == (None, ["Current ripples", "Ammonites"])
    assert b.unread == ["blabla"]


# ── The figure ──

TYPED = "10 - 12 : barre de méandre, stratifications en auge\n12 - 12.2 : crevasse splay\n12.2 - 15 : plaine d'inondation, racines\n15 - 20 : prodelta"


def test_the_columns_and_the_key(core):
    text = words(strat_log(core, facies=TYPED))
    assert {"Environment", "Facies", "Fluvial", "Deltaic", "Point bar", "Floodplain", "Crevasse splay", "Trough cross-bedding", "Roots"} <= text


def test_a_facies_too_thin_for_its_name_gets_a_code(core):
    assert "F2" in words(strat_log(core, facies=TYPED))
    named = words(strat_log(core, facies=TYPED, facies_text="name"))
    assert not {"F1", "F2"} & named
    assert {"F1", "F2", "F3", "F4"} <= words(strat_log(core, facies=TYPED, facies_text="code"))


def test_the_same_facies_keeps_its_code(core):
    text = words(strat_log(core, facies="10 - 12 : prodelta\n12 - 14 : lobe turbiditique\n14 - 16 : prodelta", facies_text="code"))
    assert {"F1", "F2"} <= text and "F3" not in text


def test_a_code_of_ones_own_is_not_given_twice(core):
    text = [t.get_text() for t in strat_log(core, facies="10 - 12 : prodelta (F2)\n12 - 14 : offshore\n14 - 16 : lagon", facies_text="code").findobj(plt.Text)]
    assert {"F1", "F2", "F3"} <= set(text)


def test_the_environment_can_be_left_out(core):
    assert "Environment" not in words(strat_log(core, facies=TYPED, shown=["facies", "pictos"]))


def test_french_figure(core):
    text = words(strat_log(core, facies=TYPED, beds="10 - 12 : sable", unit="m", language="fr"))
    assert {"Milieu", "Faciès", "Fluviatile", "Barre de méandre", "Racines", "Sable", "Profondeur (m)"} <= text


def test_the_key_renames_a_facies(core):
    text = words(strat_log(core, facies=TYPED, key="barre de méandre : My bar #112233\nfluviatile : River"))
    assert {"My bar", "River"} <= text and not {"Point bar", "Fluvial"} & text


def test_facies_stretch_the_section_and_follow_the_window(core):
    fig = strat_log(core, facies="10 - 24 : offshore")
    scale = next(ax for ax in fig.axes if ax.get_label() == "scale")
    assert max(scale.get_ylim()) > 24
    assert "Prodelta" not in words(strat_log(core, facies=TYPED, window="10 - 13"))


def test_what_was_not_understood_is_said(core):
    assert strat_log(core, facies="10 - 12 : prodelta, blabla")._unread == ["blabla"]


@pytest.mark.parametrize("facies", ["", "abc", "10 - 12", "10 - 12 :", "10 - 12 : ,", "10 - 12 : ()", "10 - 12 : #", "900 - 901 : dune", "12 - 12 : dune"])
def test_half_typed_facies_never_stop_the_figure(core, facies):
    strat_log(core, facies=facies)


@pytest.mark.parametrize("place", ["bottom", "right"])
def test_the_whole_library_fits_in_a_key(core, place):
    text = "\n".join(f"{10 + i / 10} - {10 + (i + 1) / 10} : {f.french}" for i, (_, f) in enumerate(FACIES))
    fig = strat_log(core, facies=text, key_place=place)
    page = next(ax for ax in fig.axes if ax.get_label() == "page")
    for t in page.texts:
        x, y = t.get_position()
        assert 0 <= x <= page.get_xlim()[1] and 0 <= y <= page.get_ylim()[1]


def test_library_for_the_page():
    found = library()
    assert found["environments"][0]["facies"][0]["french"] and found["pictos"][0]["pictos"][0]["strokes"]


def test_an_environment_too_thin_for_its_name_is_only_in_the_key(core):
    typed = "10 - 12 : prodelta\n12 - 12.1 : paléosol\n12.1 - 20 : offshore"

    def times(**kw):
        return sum(t.get_text().replace("\n", " ") == "Soils and wetlands" for t in strat_log(core, facies=typed, **kw).findobj(plt.Text))
    assert times() == 1 and times(key_place="none") == 1


def test_names_of_the_key_stay_out_of_each_other(core):
    text = "\n".join(f"{10 + i / 10} - {10 + (i + 1) / 10} : {f.french}" for i, (_, f) in enumerate(FACIES))
    for language in ("en", "fr"):
        fig = strat_log(core, facies=text, language=language)
        fig.draw_without_rendering()
        page = next(ax for ax in fig.axes if ax.get_label() == "page")
        boxes = [t.get_window_extent() for t in page.texts]
        assert not any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[:i])
        assert max(b.x1 for b in boxes) <= fig.bbox.width


def test_the_facies_of_an_environment_are_beside_it():
    from geochem.diagrams.strat import _spots
    entries = [("Sand", "pattern", None), ("Fluvial", "environment", None), *[(str(i), "facies", None) for i in range(5)], ("Deltaic", "environment", None)]
    assert _spots(entries, 3) == [(0, 0), (1, 0), (1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (4, 0)]
    assert _spots(entries, 1) == [(i, 0) for i in range(8)]


def test_a_code_that_was_typed_is_written_as_such(core):
    text = words(strat_log(core, facies="10 - 15 : St\n15 - 20 : prodelta (PD)"))
    assert {"St", "PD", "Trough cross-bedded sand", "Prodelta"} <= text
    assert "St" not in words(strat_log(core, facies="10 - 15 : St", facies_text="name"))


def test_an_environment_or_a_facies_can_leave_the_key(core):
    text = words(strat_log(core, facies=TYPED, key="fluviatile :\nprodelta :"))
    assert not {"Fluvial", "Prodelta"} & text and "Deltaic" in text


@pytest.mark.parametrize("shown, there, absent", [
    (["environment"], {"Environment", "Deltaic"}, {"Facies", "Prodelta", "Sand", "Stage", "Burrows"}),
    (["facies"], {"Facies", "Prodelta"}, {"Environment", "Deltaic", "Sand", "Stage", "Burrows"}),
    (["pictos"], {"Burrows"}, {"Environment", "Deltaic", "Facies", "Prodelta", "Sand", "Stage"}),
    (["beds"], {"Sand"}, {"Environment", "Facies", "Prodelta", "Stage", "Burrows"}),
    (["layers"], {"Stage", "One"}, {"Environment", "Facies", "Sand", "Burrows"}),
    ([], {"Depth"}, {"Environment", "Facies", "Sand", "Stage", "Burrows"})])
def test_each_column_can_be_shown_alone(core, shown, there, absent):
    text = words(strat_log(core, facies="10 - 20 : prodelta, terriers", beds="10 - 20 : sable", layers="Stage\n10 - 20 : One", shown=shown))
    assert there <= text and not absent & text


def test_hiding_a_column_keeps_the_scale(core):
    def ends(**kw):
        return next(ax for ax in strat_log(core, facies="8 - 22 : prodelta", **kw).axes if ax.get_label() == "scale").get_ylim()
    assert ends() == ends(shown=[])


def test_groups_can_stay_out_of_the_left(core):
    core["Unit"] = ["A"] * 10 + ["B"] * 11
    assert "Unit" in words(strat_log(core, group_col="Unit")) and "Unit" not in words(strat_log(core, group_col="Unit", shown=["beds"]))


def test_an_unknown_column_is_refused(core):
    with pytest.raises(ValueError, match="need"):
        strat_log(core, shown=["stage"])
