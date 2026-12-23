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
from geochem.markers import symbol_chart
from geochem.style import PALETTES, palette_colors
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
# In dealing order: the first ones are the easiest to tell apart
SHAPE_LABELS = {
    "● Cercle": "o", "■ Carré": "s", "▲ Triangle": "^", "◆ Losange": "D",
    "▼ Triangle bas": "v", "★ Étoile": "*", "✚ Plus épais": "P", "✖ Croix épaisse": "X",
    "⬟ Pentagone": "p", "⬢ Hexagone": "h", "◀ Triangle gauche": "<", "▶ Triangle droit": ">",
    "♦ Losange fin": "d", "⬣ Hexagone couché": "H", "⯃ Octogone": "8",
    "✦ Étoile à 4 branches": "star4", "✶ Étoile à 6 branches": "star6",
    "✷ Étoile à 8 branches": "star8", "◓ Dôme": "dome", "◒ Coupe": "bowl",
    "× Croix": "x", "+ Plus": "+", "✳ Astérisque": "asterisk",
    "Y Trépied bas": "1", "⅄ Trépied haut": "2",
}
FILL_LABELS = {
    "● Plein": "full", "○ Vide": "open", "◎ Anneau": "ring", "⊙ Point au centre": "dot",
    "◐ Demi-plein": "half", "◍ Pastel": "light", "◯ Fond blanc": "white",
}
VARIED = "Au choix par groupe"
OUTLINES = {"Noir": "black", "Blanc": "white", "Gris": "#666666", "Couleur du groupe": None}

# Beyond this many values a column is not offered for grouping (unreadable legend)
MAX_GROUPS = 30

# Beyond this many rows the points start smaller and see-through
CROWDED = 300

PALETTE_LABELS = {
    "Okabe-Ito": "Okabe-Ito (daltoniens)", "Tol bright": "Tol vif (daltoniens)",
    "Tol vibrant": "Tol contrasté (daltoniens)", "Tol muted": "Tol doux (daltoniens)",
    "cividis": "Dégradé cividis (daltoniens)", "viridis": "Dégradé viridis",
    "plasma": "Dégradé plasma", "coolwarm": "Dégradé bleu-rouge", "tab10": "Tableau 10",
    "Set1": "Set1", "Dark2": "Dark2", "Greys": "Niveaux de gris",
}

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


@st.cache_resource
def _matplotlib_lock():
    """matplotlib is not thread-safe, and every visitor of the app is a thread."""
    return threading.RLock()


@st.cache_data(show_spinner=False)
def _symbol_chart() -> bytes:
    with _matplotlib_lock():
        geochem.apply_publication_style()
        fig = symbol_chart(names={code: name.split(" ", 1)[1] for name, code in SHAPE_LABELS.items()},
                           fill_names={code: name.split(" ", 1)[1].replace(" ", "\n")
                                       for name, code in FILL_LABELS.items()})
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=160, bbox_inches="tight")
        plt.close(fig)
    return buf.getvalue()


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
    with st.expander("Points (forme · intérieur · couleur · taille · opacité)",
                     expanded=bool(group_col)):
        show_symbols = st.toggle("Voir tous les symboles")
        crowded = len(df) > CROWDED
        marker_size = st.slider("Taille", 5, 200, 25 if crowded else 50)
        marker_alpha = st.slider("Opacité", 0.1, 1.0, 0.75 if crowded else 1.0, 0.05,
                                 help="Le format EPS ne connaît pas la transparence.")
        c1, c2 = st.columns([3, 2])
        outline = c1.selectbox("Contour des points pleins", OUTLINES)
        outline_width = c2.number_input("Épaisseur", 0.0, 4.0, 0.8, 0.2,
                                        help="Aussi le trait des points vides. "
                                             "0 : points pleins sans contour.")
        all_fill = st.selectbox("Remplissage", [*FILL_LABELS, VARIED])
        group_styles = {}
        if group_col and group_col in df.columns:
            all_shape = st.selectbox("Formes", [VARIED, *SHAPE_LABELS])
            palette = st.selectbox("Palette", PALETTES, format_func=PALETTE_LABELS.get,
                                   help="Dégradés : pour des groupes ordonnés "
                                        "(âge, profondeur).")
            by_group = st.checkbox("Taille et opacité par groupe")
            geochem.apply_publication_style()
            names = [str(g) for g in df[group_col].dropna().unique()]
            with plt.rc_context({"axes.prop_cycle":
                                 plt.cycler(color=palette_colors(palette, len(names)))}):
                default_colors = group_colors(df, group_col)
            # A new choice for all groups gives new keys: it replaces what was set one by one
            for i, (g, default_color) in enumerate(default_colors.items()):
                c1, c2 = st.columns([1, 4])
                color = c1.color_picker("Couleur", default_color, key=f"col_{palette}_{g}",
                                        label_visibility="collapsed")
                c2.markdown(f"**{g}**")
                shape = c2.selectbox(
                    "Forme", SHAPE_LABELS, key=f"shp_{all_shape}_{g}",
                    index=(i % len(SHAPE_LABELS) if all_shape == VARIED
                           else list(SHAPE_LABELS).index(all_shape)),
                    label_visibility="collapsed")
                fill = c2.selectbox(
                    "Intérieur", FILL_LABELS, key=f"fil_{all_fill}_{g}",
                    index=(i % len(FILL_LABELS) if all_fill == VARIED
                           else list(FILL_LABELS).index(all_fill)),
                    label_visibility="collapsed")
                style = {"color": color, "marker": SHAPE_LABELS[shape],
                         "fill": FILL_LABELS[fill]}
                if by_group:
                    c1, c2 = st.columns(2)
                    style["size"] = c1.slider(f"Taille {g}", 5, 200, marker_size,
                                              key=f"siz_{marker_size}_{g}")
                    style["alpha"] = c2.slider(f"Opacité {g}", 0.1, 1.0, marker_alpha, 0.05,
                                               key=f"opa_{marker_alpha}_{g}")
                group_styles[str(g)] = style
            marker_shape = marker_color = marker_fill = None
        else:
            marker_shape = SHAPE_LABELS[st.selectbox("Forme", SHAPE_LABELS)]
            marker_color = st.color_picker("Couleur des points", "#0072B2")
            marker_fill = FILL_LABELS.get(all_fill, "full")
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
    cfg.marker_fill = marker_fill
    cfg.marker_alpha = marker_alpha
    cfg.group_styles = group_styles
    cfg.marker_edgecolor = OUTLINES[outline]
    cfg.marker_edgewidth = outline_width
    cfg.legend.loc = legend_loc
    cfg.legend.fontsize = legend_size
    return cfg


# ── 4. Diagram selection & live preview ─────────────────────────────────────────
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


if show_symbols:
    st.image(_symbol_chart(), width=720)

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
