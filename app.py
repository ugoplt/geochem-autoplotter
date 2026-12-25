"""
geochem-autoplotter — interactive Streamlit app.

Run with:
    streamlit run app.py
"""
import io
import json
import re
import sys
import threading
import zipfile
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

import geochem
from geochem.catalog import (
    CROWDED, DIAGRAMS, EXPORT_FORMATS, FAMILIES, FILL_LABELS, MAX_GROUPS, MAX_NAMES,
    OUTLINES, PALETTE_LABELS, SHAPE_LABELS, file_name, group_columns,
)
from geochem.diagrams import (
    boxplot, contamination, density_scatter, depth_profile, strat_log, enrichment_factor, geoaccumulation, histogram, measured_vs_recommended, pca_biplot, rb_sr_isochron, sediment_quality, drinking_water,
    ree_normalized, scatter_matrix, sm_nd_isochron, spider_normalized, sr_nd, violin,
)
from geochem.diagrams.environment import BACKGROUNDS, DEEPEST, metals_of, references_of
from geochem.diagrams.facies import ENVIRONMENTS
from geochem.diagrams.pictos import PICTOS
from geochem.diagrams.thresholds import GUIDELINES
from geochem.diagrams.water import is_water
from geochem.diagrams.profile import BAND, profile_columns
from geochem.diagrams.standards import REE_STANDARDS, SPIDER_STANDARDS, STANDARDS
from geochem.customize import customize, PlotConfig
from geochem.diagrams.stats import _chemistry_cols, group_colors
from geochem.initial import EARTH_AGE, missing_for_age
from geochem.markers import symbol_chart
from geochem.recognizer import TITLES
from geochem.reference_materials import MATERIALS, materials_of
from geochem.style import PALETTES, palette_colors
from examples import zircon_alaska


SHAPE_NAMES, FILL_NAMES = list(SHAPE_LABELS), list(FILL_LABELS)
VARIED = "Au choix par groupe"
CLR = "Log-ratios centrés (clr)"


# Example → (column to color by, category to open)
EXAMPLES = {"Roches totales": ("Rock_type", "Majeurs"),
            "Grand Canyon": ("Group", "Majeurs"),
            "Arizona": ("Rock_type", "Majeurs"),
            "Ophiolite d'Oman": ("Rock_type", "Majeurs"),
            "Isochrones d'Arizona": ("Sample", "Isotopes"),
            "Carottes de sédiments": ("Site", "Coupes et carottes"),
            "Eaux du Yucatán": ("Zone", "Environnement : eaux"),
            "Apatites de Taurus (USGS)": ("Description", "Apatites"),
            "Zircons d'Alaska (USGS)": ("Période", "Fertilité")}

# Published tables, credited in examples/published/README.md: (file, credit)
PUBLISHED = {
    "Grand Canyon": ("grand_canyon.csv", "31 roches : Cruz (2025), CC BY 4.0, "
                     "[doi:10.5281/zenodo.16754507](https://doi.org/10.5281/zenodo.16754507), "
                     "[doi:10.5281/zenodo.17218697](https://doi.org/10.5281/zenodo.17218697)"),
    "Arizona": ("arizona_granites.csv", "526 roches magmatiques : Lamont (2024), CC BY 4.0, "
                "[doi:10.5281/zenodo.13763104](https://doi.org/10.5281/zenodo.13763104)"),
    "Isochrones d'Arizona": ("arizona_micas.csv", "254 analyses Rb-Sr de 5 roches : Lamont (2024), "
                             "CC BY 4.0, [doi:10.5281/zenodo.13763104]"
                             "(https://doi.org/10.5281/zenodo.13763104)"),
    "Carottes de sédiments": ("stockholm_sediments.csv", "9 carottes côtières : Paul et al. (2024), CC BY 4.0, "
                              "[doi:10.5281/zenodo.12759164](https://doi.org/10.5281/zenodo.12759164)"),
    "Eaux du Yucatán": ("yucatan_groundwater.csv", "359 eaux : Narvaez-Montoya et al. (2025), CC BY 4.0, "
                        "[doi:10.5281/zenodo.15604505](https://doi.org/10.5281/zenodo.15604505)"),
    "Apatites de Taurus (USGS)": ("taurus_apatite.csv", "429 grains d'un porphyre et de ses alentours : Kelley et al. (2022), "
                                  "[doi:10.5066/P99KTPHU](https://doi.org/10.5066/P99KTPHU)"),
    "Ophiolite d'Oman": ("oman_ophiolite.csv", "66 roches : VanTongeren et al. (2021), CC0, "
                         "[doi:10.5061/dryad.c59zw3r6v](https://doi.org/10.5061/dryad.c59zw3r6v)"),
}


# ── Page config ─────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Geochem Autoplotter", page_icon="🌋", layout="wide")
st.title("🌋 Geochem Autoplotter")
st.caption("Tableur → diagrammes géochimiques de qualité publication, en direct.")


# ── Settings kept from one session to the next ──────────────────────────────────
# Their keys start with "s_". A file read at the end of the page waits in "_restore":
# a value can only be set before its widget is drawn.
st.session_state.update({k: v for k, v in st.session_state.pop("_restore", {}).items()
                         if k.startswith("s_")})


def kept(widget, label, key, default, *args, valid=None, **kwargs):
    """
    A widget whose value can be saved. It goes back to its default when this default
    changes (a new palette gives new colors) or when a file holds an unusable value.
    """
    key, state = f"s_{key}", st.session_state
    try:
        usable = key in state and (valid is None or bool(valid(state[key])))
    except TypeError:
        usable = False
    # hidden widgets lose their value, and only these markers stay
    if not usable or state.get(f"default_{key}", default) != default:
        state[key] = default
    state[f"default_{key}"] = default
    return widget(label, *args, key=key, **kwargs)


def kept_slider(label, key, default, low, high, step=None, where=st, **kwargs):
    return kept(where.slider, label, key, default, low, high, step=step,
                valid=lambda v: type(v) in (int, float) and low <= v <= high, **kwargs)


def kept_choice(label, key, options, default=None, where=st, **kwargs):
    options = list(options)
    return kept(where.selectbox, label, key, options[0] if default is None else default,
                options, valid=lambda v: v in options, **kwargs)


def kept_check(label, key, default=False, **kwargs):
    return kept(st.checkbox, label, key, default, valid=lambda v: isinstance(v, bool), **kwargs)


def kept_color(label, key, default, where=st, **kwargs):
    return kept(where.color_picker, label, key, default,
                valid=lambda v: re.fullmatch("#[0-9a-fA-F]{6}", v), **kwargs)


# ── 1. Data loading ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("1 · Données")
    uploaded = st.file_uploader("Tableur (CSV ou Excel)", type=["csv", "xlsx", "xls", "txt", "tsv"])
    example = None if uploaded else st.selectbox("Ou un exemple", EXAMPLES, key="example")
    if example == "Zircons d'Alaska (USGS)":
        st.caption("852 grains, 54 échantillons : Kreiner & Vazquez (2022), "
                   "[doi:10.5066/P9Q6GYMH](https://doi.org/10.5066/P9Q6GYMH)")
    elif example in PUBLISHED:
        st.caption(PUBLISHED[example][1])


@st.cache_data(show_spinner=False)
def _load_dataset(data: bytes, name: str, sheet: str | None = None):
    """Use the robust geochem.load() loader (handles messy real-world files)."""
    import tempfile, os
    suffix = Path(name).suffix or ".csv"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tf:
        tf.write(data)
        tmp_path = tf.name
    try:
        return geochem.load(tmp_path, sheet)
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
    file = f"published/{PUBLISHED[name][0]}" if name in PUBLISHED else "sample_data.csv"
    rocks = geochem.load(Path(__file__).parent / "examples" / file)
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
    if len(dataset.sheets) > 1:
        sheet = st.sidebar.selectbox("Feuille", dataset.sheets, dataset.sheets.index(dataset.sheet)
                                     if dataset.sheet in dataset.sheets else 0)
        if sheet != dataset.sheet:
            dataset = _load_dataset(uploaded.getvalue(), uploaded.name, sheet)
    df = dataset.canonical_df(keep=dataset.unknown)   # kept as labels, to color by them

if dataset.notes:
    st.info("**À la lecture du fichier**\n\n" + "\n".join(f"- {note}" for note in dataset.notes))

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
    group_options = ["(aucun)"] + group_columns(df)
    default_grp, default_category = EXAMPLES.get(example, ("Rock_type", "Majeurs"))
    default_grp = next((g for g in (default_grp, "Group", TITLES) if g in group_options), "(aucun)")
    group_col = kept_choice("Colorer par", "group", group_options, default_grp,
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

every_analysis = df                      # the comparison with the reference materials keeps them
found_materials = materials_of(df)
if 0 < found_materials.notna().sum() < len(df):
    counts = found_materials.value_counts()
    if st.sidebar.checkbox("Retirer les matériaux de référence", key=f"hide_materials_{example}",
                           help=", ".join(f"{MATERIALS[k].name} ({n})" for k, n in counts.items())
                                + ". Ils restent dans « Qualité des mesures »."):
        df = df[found_materials.isna()].reset_index(drop=True)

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
        custom_title = kept(st.text_input, "Titre (vide = défaut)", "title", "",
                            valid=lambda v: isinstance(v, str))
        title_size = kept_slider("Taille du titre", "title_size", 12, 8, 24)
        title_bold = kept_check("Titre en gras", "title_bold", True)
        font_family = kept_choice("Police", "font", ["sans-serif", "serif", "Carlito", "Arial", "Helvetica",
                                                     "DejaVu Sans", "Times New Roman"])
        base_font = kept_slider("Taille de police (axes/ticks)", "font_size", 10, 6, 18)
    with st.expander("Axes"):
        label_size = kept_slider("Taille des labels d'axes", "label_size", 11, 6, 20)
        tick_size = kept_slider("Taille des ticks", "tick_size", 9, 6, 18)
        show_grid = kept_check("Afficher la grille", "grid")
        bands = kept_check("Titres en bandeaux, cadres épais (style poster)", "bands")
        band_color = kept_color("Couleur des bandeaux", "band_color", BAND)
    with st.expander("Points (forme · intérieur · couleur · taille · opacité)",
                     expanded=bool(group_col)):
        show_symbols = st.toggle("Voir tous les symboles")
        crowded = len(df) > CROWDED
        marker_size = kept_slider("Taille", "size", 25 if crowded else 50, 5, 200)
        marker_alpha = kept_slider("Opacité", "alpha", 0.75 if crowded else 1.0, 0.1, 1.0, 0.05,
                                   help="Le format EPS ne connaît pas la transparence.")
        c1, c2 = st.columns([3, 2])
        outline = kept_choice("Contour des points pleins", "outline", OUTLINES, where=c1)
        outline_width = kept(c2.number_input, "Épaisseur", "outline_width", 0.8, 0.0, 4.0,
                             step=0.2, valid=lambda v: 0 <= v <= 4,
                             help="Aussi le trait des points vides. "
                                  "0 : points pleins sans contour.")
        all_fill = kept_choice("Remplissage", "fill", [*FILL_LABELS, VARIED])
        group_styles = {}
        if group_col:
            all_shape = kept_choice("Formes", "shape", [VARIED, *SHAPE_LABELS])
            palette = kept_choice("Palette", "palette", PALETTES, format_func=PALETTE_LABELS.get,
                                  help="Dégradés : pour des groupes ordonnés (âge, profondeur).")
            by_group = kept_check("Taille et opacité par groupe", "by_group")
            geochem.apply_publication_style()
            with plt.rc_context({"axes.prop_cycle":
                                 plt.cycler(color=palette_colors(palette, df[group_col].nunique()))}):
                default_colors = group_colors(df, group_col)
            for i, (g, default_color) in enumerate(default_colors.items()):
                c1, c2 = st.columns([1, 4])
                color = kept_color("Couleur", f"col_{g}", default_color, where=c1,
                                   label_visibility="collapsed")
                c2.markdown(f"**{g}**")
                shape = kept_choice("Forme", f"shape_{g}", SHAPE_LABELS,
                                    SHAPE_NAMES[i % len(SHAPE_NAMES)] if all_shape == VARIED
                                    else all_shape, where=c2, label_visibility="collapsed")
                fill = kept_choice("Intérieur", f"fill_{g}", FILL_LABELS,
                                   FILL_NAMES[i % len(FILL_NAMES)] if all_fill == VARIED
                                   else all_fill, where=c2, label_visibility="collapsed")
                style = {"color": color, "marker": SHAPE_LABELS[shape],
                         "fill": FILL_LABELS[fill]}
                if by_group:
                    c1, c2 = st.columns(2)
                    style["size"] = kept_slider(f"Taille {g}", f"size_{g}", marker_size,
                                                5, 200, where=c1)
                    style["alpha"] = kept_slider(f"Opacité {g}", f"alpha_{g}", marker_alpha,
                                                 0.1, 1.0, 0.05, where=c2)
                group_styles[str(g)] = style
            marker_shape = marker_color = marker_fill = None
        else:
            marker_shape = SHAPE_LABELS[kept_choice("Forme", "one_shape", SHAPE_LABELS)]
            marker_color = kept_color("Couleur des points", "one_color", "#0072B2")
            marker_fill = FILL_LABELS.get(all_fill, "full")
    with st.expander("Noms des échantillons"):
        point_names, names_size = {}, 7
        if st.checkbox("Nommer les points"):
            text_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
            text_cols.sort(key=lambda c: c != "Sample")
            name_col = st.selectbox("Colonne des noms", text_cols) if text_cols else None
            names = df[name_col] if name_col else df.index.to_series()
            names = names.astype(str).where(names.notna(), "")
            chosen = st.multiselect("Lesquels (vide : tous)", [n for n in names.unique() if n])
            names_size = kept_slider("Taille des noms", "names_size", 7, 4, 14)
            if not chosen and len(df) > MAX_NAMES:
                st.info(f"Plus de {MAX_NAMES} analyses : choisis celles à nommer.")
            else:
                def written(rows):
                    return [n if n and (not chosen or n in chosen) else None for n in names[rows]]

                point_names = ({str(g): written(i) for g, i in df.groupby(group_col).groups.items()}
                               if group_col else {"": written(df.index)})
    with st.expander("Statistiques"):
        chemistry = [c for c in _chemistry_cols(df) if df[c].notna().any()]
        elements = kept(st.multiselect, "Éléments (vide : choix automatique)", "elements", [],
                        chemistry, valid=lambda v: set(v) <= set(chemistry),
                        help="Pour les boîtes, violons et histogrammes. "
                             "La matrice prend les 6 premiers.")
        pca_data = kept_choice("Données de l'ACP", "pca", ["Concentrations", CLR],
                               help="Des concentrations somment à 100 % : quand l'une monte, "
                                    "les autres baissent. Les log-ratios évitent ces fausses "
                                    "corrélations.")
        # {diagram: arguments}
        options = {pca_biplot: {"transform": "clr" if pca_data == CLR else "none"}}
        for fn, usable, start in ((ree_normalized, REE_STANDARDS, "PAAS_McLennan1989"),
                                  (spider_normalized, SPIDER_STANDARDS, "CI_Palme2014")):
            options[fn] = {"standard": st.selectbox(
                "Autre normalisation, " + ("spectre" if fn is ree_normalized else "spider"),
                usable, usable.index(start), key=f"norm_{fn.__name__}",
                format_func=lambda k: f"{STANDARDS[k].label}, {STANDARDS[k].reference}")}
        ways = {"Tels quels": None}
        if not missing_for_age(df, 0, dataset.initial):
            ways["À un âge donné"] = 0
        if not missing_for_age(df, "Age", dataset.initial):
            ways["À l'âge de chaque analyse"] = "Age"
        if len(ways) > 1:
            age = ways[st.selectbox("Rapports Sr et Nd", ways, key="age_way",
                                    help="Rapports initiaux et εNd(t). Les analyses sans âge, "
                                         "Rb ou Sm ne sont pas tracées.")]
            if age == 0:
                age = st.number_input("Âge (Ma)", 0.0, float(EARTH_AGE), 0.0, key="age_ma") or None
            options[sr_nd] = {"age": age, "initial": dataset.initial}
        if {"87Rb/86Sr", "147Sm/144Nd"} & set(df) or {"Rb", "Sr", "87Sr/86Sr"} <= set(df):
            by_group = bool(group_col) and st.checkbox(
                "Une isochrone par groupe", example == "Isochrones d'Arizona",
                key=f"iso_group_{example}",
                help="Une isochrone n'a de sens que pour des roches ou minéraux formés ensemble.")
            x_error = st.number_input("Incertitude sur ⁸⁷Rb/⁸⁶Sr et ¹⁴⁷Sm/¹⁴⁴Nd (%, 2σ)", 0.01, 20.0, 1.0,
                                      key="iso_x", help="Là où le tableau n'en donne pas.")
            y_error = st.number_input("Incertitude sur ⁸⁷Sr/⁸⁶Sr et ¹⁴³Nd/¹⁴⁴Nd (%, 2σ)", 0.0001, 1.0, 0.003,
                                      format="%.4f", key="iso_y")
            options |= {fn: {"by_group": by_group, "x_error": x_error, "y_error": y_error,
                             "initial": dataset.initial} for fn in (rb_sr_isochron, sm_nd_isochron)}
        if elements:
            options |= {fn: {"elements": elements} for fn in (boxplot, violin, histogram)}
        if len(elements) > 1:
            options[scatter_matrix] = {"elements": elements[:6]}
    if {"Depth", "Height"} & set(df):
        with st.expander("Coupe ou carotte", expanded=True):
            cores = sorted(df[group_col].dropna().astype(str).unique()) if group_col else []
            core = st.selectbox("Carotte", [None, *cores], key="core",
                                format_func=lambda c: c or "Toutes ensemble") if len(cores) > 1 else None
            columns = st.multiselect("Colonnes (vide : choix automatique, 10 au plus)", profile_columns(df), key="columns")
            marks = st.text_area("Événements, un par ligne", key="marks", placeholder="2,5 - 3 : Zone 1\n5 : Niveau 2",
                                 help="Une profondeur ou un intervalle, puis son nom.")
            options[depth_profile] = {"unit": dataset.level_unit, "only": core, "elements": columns,
                                      "marks": marks, "band": band_color}
        with st.expander("Log stratigraphique"):
            typed = {key: st.text_area(label, key=key, placeholder=example, help=help) for key, label, example, help in (
                ("curves", "Courbes, une colonne par ligne", "d13C bulk + d13C n-C27\nHg : 50\nHg/TOC si TOC > 0.5",
                 "A + B : même axe. A/B : rapport. A : 50 : ligne de référence. A : 0 à 1 : bande. A log : échelle logarithmique."),
                ("ages", "Âges géologiques", "10 - 13 : Turonien\n13 - 18 : Cénomanien",
                 "L'intervalle et l'étage : la série et le système s'ajoutent, avec les couleurs de la charte internationale."),
                ("layers", "Colonnes de gauche", "Étage\n10 - 18 : Étage 1\nFormation\n10 - 14 : Formation A",
                 "Un titre, puis ses intervalles."),
                ("beds", "Lithologie", "10 - 12 : sable, glauconie\n12 - 12.5 : lignite, niveau 1", "Un banc par ligne."),
                ("facies", "Faciès", "10 - 12 : barre de méandre, stratifications en auge\n12 - 15 : plaine d'inondation, racines",
                 "L'intervalle, le faciès, puis ses pictos. Le milieu de dépôt suit le faciès."),
                ("log_marks", "Repères", "11 - 12 : Zone 1\nHg | 13 : Pic 1\nd13C bulk | 15 - 14 : Baisse",
                 "Bandeau, repère sur une courbe, ou flèche."))}
            sizes = {name: st.slider(label, low, high, start, key=f"log_{name}") / 2.54 for name, label, low, high, start in (
                ("height", "Hauteur de la coupe (cm)", 5.0, 60.0, 16.0), ("curve_width", "Largeur des courbes (cm)", 1.5, 12.0, 4.2),
                ("log_width", "Largeur de la lithologie (cm)", 1.0, 8.0, 2.0),
                ("layer_width", "Largeur des colonnes de gauche (cm)", 0.5, 5.0, 1.1))}
            with st.popover("Bibliothèque de faciès"):
                shelf = st.selectbox("Milieu de dépôt", ENVIRONMENTS, format_func=lambda e: e.french, key="milieu")
                st.dataframe([{"Faciès": f.french, "Pictos habituels": ", ".join(PICTOS[p].french for p in f.pictos)} for f in shelf.facies], hide_index=True)
            options[strat_log] = {
                "unit": dataset.level_unit, "only": core, "marks": typed.pop("log_marks"), **typed, **sizes,
                "key": st.text_area("Légende des motifs", key="log_key", placeholder="coquilles : Coquilles d'Unio #1F6FB2",
                                    help="Un motif, son nom, sa couleur. Rien après « : » le retire."),
                "key_place": st.selectbox("Place de la légende", ["bottom", "right", "none"], key="log_key_place",
                                          format_func={"bottom": "En bas", "right": "À droite", "none": "Sans légende"}.get),
                "age_ranks": st.selectbox("Colonnes des âges", ["period epoch age", "epoch age", "period age", "era period epoch age", ""], key="log_age_ranks",
                                          format_func={"period epoch age": "Système, série, étage", "epoch age": "Série, étage", "period age": "Système, étage",
                                                       "era period epoch age": "Érathème, système, série, étage", "": "Seulement ce qui est tapé"}.get),
                "facies_text": st.selectbox("Colonne des faciès", ["auto", "name", "code"], key="log_facies_text", format_func={
                    "auto": "Nom, ou code si trop petit", "name": "Toujours le nom", "code": "Toujours le code"}.get),
                "facies_environment": st.checkbox("Colonne des milieux", True, key="log_facies_environment"),
                "language": st.selectbox("Langue du log", ["en", "fr"], key="log_language", format_func={"en": "Anglais", "fr": "Français"}.get),
                "window": st.text_input("Montrer seulement", key="log_window", placeholder="12 - 14"),
                "points": st.checkbox("Montrer les points", True, key="log_points"),
                "text": base_font, "heading": label_size, "tick_size": tick_size, "header": band_color if bands else None}
    if metals_of(df) and not is_water(df):
        with st.expander("Pollution des sols et sédiments"):
            background = st.selectbox(
                "Fond géochimique", [*BACKGROUNDS, *([DEEPEST] if {"Depth", "Height"} & set(df) else [])], key="background",
                format_func=lambda b: "Fond de chaque carotte" if b == DEEPEST else BACKGROUNDS[b].label)
            reference = st.selectbox("Élément de référence", [None, *references_of(df)], key="reference",
                                     format_func=lambda e: e or "Automatique",
                                     help="Pour le facteur d'enrichissement : corrige de la taille des grains.")
            metals = st.multiselect("Métaux (vide : tous)", metals_of(df, background), key="metals")
            shared = {"background": background, "elements": metals}
            options |= {enrichment_factor: {**shared, "reference": reference}, geoaccumulation: shared, contamination: shared,
                        sediment_quality: {"elements": metals}}
    if is_water(df):
        with st.expander("Eau potable"):
            options |= {drinking_water: {"guideline": st.selectbox("Limites", list(GUIDELINES), key="guideline",
                                                                  format_func=lambda g: GUIDELINES[g].label)}}
    with st.expander("Légende"):
        legend_loc = kept_choice("Position de la légende", "legend_loc",
                                 ["best", "upper right", "upper left",
                                  "lower right", "lower left"])
        legend_size = kept_slider("Taille de la légende", "legend_size", 9, 6, 16)
        if strat_log in options:
            options[strat_log]["key_size"] = legend_size
    with st.expander("Export"):
        export_formats = kept(st.multiselect, "Formats de téléchargement", "formats",
                              ["pdf", "png"], EXPORT_FORMATS,
                              valid=lambda v: set(v) <= set(EXPORT_FORMATS))
        export_dpi = kept_slider("Résolution (DPI, pour PNG)", "dpi", 300, 72, 600)
    with st.expander("Enregistrer mes réglages"):
        st.caption("Pour retrouver le même style plus tard, ou sur un autre tableau. "
                   "Le fichier contient le nom des groupes, pas les analyses.")
        st.download_button(
            "⬇ Enregistrer les réglages",
            json.dumps({k: v for k, v in st.session_state.items() if k.startswith("s_")},
                       ensure_ascii=False, indent=1),
            file_name="reglages.json", mime="application/json", on_click="ignore")
        saved = st.file_uploader("Reprendre des réglages", type="json")
        if saved and st.session_state.get("settings_file") != saved.file_id:
            st.session_state["settings_file"] = saved.file_id      # once, not at every run
            try:
                st.session_state["_restore"] = dict(json.loads(saved.getvalue()))
            except (ValueError, TypeError):
                st.error("Ce fichier ne contient pas de réglages.")
            else:
                st.rerun()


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
    cfg.band_color = band_color if bands else None
    if show_grid and not bands:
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
    cfg.point_names = point_names
    cfg.point_names_fontsize = names_size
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
category = st.radio("Catégorie", FAMILIES, index=FAMILIES.index(default_category),
                    horizontal=True, label_visibility="collapsed")
cfg = build_config()


def table_for(fn) -> pd.DataFrame:
    return every_analysis if fn is measured_vs_recommended else df


def zip_all_figures() -> tuple[bytes, int]:
    """Every diagram the data allow, in the chosen formats."""
    buf, n = io.BytesIO(), 0
    bar = st.progress(0.0)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, (name, (fn, cat, kw)) in enumerate(DIAGRAMS.items()):
            bar.progress(i / len(DIAGRAMS), text=name)
            kw = {**kw, **options.get(fn, {})}
            try:
                files = {fmt: render(name, table_for(fn), group_col, kw, cfg, base_font, fmt, export_dpi)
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
        run_kw = {**kw, **options.get(fn, {}),
                  **(density_axes(name) if fn is density_scatter else {})}
        args = (name, table_for(fn), group_col, run_kw, cfg, base_font)
        try:
            preview = render(*args, "png", 150)
        except Exception as e:
            unavailable[name] = e
            slot.empty()
            continue
        st.image(preview)

        safe = file_name(name)
        for col, fmt in zip(st.columns(max(len(export_formats), 1)), export_formats):
            col.download_button(
                f"⬇ {fmt.upper()}",
                partial(render, *args, fmt, export_dpi),       # written when clicked
                file_name=f"{safe}.{fmt}",
                mime={"pdf": "application/pdf", "svg": "image/svg+xml",
                      "eps": "application/postscript"}.get(fmt, f"image/{fmt}"),
                key=f"dl_{safe}_{fmt}")

if unavailable:
    st.caption("Indisponibles avec ces données : "
               + " · ".join(f"**{name}** ({why})" for name, why in unavailable.items()))
