# Tableaux publiés, proposés en exemple sur le site

Aucune valeur n'a été corrigée ni retirée. Les classeurs Excel ont été convertis en CSV
(7 chiffres significatifs) avec les changements indiqués pour chacun.

## `grand_canyon.csv` : 31 roches paléoprotérozoïques, majeurs, traces et Sr-Nd-Pb

> Cruz, D. J. N., 2025, Whole-Rock Geochemical Data for Paleoproterozoic Rocks from the
> Grand Canyon: Zenodo, https://doi.org/10.5281/zenodo.16754507
>
> Cruz, D. J. N., 2025, Whole-Rock Sr–Nd–Pb isotopic ratios and trace element concentrations
> for 25 samples from the Grand Canyon: Zenodo, https://doi.org/10.5281/zenodo.17218697

Licence CC BY 4.0. Changements : isotopes ajoutés aux éléments par nom d'échantillon, notes
de bas de tableau retirées.

## `arizona_granites.csv` : 526 roches magmatiques d'Arizona, dont des porphyres à cuivre

> Lamont, T., 2024, Porphyry copper formation driven by water-fluxed crustal anatexis during
> flat-slab subduction (Table S2): Zenodo, https://doi.org/10.5281/zenodo.13763104

Licence CC BY 4.0. Compilation : la source de chaque analyse est dans la colonne
`Description and source`. Changements : rapports et indices recalculés par l'auteur retirés,
colonne `Sample/Descrip/Ref` coupée en deux, deux lignes sans analyse retirées.

## `arizona_micas.csv` : 254 analyses Rb-Sr in situ, cinq roches d'Arizona

Même dépôt que `arizona_granites.csv`, Table S6. Licence CC BY 4.0. Changements :
standards, âges calculés et colonne du facteur de correction retirés (les âges publiés se retrouvent
sans l'appliquer aux rapports), rapports arrondis à 7 chiffres, erreurs à 4 et corrélations à 3.

## `stockholm_sediments.csv` : 201 niveaux de neuf carottes de sédiments côtiers

> Paul, K. M., van Helmond, N. A. G. M., Slomp, C. P., Jilbert, T., 2024, Trace metals in coastal
> marine sediments: anthropogenic sources, correlation patterns, and proxy potentials: Zenodo,
> https://doi.org/10.5281/zenodo.12759164

Licence CC BY 4.0. Baltique, côte ouest de la Suède, mer du Nord et mer Noire. Changements :
unités écrites dans les en-têtes, région répétée sur chaque ligne, colonne de notes retirée.
D'après ces notes, les premiers niveaux de certaines carottes sont une couche floconneuse que
les auteurs écartent de leurs statistiques.

## `yucatan_groundwater.csv` : 357 eaux souterraines de la péninsule du Yucatán

> Narvaez-Montoya, C., Mondragón Bonilla, R., Goldscheider, N., Mahlknecht, J., 2025,
> Hydrogeochemistry of the large Yucatan Peninsula karst aquifer system (V2): Zenodo,
> https://doi.org/10.5281/zenodo.15604505

Licence CC BY 4.0. Changements : seulement la saison des pluies 2014, la pluie et l'eau de mer que
les auteurs prennent comme pôles, les ions en mg/L et quelques colonnes de contexte.

## `oman_ophiolite.csv` : 33 gabbros et 33 filons de l'ophiolite de Samail

> VanTongeren, J., Kelemen, P., Garrido, C., Godard, M., Hanghoj, K., Braun, M., Pearce, J.,
> 2021, The composition of the lower oceanic crust in the Wadi Khafifah section of the
> southern Samail (Oman) ophiolite (Table 2): Dryad, https://doi.org/10.5061/dryad.c59zw3r6v

Licence CC0 1.0 (domaine public). Changements : deux feuilles mises bout à bout, un
échantillon par ligne, standards et facteur d'enrichissement retirés, abréviations des
lithologies écrites en entier.

## `taurus_apatite.csv` : 429 apatites du porphyre Cu-Mo de Taurus et de ses alentours (Alaska)

> Kelley, K. D., Graham, G. E., Koenig, A. E., Leybourne, M. I., Chang, Z., 2022, Laser ablation
> inductively coupled plasma mass spectrometry (LA-ICP-MS) geochemical data for apatite grains in
> rocks and stream sediments from the Taurus porphyry copper deposit area, eastern Tanacross
> quadrangle, Alaska: U.S. Geological Survey data release, https://doi.org/10.5066/P99KTPHU

Données de l'USGS, domaine public. Grains de forages du gisement, de roches métamorphiques et de
sédiments de ruisseau. Changements : les valeurs sous la limite de détection, notées `-20`,
sont écrites `<20` ; en-têtes raccourcis ; `Stream_Sediment` écrit `Sediment`.
Neuf grains ont Eu = 0 dans la source : les diagrammes qui prennent son logarithme les laissent de côté.
