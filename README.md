# geochem-autoplotter

Génère automatiquement des diagrammes géochimiques de qualité publication à partir
de n'importe quel tableur (CSV ou Excel), quels que soient les noms de colonnes.

## Fonctionnalités

- **Reconnaissance automatique des colonnes** — ~150 éléments/oxydes avec leurs
  variantes (FR/EN, abréviations, unités, fautes de frappe). `Nickel`→Ni,
  `SiO2 (wt%)`→SiO2, `Fe2O3T`→Fe2O3… Correspondance exacte puis *fuzzy matching*.
- **Format LA-ICP-MS / iolite** — colonnes type `Mg24_ppm_mean`, `Ce140_ppm_mean`
  reconnues (masse isotopique retirée → Mg, Ce). Les colonnes d'incertitude
  (`_2SE`, `_LOD`), de ratios et de datation U-Pb (`Final…`, `age`, `/`) sont
  automatiquement écartées. Quand plusieurs colonnes désignent le même élément,
  la plus remplie est conservée.
- **Tous les diagrammes standards** générés selon les données disponibles.
- **Style publication** par défaut (300 DPI, PDF vectoriel, palette colorblind-safe).
- **Personnalisation fine** de tous les éléments (axes, police, titre, légende…).

## Installation

```bash
pip install -r requirements.txt
```

## Application interactive (aperçu en direct)

```bash
streamlit run app.py
```

Upload d'un tableur → reconnaissance des colonnes → aperçu live de tous les
diagrammes disponibles, organisés par onglets (Majeurs, REE, Spider, Traces,
Isotopes). Contrôles de mise en forme dans la barre latérale (titre, police,
axes, marqueurs, légende) appliqués en temps réel. Boutons de téléchargement
PDF / PNG / SVG / EPS pour chaque figure.

## Utilisation rapide (ligne de commande)

```bash
# Génère tous les diagrammes possibles
python main.py mon_tableau.xlsx

# Avec couleurs par lithologie, sortie PDF + PNG
python main.py data.csv --group Rock_type --out figures/ --fmt pdf png

# Juste voir la reconnaissance des colonnes
python main.py data.csv --summary
```

## Utilisation en script

```python
import geochem

ds = geochem.load("data.xlsx")
print(ds.summary())                      # rapport de reconnaissance

# Auto : tous les diagrammes
geochem.diagrams.auto_plot_all(ds, output_dir="figures", group_col="Rock_type")

# Ou un diagramme précis
df = ds.canonical_df()
fig = geochem.diagrams.tas(df, group_col="Rock_type")
```

## Diagrammes disponibles

| Catégorie | Fonctions |
|-----------|-----------|
| **Majeurs** | `harker`, `tas`, `afm`, `k2o_sio2`, `shand`, `anorthite_alkali` (MALI) |
| **REE** | `ree_pattern` (chondrite), `la_yb_yb`, `eu_anomaly` |
| **Spider** | `spider_pm` (manteau primitif), `spider_morb` (N-MORB) |
| **Traces** | `nb_y_zr_y`, `zr_ti`, `th_yb_nb_yb`, `la_yb_nb_yb`, `cr_ni`, `zr_nb` |
| **Isotopes** | `sr_nd`, `pb_pb` |
| **Fertilité** | `sr_y`, `la_yb`, `fertility_crossplot` |
| **Stats** | `boxplot`, `violin`, `histogram`, `density_scatter`, `correlation_heatmap`, `scatter_matrix`, `pca_biplot`, `dendrogram` |

Les figures **Fertilité** (Sr/Y vs Y, (La/Yb)N vs Y, et leur cross-plot) servent
à discriminer les magmas hydratés/profonds « adakitiques » fertiles pour les
systèmes porphyriques. ⚠️ Les seuils par défaut (Sr/Y > 40, (La/Yb)N > 20) sont
des conventions **roche totale** ; pour la chimie minérale (apatite, zircon) les
valeurs diffèrent — passe ton propre `threshold=` ou `show_threshold=False`.

Les figures **Stats** explorent la distribution et la structure des données :
box plots, **violons avec points individuels superposés** (densité dans la
distribution), histogrammes — ces trois passent en **échelle log automatique**
quand un élément couvre plusieurs ordres de grandeur (`log="auto"|True|False`) — **densité de points 2D** (hexbin, axes X/Y au choix
dans l'appli — idéal pour les gros jeux où les points se chevauchent), matrice de
corrélation (Pearson), matrice de nuages, **ACP biplot** (PC1/PC2 + loadings des
variables) et **dendrogramme** (classification hiérarchique de Ward).

Références : Le Bas (1986), Irvine & Baragar (1971), Peccerillo & Taylor (1976),
Frost (2001), Sun & McDonough (1989), McDonough & Sun (1995), Boynton (1984),
Winchester & Floyd (1977), Pearce (2008).

## Personnalisation

Toute figure retournée peut être affinée avec `customize()`.

### Méthode A — raccourcis clavier (rapide)

```python
from geochem.customize import customize

fig = geochem.diagrams.tas(df, group_col="Rock_type")
customize(fig,
    title="Suite volcanique — TAS", title_fontsize=14, title_weight="bold",
    xlabel=r"SiO$_2$ (wt%)", ylabel=r"Na$_2$O + K$_2$O (wt%)",
    xlim=(40, 80), ylim=(0, 14),
    legend_loc="upper left", legend_title="Lithologie",
    font_family="serif",
    marker_size=80, marker_edgecolor="black", marker_edgewidth=0.8,
)
geochem.save_figure(fig, "tas_final", formats=("pdf", "png"))
```

Raccourcis disponibles : `title`, `title_fontsize`, `title_color`, `title_weight`,
`title_loc`, `xlabel`/`ylabel`, `xlim`/`ylim`, `xscale`/`yscale`,
`xticks`/`yticks`, `xticklabels`/`yticklabels`, `xlabel_fontsize`/`ylabel_fontsize`,
`xtick_fontsize`/`ytick_fontsize`, `xtick_rotation`, `invert_x`/`invert_y`,
`legend_loc`, `legend_fontsize`, `legend_title`, `legend_ncol`, `show_legend`,
`font_family`, `font_size`, `figsize`, `facecolor`, `dpi`, `marker_size`,
`marker_shape`, `marker_color`, `marker_edgecolor`, `marker_edgewidth`,
`marker_alpha`, `line_width`, `group_styles`.

### Style par groupe (forme · couleur · taille)

Pour donner à chaque groupe sa propre forme, couleur et taille de point :

```python
styles = {
    "Basalt":   {"color": "#d62728", "marker": "^", "size": 90},   # triangle rouge
    "Andesite": {"color": "#2ca02c", "marker": "s", "size": 70},   # carré vert
    "Dacite":   {"color": "#1f77b4", "marker": "D", "size": 70},   # losange bleu
    "Rhyolite": {"color": "#9467bd", "marker": "*", "size": 160},  # étoile violette
}
fig = geochem.diagrams.tas(df, group_col="Rock_type")
customize(fig, group_styles=styles, marker_edgecolor="black")
```

Les clés sont les valeurs du `group_col`. Formes matplotlib courantes :
`o` cercle, `s` carré, `^ v < >` triangles, `D` losange, `*` étoile,
`P` plus, `X` croix, `p` pentagone, `h` hexagone. La légende est
automatiquement mise à jour pour refléter ces styles. Dans l'application,
ces contrôles apparaissent automatiquement par catégorie dès qu'un
regroupement est actif.

### Méthode B — objet `PlotConfig` (contrôle maximal, réutilisable)

```python
from geochem.customize import customize, PlotConfig, AxisConfig, TitleConfig, LegendConfig

cfg = PlotConfig(
    figsize=(10, 6), dpi=300,
    title=TitleConfig(text="REE", fontsize=15, fontweight="bold", loc="left", pad=12),
    x=AxisConfig(label="REE", label_fontweight="bold", grid=True, grid_linestyle=":"),
    y=AxisConfig(label="Sample / Chondrite", scale="log", lim=(1, 300), minor_ticks=True),
    legend=LegendConfig(loc="upper right", title="Rock type", ncol=2, frameon=True),
    line_width=2.0,
    annotations=[dict(text="Eu anomaly", xy=(5, 12), xytext=(6, 40),
                      arrowprops=dict(arrowstyle="->"))],
)

fig = geochem.diagrams.ree_pattern(df, group_col="Rock_type")
customize(fig, cfg)
```

Un même `PlotConfig` peut être réutilisé sur toutes les figures pour un rendu
homogène (charte graphique). Voir `examples/customization_demo.py`.

## Filtrage qualité (enlever les valeurs bizarres)

Trois contrôles indépendants, dans l'appli (« 2b · Nettoyage qualité ») ou en code :

```python
from geochem import quality

clean_df, report = quality.clean(
    df,
    remove_impossible=True,            # négatifs, oxyde > 100 %, isotope hors plage
    check_totals=True, total_range=(95, 105),   # somme des oxydes ~100 %
    outlier_method="mad",              # "mad" (robuste) | "iqr" | None
    outlier_threshold=3.5,
    outlier_by="Rock_type",            # stats par groupe (optionnel)
    action="nan",                      # "nan" (vide la cellule) | "drop" (ôte l'échantillon)
)
print(report.summary())
```

- **Valeurs impossibles** : bornes physiques par élément (`PLAUSIBLE_RANGES`)
- **Fermeture des oxydes** : total des majeurs hors `total_range` → échantillon retiré
- **Outliers** : z-score robuste (MAD) ou IQR, global ou par groupe
- `action="nan"` neutralise juste la cellule fautive (garde le reste de l'analyse),
  `action="drop"` retire tout l'échantillon
- Le rapport liste chaque anomalie (ligne, colonne, valeur, raison)

Fichier d'exemple corrompu pour tester : `examples/messy_data.csv`.

## Robustesse / nettoyage des données

Le **loader** (`geochem.load`) gère automatiquement les fichiers du monde réel :

- **Délimiteur auto** : virgule, point-virgule, tabulation, pipe, **espaces** (`.txt`/`.dat`)
- **Tableau transposé** : éléments en lignes / échantillons en colonnes → **remis dans le bon sens**
- **Préambule** : lignes de commentaires/titres avant l'en-tête → ignorées
- **En-tête détecté** : la bonne ligne d'en-tête est trouvée même précédée de texte
- **Excel multi-feuilles** : la feuille la plus riche en colonnes géochimiques est choisie
- **Encodage** : BOM UTF-8, accents, indices unicode (`SiO₂`→SiO2), repli latin-1
- **Fins de ligne** : Unix (`\n`) ou Windows (`\r\n`)
- **Champs entre guillemets**, **lignes vides / inégales**, **ordre de colonnes quelconque** : tolérés
- **Colonnes vides / sans nom** : supprimées
- Fichier sans donnée numérique → échoue proprement (jamais de crash)

Puis les colonnes reconnues sont nettoyées (`canonical_df()`) :

- **Limites de détection** : `<0.5` → 0.25 (moitié), `>100` → 100
- **Valeurs manquantes** : `n.d.`, `b.d.l.`, `n/a`, `-`, `?`, vide… → NaN
- **Unités dans les cellules** : `49.2 wt%`, `12 ppm`, `55%` → valeur numérique
- **Décimale virgule** : `49,2` → 49.2 · **séparateur de milliers** : `12,345.6` → 12345.6
- **Notation scientifique** : `3.06e-01` → 0.306
- **Doublons** : deux colonnes mappant sur le même élément → la première est gardée
- **Ligne d'unités** sous l'en-tête / lignes vides → supprimées

Un banc de test de robustesse (`tests/stress_test.py`) passe **44 scénarios de
tableurs × 20 diagrammes = 880 exécutions** (en-têtes sales, données trouées,
limites de détection, zéros/négatifs, échantillon unique, groupes multiples,
isotopes, Excel multi-feuilles, préambule, tabulations, décimale européenne,
unités dans les cellules, BOM/accents, tableau transposé, fichiers `.txt`/`.dat`,
CRLF, ordre aléatoire, fichier géant 5000 lignes, unicode…). Chaque figure est
**rendue puis exportée en PDF et PNG avec vérification des octets** — le test
échoue si un seul export est invalide :

```bash
python tests/stress_test.py
```

État actuel : **0 crash, 0 échec d'export, 0 warning** sur 880 exécutions.

## Structure

```
geochem/
  aliases.py        dictionnaire d'alias + reconnaissance
  recognizer.py     chargement tableur + classement des colonnes
  style.py          style publication
  customize.py      couche de personnalisation fine
  diagrams/         tous les diagrammes
examples/           données et scripts de démonstration
main.py             CLI
```
