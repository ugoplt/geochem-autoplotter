# geochem-autoplotter

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25570552.svg)](https://doi.org/10.5281/zenodo.25570552)

Génère automatiquement des diagrammes géochimiques de qualité publication à partir
de n'importe quel tableur (CSV ou Excel), quels que soient les noms de colonnes.

**[Ouvrir le site](https://geochem-autoplotter.vercel.app)**, sans installation : dépose
ton tableau, choisis un diagramme dans la liste, règle la figure, télécharge-la. Tout
tourne dans le navigateur : le tableur reste sur ton ordinateur. Le premier chargement
pèse 24 Mo, soit une dizaine de secondes avec une bonne connexion.

Un clic sur un point ouvre sa fiche : nom, ligne dans le fichier, valeurs telles
qu'écrites. Le point y change de couleur, de forme, d'intérieur ou de taille, ou sort des
figures et des calculs (médianes, isochrones, ACP). Maj + clic en choisit plusieurs, et un
échantillon se cherche aussi par son nom ou son numéro de ligne.
Une colonne mal reconnue se corrige d'un clic sur le résumé du fichier : ce qu'elle
contient et son unité.

Le tableau, les corrections et les réglages restent dans le navigateur pendant 30 jours :
recharger la page ne perd rien, et « Oublier » les efface.

## Fonctionnalités

- **Reconnaissance automatique des colonnes** — oxydes, éléments et rapports
  isotopiques avec leurs variantes (FR/EN, abréviations, unités, appels de note).
  `Nickel`→Ni, `SiO2 (wt%)`→SiO2, `143Nd/144Nd(i)`→143Nd/144Nd… Une formule
  chimique n'est jamais devinée ; seules les fautes de frappe sur l'échantillon, la
  lithologie, les coordonnées ou la perte au feu sont corrigées.
- **Tableaux publiés lus tels quels** — titres, lignes d'unités, notes de bas de page,
  tableaux couchés, classeurs à plusieurs feuilles (la feuille se choisit). Lecture
  essayée sur 179 tableaux en libre accès (Zenodo, Dryad).
- **Unités converties** — oxydes en wt%, éléments en ppm, que le tableur soit en
  ppb, ppt, %, mg/kg, µg/g ou g/t. L'unité est lue dans l'en-tête, sur la ligne
  d'unités ou dans la cellule. S, I, Hg, Re et les platinoïdes, publiés aussi bien en %
  qu'en ppm ou en ppb, ne sont lus que si leur unité est écrite ; sinon le rapport de
  lecture le dit, et l'unité se donne sur le site ou avec `read_as()`.
- **Fer total sans double compte** — `FeO`, `Fe2O3`, `FeOT` et `Fe2O3T` restent
  distincts ; le fer total mesuré passe avant la somme FeO + Fe2O3.
- **Format LA-ICP-MS / iolite** — colonnes type `Mg24_ppm_mean`, `Ce140_ppm_mean`
  reconnues (masse isotopique retirée → Mg, Ce). Les colonnes d'incertitude
  (`_2SE`, `_LOD`), de rapports élémentaires et de datation U-Pb sont écartées. Quand plusieurs colonnes désignent le même élément,
  la plus remplie est conservée.
- **Tous les diagrammes standards** générés selon les données disponibles.
- **Style publication** par défaut (300 DPI, PDF vectoriel, palette colorblind-safe).
- **Limites de champs vérifiées** sur les publications citées, et testées
  (voir [Sources des limites](#sources-des-limites)).
- **Personnalisation fine** de tous les éléments (axes, police, titre, légende…).

## Installation

```bash
pip install git+https://github.com/ugoplt/geochem-autoplotter
```

Cette commande installe la bibliothèque (`import geochem`) et la commande
`geochem-autoplotter`. Pour l'application Streamlit et les exemples, clone le dépôt
puis lance `pip install -r requirements.txt`.

## Application interactive (aperçu en direct)

```bash
streamlit run app.py
```

L'application locale offre les diagrammes et les réglages du site, sauf le choix d'un
point sur la figure et la correction des colonnes.
Upload d'un tableur → reconnaissance des colonnes → aperçu des diagrammes
disponibles, par catégorie (Majeurs, Terres rares, Multi-éléments, Traces, Isotopes,
Fertilité, Statistiques). Contrôles de mise en forme dans la barre latérale (titre, police,
axes, marqueurs, légende) appliqués en temps réel. Boutons de téléchargement
PDF / PNG / SVG / EPS pour chaque figure, ou toutes les figures dans un ZIP. Six
exemples sont intégrés, dont cinq jeux de données publiés
([roches](examples/published/README.md), [zircons](examples/usgs_yukon_tanana/README.md)).

## Utilisation rapide (ligne de commande)

```bash
# Génère tous les diagrammes possibles
python main.py mon_tableau.xlsx

# Avec couleurs par lithologie, sortie PDF + PNG
# (--group accepte n'importe quelle colonne, sous son nom dans le tableur)
python main.py data.csv --group Lithologie --out figures/ --fmt pdf png

# Une feuille précise du classeur
python main.py classeur.xlsx --sheet "Table S2"

# Rapports Sr-Nd initiaux : un âge en Ma, ou « Age » pour la colonne du tableau
python main.py granites.xlsx --age 320

# Juste voir la reconnaissance des colonnes
python main.py data.csv --summary
```

## Utilisation en script

```python
import geochem

ds = geochem.load("data.xlsx")
print(ds.summary())                      # rapport de reconnaissance

# Une colonne mal lue ? Dire ce qu'elle contient, et son unité si l'en-tête ne la donne pas
ds = ds.read_as({"Zirconio": "Zr", "Ba": ("Ba", "wt%"), "Total": None})   # None : pas lue

# Auto : tous les diagrammes
geochem.diagrams.auto_plot_all(ds, output_dir="figures", group_col="Lithologie")

# Ou un diagramme précis
df = ds.canonical_df()                   # la lithologie s'y appelle Rock_type
fig = geochem.diagrams.tas(df, group_col="Rock_type")

# Colorer par une colonne que la géochimie ne connaît pas
df = ds.canonical_df(keep=["Pluton"])
fig = geochem.diagrams.tas(df, group_col="Pluton")
```

## Diagrammes disponibles

| Catégorie | Fonctions |
|-----------|-----------|
| **Majeurs** | `harker`, `tas`, `afm`, `k2o_sio2`, `shand`, `anorthite_alkali` (MALI) |
| **REE** | `ree_pattern` (chondrite), `la_yb_yb`, `eu_anomaly` |
| **Spider** | `spider_pm` (manteau primitif), `spider_morb` (N-MORB) |
| **Traces** | `nb_y_zr_y`, `zr_ti`, `th_yb_nb_yb`, `la_yb_nb_yb`, `cr_ni`, `zr_nb` |
| **Isotopes** | `sr_nd`, `pb_pb`, `rb_sr_isochron`, `sm_nd_isochron` |
| **Fertilité** | `sr_y`, `la_yb`, `fertility_crossplot` (roche totale), `zircon_fertility`, `zircon_redox` (zircon) |
| **Stats** | `boxplot`, `violin`, `histogram`, `density_scatter`, `correlation_heatmap`, `scatter_matrix`, `pca_biplot`, `dendrogram` |

Les figures **Fertilité** (Sr/Y vs Y, (La/Yb)N vs Y, et leur cross-plot) servent
à discriminer les magmas hydratés/profonds « adakitiques » fertiles pour les
systèmes porphyriques. ⚠️ Les seuils par défaut (Sr/Y ≥ 20 et La/Yb ≥ 20, soit
(La/Yb)N ≥ 13,6 ; Richards & Kerrich 2007) valent pour la **roche totale** ; pour
l'apatite, passe ton propre `threshold=` ou `show_threshold=False`. Pour le zircon,
`zircon_fertility` applique les critères de Lu et al. (2016).

Les figures **Stats** explorent la distribution et la structure des données :
box plots, **violons avec points individuels superposés** (densité dans la
distribution), histogrammes — ces trois passent en **échelle log automatique**
quand un élément couvre plusieurs ordres de grandeur (`log="auto"|True|False`) — **densité de points 2D** (hexbin, axes X/Y au choix
dans l'appli — idéal pour les gros jeux où les points se chevauchent), matrice de
corrélation (Pearson), matrice de nuages, **ACP biplot** (PC1/PC2 + loadings des
variables) et **dendrogramme** (classification hiérarchique de Ward).

`boxplot`, `violin`, `histogram` et `scatter_matrix` prennent les éléments de ton choix
(`elements=["Sr", "Y"]`). `pca_biplot(df, transform="clr")` travaille sur des
log-ratios centrés (Aitchison & Greenacre 2002) : le résultat ne dépend plus des unités
ni de la dilution, et la somme à 100 % ne crée plus de fausses corrélations.

### Rapports isotopiques initiaux

`sr_nd(df, age=320)` ramène ⁸⁷Sr/⁸⁶Sr et ¹⁴³Nd/¹⁴⁴Nd à l'âge de la roche et trace εNd(t) ;
`age="Age"` prend l'âge de chaque échantillon. `geochem.initial.initial_ratios` rend le tableau
corrigé. ⁸⁷Rb/⁸⁶Sr et ¹⁴⁷Sm/¹⁴⁴Nd viennent du tableau, sinon des teneurs en Rb, Sr, Sm et Nd.

- Un rapport déjà initial (`(87Sr/86Sr)i`, `εNd(t)`) n'est pas corrigé une seconde fois :
  passer `initial=dataset.initial`.
- Une analyse sans âge, Rb ou Sm n'est pas tracée : mesurée, elle se lirait comme initiale.
- Le site signale les ⁸⁷Sr/⁸⁶Sr initiaux sous 0,69897, impossibles pour une roche terrestre.

Le calcul est testé sur deux tableaux publiés, de 152 et 2807 Ma
([Wu 2023](https://doi.org/10.5281/zenodo.8163113), [Zhou 2025](https://doi.org/10.5281/zenodo.15029797)),
et comparé à [IsoplotR](https://github.com/pvermees/IsoplotR) 7.2 (Vermeesch 2018), qui utilise
les mêmes constantes de désintégration. Aucun code n'en est repris.

### Isochrones Rb-Sr et Sm-Nd

`rb_sr_isochron(df)` et `sm_nd_isochron(df)` donnent l'âge, le rapport initial et le MSWD, avec
des intervalles à 95 %. `group_col="Pluton", by_group=True` trace une isochrone par groupe.

- Régression de York et al. (2004), qui tient compte des erreurs sur les deux axes.
- Incertitudes lues dans la colonne à droite du rapport (`2SE`, `±2σ`, `1s`…), et leur corrélation
  (`ρ`) juste après. Sinon elles sont supposées : 1 % et 0,003 % à 2σ, réglables par `x_error` et
  `y_error`. L'âge et le MSWD en dépendent.
- Si les points se dispersent plus que leurs incertitudes (« excess scatter », test du χ² à 5 %),
  l'intervalle est élargi de √MSWD. L'erreur sur la constante de désintégration n'est pas comptée.
- Une droite peut aussi être un mélange : le calcul ne fait pas la différence.

Le calcul est testé sur le cas de référence de York et al. (2004), sur les cinq âges publiés de
[Lamont (2024)](https://doi.org/10.5281/zenodo.13763104) et contre IsoplotR 7.2.

### Sources des limites

| Diagramme | Limites et valeurs |
|-----------|--------------------|
| TAS | Champs de Le Bas et al. (1986), Le Maitre et al. (2002) ; limite alcaline d'Irvine & Baragar (1971), coordonnées de Rickwood (1989) |
| AFM | Irvine & Baragar (1971), coordonnées de Rickwood (1989) ; fer total en FeO |
| K₂O-SiO₂ | Bandes de Rickwood (1989), qui résument les limites publiées |
| Shand | A/CNK corrigé du Ca de l'apatite (10/3 × P₂O₅ en moles) |
| MALI | Équations de Frost et al. (2001) |
| Nb/Y-Zr/Y | Ligne ΔNb = 0 de Fitton et al. (1997), basaltes |
| Zr/TiO₂-Nb/Y | Winchester & Floyd (1977), numérisé par BIRDS |
| Th/Yb-Nb/Yb | Réseau MORB-OIB de Pearce (2008), numérisé par BIRDS |
| Sr-Nd | CHUR : Jacobsen & Wasserburg (1980) ; Terre globale : DePaolo & Wasserburg (1976) |
| Isochrones | York et al. (2004), [doi:10.1119/1.1632486](https://doi.org/10.1119/1.1632486) ; mêmes constantes que les rapports initiaux |
| Rapports initiaux | λ⁸⁷Rb = 1,3972 × 10⁻¹¹ (Villa et al. 2015), λ¹⁴⁷Sm = 6,524 × 10⁻¹² (Villa et al. 2020) ; CHUR : ¹⁴³Nd/¹⁴⁴Nd = 0,512638, ¹⁴⁷Sm/¹⁴⁴Nd = 0,1967 ; ⁸⁷Sr/⁸⁶Sr minimal : Papanastassiou & Wasserburg (1969) |
| Pb-Pb | NHRL : Hart (1984) |
| Fertilité | Richards & Kerrich (2007), seuils roche totale |
| Oxydation et température du zircon | Loucks et al. (2020), étalonné de FMQ-4,9 à FMQ+2,9 ; Ferry & Watson (2007) |
| Fertilité du zircon | Lu et al. (2016) : Eu/Eu* > 0,3 ; 10⁴(Eu/Eu*)/Y > 1 ; (Ce/Nd)/Y > 0,01 ; Dy/Yb < 0,3 |
| Normalisation | McDonough & Sun (1995), Boynton (1984), Sun & McDonough (1989) |

Les pôles mantelliques (DMM, EM1, EM2, HIMU) ne sont pas tracés, faute d'une
publication précise à laquelle rattacher les valeurs en circulation.

## Exemple : fertilité de zircons publiés

```bash
python examples/zircon_alaska.py
```

![Fertilité du zircon, est de l'Alaska](docs/zircon_fertility.png)

852 grains de zircon de 54 échantillons de l'est de l'Alaska, dont le district à
Cu-Mo de Taurus ([Kreiner & Vazquez 2022](https://doi.org/10.5066/P9Q6GYMH), USGS,
CC0). Les tables sont lues telles quelles ; les grains à inclusions écartés par les
auteurs le sont aussi ici.

| Période | Grains | Eu/Eu* > 0,3 | 10⁴(Eu/Eu*)/Y > 1 | (Ce/Nd)/Y > 0,01 | Dy/Yb < 0,3 |
|---|---|---|---|---|---|
| 55-57 Ma | 28 | 0 % | 32 % | 0 % | 4 % |
| 66-74 Ma | 423 | 93 % | 96 % | 74 % | 90 % |
| 95-112 Ma | 256 | 43 % | 81 % | 26 % | 77 % |
| 116-133 Ma | 89 | 100 % | 100 % | 67 % | 99 % |
| 181-199 Ma | 56 | 98 % | 100 % | 79 % | 100 % |

Ces critères décrivent le magma. Ils ne prouvent pas la présence d'un gisement, et les
groupes les plus petits reposent sur 2 à 6 échantillons.

![Oxydation et température des mêmes zircons](docs/zircon_redox.png)

Le même script trace l'oxydation du magma en fonction de la température. Les
intrusions de 116-133 Ma ressortent comme les plus oxydées (médiane FMQ+2,4), celles
de 55-57 Ma comme les plus réduites (FMQ-0,8).

- **Température** : le calcul redonne les 1021 valeurs publiées par l'USGS, à moins de
  2 °C près (aTiO₂ = 0,7, aSiO₂ = 1).
- **Oxydation** : à lire par population, pas grain par grain. L'erreur type est de
  0,6 unité log, et des mesures directes de la valence de l'uranium
  ([Houchin, thèse Caltech](https://thesis.caltech.edu/18771/)) trouvent cette méthode
  moins juste et moins précise sur certains zircons. Les bandes grises sont hors du
  domaine d'étalonnage.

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
`marker_shape`, `marker_fill`, `marker_color`, `marker_edgecolor`, `marker_edgewidth`,
`marker_alpha`, `line_width`, `group_styles`, `point_styles`, `point_names`.

### Style par groupe (forme · intérieur · couleur · taille · opacité)

![Les 145 symboles](docs/symbols.png)

20 formes en 7 remplissages, et 5 croix. Chaque groupe a son propre style :

```python
styles = {
    "Basalt":   {"color": "#d62728", "marker": "^", "size": 90},                  # plein
    "Andesite": {"color": "#2ca02c", "marker": "s", "fill": "open"},              # vide
    "Dacite":   {"color": "#1f77b4", "marker": "o", "fill": "ring", "size": 70},  # anneau
    "Rhyolite": {"color": "#9467bd", "marker": "star4", "fill": "light", "alpha": 0.7},
}
fig = geochem.diagrams.tas(df, group_col="Rock_type")
customize(fig, group_styles=styles, marker_edgecolor="black")
```

Les clés sont les valeurs du `group_col`. Clés de style : `color`, `marker`, `fill`,
`size`, `alpha`, `edgecolor`. Remplissages : `full`, `open`, `ring`, `dot`, `half`,
`light` (pastel), `white` (fond blanc). `geochem.markers.symbol_chart()` dessine la
planche ci-dessus, et `geochem.style.palette_colors("viridis", 5)` donne les couleurs
d'une des 12 palettes, dont 5 lisibles par les daltoniens. La légende est
automatiquement mise à jour pour refléter ces styles. Dans l'application,
ces contrôles apparaissent automatiquement par catégorie dès qu'un
regroupement est actif.

Pour écrire le nom des échantillons à côté des points, dans l'ordre du tableau
(`None` : pas de nom) :

```python
names = {g: list(s) for g, s in df.groupby("Rock_type")["Sample"]}
customize(fig, point_names=names)
```

Pour changer un seul échantillon, donne son rang dans son groupe, à partir de 0 (groupe
`""` pour une figure sans groupes). Ce qui n'est pas précisé vient du groupe :

```python
customize(fig, point_styles={"Basalt": {2: {"color": "#e00000", "marker": "*", "size": 150}}})
```

`geochem.load()` garde la ligne de chaque analyse dans le fichier, telle qu'un tableur la
numérote : `dataset.lines`, dans l'ordre de `dataset.df`.

Dans l'application, « Enregistrer mes réglages » garde le style dans un fichier
`reglages.json`, à reprendre plus tard ou sur un autre tableau.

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
- **Préambule** : lignes de commentaires/titres avant l'en-tête → ignorées (CSV et Excel)
- **Lignes ajoutées par les labos** : limites de détection, méthodes, moyennes, écarts-types → retirées, elles ne sont pas tracées comme des échantillons
- **En-tête détecté** : la bonne ligne d'en-tête est trouvée même précédée de texte
- **Excel multi-feuilles** : majeurs et traces sur deux feuilles → réunis par nom d'échantillon ; une feuille qui porte sur d'autres échantillons n'est pas mélangée
- **Noms des échantillons** : sans colonne reconnue, la première colonne de texte est prise si chaque nom est unique
- **Encodage** : UTF-8, UTF-16 (« Texte Unicode » d'Excel), accents, indices unicode (`SiO₂`→SiO2), repli latin-1
- **Fins de ligne** : Unix (`\n`) ou Windows (`\r\n`)
- **Champs entre guillemets**, **lignes vides / inégales**, **ordre de colonnes quelconque** : tolérés
- **Colonnes vides / sans nom** : supprimées
- Fichier sans donnée numérique → échoue proprement (jamais de crash)

`dataset.notes` dit ce qui a été retiré, réuni ou laissé de côté ; l'application l'affiche
au-dessus des figures.

Puis les colonnes reconnues sont nettoyées (`canonical_df()`) :

- **Limites de détection** : `<0.5` → 0.25 (moitié), `>100` → 100
- **Valeurs manquantes** : `n.d.`, `b.d.l.`, `n/a`, `-`, `?`, vide… → NaN
- **Unités dans les cellules** : `49.2 wt%`, `12 ppm`, `800 ppb` → valeur convertie
- **Virgule** : `49,2` → 49.2, `12,345.6` → 12345.6 ; un cas ambigu comme `0,123` est
  tranché d'après le reste de la colonne, puis du fichier
- **Notation scientifique** : `3.06e-01` → 0.306
- **Doublons** : deux colonnes pour le même élément → la plus remplie est gardée
- **Ligne d'unités** sous l'en-tête / lignes vides → supprimées

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest                 # lecture des colonnes, unités, limites, application
python tests/stress_test.py      # banc de robustesse, quelques minutes
```

Le banc passe **45 tableurs × 35 diagrammes = 1575 exécutions** (en-têtes sales,
données trouées, limites de détection, zéros/négatifs, échantillon unique, Excel
multi-feuilles, préambule, décimale européenne, unités dans les cellules, tableau
transposé, fichier de 5000 lignes…). Chaque figure est exportée en PDF et en PNG, et
l'en-tête des fichiers est vérifié. Un diagramme sans données suffisantes est
compté à part (`skip`), ni réussi ni en échec.

## Citer

> Pillault, U. (2026). geochem-autoplotter: automatic geochemical diagrams from any
> spreadsheet (v1.1.0). Zenodo. https://doi.org/10.5281/zenodo.25570552

Ce DOI mène toujours à la dernière version ; chaque version a aussi le sien sur la page
Zenodo. Formats APA et BibTeX : bouton « Cite this
repository » sur GitHub.

## Structure

```
geochem/
  aliases.py        dictionnaire d'alias + reconnaissance
  units.py          unités et conversions
  iron.py           fer total
  recognizer.py     chargement tableur + classement des colonnes
  style.py          style publication
  customize.py      couche de personnalisation fine
  markers.py        les 145 symboles (formes et remplissages)
  catalog.py        liste des diagrammes et noms français des options
  cli.py            commande geochem-autoplotter
  diagrams/         tous les diagrammes
tests/              tests automatiques et banc de robustesse
examples/           données et scripts de démonstration
app.py              application Streamlit
web/                le site : la page, et studio.py qui tourne dans le navigateur (Pyodide)
main.py             ligne de commande, sans installation
pyproject.toml      paquet installable avec pip
```
