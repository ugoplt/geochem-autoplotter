"""
What both interfaces (app.py and web/) offer: the diagrams, and the French names of the options.
"""
import re
import unicodedata

import pandas as pd

from .diagrams import (
    harker, tas, afm, k2o_sio2, anorthite_alkali, shand,
    ree_pattern, ree_normalized, la_yb_yb, eu_anomaly,
    spider_pm, spider_morb, spider_normalized,
    nb_y_zr_y, zr_ti, th_yb_nb_yb, la_yb_nb_yb, cr_ni, zr_nb,
    sr_nd, pb_pb, rb_sr_isochron, sm_nd_isochron,
    sr_y, la_yb, fertility_crossplot, zircon_fertility, zircon_redox,
    apatite_source, apatite_deposit, apatite_porphyry, apatite_halogens,
    boxplot, violin, histogram, correlation_heatmap,
    scatter_matrix, pca_biplot, dendrogram, density_scatter,
    measured_vs_recommended, depth_profile, strat_log,
    enrichment_factor, geoaccumulation, contamination, sediment_quality, piper, schoeller, gibbs, ionic_balance, drinking_water,
)

# name: (function, family, arguments)
DIAGRAMS = {
    "Harker (oxydes vs SiO₂)":                   (harker, "Majeurs", {}),
    "TAS":                                       (tas, "Majeurs", {}),
    "AFM":                                       (afm, "Majeurs", {}),
    "K₂O vs SiO₂":                               (k2o_sio2, "Majeurs", {}),
    "Indice de Shand":                           (shand, "Majeurs", {}),
    "MALI (Frost 2001)":                         (anorthite_alkali, "Majeurs", {}),
    "Spectre, chondrite (McDonough & Sun)":      (ree_pattern, "Terres rares", {"normalization": "mcdonough1995"}),
    "Spectre, chondrite (Boynton)":              (ree_pattern, "Terres rares", {"normalization": "boynton1984"}),
    "Spectre, autre normalisation":              (ree_normalized, "Terres rares", {}),
    "(La/Yb)N vs YbN":                           (la_yb_yb, "Terres rares", {}),
    "Anomalie en Eu":                            (eu_anomaly, "Terres rares", {}),
    "Spider, manteau primitif":                  (spider_pm, "Multi-éléments", {}),
    "Spider, N-MORB":                            (spider_morb, "Multi-éléments", {}),
    "Spider, autre normalisation":               (spider_normalized, "Multi-éléments", {}),
    "Nb/Y vs Zr/Y":                              (nb_y_zr_y, "Traces", {}),
    "Zr/TiO₂ vs Nb/Y":                           (zr_ti, "Traces", {}),
    "Th/Yb vs Nb/Yb (Pearce)":                   (th_yb_nb_yb, "Traces", {}),
    "La/Yb vs Nb/Yb":                            (la_yb_nb_yb, "Traces", {}),
    "Cr vs Ni":                                  (cr_ni, "Traces", {}),
    "Zr vs Nb":                                  (zr_nb, "Traces", {}),
    "Sr-Nd":                                     (sr_nd, "Isotopes", {}),
    "Pb-Pb":                                     (pb_pb, "Isotopes", {}),
    "Isochrone Rb-Sr":                           (rb_sr_isochron, "Isotopes", {}),
    "Isochrone Sm-Nd":                           (sm_nd_isochron, "Isotopes", {}),
    "Sr/Y vs Y":                                 (sr_y, "Fertilité", {}),
    "(La/Yb)N vs Y":                             (la_yb, "Fertilité", {}),
    "Sr/Y vs (La/Yb)N":                          (fertility_crossplot, "Fertilité", {}),
    "Zircon : fertilité (Lu et al. 2016)":       (zircon_fertility, "Fertilité", {}),
    "Zircon : oxydation et température":         (zircon_redox, "Fertilité", {}),
    "Apatite : roche ou gisement":               (apatite_source, "Apatites", {}),
    "Apatite : type de gisement":                (apatite_deposit, "Apatites", {}),
    "Apatite : porphyres et skarns":             (apatite_porphyry, "Apatites", {}),
    "Apatite : F, Cl, OH":                       (apatite_halogens, "Apatites", {}),
    "Profil en profondeur":                      (depth_profile, "Coupes et carottes", {}),
    "Log stratigraphique":                       (strat_log, "Coupes et carottes", {}),
    "Facteur d'enrichissement":                  (enrichment_factor, "Environnement : sols et sédiments", {}),
    "Géoaccumulation (Igeo)":                    (geoaccumulation, "Environnement : sols et sédiments", {}),
    "Contamination (CF, PLI)":                   (contamination, "Environnement : sols et sédiments", {}),
    "Seuils écologiques (TEC, PEC)":             (sediment_quality, "Environnement : sols et sédiments", {}),
    "Piper":                                     (piper, "Environnement : eaux", {}),
    "Schoeller":                                 (schoeller, "Environnement : eaux", {}),
    "Gibbs":                                     (gibbs, "Environnement : eaux", {}),
    "Balance ionique":                           (ionic_balance, "Environnement : eaux", {}),
    "Eau potable (UE, OMS)":                     (drinking_water, "Environnement : eaux", {}),
    "Boîtes à moustaches":                       (boxplot, "Statistiques", {}),
    "Violons":                                   (violin, "Statistiques", {}),
    "Histogrammes":                              (histogram, "Statistiques", {}),
    "Matrice de corrélation":                    (correlation_heatmap, "Statistiques", {}),
    "Matrice de nuages":                         (scatter_matrix, "Statistiques", {}),
    "ACP (biplot)":                              (pca_biplot, "Statistiques", {}),
    "Dendrogramme":                              (dendrogram, "Statistiques", {}),
    "Densité de points (2D)":                    (density_scatter, "Statistiques", {}),
    "Matériaux de référence":                    (measured_vs_recommended, "Qualité des mesures", {}),
}

FAMILIES = list(dict.fromkeys(family for _, family, _ in DIAGRAMS.values()))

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
OUTLINES = {"Noir": "black", "Blanc": "white", "Gris": "#666666", "Couleur du groupe": None}

PALETTE_LABELS = {
    "Okabe-Ito": "Okabe-Ito (daltoniens)", "Tol bright": "Tol vif (daltoniens)",
    "Tol vibrant": "Tol contrasté (daltoniens)", "Tol muted": "Tol doux (daltoniens)",
    "Log": "Coupe géologique (noir, vert, bleu, rouge)",
    "cividis": "Dégradé cividis (daltoniens)", "viridis": "Dégradé viridis",
    "plasma": "Dégradé plasma", "coolwarm": "Dégradé bleu-rouge", "tab10": "Tableau 10",
    "Set1": "Set1", "Dark2": "Dark2", "Greys": "Niveaux de gris",
}

# Beyond this many values a column is not offered for grouping (unreadable legend)
MAX_GROUPS = 30


def group_columns(df) -> list:
    """
    Columns that can color the points: a few distinct texts, or whole numbers that come
    back (a year, a unit). Errors and concentrations are not categories.
    """
    def is_category(values):
        values = values.dropna()
        if not 0 < values.nunique() <= MAX_GROUPS:
            return False
        numbers = pd.to_numeric(values.astype(str).str.lstrip("<> "), errors="coerce")
        if numbers.notna().mean() <= 0.5:
            return True
        return bool((numbers.dropna() % 1 == 0).all()) and 2 * values.nunique() <= len(values)
    return [c for c in df.columns if is_category(df[c])]


# Beyond this many points, only chosen samples are named
MAX_NAMES = 60

# Beyond this many rows the points start smaller and see-through
CROWDED = 300

EXPORT_FORMATS = ["pdf", "png", "svg", "eps"]


def file_name(name) -> str:
    """Plain ASCII: with a "₂" in it, the browser saves the file as "download"."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"\W+", "_", ascii_name).strip("_")
