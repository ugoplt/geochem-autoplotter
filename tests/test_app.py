"""L'application s'affiche, catégorie par catégorie."""
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

# figures que permet examples/sample_data.csv (pas de rapports Pb-Pb)
FIGURES = {"Majeurs": 6, "REE": 4, "Spider": 2, "Traces": 6, "Isotopes": 1,
           "Fertilité": 3, "Stats": 8}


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
    assert colors["col_Andesite"] == "#000000"
    assert colors["col_Basalt"] == "#E69F00"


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


def test_browser_demo_gets_files_without_a_server(monkeypatch):
    # dans la démo (stlite), aucun serveur ne peut fabriquer le fichier au clic
    monkeypatch.setattr("sys.platform", "emscripten")
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    buttons = app.get("download_button")
    assert not app.exception and buttons
    assert all(b.proto.url and not b.proto.deferred_file_id for b in buttons)


def test_zircon_example_opens_on_the_zircon_diagrams():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.sidebar.selectbox(key="example").set_value("Zircons d'Alaska (USGS)").run()
    assert not app.exception
    assert app.radio[0].value == "Fertilité"
    assert color_by(app).value == "Période"
    drawn = {h.value for h in app.subheader}
    assert {"Zircon : fertilité (Lu et al. 2016)", "Zircon : oxydation et température"} <= drawn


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
    # 30 figures possibles avec l'exemple de roches totales, moins les 2 du zircon
    assert any("30 figures" in s.value for s in app.success)
