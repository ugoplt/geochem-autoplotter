"""
geochem-autoplotter — interactive Streamlit app.

Run with:
    streamlit run app.py
"""
import io
import re
import sys
import threading
import unicodedata
import zipfile
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

import geochem
from geochem import recognizer
from geochem.diagrams import (
    harker, tas, afm, k2o_sio2, anorthite_alkali, shand,
    ree_pattern, la_yb_yb, eu_anomaly,
    spider_pm, spider_morb,
    nb_y_zr_y, zr_ti, th_yb_nb_yb, la_yb_nb_yb, cr_ni, zr_nb,
    sr_nd, pb_pb,
    sr_y, la_yb, fertility_crossplot, zircon_fertility, zircon_redox,
    boxplot, violin, histogram, correlation_heatmap,
    scatter_matrix, pca_biplot, dendrogram, density_scatter,
)
from geochem.customize import customize, PlotConfig
from geochem.diagrams.stats import group_colors
from examples import zircon_alaska


# ── Diagram registry ────────────────────────────────────────────────────────────
# name → (function, category, extra kwargs)
DIAGRAMS = {
    "Harker (oxydes vs SiO₂)":        (harker, "Majeurs", {}),
    "TAS":                            (tas, "Majeurs", {}),
    "AFM":                            (afm, "Majeurs", {}),
    "K₂O vs SiO₂":                    (k2o_sio2, "Majeurs", {}),
    "Indice de Shand":                (shand, "Majeurs", {}),
    "MALI (Frost 2001)":              (anorthite_alkali, "Majeurs", {}),
    "REE — chondrite (McDonough)":    (ree_pattern, "REE", {"normalization": "mcdonough1995"}),
    "REE — chondrite (Boynton)":      (ree_pattern, "REE", {"normalization": "boynton1984"}),
    "(La/Yb)N vs YbN":                (la_yb_yb, "REE", {}),
    "Anomalie Eu":                    (eu_anomaly, "REE", {}),
    "Spider — Manteau primitif":      (spider_pm, "Spider", {}),
    "Spider — N-MORB":                (spider_morb, "Spider", {}),
    "Nb/Y vs Zr/Y":                   (nb_y_zr_y, "Traces", {}),
    "Zr/TiO₂ vs Nb/Y":                (zr_ti, "Traces", {}),
    "Th/Yb vs Nb/Yb (Pearce)":        (th_yb_nb_yb, "Traces", {}),
    "La/Yb vs Nb/Yb":                 (la_yb_nb_yb, "Traces", {}),
    "Cr vs Ni":                       (cr_ni, "Traces", {}),
    "Zr vs Nb":                       (zr_nb, "Traces", {}),
    "Sr–Nd isotopes":                 (sr_nd, "Isotopes", {}),
    "Pb–Pb isotopes":                 (pb_pb, "Isotopes", {}),
    "Sr/Y vs Y":                      (sr_y, "Fertilité", {}),
    "(La/Yb)N vs Y":                  (la_yb, "Fertilité", {}),
    "Sr/Y vs (La/Yb)N":               (fertility_crossplot, "Fertilité", {}),
    "Zircon : fertilité (Lu et al. 2016)": (zircon_fertility, "Fertilité", {}),
    "Zircon : oxydation et température":   (zircon_redox, "Fertilité", {}),
    "Box plots":                      (boxplot, "Stats", {}),
    "Violons":                        (violin, "Stats", {}),
    "Histogrammes":                   (histogram, "Stats", {}),
    "Matrice de corrélation":         (correlation_heatmap, "Stats", {}),
    "Matrice de nuages":              (scatter_matrix, "Stats", {}),
    "ACP (PCA) biplot":               (pca_biplot, "Stats", {}),
    "Dendrogramme":                   (dendrogram, "Stats", {}),
    "Densité de points (2D)":         (density_scatter, "Stats", {}),
}

CATEGORIES = ["Majeurs", "REE", "Spider", "Traces", "Isotopes", "Fertilité", "Stats"]

# Friendly marker name → matplotlib code
MARKER_SHAPES = {
    "● Cercle": "o", "■ Carré": "s", "▲ Triangle haut": "^",
    "▼ Triangle bas": "v", "◆ Losange": "D", "★ Étoile": "*",
    "✚ Plus": "P", "✖ Croix": "X", "⬟ Pentagone": "p", "⬢ Hexagone": "h",
    "◀ Triangle gauche": "<", "▶ Triangle droit": ">",
}
SHAPE_NAMES = list(MARKER_SHAPES.keys())

# Beyond this many values a column is not offered for grouping (unreadable legend)
MAX_GROUPS = 30

# Example → (column to color by, category to open)
EXAMPLES = {"Roches totales": ("Rock_type", "Majeurs"),
            "Zircons d'Alaska (USGS)": ("Période", "Fertilité")}


# ── Page config ─────────────────────────────────────────────────────────────────
# A file is written when its button is clicked, except in the browser demo (web/),
# which has no server to ask it from: there every file is written with the page.
IN_BROWSER = sys.platform == "emscripten"

st.set_page_config(page_title="Geochem Autoplotter", page_icon="🌋", layout="wide")
st.title("🌋 Geochem Autoplotter")
st.caption("Tableur → diagrammes géochimiques de qualité publication, en direct.")


# ── 1. Data loading ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("1 · Données")
    uploaded = st.file_uploader("Tableur (CSV ou Excel)", type=["csv", "xlsx", "xls"])
    example = None if uploaded else st.selectbox("Ou un exemple", EXAMPLES, key="example")
    if example == "Zircons d'Alaska (USGS)":
        st.caption("852 grains, 54 échantillons : Kreiner & Vazquez (2022), "
                   "[doi:10.5066/P9Q6GYMH](https://doi.org/10.5066/P9Q6GYMH)")


@st.cache_data(show_spinner=False)
def _load_dataset(data: bytes, name: str):
    """Use the robust geochem.load() loader (handles messy real-world files)."""
    import tempfile, os
    suffix = Path(name).suffix or ".csv"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tf:
        tf.write(data)
        tmp_path = tf.name
    try:
        return geochem.load(tmp_path)
    finally:
        os.unlink(tmp_path)


@st.cache_data(show_spinner=False)
def _load_example(name: str):
    """The recognized columns, and the table to plot."""
    if name == "Zircons d'Alaska (USGS)":
        grains = zircon_alaska.load_grains()
        return grains, zircon_alaska.load_zircons(grains)
    rocks = geochem.load(Path(__file__).parent / "examples" / "sample_data.csv")
    return rocks, rocks.canonical_df(keep=rocks.unknown)


# ── 2. Recognition ──────────────────────────────────────────────────────────────
if uploaded is None:
    dataset, df = _load_example(example)
else:
    try:
        dataset = _load_dataset(uploaded.getvalue(), uploaded.name)
    except Exception as e:
        st.error(f"Impossible de lire le fichier : {e}")
        st.stop()
    df = dataset.canonical_df(keep=dataset.unknown)   # kept as labels, to color by them

with st.expander("🔍 Reconnaissance des colonnes", expanded=False):
    rec_table = pd.DataFrame([
        {"Colonne d'origine": c.raw_name,
         "Reconnu comme": c.canonical or "—",
         "Groupe": c.group,
         "Unité": c.unit}
        for c in dataset.columns
    ])
    st.dataframe(rec_table, hide_index=True)
    n_ok = sum(1 for c in dataset.columns if c.canonical)
    st.caption(f"{n_ok}/{len(dataset.columns)} colonnes reconnues.")
    if dataset.unknown:
        st.warning("Non reconnues : " + ", ".join(dataset.unknown))


# ── Group column selector ───────────────────────────────────────────────────────
with st.sidebar:
    st.header("2 · Regroupement")
    group_options = ["(aucun)"] + [c for c in df.columns if df[c].nunique() <= MAX_GROUPS]
    default_grp, default_category = EXAMPLES.get(example, ("Rock_type", "Majeurs"))
    if default_grp not in group_options:
        default_grp = "(aucun)"
    group_col = st.selectbox("Colorer par", group_options,
                             index=group_options.index(default_grp),
                             help=f"Colonnes de {MAX_GROUPS} valeurs distinctes au plus")
    group_col = None if group_col == "(aucun)" else group_col


# ── 2b. Quality filtering (remove weird values) ─────────────────────────────────
with st.sidebar:
    st.header("2b · Nettoyage qualité")
    do_clean = st.checkbox("Activer le filtrage des valeurs bizarres", False)
    q_impossible = q_totals = False
    q_total_lo, q_total_hi = 95, 105
    q_method = None
    q_thr = 3.5
    q_pergroup = False
    q_action = "nan"
    if do_clean:
        q_impossible = st.checkbox(
            "Valeurs physiquement impossibles", True,
            help="Concentration négative, oxyde > 100 %, ratio isotopique hors plage…")
        q_totals = st.checkbox(
            "Somme des oxydes hors plage", False,
            help="Supprime les analyses dont le total des majeurs ne ferme pas à ~100 %")
        if q_totals:
            q_total_lo, q_total_hi = st.slider(
                "Plage du total des oxydes (%)", 80, 120, (95, 105))
        method_label = st.selectbox(
            "Outliers statistiques", ["Aucun", "MAD (robuste)", "IQR (boîte à moustaches)"])
        q_method = {"Aucun": None, "MAD (robuste)": "mad",
                    "IQR (boîte à moustaches)": "iqr"}[method_label]
        if q_method:
            q_thr = st.slider("Seuil (plus bas = plus strict)", 1.5, 6.0, 3.5, 0.5)
            if group_col:
                q_pergroup = st.checkbox(f"Calcul par groupe « {group_col} »", True)
        q_action = st.radio(
            "Que faire des valeurs détectées ?",
            ["nan", "drop"],
            format_func=lambda x: {"nan": "Mettre la cellule à vide (garde l'analyse)",
                                   "drop": "Supprimer tout l'échantillon"}[x])

if do_clean and (q_impossible or q_totals or q_method):
    df, _qrep = geochem.quality.clean(
        df,
        remove_impossible=q_impossible,
        check_totals=q_totals,
        total_range=(q_total_lo, q_total_hi),
        outlier_method=q_method,
        outlier_threshold=q_thr,
        outlier_by=(group_col if q_pergroup else None),
        action=q_action,
    )
    with st.expander("🧹 Rapport de nettoyage", expanded=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Lignes", f"{_qrep.n_rows_out}", f"-{_qrep.n_rows_dropped}" if _qrep.n_rows_dropped else None)
        c2.metric("Cellules vidées", _qrep.n_cells_nulled or "0")
        c3.metric("Anomalies", len(_qrep.flags))
        if _qrep.flags:
            ftab = _qrep.as_frame()
            ftab.columns = ["Ligne", "Colonne", "Valeur", "Raison"]
            st.dataframe(ftab, hide_index=True)
        else:
            st.success("Aucune valeur bizarre détectée 👍")


# ── 3. Customization controls ───────────────────────────────────────────────────
with st.sidebar:
    st.header("3 · Mise en forme")
    with st.expander("Titre & police"):
        custom_title = st.text_input("Titre (vide = défaut)", "")
        title_size = st.slider("Taille du titre", 8, 24, 12)
        title_bold = st.checkbox("Titre en gras", True)
        font_family = st.selectbox("Police", ["sans-serif", "serif", "Arial",
                                              "Helvetica", "DejaVu Sans", "Times New Roman"])
        base_font = st.slider("Taille de police (axes/ticks)", 6, 18, 10)
    with st.expander("Axes"):
        label_size = st.slider("Taille des labels d'axes", 6, 20, 11)
        tick_size = st.slider("Taille des ticks", 6, 18, 9)
        show_grid = st.checkbox("Afficher la grille", False)
    with st.expander("Marqueurs (forme · couleur · taille)", expanded=bool(group_col)):
        marker_edge = st.checkbox("Bordure noire sur marqueurs", True)
        group_styles = {}
        if group_col and group_col in df.columns:
            st.caption(f"Style par valeur de « {group_col} »")
            geochem.apply_publication_style()
            default_colors = group_colors(df, group_col)
            uniform_size = st.slider("Taille (toutes catégories)", 10, 200, 50)
            for i, (g, default_color) in enumerate(default_colors.items()):
                st.markdown(f"**{g}**")
                c1, c2 = st.columns([1, 2])
                color = c1.color_picker(
                    "Couleur", default_color,
                    key=f"col_{g}", label_visibility="collapsed")
                shape_name = c2.selectbox(
                    "Forme", SHAPE_NAMES, index=i % len(SHAPE_NAMES),
                    key=f"shp_{g}", label_visibility="collapsed")
                group_styles[str(g)] = {
                    "color": color,
                    "marker": MARKER_SHAPES[shape_name],
                    "size": uniform_size,
                }
            marker_size = uniform_size
            marker_shape = None
            marker_color = None
        else:
            marker_size = st.slider("Taille des marqueurs", 10, 200, 40)
            shape_name = st.selectbox("Forme", SHAPE_NAMES, index=0)
            marker_shape = MARKER_SHAPES[shape_name]
            marker_color = st.color_picker("Couleur des points", "#0072B2")
    with st.expander("Légende"):
        legend_loc = st.selectbox("Position de la légende",
                                  ["best", "upper right", "upper left",
                                   "lower right", "lower left"])
        legend_size = st.slider("Taille de la légende", 6, 16, 9)
    with st.expander("Export"):
        export_formats = st.multiselect("Formats de téléchargement",
                                        ["pdf", "png", "svg", "eps"],
                                        default=["pdf"] if IN_BROWSER else ["pdf", "png"])
        export_dpi = st.slider("Résolution (DPI, pour PNG)", 72, 600, 300)


def build_config() -> PlotConfig:
    cfg = PlotConfig()
    if custom_title:
        cfg.title.text = custom_title
    cfg.title.fontsize = title_size
    cfg.title.fontweight = "bold" if title_bold else "normal"
    cfg.font.family = font_family
    cfg.x.label_fontsize = label_size
    cfg.y.label_fontsize = label_size
    cfg.x.tick_fontsize = tick_size
    cfg.y.tick_fontsize = tick_size
    if show_grid:
        cfg.x.grid = True
        cfg.y.grid = True
        cfg.x.grid_alpha = 0.3
        cfg.y.grid_alpha = 0.3
    cfg.marker_size = marker_size
    cfg.marker_shape = marker_shape
    cfg.marker_color = marker_color
    cfg.group_styles = group_styles
    if marker_edge:
        cfg.marker_edgecolor = "black"
        cfg.marker_edgewidth = 0.6
    cfg.legend.loc = legend_loc
    cfg.legend.fontsize = legend_size
    return cfg


# ── 4. Diagram selection & live preview ─────────────────────────────────────────
@st.cache_resource
def _matplotlib_lock():
    """matplotlib is not thread-safe, and every visitor of the app is a thread."""
    return threading.RLock()


@st.cache_data(show_spinner=False, max_entries=300)
def render(name, df, group_col, run_kw, cfg, base_font, fmt, dpi) -> bytes:
    """One diagram as a file. Raises ValueError when the data do not allow it."""
    with _matplotlib_lock():
        geochem.apply_publication_style()
        plt.rcParams["font.size"] = base_font
        fig = DIAGRAMS[name][0](df, group_col=group_col, **run_kw)
        try:
            customize(fig, cfg)
            buf = io.BytesIO()
            fig.savefig(buf, format=fmt, dpi=dpi, bbox_inches="tight")
        finally:
            plt.close(fig)
    return buf.getvalue()


def file_name(name) -> str:
    """Plain ASCII: with a "₂" in it, the browser saves the file as "download"."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"\W+", "_", ascii_name).strip("_")


def density_axes(name) -> dict:
    """Let the user choose the X and Y axes of the density plot."""
    num_cols = [c for c in df.columns if c not in ("Sample", "Rock_type")
                and pd.api.types.is_numeric_dtype(df[c])]
    if len(num_cols) < 2:
        return {}
    ax_x, ax_y = st.columns(2)
    dx = "SiO2" if "SiO2" in num_cols else num_cols[0]
    x = ax_x.selectbox("Axe X", num_cols, index=num_cols.index(dx), key=f"densx_{name}")
    y = ax_y.selectbox("Axe Y", [c for c in num_cols if c != x], key=f"densy_{name}")
    return {"x": x, "y": y}


st.header("Diagrammes")
# Only the open category is drawn.
category = st.radio("Catégorie", CATEGORIES, index=CATEGORIES.index(default_category),
                    horizontal=True, label_visibility="collapsed")
cfg = build_config()


def zip_all_figures() -> tuple[bytes, int]:
    """Every diagram the data allow, in the chosen formats."""
    buf, n = io.BytesIO(), 0
    bar = st.progress(0.0)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, (name, (_, cat, kw)) in enumerate(DIAGRAMS.items()):
            bar.progress(i / len(DIAGRAMS), text=name)
            try:
                files = {fmt: render(name, df, group_col, kw, cfg, base_font, fmt, export_dpi)
                         for fmt in export_formats}
            except Exception:
                continue                 # not enough data: the page says why
            for fmt, data in files.items():
                z.writestr(f"{file_name(cat)}/{file_name(name)}.{fmt}", data)
            n += 1
    bar.empty()
    return buf.getvalue(), n


if st.button("📦 Préparer toutes les figures (ZIP)", key="make_zip",
             disabled=not export_formats):
    archive, n_figures = zip_all_figures()
    st.success(f"{n_figures} figures prêtes, en {', '.join(export_formats).upper()}.")
    st.download_button("⬇ Télécharger le ZIP", archive, file_name="figures.zip",
                       mime="application/zip", on_click="ignore")

unavailable = {}

for name in [n for n, (_, cat, _) in DIAGRAMS.items() if cat == category]:
    fn, _, kw = DIAGRAMS[name]
    slot = st.empty()
    with slot.container(border=True):
        st.subheader(name)
        run_kw = {**kw, **(density_axes(name) if fn is density_scatter else {})}
        args = (name, df, group_col, run_kw, cfg, base_font)
        try:
            preview = render(*args, "png", 150)
        except Exception as e:
            unavailable[name] = e
            slot.empty()
            continue
        st.image(preview)

        safe = file_name(name)
        for col, fmt in zip(st.columns(max(len(export_formats), 1)), export_formats):
            make_file = partial(render, *args, fmt, export_dpi)
            col.download_button(
                f"⬇ {fmt.upper()}",
                make_file() if IN_BROWSER else make_file,
                file_name=f"{safe}.{fmt}",
                mime={"pdf": "application/pdf", "svg": "image/svg+xml",
                      "eps": "application/postscript"}.get(fmt, f"image/{fmt}"),
                key=f"dl_{safe}_{fmt}")

if unavailable:
    st.caption("Indisponibles avec ces données : "
               + " · ".join(f"**{name}** ({why})" for name, why in unavailable.items()))
