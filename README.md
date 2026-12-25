<img src="web/logo.svg" width="96" alt="">

# GeoChem

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25570552.svg)](https://doi.org/10.5281/zenodo.25570552)

`geochem-autoplotter` génère automatiquement des diagrammes géochimiques de qualité publication à partir
de n'importe quel tableur (CSV ou Excel), quels que soient les noms de colonnes.

**[Ouvrir le site](https://geochem-autoplotter.vercel.app)**, sans installation : pars
d'un exemple ou dépose ton tableau, choisis un diagramme dans la liste, règle la figure,
télécharge-la. Tout tourne dans le navigateur : le tableur reste sur ton ordinateur. Le
premier chargement pèse 24 Mo, soit une dizaine de secondes avec une bonne connexion.

Un clic sur un point ouvre sa fiche : nom, ligne dans le fichier, valeurs telles
qu'écrites. Le point y change de couleur, de forme, d'intérieur ou de taille, ou sort des
figures et des calculs (médianes, isochrones, ACP). Maj + clic en choisit plusieurs, et un
échantillon se cherche aussi par son nom ou son numéro de ligne.
La figure se zoome de 25 % à 800 %, à la molette, avec les boutons + et − ou à deux doigts ;
glisse-la pour la déplacer. Les fichiers téléchargés gardent toujours la vue entière.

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

L'application locale offre les diagrammes et les réglages du site, sauf le zoom, le choix d'un
point sur la figure et la correction des colonnes.
Upload d'un tableur → reconnaissance des colonnes → aperçu des diagrammes
disponibles, par catégorie (Majeurs, Terres rares, Multi-éléments, Traces, Isotopes,
Fertilité, Apatites, Coupes et carottes, Environnement, Statistiques). Contrôles de mise en forme dans la barre latérale (titre, police,
axes, marqueurs, légende) appliqués en temps réel. Boutons de téléchargement
PDF / PNG / SVG / EPS pour chaque figure, ou toutes les figures dans un ZIP. Neuf
exemples sont intégrés, dont huit jeux de données publiés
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
| **REE** | `ree_pattern` (chondrite), `ree_normalized` (au choix), `la_yb_yb`, `eu_anomaly` |
| **Spider** | `spider_pm` (manteau primitif), `spider_morb` (N-MORB), `spider_normalized` (au choix) |
| **Traces** | `nb_y_zr_y`, `zr_ti`, `th_yb_nb_yb`, `la_yb_nb_yb`, `cr_ni`, `zr_nb` |
| **Isotopes** | `sr_nd`, `pb_pb`, `rb_sr_isochron`, `sm_nd_isochron` |
| **Fertilité** | `sr_y`, `la_yb`, `fertility_crossplot` (roche totale), `zircon_fertility`, `zircon_redox` (zircon) |
| **Apatites** | `apatite_source`, `apatite_deposit`, `apatite_porphyry` (Mao et al. 2016), `apatite_halogens` (F-Cl-OH) |
| **Coupes et carottes** | `depth_profile`, `strat_log` |
| **Sols et sédiments** | `enrichment_factor` (EF), `geoaccumulation` (Igeo), `contamination` (CF et PLI) |
| **Eaux** | `piper`, `schoeller`, `gibbs`, `ionic_balance` |
| **Stats** | `boxplot`, `violin`, `histogram`, `density_scatter`, `correlation_heatmap`, `scatter_matrix`, `pca_biplot`, `dendrogram` |
| **Qualité des mesures** | `measured_vs_recommended` (matériaux de référence) |

Les figures **Fertilité** (Sr/Y vs Y, (La/Yb)N vs Y, et leur cross-plot) servent
à discriminer les magmas hydratés/profonds « adakitiques » fertiles pour les
systèmes porphyriques. ⚠️ Les seuils par défaut (Sr/Y ≥ 20 et La/Yb ≥ 20, soit
(La/Yb)N ≥ 13,6 ; Richards & Kerrich 2007) valent pour la **roche totale** ; pour
l'apatite, aucun seuil n'est tracé, sauf si tu donnes le tien (`threshold=`). Pour le zircon,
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
| Apatite | Mao et al. (2016) : fonctions du tableau 5, ellipses des figures 7a, 8a, 8c, 10a et 10b |
| Normalisation | McDonough & Sun (1995), Boynton (1984), Sun & McDonough (1989), et 40 compositions au choix (ci-dessous) |

### Normaliser à une autre composition

« Spectre, autre normalisation » et « Spider, autre normalisation » divisent les
analyses par la composition de ton choix : chondrites, manteau, basaltes océaniques,
croûte, schistes. En Python :

```python
from geochem.diagrams import ree_normalized, spider_normalized
ree_normalized(df, group_col="Rock_type", standard="PAAS_McLennan1989")
spider_normalized(df, group_col="Rock_type", standard="UCC_Rudnick2003")
```

<details>
<summary>Les 40 compositions et leurs sources</summary>

| Nom en Python | Composition | Diagrammes | Source |
|---|---|---|---|
| `CI_McDonough1995` | Chondrite CI, McDonough & Sun (1995) | spectre et spider | [10.1016/0009-2541(94)00140-4](https://doi.org/10.1016/0009-2541%2894%2900140-4) |
| `CI_Sun1989` | Chondrite CI, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `CI_Palme2014` | Chondrite CI, Palme & O'Neill (2014) | spectre et spider | [10.1016/B978-0-08-095975-7.00201-1](https://doi.org/10.1016/B978-0-08-095975-7.00201-1) |
| `CI_ONeill2016` | Chondrite CI, O'Neill (2016) | spectre | [10.1093/petrology/egw047](https://doi.org/10.1093/petrology/egw047) |
| `CI_Anders1989` | Chondrite CI, Anders & Grevesse (1989) | spectre | [10.1016/0016-7037(89)90286-X](https://doi.org/10.1016/0016-7037%2889%2990286-X) |
| `Chondrite_Boynton1984` | Chondrite, Boynton (1984) | spectre | Rare Earth Element Geochemistry, Elsevier, 63-114 |
| `Chondrite_Nakamura1974` | Chondrite, Nakamura (1974) | spectre | [10.1016/0016-7037(74)90149-5](https://doi.org/10.1016/0016-7037%2874%2990149-5) |
| `Chondrite_Thompson1982` | Chondrite, Thompson (1982) | spider | [10.1144/sjg18010049](https://doi.org/10.1144/sjg18010049) |
| `PM_Sun1989` | Manteau primitif, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `PM_McDonough1995` | Manteau primitif, McDonough & Sun (1995) | spectre et spider | [10.1016/0009-2541(94)00140-4](https://doi.org/10.1016/0009-2541%2894%2900140-4) |
| `PM_Palme2014` | Manteau primitif, Palme & O'Neill (2014) | spectre et spider | [10.1016/B978-0-08-095975-7.00201-1](https://doi.org/10.1016/B978-0-08-095975-7.00201-1) |
| `DMM_Workman2005` | Manteau appauvri (DMM), Workman & Hart (2005) | spectre et spider | [10.1016/j.epsl.2004.12.005](https://doi.org/10.1016/j.epsl.2004.12.005) |
| `DM_Salters2004` | Manteau appauvri, Salters & Stracke (2004) | spectre et spider | [10.1029/2003GC000597](https://doi.org/10.1029/2003GC000597) |
| `NMORB_Sun1989` | N-MORB, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `EMORB_Sun1989` | E-MORB, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `OIB_Sun1989` | OIB, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `MORB_Gale2013` | MORB moyen, Gale et al. (2013) | spectre et spider | [10.1029/2012GC004334](https://doi.org/10.1029/2012GC004334) |
| `NMORB_Gale2013` | N-MORB, Gale et al. (2013) | spectre et spider | [10.1029/2012GC004334](https://doi.org/10.1029/2012GC004334) |
| `DMORB_Gale2013` | D-MORB, Gale et al. (2013) | spectre et spider | [10.1029/2012GC004334](https://doi.org/10.1029/2012GC004334) |
| `MORB_Pearce1983` | MORB, Pearce (1983) | spider | Continental Basalts and Mantle Xenoliths, Shiva, 230-249 |
| `ORG_Pearce1984` | Granite de dorsale (ORG), Pearce et al. (1984) | spider | [10.1093/petrology/25.4.956](https://doi.org/10.1093/petrology/25.4.956) |
| `UCC_Rudnick2003` | Croûte supérieure, Rudnick & Gao (2003) | spectre et spider | [10.1016/B0-08-043751-6/03016-4](https://doi.org/10.1016/B0-08-043751-6/03016-4) |
| `MCC_Rudnick2003` | Croûte moyenne, Rudnick & Gao (2003) | spectre et spider | [10.1016/B0-08-043751-6/03016-4](https://doi.org/10.1016/B0-08-043751-6/03016-4) |
| `LCC_Rudnick2003` | Croûte inférieure, Rudnick & Gao (2003) | spectre et spider | [10.1016/B0-08-043751-6/03016-4](https://doi.org/10.1016/B0-08-043751-6/03016-4) |
| `BCC_Rudnick2003` | Croûte totale, Rudnick & Gao (2003) | spectre et spider | [10.1016/B0-08-043751-6/03016-4](https://doi.org/10.1016/B0-08-043751-6/03016-4) |
| `UCC_McLennan2001` | Croûte supérieure, McLennan (2001) | spectre et spider | [10.1029/2000GC000109](https://doi.org/10.1029/2000GC000109) |
| `LCC_McLennan2001` | Croûte inférieure, McLennan (2001) | spectre et spider | [10.1029/2000GC000109](https://doi.org/10.1029/2000GC000109) |
| `BCC_McLennan2001` | Croûte totale, McLennan (2001) | spectre et spider | [10.1029/2000GC000109](https://doi.org/10.1029/2000GC000109) |
| `UCC_Taylor1995` | Croûte supérieure, Taylor & McLennan (1995) | spectre et spider | [10.1029/95RG00262](https://doi.org/10.1029/95RG00262) |
| `LCC_Taylor1995` | Croûte inférieure, Taylor & McLennan (1995) | spider | [10.1029/95RG00262](https://doi.org/10.1029/95RG00262) |
| `BCC_Taylor1995` | Croûte totale, Taylor & McLennan (1995) | spider | [10.1029/95RG00262](https://doi.org/10.1029/95RG00262) |
| `BCC_Weaver1984` | Croûte totale, Weaver & Tarney (1984) | spider | [10.1038/310575a0](https://doi.org/10.1038/310575a0) |
| `TTG_Moyen2012` | TTG archéenne, Moyen & Martin (2012) | spectre et spider | Lithos 148, 312-336 |
| `PAAS_McLennan1989` | PAAS, McLennan (1989) | spectre | Reviews in Mineralogy 21, 169-200 |
| `PAAS_Taylor1985` | PAAS, Taylor & McLennan (1985) | spectre et spider | The Continental Crust: Its Composition and Evolution, Blackwell |
| `PAAS_Pourmand2012` | PAAS, Pourmand et al. (2012) | spectre | [10.1016/j.chemgeo.2011.08.011](https://doi.org/10.1016/j.chemgeo.2011.08.011) |
| `NASC_Gromet1984` | NASC, Gromet et al. (1984) | spectre et spider | [10.1016/0016-7037(84)90298-9](https://doi.org/10.1016/0016-7037%2884%2990298-9) |
| `EUS_Bau2018` | Schiste européen (EUS), Bau et al. (2018) | spectre | [10.1016/j.apgeochem.2018.01.008](https://doi.org/10.1016/j.apgeochem.2018.01.008) |
| `MUQ_Kamber2005` | Alluvions du Queensland (MUQ), Kamber et al. (2005) | spectre et spider | [10.1016/j.gca.2004.08.020](https://doi.org/10.1016/j.gca.2004.08.020) |
| `GLOSS2_Plank2014` | Sédiment subduit (GLOSS-II), Plank (2014) | spectre et spider | Treatise on Geochemistry, 2e éd., vol. 4, chap. 17 |

</details>

Les valeurs viennent de trois compilations publiques (pyrolite, GCDkit 6.3, georunes),
pas d'une relecture de chaque article. Quand deux d'entre elles donnent la même
composition, elles concordent aux arrondis près, sauf pour Nb du manteau de McDonough &
Sun (0,658 ici, 0,685 dans georunes). Une vingtaine ne figurent que dans une seule :
vérifie l'article avant de publier. Les compositions avec une erreur visible ou un article
ambigu sont écartées. Dans Nakamura (1974), Pr, Tb, Ho et Tm n'ont pas été mesurés : ce
sont les valeurs de GCDkit.

Les pôles mantelliques (DMM, EM1, EM2, HIMU) ne sont pas tracés, faute d'une
publication précise à laquelle rattacher les valeurs en circulation.

### Géochimie de l'environnement

![Facteur d'enrichissement des métaux dans deux carottes de Stockholm](docs/enrichment_factor.png)

**Sols et sédiments.** Les métaux sont comparés à un fond naturel : la croûte supérieure de Rudnick &
Gao (2003) ou de McLennan (2001), le shale PAAS de Taylor & McLennan (1985), ou le niveau le plus
profond de chaque carotte (`background="deepest"`).

| Indice | Calcul | Limites des classes |
|--------|--------|---------------------|
| EF | (M/Al) mesuré / (M/Al) du fond ; Fe, Ti ou Sc à la place d'Al avec `reference` | 1, 3, 5, 10, 25, 50 |
| Igeo, Müller (1979) | log₂ (M / 1,5 × fond) | 0, 1, 2, 3, 4, 5 |
| CF, Hakanson (1980) | M / fond | 1, 3, 6 |
| PLI, Tomlinson et al. (1980) | moyenne géométrique des CF tracés | 1 |

Formules et limites relues dans [Kırat & Erdem (2024)](https://doi.org/10.5281/zenodo.13624736), qui
les réunissent. Les fonds sont lus dans pyrolite. ⚠️ Un enrichissement n'est pas toujours une pollution :
Mo, U, V et Cd s'accumulent aussi dans les sédiments déposés sans oxygène.

![Métaux de deux carottes de Stockholm face aux seuils TEC et PEC](docs/sediment_quality.png)

`sediment_quality` place les teneurs face aux seuils de MacDonald et al. (2000),
[10.1007/s002440010075](https://doi.org/10.1007/s002440010075), en ppm de sédiment sec. Sous le TEC, un effet
sur les animaux du fond est peu probable ; au-dessus du PEC, il est probable. Le pourcentage sous chaque métal
est la part d'échantillons au-dessus du PEC. ⚠️ Ces seuils valent pour l'eau douce ; celui du mercure (PEC) n'a
pas pu être vérifié par ses auteurs, faute d'échantillons.

| | As | Cd | Cr | Cu | Pb | Hg | Ni | Zn |
|---|---|---|---|---|---|---|---|---|
| TEC | 9,79 | 0,99 | 43,4 | 31,6 | 35,8 | 0,18 | 22,7 | 121 |
| PEC | 33,0 | 4,98 | 111 | 149 | 128 | 1,06 | 48,6 | 459 |

![Diagramme de Piper des eaux souterraines du Yucatán](docs/piper.png)

**Eaux.** Les ions se lisent en `mg/L`, `µg/L`, `ng/L`, `meq/L`, `mmol/L` ou `µmol/L`, sous toutes leurs
écritures (`HCO3-`, `SO₄²⁻`, `Calcium (Ca2+)`, `Chlorures`). Dans le tableau, une eau est en mg/L, compté
comme des ppm. La géométrie du Piper est recalculée depuis sa définition. Gibbs (1970) n'a pas donné
d'équation pour les limites de ses trois domaines : ils sont nommés, pas tracés. Le bilan ionique
retrouve celui publié pour 1647 eaux du Yucatán, à 0,002 % près en médiane.

`drinking_water` divise chaque teneur par sa limite pour l'eau potable, lue dans le texte officiel :
[directive (UE) 2020/2184](https://eur-lex.europa.eu/eli/dir/2020/2184/oj) (`guideline="EU_2020"`) ou
[recommandations de l'OMS, édition 2026](https://iris.who.int/handle/10665/385570) (`guideline="WHO_2026"`).
Pour l'UE, plomb (10 µg/L) et chrome (50 µg/L) sont les limites en vigueur ; elles passent à 5 et 25 µg/L au plus
tard le 12 janvier 2036. Na, Cl, SO₄, NH₄, Al, Fe et Mn y sont des indicateurs, marqués d'une étoile, pas des
limites de santé. ⚠️ Une eau sous toutes ces limites n'est pas forcément potable : bactéries, pesticides et
solvants ne sont pas vus ici. L'azote des nitrates (`NO3-N`) n'est pas lu comme du nitrate.

### Le long d'une coupe ou d'une carotte

![Plomb, cadmium, cuivre et zinc dans une carotte de Stockholm](docs/depth_profile.png)

Une colonne par élément, sur la même échelle de profondeur (`Profondeur (cm)`, `Depth`) ou de
hauteur (`Côte (m)`, `Height`). Un intervalle comme `0-2` est placé à son milieu. Les minéraux
(`Illite (%)`) et les autres colonnes de nombres (`d13C (‰)`) se tracent aussi.

Des groupes superposés sont les unités de la coupe, nommées sur le côté. Des groupes qui se
recouvrent sont plusieurs carottes, une courbe chacune, ou une seule avec `only` :

```python
from geochem.diagrams import depth_profile
depth_profile(df, group_col="Site", only="Skurusundet (St. 7)", unit="cm",
              elements=["Pb", "Cd", "Cu", "Zn"], marks="12-20 : A\n30 : B")
```

### Log stratigraphique

![Log : étages, formations, lithologie, δ¹³C, Hg, Hg/COT, COT et Δ¹⁹⁹Hg, données inventées](docs/strat_log.png)

`strat_log` met à côté des courbes les subdivisions et la colonne lithologique. Le tableau donne les
mesures ; le reste se tape, une chose par ligne (les données de cette image sont inventées) :

```python
from geochem.diagrams import strat_log
strat_log(df, unit="m",
          layers="Stage\n10 - 16 : Stage 2 #CFE3B4\n16 - 19 : Stage 1",
          beds="10 - 12 : sable, glauconie\n12 - 12.5 : lignite\n12.5 - 15 : argile, racines, 80 %",
          curves="d13C bulk + d13C n-C27\nHg : 30\nHg/TOC si TOC > 0.5\nTOC log",
          marks="11.5 - 13.5 : A\nHg | 13 : Peak 2\nd13C bulk | 13.4 - 12 : Shift?")
```

| Courbes | |
|---|---|
| `A + B` | deux courbes sur le même axe |
| `A/B` | un rapport |
| `A : 30`, `A : 0 à 1 nom` | une ligne, une bande grise |
| `A log` | une échelle logarithmique |
| `A si B > 0.5` | seulement les échantillons où B dépasse 0,5 |
| `A #C4302B tirets` | la couleur et le trait (`tirets`, `pointillés`) |
| `A [0 - 60]` | les bornes de l'axe ; `[60 - 0]` l'inverse |
| `A "Mercure (ppb)"` | un autre nom |

Une couleur peut finir n'importe quelle ligne : une subdivision, un banc, un repère.

Pour les repères, un intervalle fait un bandeau (gris sans nom), un niveau une ligne ;
`Courbe | niveau : nom` écrit sur la courbe et `Courbe | de - à : nom` trace une flèche, en tirets si le nom
finit par `?`. Les bancs se collent aussi depuis Excel (haut, bas, roche). Les roches et leur contenu
se tapent en français ou en anglais ; la liste est dans `geochem/diagrams/lithology.py` et `pictos.py`. Les motifs sont
simplifiés, ce ne sont pas les figurés normalisés du FGDC. Une `lacune` coupe les courbes.

#### Choisir les colonnes

`shown=["period"]` ne montre que le système, `shown=["age", "facies"]` que l'étage et les faciès. Les colonnes possibles :
`eon`, `era`, `period`, `epoch`, `age`, `layers` (colonnes de gauche), `environment` (milieu), `facies`, `beds` (lithologie) et `pictos`.
Sans `shown`, tout ce qui est tapé est montré. Sur la page, ce sont les cases de « Colonnes à montrer », dans l'onglet Couches.

#### Dessiner le log à la main

Sur la page, un clic sur le log, ou « Ajouter une couche », ouvre une petite fenêtre : roche, faciès, âge, autre colonne ou
repère. La couche part de la fin de la précédente ; ses deux limites se tirent à la souris ou au doigt, et le contact avec la
voisine suit. « Couche suivante » continue la coupe. Un clic sur une couche, dans la figure ou dans la liste du panneau, la
modifie ou l'efface. L'onglet Courbes allume et éteint chaque courbe d'un clic.

#### Âges géologiques

![Log avec système, série et étage aux couleurs de la charte ICS, données inventées](docs/ages.png)

```python
strat_log(df, unit="m", ages="""0 - 8 : Hettangien
8 - 20 : Rhétien
20 - 30 : Norien""", language="fr")
```

Un étage suffit : la série et le système qui le contiennent s'ajoutent, avec leurs noms et leurs couleurs officielles.
Les 178 unités de la charte sont reconnues en français et en anglais, de l'éonothème à l'étage, ainsi qu'une partie
d'unité (`Albien supérieur`) et un doute (`Albien ?`). Un nom hors de la charte est gardé sans couleur ; `#F4C27A` en fin de ligne
en donne une. Un nom de la charte écrit dans
`layers` prend aussi sa couleur.

Noms, ordre et couleurs : Commission internationale de stratigraphie, [données de la charte](https://github.com/i-c-stratigraphy/chart),
licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). À citer : Cohen, Harper, Gibbard & Car 2025, *Episodes* 48:105-115,
[doi:10.18814/epiiugs/2025/025001](https://doi.org/10.18814/epiiugs/2025/025001). Quatre noms français y sont corrigés ;
le détail est dans `geochem/diagrams/ages.py`.

#### Faciès et milieux de dépôt

![Log avec milieux, faciès et pictos, données inventées](docs/facies.png)

Une ligne par faciès : l'intervalle, le faciès, puis les pictos à dessiner à côté du log.

```python
strat_log(df, unit="m", facies="""0 - 3 : plaine d'inondation, racines, fentes de dessiccation
3 - 7 : barre de méandre, base érosive, stratifications en auge
7 - 9 : St, fluviatile
9 - 12 : mon faciès (X1) #CFE3B4, terriers""")
```

La bibliothèque range 111 faciès dans 18 milieux : cône alluvial, fluviatile, sols et marais, lacustre, éolien, glaciaire,
volcanique, deltaïque, estuarien, plaine de marée, lagune et cordon littoral, plage et plate-forme, plate-forme
carbonatée, récif, évaporitique, talus, éventail sous-marin, pélagique. Chacun a sa couleur, et la légende se groupe
par milieu. Un mot commun à plusieurs milieux suit celui qui est tapé (`chenal, deltaïque`), sinon celui de la ligne du dessus.
Un nom qui n'est pas dans la bibliothèque est gardé tel quel.

Les pictos rangés avec un faciès sont ceux qu'on y trouve souvent, pas un diagnostic : la figure ne montre que ceux que tu tapes.
Les noms sont ceux des manuels de sédimentologie. Les codes publiés décrivent un banc sans dire son milieu :
`Gmm` à `Fr` (Miall 1978, 1996, sans ses codes C et P), `Dmm` à `Dcg` (Eyles, Eyles & Miall 1983,
[doi:10.1111/j.1365-3091.1983.tb00679.x](https://doi.org/10.1111/j.1365-3091.1983.tb00679.x)), `Ta` à `Te` (Bouma 1962).
Ces listes ont été recoupées avec des articles qui les reproduisent, pas avec les originaux.

![Les 90 pictos](docs/pictos.png)

`facies_text` (`auto`, `name`, `code`), `facies_width` et `picto_size` règlent ces colonnes ;
`language="fr"` écrit le log en français. La liste complète est dans `geochem/diagrams/facies.py` et `geochem/diagrams/pictos.py`.

Le reste se règle par arguments : `window="12 - 14"` pour une partie de la coupe, `key="coquilles : Unio shells #1F6FB2"`
pour renommer, recolorer ou retirer un motif de la légende, `key_place` (`bottom`, `right`, `none`), les dimensions en
pouces (`height`, `curve_width`, `log_width`, `layer_width`), l'échelle (`scale`, `step`), les tailles de texte,
l'épaisseur des courbes, les couleurs des repères et les noms des échantillons.

Les bandeaux et les cadres épais existent pour toutes les figures :
`customize(fig, band_color="#FBBA95", font_family="Carlito")`. Carlito, de mêmes largeurs que
Calibri, est fournie avec l'outil (licence [SIL OFL](geochem/fonts/OFL.txt)).

### Matériaux de référence

Les analyses de verres et de minéraux de référence sont reconnues à leur nom dans ton
tableau (`NIST612_5`, `BHVO-2G`, `DUR_286`, `GJ-1`…). « Matériaux de référence » trace
mesuré / recommandé, élément par élément, et le tableau des écarts (moyenne, dispersion,
écart en %) se télécharge. Une case les retire des autres figures. Rien n'est retiré sans
que tu le demandes. En Python :

```python
from geochem.diagrams import measured_vs_recommended
from geochem.reference_materials import accuracy_table, materials_of
measured_vs_recommended(df)
accuracy_table(df)                       # une ligne par matériau et par élément
rocks = df[materials_of(df).isna()]      # sans les matériaux de référence
```

<details>
<summary>Les 31 matériaux et leurs sources</summary>

| Matériau | Famille | Valeurs | Source |
|---|---|---|---|
| Durango apatite | Apatites | 25 | [Mao et al. (2016)](https://doi.org/10.2113/econgeo.111.5.1187) ; [Apen (2022)](https://doi.org/10.25349/D94K79) ; [Chappell et al. (2022)](https://doi.org/10.2138/am-2022-8589) ; [Dremel et al. (2026)](https://doi.org/10.5281/zenodo.18661110) |
| Madagascar apatite | Apatites | 22 | [Mao et al. (2016)](https://doi.org/10.2113/econgeo.111.5.1187) ; [Apen (2022)](https://doi.org/10.25349/D94K79) |
| McClure Mountain apatite | Apatites | 18 | [Apen (2022)](https://doi.org/10.25349/D94K79) |
| OD306 | Apatites | 18 | [Apen (2022)](https://doi.org/10.25349/D94K79) |
| CTA-AC-1 | Apatites | 16 | [Dybczynski et al. (1991), in Mao et al. (2016)](https://doi.org/10.2113/econgeo.111.5.1187) |
| 91500 | Zircons | 16 | [iolite, d'après Wiedenbeck et al. (1995) et GeoReM](https://doi.org/10.1111/j.1751-908X.1995.tb00147.x) ; [Apen (2022)](https://doi.org/10.25349/D94K79) |
| GJ-1 | Zircons | 18 | [iolite, d'après Liu et al. (2010)](https://doi.org/10.1007/s11434-010-3052-4) ; [Apen (2022)](https://doi.org/10.25349/D94K79) |
| Plešovice | Zircons | 17 | [Apen (2022)](https://doi.org/10.25349/D94K79) ; [iolite, d'après Sláma et al. (2008)](https://doi.org/10.1016/j.chemgeo.2007.11.005) |
| NIST SRM 610 | Verres NIST | 69 | [Jochum et al. (2011)](https://doi.org/10.1111/j.1751-908X.2011.00120.x) |
| NIST SRM 612 | Verres NIST | 68 | [Jochum et al. (2011)](https://doi.org/10.1111/j.1751-908X.2011.00120.x) |
| NIST SRM 614 | Verres NIST | 68 | [Jochum et al. (2011)](https://doi.org/10.1111/j.1751-908X.2011.00120.x) |
| NIST SRM 616 | Verres NIST | 60 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| BCR-2G | Verres USGS | 68 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| BHVO-2G | Verres USGS | 65 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| BIR-1G | Verres USGS | 62 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GSA-1G | Verres USGS | 67 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GSC-1G | Verres USGS | 67 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GSD-1G | Verres USGS | 68 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GSE-1G | Verres USGS | 69 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| ATHO-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| BM90/21-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GOR128-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GOR132-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| KL2-G | Verres MPI-DING | 73 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| ML3B-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| StHs6/80-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| T1-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| MKED1 | Titanites | 24 | [Droubi et al. (2023)](https://doi.org/10.1111/ggr.12488) |
| BLR-1 | Titanites | 24 | [Droubi et al. (2023)](https://doi.org/10.1111/ggr.12488) |
| R632 | Rutiles | 11 | [Axelsson et al. (2018)](https://doi.org/10.1111/ggr.12213) |
| KNW | Rutiles | 6 | [Meng et al. (2024)](https://doi.org/10.1039/D4JA00190G) |

</details>

Un minéral naturel varie d'un cristal à l'autre : pour les apatites et les zircons, la
valeur est la moyenne des sources citées, et la bande grise de la figure montre l'étendue
des analyses publiées. Ce n'est pas une valeur certifiée. Plešovice est zoné, prends ses
écarts avec prudence. Les poudres de roches (BHVO-2, BCR-2…) ne sont pas les verres
(BHVO-2G, BCR-2G…) et ne sont pas comparées.

Les valeurs des verres viennent de bibliothèques publiques (latools, lasertram, iolite) qui
reprennent GeoReM : NIST 610, 612, 614 et 616, BCR-2G, BHVO-2G et GSD-1G y concordent,
les autres verres ne sont que dans une seule. Vérifie GeoReM avant de publier.

## Apatites : roche, gisement, halogènes

![Apatites du porphyre de Taurus dans le diagramme des types de gisement](docs/apatite_deposit.png)

`apatite_source`, `apatite_deposit` et `apatite_porphyry` appliquent les fonctions
discriminantes de [Mao et al. (2016)](https://doi.org/10.2113/econgeo.111.5.1187) : d'abord roche,
carbonatite ou gisement, puis le type de gisement, puis les porphyres et les skarns. Chaque
ellipse contient environ 95 % des grains d'un groupe de l'article, et elles se recouvrent.

- **Une ellipse n'est pas une preuve.** Sur le porphyre connu de Taurus, en Alaska
  ([Kelley et al. 2022](https://doi.org/10.5066/P99KTPHU)), 28 des 94 grains de forage seulement
  tombent dans le champ des porphyres (valeurs sous la limite de détection comptées à la moitié).
  Les auteurs conseillent de croiser avec la géologie.
- **Éléments demandés.** `apatite_source` : Mn, Sr, Y, La, Ce, Eu, Dy, Yb, Pb, Th, U.
  `apatite_deposit` : les mêmes sans La ni Pb ; avec Mg et Pb, un second diagramme
  s'ajoute. `apatite_porphyry` : Mg, Mn, Sr, Y, Ce, Eu, Yb, Pb, Th, U. MgO et MnO de la
  microsonde conviennent.
- **`apatite_halogens`** place F, Cl et OH dans leur site du minéral. OH n'est pas mesuré :
  c'est ce que laissent F (3,77 % dans une fluorapatite pure) et Cl (6,81 % dans une chlorapatite).
- **L'oxybaromètre au manganèse** de Miles et al. (2014) n'est pas proposé : des expériences
  ([Stokes et al.](https://figshare.le.ac.uk/articles/journal_contribution/12181929))
  montrent que Mn suit la composition du magma, pas son oxydation.

Une table est lue comme de l'apatite quand P₂O₅ dépasse 30 % ou, sans oxydes, quand Zr est bien
plus bas que Y.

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
`marker_alpha`, `line_width`, `band_color`, `group_styles`, `point_styles`, `point_names`.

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
d'une des 13 palettes, dont 5 lisibles par les daltoniens. La légende est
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

Le banc passe **48 tableurs × 53 diagrammes = 2544 exécutions** (en-têtes sales,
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
