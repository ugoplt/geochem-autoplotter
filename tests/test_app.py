"""L'application s'affiche, catégorie par catégorie."""
import json

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

import geochem

# figures que permet examples/sample_data.csv (pas de rapports Pb-Pb)
FIGURES = {"Majeurs": 6, "Terres rares": 5, "Multi-éléments": 3, "Traces": 6, "Isotopes": 3,
           "Fertilité": 3, "Statistiques": 8}


@pytest.fixture(scope="module")
def app():
    return AppTest.from_file("../app.py", default_timeout=60).run()


def color_by(app):
    return next(s for s in app.sidebar.selectbox if s.label == "Colorer par")


@pytest.mark.parametrize("category, figures", FIGURES.items())
def test_each_category_draws_the_example(app, category, figures):
    app.radio[0].set_value(category).run()
    assert not app.exception
    # "imgs" jusqu'à Streamlit 1.5x, "image" ensuite
    assert len([*app.get("image"), *app.get("imgs")]) == figures


def test_default_colors_match_the_diagrams(app):
    app.radio[0].set_value("Majeurs").run()
    colors = {p.key: p.value for p in app.sidebar.color_picker}
    # ordre alphabétique des groupes, comme dans les figures
    assert colors["s_col_Andesite"] == "#000000"
    assert colors["s_col_Basalt"] == "#E69F00"


def test_app_works_without_groups(app):
    color_by(app).set_value("(aucun)").run()
    assert not app.exception
    assert app.subheader


def test_download_names_survive_the_browser(app):
    app.radio[0].set_value("Majeurs").run()
    # un indice (₂) dans l'en-tête HTTP, et le fichier s'appelle « download »
    urls = [b.proto.id for b in app.get("download_button")]
    assert any("dl_Harker_oxydes_vs_SiO2_pdf" in u for u in urls)
    assert all(u.isascii() for u in urls)


def test_zircon_example_opens_on_the_zircon_diagrams():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.sidebar.selectbox(key="example").set_value("Zircons d'Alaska (USGS)").run()
    assert not app.exception
    assert app.radio[0].value == "Fertilité"
    assert color_by(app).value == "Période"
    drawn = {h.value for h in app.subheader}
    assert {"Zircon : fertilité (Lu et al. 2016)", "Zircon : oxydation et température"} <= drawn


@pytest.mark.parametrize("name, group", [
    ("Grand Canyon", "Group"), ("Arizona", "Rock_type"), ("Ophiolite d'Oman", "Rock_type")])
def test_published_examples(name, group):
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.sidebar.selectbox(key="example").set_value(name).run()
    assert not app.exception and color_by(app).value == group
    assert any("doi.org" in c.value for c in app.sidebar.caption)


def test_unavailable_diagrams_are_listed_once(app):
    app.radio[0].set_value("Fertilité").run()
    assert "Zircon : fertilité (Lu et al. 2016)" not in {h.value for h in app.subheader}
    assert any("Zircon : fertilité (Lu et al. 2016)" in c.value for c in app.caption)


def test_all_figures_in_one_zip():
    app = AppTest.from_file("../app.py", default_timeout=180).run()
    app.button(key="make_zip").click().run()
    assert not app.exception
    [z] = [b for b in app.get("download_button") if "ZIP" in b.proto.label]
    assert z.proto.url and not z.proto.deferred_file_id
    # les roches totales donnent tout sauf les figures du zircon
    assert any("37 figures" in s.value for s in app.success)


def widget(app, kind, label):
    return next(w for w in app.sidebar.get(kind) if w.label == label)


def test_palette_fill_and_shape_for_all_groups():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    widget(app, "selectbox", "Palette").set_value("Tol bright")
    widget(app, "selectbox", "Remplissage").set_value("○ Vide")
    widget(app, "selectbox", "Formes").set_value("■ Carré").run()
    assert not app.exception
    assert "#4477AA" in {c.value for c in app.sidebar.color_picker}
    shapes = [s.value for s in app.sidebar.selectbox if s.label == "Forme"]
    fills = [s.value for s in app.sidebar.selectbox if s.label == "Intérieur"]
    assert len(shapes) == 4 and set(shapes) == {"■ Carré"} and set(fills) == {"○ Vide"}


def test_size_and_opacity_by_group_and_symbol_panel():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    before = len([s for s in app.sidebar.slider if s.label.startswith("Taille ")])
    widget(app, "checkbox", "Taille et opacité par groupe").check()
    widget(app, "toggle", "Voir tous les symboles").set_value(True).run()
    assert not app.exception
    after = [s for s in app.sidebar.slider if s.label.startswith("Taille ")]
    assert len(after) == before + 4


def test_ungrouped_points_can_be_open():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    color_by(app).set_value("(aucun)").run()
    widget(app, "selectbox", "Remplissage").set_value("◎ Anneau")
    widget(app, "selectbox", "Forme").set_value("★ Étoile").run()
    assert not app.exception and app.subheader


def settings(app):
    return {k: v for k, v in app.session_state._state.filtered_state.items() if k.startswith("s_")}


def test_settings_come_back_in_another_session():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    widget(app, "selectbox", "Palette").set_value("Tol bright")
    widget(app, "slider", "Taille").set_value(90).run()
    app.sidebar.color_picker[0].set_value("#123456").run()
    saved = json.loads(json.dumps(settings(app)))

    other = AppTest.from_file("../app.py", default_timeout=120)
    other.session_state["_restore"] = saved
    other.run()
    assert not other.exception and not other.warning
    assert widget(other, "slider", "Taille").value == 90
    assert widget(other, "selectbox", "Palette").value == "Tol bright"
    assert other.sidebar.color_picker[0].value == "#123456"
    assert settings(other) == saved


def test_a_damaged_settings_file_changes_nothing():
    app = AppTest.from_file("../app.py", default_timeout=120)
    app.session_state["_restore"] = {"s_size": "grand", "s_palette": "inconnue", "s_col_Basalt": "rouge",
                                     "s_alpha": 12, "s_group": "Colonne absente", "make_zip": True}
    app.run()
    assert not app.exception
    assert widget(app, "slider", "Taille").value == 50
    assert widget(app, "selectbox", "Palette").value == "Okabe-Ito"
    assert color_by(app).value == "Rock_type"


def test_elements_of_the_statistics():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.radio[0].set_value("Statistiques").run()
    app.multiselect(key="s_elements").set_value(["Sr", "Y", "La"]).run()
    assert not app.exception
    assert len([*app.get("image"), *app.get("imgs")]) == FIGURES["Statistiques"]


def test_naming_the_points():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    widget(app, "checkbox", "Nommer les points").check().run()
    assert not app.exception
    names = widget(app, "multiselect", "Lesquels (vide : tous)")
    assert "GE-01" in names.options
    names.set_value(["GE-01"]).run()
    assert not app.exception


@pytest.mark.skipif(not hasattr(AppTest, "file_uploader"), reason="needs a newer streamlit")
def test_the_app_says_what_was_left_out_of_the_file():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    table = ("Analyte Symbol,SiO2,Na2O,K2O\nUnit Symbol,%,%,%\nDetection Limit,0.01,0.01,0.01\n"
             "R1,55.1,3.2,<0.01\nR2,61.3,3.5,2.1\n")
    app.file_uploader[0].upload("labo.csv", table.encode(), "text/csv").run()
    assert not app.exception
    shown = " ".join(i.value for i in app.info)
    assert "Detection Limit" in shown and "limite de détection" in shown


def test_initial_ratios_in_the_app():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.selectbox(key="example").set_value("Grand Canyon").run()
    way = app.selectbox(key="age_way")
    assert way.options == ["Tels quels", "À un âge donné"]          # no Age column
    way.set_value("À un âge donné").run()
    app.number_input(key="age_ma").set_value(1750.0).run()
    app.radio[0].set_value("Isotopes").run()
    assert not app.exception and "Sr-Nd" in [h.value for h in app.subheader]


def test_another_normalization_in_the_app():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    box = app.selectbox(key="norm_ree_normalized")
    assert "NASC, Gromet et al. (1984)" in box.options
    box.set_value("NASC_Gromet1984").run()
    app.radio[0].set_value("Terres rares").run()
    assert not app.exception and "Spectre, autre normalisation" in [h.value for h in app.subheader]


def test_isochrons_in_the_app():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.selectbox(key="example").set_value("Isochrones d'Arizona").run()
    assert not app.exception and "Isochrone Rb-Sr" in [h.value for h in app.subheader]
    box = next(b for b in app.checkbox if b.label == "Une isochrone par groupe")
    assert box.value is True
    box.uncheck().run()
    assert not app.exception and "Isochrone Rb-Sr" in [h.value for h in app.subheader]



def test_the_reference_materials_can_leave_the_figures_of_the_app(tmp_path, monkeypatch):
    import streamlit
    lab = tmp_path / "lab.csv"
    lab.write_text("Sample,Rock_type,SiO2,La,Ce,Nd,Sr\nNIST612_1,,72,36,38,35,78\nA,Granite,70,30,60,25,300\n"
                   "B,Granite,71,31,62,26,310\nC,Granite,72,32,64,27,320\n")
    load = geochem.load
    monkeypatch.setattr(geochem, "load", lambda *args: load(lab))
    streamlit.cache_data.clear()
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    box = next(c for c in app.checkbox if "matériaux de référence" in c.label)
    assert "NIST SRM 612 (1)" in box.help and box.value is False
    box.check().run()
    app.radio[0].set_value("Qualité des mesures").run()
    assert not app.exception and [h.value for h in app.subheader] == ["Matériaux de référence"]
    streamlit.cache_data.clear()
