"""
Facies of a log, by environment of deposition, each with the structures and fossils often found in it.

The names are the usual ones of textbooks. The pictos beside them are common, not a diagnosis: a
figure shows only the ones that are typed.

Published codes describe a bed without saying where it was laid down, so they have no environment:
  Miall (1978, 1996)          gravel, sand and fines of rivers; his C and P are left out, too easily typed for something else
  Eyles, Eyles & Miall (1983) diamicts, Sedimentology 30, 393-410
  Bouma (1962)                divisions of a turbidite
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import NamedTuple

import numpy as np
from matplotlib.colors import to_hex, to_rgb

from .lithology import ROCKS
from .pictos import KINDS, PICTOS, WORDS, found_words, pattern_of, plain
from .profile import read_marks


class Facies(NamedTuple):
    name: str
    french: str
    pictos: tuple[str, ...] = ()
    words: str = ""


class Environment(NamedTuple):
    name: str
    french: str
    color: str
    words: str
    facies: list[Facies]


F, E = Facies, Environment
ENVIRONMENTS = [
    E("Alluvial fan", "Cône alluvial", "#E9AE6B", r"alluvial fans?|cones? alluvia\w+|piedmont", [
        F("Debris flow", "Coulée de débris", ("Inverse grading",), r"debris[- ]flows?|coulees? (?:boueuses?|de debris)|mud ?flows?"),
        F("Sheetflood", "Crue en nappe", ("Laminated deposits", "Normal grading"), r"sheet[- ]?floods?|crues? en nappes?|ecoulements? en nappes?"),
        F("Fan channel", "Chenal de cône alluvial", ("Erosive base", "Imbrication", "Trough cross-bedding"), r"chenal|chenaux|channels?"),
        F("Sieve deposit", "Dépôt de tamisage", (), r"sieves?|tamis\w*"),
        F("Distal fan", "Cône alluvial distal", ("Laminated deposits", "Mud cracks", "Roots"), r"distal|fan toe|pied de cone"),
    ]),
    E("Fluvial", "Fluviatile", "#F2D377", r"fluvi\w+|rivers?|rivieres?|fleuves?|alluvions?|en tresses?|braided|meandering|meandriforme", [
        F("Gravel bar", "Barre de graviers", ("Imbrication", "Cross-bedding"), r"gravel bars?|barres? (?:graveleuses?|de galets)"),
        F("Channel lag", "Lag de chenal", ("Erosive base", "Mud clasts"), r"lags?|fonds? de chenal|pavage de fond"),
        F("River channel", "Chenal fluviatile", ("Erosive base", "Trough cross-bedding", "Mud clasts"), r"(?:fluvial |braided )?channels?|chenal|chenaux|(?:chenal|chenaux) fluviatiles?"),
        F("Sand bar", "Barre sableuse", ("Cross-bedding", "Current ripples"), r"barres?|bars?"),
        F("Point bar", "Barre de méandre", ("Erosive base", "Trough cross-bedding", "Climbing ripples"), r"meandres?|accretion laterale|lateral accretion"),
        F("Levee", "Levée", ("Climbing ripples", "Roots"), r"natural levees?|levees? (?:naturelles?|alluviales?)"),
        F("Crevasse splay", "Cône de débordement", ("Climbing ripples", "Normal grading"), r"splays?|crevasses?|debordements?|lobes? de crevasse"),
        F("Floodplain", "Plaine d'inondation", ("Roots", "Mud cracks", "Mottling"), r"flood[- ]?plains?|over[- ]?bank|plaines? alluviales?"),
        F("Abandoned channel", "Chenal abandonné", ("Laminated deposits", "Plant debris"), r"ox[- ]?bows?(?: lakes?)?|bras morts?|meandres? abandonnes?|(?:chenal|chenaux) abandonnes?"),
    ]),
    E("Soils and wetlands", "Sols et marais", "#C9B57C", r"soils?|sols?|palustr\w+|wetlands?|marais|pedogen\w+", [
        F("Paleosol", "Paléosol", ("Roots", "Mottling", "Carbonate nodules"), r"pal[a]?eosols?|paleosols?|horizons? pedologiques?"),
        F("Calcrete", "Calcrète", ("Carbonate nodules", "Roots"), r"calcretes?|caliche"),
        F("Ferricrete", "Cuirasse ferrugineuse", ("Iron crust",), r"laterit\w*|cuirasses?|ferricretes?"),
        F("Swamp", "Marécage", ("Roots", "Wood", "Plant debris"), r"swamps?|marecag\w+|marais boises?"),
        F("Peat bog", "Tourbière", ("Plant debris", "Wood"), r"bogs?|mires?|tourbieres?"),
        F("Tufa", "Tuf calcaire (travertin)", ("Plant debris", "Algae"), r"tufas?|tufs? calcaires?|travertins?|travertines?"),
    ]),
    E("Lacustrine", "Lacustre", "#94D4CC", r"lacustr\w+|lakes?|lacs?", [
        F("Lake shore", "Rive de lac", ("Wave ripples", "Shells", "Mud cracks"), r"littoral lacustre|lacustrine shore\w*|rives?|plages? de lac"),
        F("Lake delta", "Delta lacustre", ("Cross-bedding", "Current ripples"), r"lacustrine deltas?|deltas?"),
        F("Shallow lake", "Lac peu profond", ("Gastropods", "Ostracods", "Burrows"), r"sublittoral lacustre|peu profond|shallow"),
        F("Deep lake", "Lac profond", ("Laminated deposits", "Fish remains", "Pyrite"), r"profundal|profond|deep"),
        F("Lake turbidite", "Turbidite lacustre", ("Normal grading", "Laminated deposits"), r"lacustrine turbidites?|turbidites?"),
        F("Saline lake", "Lac salé", ("Gypsum crystals", "Halite crystals", "Mud cracks"), r"lacs? (?:hypersalins?|alcalins?|sales?)|alkaline lakes?"),
    ]),
    E("Eolian", "Éolien", "#F7E7AE", r"[a]?eolian\w*|eolien\w*|deserti?\w*|wind[- ]?blown", [
        F("Dune", "Dune éolienne", ("Cross-bedding",), r"dunes?(?: eoliennes?)?|ergs?"),
        F("Interdune", "Interdune", ("Mud cracks", "Roots"), r"inter[- ]?dunes?|inter[- ]?dunaire"),
        F("Sand sheet", "Nappe de sable éolien", ("Low-angle bedding",), r"sand sheets?|nappes? (?:sableuses?|de sables?)"),
        F("Loess", "Lœss", ("Roots", "Carbonate nodules"), r"loess\w*"),
        F("Deflation lag", "Pavage désertique (reg)", (), r"desert pavements?|regs?|ventifacts?|pavage de deflation|deflation"),
    ]),
    E("Glacial", "Glaciaire", "#CFCBE2", r"glaci\w+|ice[- ]contact|periglaciaire", [
        F("Subglacial till", "Till sous-glaciaire", ("Striated clasts",), r"tills?|lodg[e]?ment till|moraines? de fond|tillites?"),
        F("Moraine", "Moraine", ("Striated clasts",), r"moraines?(?: (?:frontales?|laterales?))?"),
        F("Outwash plain", "Plaine d'épandage (sandur)", ("Imbrication", "Cross-bedding"), r"outwash|sandurs?|(?:glacio)?fluvio[- ]?glaciaires?|glaciofluvial|epandage"),
        F("Esker", "Esker", ("Cross-bedding", "Climbing ripples"), r"eskers?|kames?"),
        F("Glacial lake", "Lac glaciaire", ("Varves", "Dropstones"), r"glacio[- ]?lacustr\w+|lacs?|lakes?"),
        F("Glaciomarine", "Glaciomarin", ("Dropstones", "Laminated deposits"), r"glacio[- ]?marine?s?|glaciomarins?"),
    ]),
    E("Volcanic", "Volcanique", "#F1AC9B", r"volcan\w+|pyroclasti\w+", [
        F("Lava flow", "Coulée de lave", ("Vesicles",), r"lavas?|laves?|coulees?"),
        F("Pillow lava", "Lave en coussins", ("Pillows",), r"pillows?(?: lavas?)?|(?:laves?|basaltes?) en coussins?|coussins?"),
        F("Ignimbrite", "Ignimbrite", ("Fiamme", "Inverse grading"), r"ignimbrit\w*|ash[- ]flows?|(?:pyroclastic|density) (?:flows?|density currents?|currents?)|coulees? pyroclastiques?|nuees? ardentes?"),
        F("Pyroclastic surge", "Déferlante pyroclastique", ("Cross-bedding", "Low-angle bedding"), r"surges?|deferlantes?"),
        F("Fallout", "Retombée pyroclastique", ("Normal grading", "Lapilli"), r"fall[- ]?outs?|air[- ]?falls?|(?:ash|pumice|tephra) falls?|retombees?(?: \w+)?"),
        F("Lahar", "Lahar", ("Inverse grading", "Wood"), r"lahars?"),
        F("Hyaloclastite", "Hyaloclastite", (), r"hyaloclast\w*"),
    ]),
    E("Deltaic", "Deltaïque", "#AED391", r"delta(?:ic|ique)s?|deltas?", [
        F("Delta plain", "Plaine deltaïque", ("Roots", "Plant debris"), r"delta[- ]?plains?|plaines? (?:deltaiques?|de delta|du delta)"),
        F("Distributary channel", "Chenal distributaire", ("Erosive base", "Trough cross-bedding"), r"distributar\w+|distributaires?|chenal|chenaux|channels?|(?:chenal|chenaux) deltaiques?"),
        F("Interdistributary bay", "Baie interdistributaire", ("Lenticular bedding", "Burrows", "Shells"), r"inter[- ]?distribut\w+|baies?|bays?"),
        F("Mouth bar", "Barre d'embouchure", ("Cross-bedding", "Climbing ripples"), r"mouth[- ]?bars?|barres?|embouchures?"),
        F("Delta front", "Front de delta", ("Current ripples", "Load casts", "Slumps"), r"delta[- ]?fronts?|fronts? (?:deltaiques?|de delta|du delta)"),
        F("Prodelta", "Prodelta", ("Laminated deposits", "Normal grading", "Plant debris"), r"pro[- ]?deltas?|prodelta\w+"),
    ]),
    E("Estuarine", "Estuarien", "#86C9A6", r"estuar\w+|estuaires?|rias?|estuariens?|estuariennes?", [
        F("Bayhead delta", "Delta de fond d'estuaire", ("Cross-bedding", "Plant debris"), r"bay[- ]?head(?: deltas?)?|deltas?|fonds? d'estuaire"),
        F("Estuary central basin", "Bassin central d'estuaire", ("Lenticular bedding", "Burrows"), r"central basins?|bassins? centra\w+"),
        F("Estuarine channel", "Chenal estuarien", ("Erosive base", "Trough cross-bedding", "Flaser bedding"), r"chenal|chenaux|channels?|(?:chenal|chenaux) (?:estuariens?|d'estuaire)"),
        F("Tidal bar", "Barre tidale", ("Herringbone cross-bedding", "Tidal rhythmites"), r"tidal (?:sand )?(?:bars?|ridges?)|barres? (?:tidales?|de maree)|barres?"),
        F("Estuary mouth", "Embouchure d'estuaire", ("Trough cross-bedding", "Shell debris"), r"embouchures?|mouth|barres? d'embouchure d'estuaire"),
    ]),
    E("Tidal flat", "Plaine de marée", "#C6E3B8", r"tidal[- ]?flats?|tidal|tidale?s?|tidaux|plaines? (?:de marees?|tidales?)|intertidale?s?|estrans?", [
        F("Salt marsh", "Schorre (marais maritime)", ("Roots", "Laminated deposits"), r"salt[- ]?marsh(?:es)?|schorres?|marais (?:maritimes?|sales?)|marsh(?:es)?|mangroves?"),
        F("Supratidal flat", "Supratidal", ("Mud cracks", "Roots"), r"supra[- ]?tidal\w*"),
        F("Mud flat", "Slikke (vasière)", ("Lenticular bedding", "Burrows"), r"mud[- ]?flats?|slikkes?|vasieres?|estrans? vaseux"),
        F("Mixed flat", "Estran mixte", ("Wavy bedding", "Flaser bedding", "Burrows"), r"mixed[- ]?flats?|estrans? (?:mixtes?|sablo[- ]vaseux)|heterolithi\w+"),
        F("Sand flat", "Estran sableux", ("Flaser bedding", "Herringbone cross-bedding", "Current ripples"), r"sand[- ]?flats?|estrans? sableux"),
        F("Tidal channel", "Chenal de marée", ("Erosive base", "Herringbone cross-bedding", "Mud clasts"), r"tidal (?:channels?|creeks?)|(?:chenal|chenaux) (?:de marees?|tida\w+)|chenal|chenaux|channels?"),
    ]),
    E("Lagoon and barrier", "Lagune et cordon littoral", "#A5DED8", r"barrier(?:s| islands?)?|back[- ]?barrier|lagun\w+|lagoons?|cordons?|iles?[- ]barrieres?", [
        F("Lagoon", "Lagune", ("Laminated deposits", "Shells", "Burrows"), r"lagoons?|lagoonal|lagunes?|lagunaires?|lagons?"),
        F("Washover fan", "Cône de washover", ("Low-angle bedding", "Laminated deposits", "Shell debris"), r"wash[- ]?overs?|(?:eventails?|cones?) de tempetes?"),
        F("Tidal inlet", "Passe tidale", ("Erosive base", "Trough cross-bedding", "Herringbone cross-bedding"), r"inlets?|passes?|graus?"),
        F("Tidal delta", "Delta de marée", ("Cross-bedding", "Herringbone cross-bedding"), r"(?:flood|ebb)[- ]?(?:tidal )?deltas?|deltas? (?:de flot|de jusant|de marees?|tida\w+)"),
        F("Barrier island", "Île-barrière", ("Low-angle bedding", "Roots"), r"barrier islands?|iles?[- ]barrieres?|cordons? littora\w+|cordons?"),
    ]),
    E("Shoreface and shelf", "Plage et plate-forme", "#9CC9EA", r"shorefaces?|shel(?:f|ves)|coastal|cotiers?|cotieres?|plateau continental|(?:marin|marine) (?:peu profond\w*|ouvert\w*)|shallow marine", [
        F("Backshore", "Haut de plage", ("Low-angle bedding", "Roots"), r"back[- ]?shores?|haute?s? plages?|dunes? littorales?|coastal dunes?"),
        F("Foreshore", "Bas de plage (foreshore)", ("Low-angle bedding", "Laminated deposits"), r"fore[- ]?shores?|beach(?:es)?|plages?|swash"),
        F("Upper shoreface", "Avant-plage supérieure", ("Trough cross-bedding", "Skolithos"), r"(?:proximal|upper) shore[- ]?face|shoreface (?:superieur|proximal)e?|avant[- ]?plages?|shore[- ]?face"),
        F("Lower shoreface", "Avant-plage inférieure", ("Hummocky cross-stratification", "Wave ripples", "Burrows"), r"(?:distal|lower|middle) shore[- ]?face|shoreface (?:inferieur|distal|moyen)e?|avant[- ]?plage (?:distale|moyenne)"),
        F("Offshore transition", "Offshore supérieur", ("Hummocky cross-stratification", "Cruziana"), r"offshore transitions?|transitions? (?:vers l'|avant[- ]plage[- ])?offshore|upper offshore"),
        F("Offshore", "Offshore", ("Laminated deposits", "Burrows", "Cruziana"), r"off[- ]?shores?(?: inferieure?)?|lower offshore|vases? du large"),
        F("Tempestite", "Tempestite", ("Erosive base", "Hummocky cross-stratification", "Shell debris"), r"tempestit\w*|storm (?:beds?|deposits?)|(?:depots?|niveaux?|couches?) de tempetes?"),
        F("Condensed section", "Niveau condensé", ("Glauconite", "Phosphate", "Ammonites"), r"condens\w+(?: sections?)?|(?:series?|niveaux?) condensee?s?|surface d'inondation maximale|mfs"),
    ]),
    E("Carbonate platform", "Plate-forme carbonatée", "#B4DDF2", r"carbonate (?:platforms?|ramps?|shel(?:f|ves))|(?:plate[- ]?formes?|rampes?) carbonatees?|rampes?|ramps?", [
        F("Peritidal carbonate", "Carbonate péritidal", ("Stromatolites", "Fenestrae", "Mud cracks"), r"peri[- ]?tida\w+"),
        F("Restricted lagoon", "Lagon restreint", ("Peloids", "Ostracods", "Burrows"), r"restricted(?: platforms?| lagoons?)?|(?:plate[- ]?formes?|lagons?) (?:restreinte?s?|confinee?s?)"),
        F("Open lagoon", "Lagon ouvert", ("Foraminifera", "Algae", "Gastropods"), r"open (?:lagoons?|platforms?)|(?:plate[- ]?formes?|lagons?) ouverte?s?|platform interior|plate[- ]?forme interne"),
        F("Ooid shoal", "Barre oolithique", ("Ooids", "Cross-bedding"), r"(?:ooi?d|ooi?litic|sand) shoals?|barres? ooi?lithiques?|shoals?"),
        F("Bioclastic shoal", "Barre bioclastique", ("Shell debris", "Crinoids", "Cross-bedding"), r"(?:bioclastic|skeletal|crinoidal) shoals?|barres? (?:bioclastiques?|crinoidiques?|a entroques)"),
        F("Inner ramp", "Rampe interne", ("Ooids", "Peloids", "Foraminifera"), r"inner ramps?|rampes? internes?"),
        F("Mid ramp", "Rampe médiane", ("Hummocky cross-stratification", "Shell debris"), r"(?:mid(?:dle)?)[- ]?ramps?|rampes? (?:moyennes?|medianes?)"),
        F("Outer ramp", "Rampe externe", ("Laminated deposits", "Burrows"), r"outer ramps?|rampes? externes?"),
        F("Deep shelf", "Plate-forme externe", ("Brachiopods", "Ammonites", "Burrows"), r"(?:deep|outer|open sea) shel(?:f|ves)|plate[- ]?formes? (?:externes?|profondes?)"),
    ]),
    E("Reef", "Récif", "#F3BFCF", r"reefs?|reefal|recif\w*|bioherm\w*|biostrom\w*|build[- ]?ups?", [
        F("Reef core", "Cœur récifal", ("Corals", "Algae", "Bryozoans"), r"reef (?:cores?|crests?|margins?)|(?:coeurs?|cretes?) (?:recifa\w+|de recifs?)|recifs? coralliens?|coral reefs?|framestones?"),
        F("Reef flat", "Platier récifal", ("Corals", "Algae", "Shell debris"), r"reef flats?|platiers?"),
        F("Back reef", "Arrière-récif", ("Corals", "Foraminifera", "Algae"), r"back[- ]?reefs?|arrieres?[- ]?recifs?"),
        F("Fore reef", "Avant-récif", ("Corals", "Shell debris", "Normal grading"), r"fore[- ]?reefs?|reef (?:slopes?|front)|avants?[- ]?recifs?|talus recifa\w+"),
        F("Mud mound", "Monticule micritique (mud mound)", ("Sponges", "Bryozoans", "Fenestrae"), r"mud[- ]?mounds?|monticules?(?: \w+)?|waulsortien\w*"),
        F("Rudist buildup", "Biostrome à rudistes", ("Rudists",), r"rudist \w+|(?:biostromes?|recifs?|biohermes?) a rudistes?"),
    ]),
    E("Evaporitic", "Évaporitique", "#F6CDE4", r"evaporit\w+|salines?|hypersalin\w*", [
        F("Sabkha", "Sabkha", ("Anhydrite nodules", "Stromatolites", "Tepees"), r"sabk?has?|sebk?has?"),
        F("Salina", "Saline (salina)", ("Gypsum crystals", "Halite crystals"), r"salinas?|marais salants?|salt pans?"),
        F("Playa", "Playa", ("Mud cracks", "Gypsum crystals", "Halite crystals"), r"playas?(?: lakes?)?|chotts?"),
        F("Deep evaporite basin", "Bassin évaporitique profond", ("Laminated deposits", "Gypsum crystals"), r"(?:deep |bassins? )evaporit\w+(?: \w+)?"),
    ]),
    E("Slope", "Talus continental", "#86B2DF", r"slopes?|talus|pentes?(?: continentales?)?|bathya\w+", [
        F("Slope mud", "Vase de talus", ("Laminated deposits", "Burrows"), r"slope muds?|(?:vases?|boues?|argiles?) de (?:talus|pente)"),
        F("Slump deposit", "Dépôt glissé (slump)", ("Slumps",), r"slump\w*|slides?|glissements?|olistostrom\w*|mass[- ]?transport deposits?|mtds?|depots? glisses?"),
        F("Debrite", "Débrite", ("Mud clasts",), r"debrit\w*|(?:submarine|subaqueous) debris flows?|coulees? de debris sous[- ]marines?"),
        F("Submarine canyon", "Canyon sous-marin", ("Erosive base", "Mud clasts"), r"canyons?"),
        F("Contourite", "Contourite", ("Burrows", "Current ripples"), r"contourit\w*"),
        F("Toe of slope", "Pied de talus", ("Normal grading", "Intraclasts"), r"toe[- ]?of[- ]?slope|(?:pieds?|bas) de (?:talus|pente)|base of slope"),
    ]),
    E("Submarine fan", "Éventail sous-marin", "#A9BFEA", r"(?:submarine|deep[- ]sea|turbidit\w+) fans?|eventails? (?:sous[- ]marins?|turbiditiques?)|cones? sous[- ]marins?|turbiditi(?:c|que)s?", [
        F("Turbidite channel", "Chenal turbiditique", ("Erosive base", "Normal grading", "Mud clasts"), r"(?:submarine|turbiditic|turbidite) channels?|(?:chenal|chenaux) (?:turbiditiques?|sous[- ]marins?)|chenal|chenaux|channels?"),
        F("Submarine levee", "Levée sous-marine", ("Climbing ripples", "Normal grading"), r"levees?|(?:turbidite|channel) levees?|levees? turbiditiques?"),
        F("Lobe", "Lobe turbiditique", ("Normal grading", "Flute casts", "Dish structures"), r"lobes?|(?:depositional|fan|turbidite) lobes?"),
        F("Lobe fringe", "Frange de lobe", ("Normal grading", "Current ripples", "Convolute bedding"), r"(?:lobe|fan) fringes?|franges?(?: \w+)?|lobe distal"),
        F("Turbidite", "Turbidite", ("Normal grading", "Flute casts", "Convolute bedding"), r"turbidit(?:e|es|y currents?)"),
    ]),
    E("Pelagic", "Pélagique", "#A3A8D8", r"pelagi\w+|abyss\w+|deep[- ]sea|deep marine|bassins? profonds?|marin\w* profond\w*", [
        F("Hemipelagite", "Hémipélagite", ("Burrows", "Planktonic foraminifera"), r"hemi[- ]?pelag\w+"),
        F("Calcareous ooze", "Boue calcaire pélagique", ("Planktonic foraminifera", "Zoophycos"), r"(?:calcareous|carbonate|globigerina|nannofossil) oozes?|boues? (?:calcaires?|a globigerines|carbonatees?)"),
        F("Siliceous ooze", "Boue siliceuse", ("Radiolarians", "Diatoms"), r"(?:siliceous|radiolarian|diatom) oozes?|boues? (?:siliceuses?|a radiolaires|a diatomees)"),
        F("Red clay", "Argile rouge abyssale", ("Manganese nodules",), r"(?:red|abyssal|pelagic) clays?|argiles? (?:rouges?|abyssales?)(?: des grands fonds)?"),
        F("Pelagic limestone", "Calcaire pélagique", ("Planktonic foraminifera", "Ammonites", "Stylolites"), r"pelagic limestones?|calcaires? pelagiques?|ammonitico rosso"),
        F("Anoxic basin", "Bassin anoxique", ("Laminated deposits", "Pyrite", "Organic matter"), r"anoxi\w+|euxini\w+|black shales?|bassins? (?:anoxiques?|euxiniques?)"),
        F("Condensed sea floor", "Fond marin durci", ("Hardground", "Borings", "Manganese nodules"), r"sea[- ]?floor hardgrounds?|fonds? (?:marins? )?(?:durcis?|indures?)"),
    ]),
]


class Code(NamedTuple):
    name: str
    french: str
    scheme: str
    color: str
    pictos: tuple[str, ...] = ()


_G, _S, _M, _D, _T = "#E9C9A0", "#F5E3A3", "#D5D5C8", "#D6D2E4", "#C5D3EE"
_MIALL, _EYLES, _BOUMA = "Miall", "Eyles", "Bouma"
CODES = {
    "Gmm": Code("Massive matrix-supported gravel", "Graviers massifs à matrice jointive", _MIALL, _G),
    "Gmg": Code("Graded matrix-supported gravel", "Graviers granoclassés à matrice jointive", _MIALL, _G, ("Normal grading",)),
    "Gci": Code("Inversely graded clast-supported gravel", "Graviers à granoclassement inverse, clastes jointifs", _MIALL, _G, ("Inverse grading",)),
    "Gcm": Code("Massive clast-supported gravel", "Graviers massifs à clastes jointifs", _MIALL, _G),
    "Gh": Code("Horizontally bedded gravel", "Graviers à litage horizontal", _MIALL, _G, ("Imbrication",)),
    "Gt": Code("Trough cross-bedded gravel", "Graviers à stratifications en auge", _MIALL, _G, ("Trough cross-bedding",)),
    "Gp": Code("Planar cross-bedded gravel", "Graviers à stratifications obliques planes", _MIALL, _G, ("Cross-bedding",)),
    "St": Code("Trough cross-bedded sand", "Sable à stratifications en auge", _MIALL, _S, ("Trough cross-bedding",)),
    "Sp": Code("Planar cross-bedded sand", "Sable à stratifications obliques planes", _MIALL, _S, ("Cross-bedding",)),
    "Sr": Code("Ripple-laminated sand", "Sable à rides", _MIALL, _S, ("Current ripples",)),
    "Sh": Code("Horizontally bedded sand", "Sable à litage horizontal", _MIALL, _S, ("Laminated deposits",)),
    "Sl": Code("Low-angle cross-bedded sand", "Sable à stratifications à faible angle", _MIALL, _S, ("Low-angle bedding",)),
    "Ss": Code("Scour-fill sand", "Sable de remplissage d'affouillement", _MIALL, _S, ("Erosive base",)),
    "Sm": Code("Massive sand", "Sable massif", _MIALL, _S),
    "Fl": Code("Laminated sand, silt and mud", "Sable, silt et argile laminés", _MIALL, _M, ("Laminated deposits",)),
    "Fsm": Code("Massive silt and mud", "Silt et argile massifs", _MIALL, _M),
    "Fm": Code("Massive mud and silt, drape", "Argile et silt massifs, drapage", _MIALL, _M),
    "Fr": Code("Root bed", "Niveau à racines", _MIALL, _M, ("Roots",)),
    "Dmm": Code("Massive matrix-supported diamict", "Diamicte massif à matrice jointive", _EYLES, _D),
    "Dms": Code("Stratified matrix-supported diamict", "Diamicte stratifié à matrice jointive", _EYLES, _D, ("Laminated deposits",)),
    "Dmg": Code("Graded matrix-supported diamict", "Diamicte granoclassé à matrice jointive", _EYLES, _D, ("Normal grading",)),
    "Dcm": Code("Massive clast-supported diamict", "Diamicte massif à clastes jointifs", _EYLES, _D),
    "Dcs": Code("Stratified clast-supported diamict", "Diamicte stratifié à clastes jointifs", _EYLES, _D, ("Laminated deposits",)),
    "Dcg": Code("Graded clast-supported diamict", "Diamicte granoclassé à clastes jointifs", _EYLES, _D, ("Normal grading",)),
    "Ta": Code("Massive or graded sand (Bouma)", "Sable massif ou granoclassé (Bouma)", _BOUMA, _T, ("Normal grading",)),
    "Tb": Code("Parallel-laminated sand (Bouma)", "Sable à laminations parallèles (Bouma)", _BOUMA, _T, ("Laminated deposits",)),
    "Tc": Code("Rippled or convolute sand (Bouma)", "Sable à rides ou convolutions (Bouma)", _BOUMA, _T, ("Current ripples", "Convolute bedding")),
    "Td": Code("Parallel-laminated silt (Bouma)", "Silt à laminations parallèles (Bouma)", _BOUMA, _T, ("Laminated deposits",)),
    "Te": Code("Mud (Bouma)", "Argile (Bouma)", _BOUMA, _T),
}
SCHEMES = {_MIALL: "Rivières : codes de Miall", _EYLES: "Diamictes : codes d'Eyles", _BOUMA: "Turbidites : divisions de Bouma"}

_FACIES = {f.name: (e, f) for e in ENVIRONMENTS for f in e.facies}
_ENVIRONMENTS = {e.name: e for e in ENVIRONMENTS}
_FACIES_WORDS = {f.name: pattern_of(f.name, f.french, words=f.words) for _, f in _FACIES.values()}
_ENVIRONMENT_WORDS = {e.name: pattern_of(e.name, e.french, words=e.words) for e in ENVIRONMENTS}
FRENCH = {**{f.name: f.french for _, f in _FACIES.values()}, **{e.name: e.french for e in ENVIRONMENTS},
          **{c.name: c.french for c in CODES.values()}, **{name: p.french for name, p in PICTOS.items()},
          **{name: r.french for name, r in ROCKS.items()}}


@dataclass
class FaciesBed:
    start: float
    end: float
    name: str | None = None         # of the library, or as typed
    environment: str | None = None
    code: str | None = None
    color: str | None = None
    pictos: list[str] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)


def _environments(text: str) -> list[str]:
    return found_words(plain(text), _ENVIRONMENT_WORDS)


def match_facies(text: str, near: list[str]) -> tuple[str | None, bool]:
    """
    (facies that a text names, does it say it whole). 'chenal' is found in several environments:
    the first of `near` that has one decides, then the order of the library.
    """
    words = plain(text).strip()
    whole, some = [], []
    for name, pattern in _FACIES_WORDS.items():
        if reach := max((m.end() - m.start() for m in re.finditer(pattern, words)), default=0):
            said = re.fullmatch(pattern, re.sub(r"\s*\(.*?\)", "", words).strip()) is not None
            (whole if said else some).append((reach, name))
    found = whole or some
    if not found:
        return None, False

    def order(item):
        home = _FACIES[item[1]][0].name
        own = plain(item[1]) == words or plain(FRENCH[item[1]]) == words
        return not own, near.index(home) if home in near else len(near), -item[0]
    return min(found, key=order)[1], bool(whole)


def read_facies(text: str) -> list[FaciesBed]:
    """
    '10 - 12 : barre de méandre, stratifications en auge, racines (PB) #F2D377': the facies, then the
    pictos to draw beside it; its environment comes with it, or is typed too ('chenal, deltaïque').
    A published code ('St') and a name of one's own are kept as they are.
    """
    found, above = [], []
    for start, end, typed in read_marks(text):
        if end is None or start == end:
            continue
        bed = FaciesBed(min(start, end), max(start, end))
        if color := re.search(r"#[0-9A-Fa-f]{6}\b", typed):
            bed.color, typed = color[0], typed.replace(color[0], "")
        parts = list(filter(None, map(str.strip, typed.split(","))))
        if parts and not found_words(plain(parts[0]), WORDS) or parts and match_facies(parts[0], [])[1]:
            if code := re.search(r"\(\s*([^()]{1,5}?)\s*\)\s*$", parts[0]):
                bed.code, parts[0] = code[1], parts[0][:code.start()].strip()
                parts = list(filter(None, parts))
        said = [e for part in parts for e in _environments(part)]
        for i, part in enumerate(parts):
            pictos = found_words(plain(part), WORDS)
            facies, whole = match_facies(part, said + above)
            places = _environments(part)
            if not i and part in CODES:
                bed.name, bed.code = CODES[part].name, bed.code or part
            elif bed.name is None and facies and (whole or not pictos and not i) and not _is_place(part, said, facies):
                bed.name = facies
                bed.environment = _FACIES[facies][0].name
            elif pictos:
                bed.pictos += [p for p in pictos if p not in bed.pictos]
            elif places:
                bed.environment = places[0] if bed.name not in _FACIES else bed.environment
            elif not i:
                bed.name = part
            else:
                bed.unread.append(part)
        above = [bed.environment] if bed.environment else above
        found.append(bed)
    return found


def _is_place(part: str, said: list[str], facies: str) -> bool:
    """An environment on its own, as 'glaciaire', and not one of its facies."""
    words = plain(part)
    own = words in (plain(facies), plain(FRENCH[facies]))
    return not own and any(re.fullmatch(_ENVIRONMENT_WORDS[name], words) for name in said)


def color_of(bed: FaciesBed, tints: dict[str, str]) -> str:
    """The color of its environment, lighter or darker from one facies to the next."""
    if given := bed.color or tints.get(bed.name):
        return given
    code = next((c for c in CODES.values() if c.name == bed.name), None)
    home = _ENVIRONMENTS.get(bed.environment)
    if home is None:
        return code.color if code else "#FFFFFF"
    base = np.array(to_rgb(tints.get(home.name, home.color)))
    names = [f.name for f in home.facies]
    if bed.name not in names:
        return to_hex(base)
    share = 0.6 * ((names.index(bed.name) * 2) % 5) / 4            # neighbours of the list far apart
    return to_hex(base + (1 - base) * share).upper()


def environment_color(name: str, tints: dict[str, str]) -> str:
    return tints.get(name, _ENVIRONMENTS[name].color)


def library() -> dict:
    """All of it, for a page: what to type and how it is drawn."""
    drawn = {name: [[kind, [round(1000 * x) for x in xs], [round(1000 * y) for y in ys]] for kind, xs, ys in p.strokes] for name, p in PICTOS.items()}
    return {
        "environments": [{"french": e.french, "color": e.color, "facies": [
            {"french": f.french, "pictos": [PICTOS[p].french for p in f.pictos]} for f in e.facies]} for e in ENVIRONMENTS],
        "codes": [{"french": label, "facies": [{"code": k, "french": c.french, "pictos": [PICTOS[p].french for p in c.pictos]}
                                              for k, c in CODES.items() if c.scheme == scheme]} for scheme, label in SCHEMES.items()],
        "pictos": [{"french": label, "pictos": [{"french": p.french, "color": p.color, "strokes": drawn[name]}
                                                for name, p in PICTOS.items() if p.kind == kind]} for kind, label in KINDS.items()],
        "rocks": [r.french for r in ROCKS.values()],
    }
