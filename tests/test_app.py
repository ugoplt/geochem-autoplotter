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
    app.sidebar.selectbox[0].set_value("(aucun)").run()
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
