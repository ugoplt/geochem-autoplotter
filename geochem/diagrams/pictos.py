"""
What beds hold, as small drawings: sedimentary structures, surfaces, traces, fossils, grains and
minerals. Simplified drawings, not the ones of a standard.

A picto is a list of strokes around (0, 0), in inches: "line", "ink" (a closed shape full of ink)
or "paper" (a closed outline that hides what is behind).
"""
from __future__ import annotations
import re
import unicodedata
from typing import NamedTuple

import numpy as np

KINDS = {"Structures": "Structures sédimentaires", "Surfaces": "Surfaces, sols et diagenèse", "Volcanic": "Volcanisme",
         "Traces": "Traces fossiles", "Fossils": "Fossiles", "Grains": "Grains et minéraux"}


class Picto(NamedTuple):
    french: str
    kind: str
    words: str                      # what names it, besides its two names
    strokes: list
    color: str | None = None        # its own ink


def plain(text: str) -> str:
    """Small letters without accents: how words are compared."""
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    return text.replace("œ", "oe").replace("’", "'")


def found_words(text: str, choices: dict[str, str]) -> list[str]:
    """What a text names, in order and once each: a longer name hides the ones inside it."""
    spans = [(m.start(), m.end(), name) for name, pattern in choices.items() for m in re.finditer(pattern, text)]
    return list(dict.fromkeys(name for a, b, name in sorted(spans, key=lambda s: (s[0], -s[1]))
                              if not any(c <= a and b <= d and d - c > b - a for c, d, _ in spans)))


def pattern_of(*names: str, words: str = "") -> str:
    """Its names, in one or in several, or the other words."""
    said = [r"[\s-]+".join(re.escape(w) + "(?:s|x|es)?" for w in re.split(r"[\s-]+", re.sub(r"\s*\(.*?\)", "", plain(name)))) for name in names]
    return rf"\b(?:{'|'.join([*said, *([words] if words else [])])})(?!\w)"


# ── Strokes ──

def _curve(xs, ys, kind="line"):
    return (kind, [round(float(x), 4) for x in np.atleast_1d(xs)], [round(float(y), 4) for y in np.atleast_1d(ys)])


def _smooth(xs, ys, kind="line"):
    """A curve through the points, closed when it ends where it starts."""
    points = np.column_stack([xs, ys]).astype(float)
    ends = (points[-2:-1], points[1:2]) if np.allclose(points[0], points[-1]) else (points[:1], points[-1:])
    a = np.vstack([ends[0], points, ends[1]])
    t = np.linspace(0, 1, 5)[:-1, None]
    pieces = [0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - v) * t**2 + (3 * q - p - 3 * r + v) * t**3)
              for p, q, r, v in zip(a, a[1:], a[2:], a[3:])]
    return _curve(*np.vstack([*pieces, points[-1:]]).T, kind)


def _path(*points, kind="line"):
    return _curve([x for x, _ in points], [y for _, y in points], kind)


def _arc(x, y, rx, ry=None, start=0, end=360, kind="line"):
    turn = np.radians(np.linspace(start, end, 17 if abs(end - start) > 200 else 9))
    return _curve(x + rx * np.cos(turn), y + (ry or rx) * np.sin(turn), kind)


def _dot(x, y, r=0.009):
    return _arc(x, y, r, kind="ink")


def _wave(y, height, count=2, left=-0.06, right=0.06, phase=0.0):
    xs = np.linspace(left, right, 16 * count + 1)
    return _curve(xs, y + height * np.sin(np.linspace(0, 2 * np.pi * count, len(xs)) + phase))


def _ripple(x, y, width=0.06, height=0.028):
    """The steep side is on the right: the current goes there."""
    return _path((x, y), (x + 0.7 * width, y + height), (x + width, y))


def _level(y, left=-0.06, right=0.06):
    return _path((left, y), (right, y))


def _star(n, r, x=0, y=0, start=90):
    ends = np.radians(start + 360 / n * np.arange(n))
    return [_path((x, y), (x + r * np.cos(a), y + r * np.sin(a))) for a in ends]


def _spiral(turns, r, x=0, y=0):
    turn = np.linspace(0, 2 * np.pi * turns, int(16 * turns) + 1)
    return _curve(x + r * turn / turn[-1] * np.cos(turn), y + r * turn / turn[-1] * np.sin(turn))


def _closed(*points, kind="paper"):
    return _path(*points, points[0], kind=kind)


_S, _U, _V, _T, _F, _G = KINDS

PICTOS = {
    # ── Structures ──
    "Laminated deposits": Picto("Laminé", _S, r"lamin\w+|laminations? (?:horizontales?|paralleles?|planes?)|(?:horizontal|parallel|planar) laminations?",
                                [_level(y) for y in (-0.045, -0.015, 0.015, 0.045)]),
    "Cross-bedding": Picto("Stratifications obliques", _S, r"cross[- ]?(?:bed\w*|strat\w*|lamin\w*)|(?:\w+ation|litage)s? (?:obliques?|entrecroise\w*)|obliques?|entrecroise\w*",
                           [_level(0.045), _level(-0.045), *[_path((x - 0.03, -0.045), (x + 0.03, 0.045)) for x in (-0.03, 0, 0.03)]]),
    "Trough cross-bedding": Picto("Stratifications en auge", _S, r"trough(?: cross[- ]?\w+)?|(?:obliques? |entrecroise\w* )?en auges?|auges?",
                                  [_arc(0, 0.045, 0.06, 0.09, 180, 360), _arc(0.01, 0.045, 0.042, 0.06, 180, 360), _arc(0.02, 0.045, 0.024, 0.03, 180, 360)]),
    "Low-angle bedding": Picto("Stratifications à faible angle", _S, r"low[- ]angle(?: \S+)?|(?:obliques? )?a faible angle|faible angle",
                               [_level(0.045), _level(-0.045), _path((-0.06, -0.03), (0.06, 0.005)), _path((-0.06, 0.0), (0.06, 0.035))]),
    "Herringbone cross-bedding": Picto("Stratifications en arêtes de poisson", _S, r"herringbones?(?: cross[- ]?\w+)?|(?:obliques? )?en aretes? de poissons?|aretes? de poissons?",
                                       [_level(0), *[_path((x - 0.015, 0), (x + 0.02, 0.05)) for x in (-0.04, 0, 0.04)],
                                        *[_path((x - 0.015, 0), (x + 0.02, -0.05)) for x in (-0.04, 0, 0.04)]]),
    "Hummocky cross-stratification": Picto("Stratifications en mamelons (HCS)", _S, r"hummocky(?: cross[- ]?\w+)?|hcs|en mamelons|mamelons",
                                           [_wave(y, h, 1, phase=-np.pi / 2) for y, h in ((0.035, 0.018), (0.0, 0.012), (-0.035, 0.018))]),
    "Current ripples": Picto("Rides de courant", _S, r"ripples?(?: marks?| lamin\w*)?|rides?(?: asymetriques?)?|asymmetric(?:al)? ripples?",
                             [_ripple(-0.06, -0.015), _ripple(0.0, -0.015)]),
    "Wave ripples": Picto("Rides de vagues", _S, r"(?:oscillation|symmetric(?:al)?) ripples?|rides? (?:de houle|d'oscillation|symetriques?)",
                          [_path((-0.06, -0.015), (-0.03, 0.02), (0, -0.015), (0.03, 0.02), (0.06, -0.015))]),
    "Climbing ripples": Picto("Rides chevauchantes", _S, r"climbing(?: ripples?)?|ripple drift|rides? (?:ascendantes?|grimpantes?|montantes?)",
                              [_ripple(-0.065, -0.045, 0.055), _ripple(-0.01, -0.045, 0.055), _ripple(-0.04, -0.01, 0.055), _ripple(0.015, -0.01, 0.055), _ripple(-0.015, 0.025, 0.055)]),
    "Flaser bedding": Picto("Litage flaser", _S, r"flasers?", [_curve([-0.055, -0.03, -0.005, -0.03, -0.055], [0.025, 0.005, 0.025, 0.013, 0.025], "ink"),
                                                              _curve([0.005, 0.03, 0.055, 0.03, 0.005], [0.025, 0.005, 0.025, 0.013, 0.025], "ink"),
                                                              _curve([-0.025, 0, 0.025, 0, -0.025], [-0.015, -0.035, -0.015, -0.027, -0.015], "ink")]),
    "Wavy bedding": Picto("Litage ondulé", _S, r"wavy|ondule\w*", [_wave(y, 0.01) for y in (-0.035, 0, 0.035)]),
    "Lenticular bedding": Picto("Litage lenticulaire", _S, r"lenticul\w+|linsen",
                                [_level(0.045), _level(-0.045), *[_arc(x, y, 0.024, 0.009, kind="paper") for x, y in ((-0.03, 0.018), (0.03, 0.018), (0, -0.018))]]),
    "Tidal rhythmites": Picto("Rythmites tidales", _S, r"(?:tidal )?rhythmites?|rythmites?|tidal bundles?|doublets? (?:tidaux|argileux)|mud drapes?|drapages? argileux",
                              [_level(y) for y in (0.05, 0.036, 0.012, -0.002, -0.034, -0.048)]),
    "Varves": Picto("Varves", _S, r"varve\w*", [_curve([-0.06, 0.06, 0.06, -0.06], [y, y, y - 0.016, y - 0.016], "ink") for y in (0.05, 0.012, -0.026)]),
    "Normal grading": Picto("Granoclassement normal", _S, r"(?:normal(?:ly)? |normal )?grad(?:ed|ing)(?: bedding)?|granoclasse\w*(?: norma\w+)?|fining[- ]upwards?",
                            [_closed((-0.04, -0.05), (0.04, -0.05), (0, 0.055))]),
    "Inverse grading": Picto("Granoclassement inverse", _S, r"(?:inverse(?:ly)?|reverse(?:ly)?) grad\w+|granoclasse\w* inverse\w*|coarsening[- ]upwards?",
                             [_closed((-0.04, 0.05), (0.04, 0.05), (0, -0.055))]),
    "Convolute bedding": Picto("Laminations convolutées", _S, r"convolut\w+(?: \w+)?",
                               [_smooth([-0.06, -0.035, -0.02, -0.03, -0.01, 0.015, 0.035, 0.02, 0.03, 0.06], np.array([-0.03, -0.03, 0.0, 0.03, 0.045, 0.03, 0.0, -0.03, -0.04, -0.03])),
                                _smooth([-0.06, -0.045, -0.055], [0.0, 0.01, 0.03]), _smooth([0.06, 0.045, 0.055], [0.0, 0.01, 0.03])]),
    "Slumps": Picto("Slumps", _S, r"slump\w*|plis synsedimentaires?|glissements? synsedimentaires?",
                    [_smooth([-0.06, 0.0, 0.035, 0.03, -0.01, -0.03, -0.01, 0.03, 0.06], [0.04, 0.045, 0.03, 0.01, 0.01, -0.01, -0.03, -0.035, -0.035])]),
    "Load casts": Picto("Figures de charge", _S, r"loads?(?: structures?)?|charges?",
                        [_level(0.03), *[_arc(x, 0.03, 0.019, 0.06, 180, 360) for x in (-0.04, 0, 0.04)]]),
    "Flame structures": Picto("Structures en flammes", _S, r"flames?|flammes?",
                              [_level(-0.04), *[_curve([x - 0.016, x - 0.006, x + 0.012, x + 0.006, x + 0.012], [-0.04, 0.0, 0.045, 0.0, -0.04]) for x in (-0.035, 0.005, 0.045)]]),
    "Flute casts": Picto("Flûtes (figures d'affouillement)", _S, r"flutes?|figures? d'affouillement|sole marks?|groove casts?|figures? de base",
                         [_smooth([x - 0.02, x - 0.018, x, x + 0.018, x + 0.02], [0.045, -0.02, -0.045, -0.02, 0.045]) for x in (-0.03, 0.03)]),
    "Dish structures": Picto("Structures en assiettes", _S, r"dish(?:es)?|assiettes?|echappements? (?:d'eau|de fluides?)|water escape(?: structures?)?",
                             [_arc(x, y, 0.024, 0.02, 200, 340) for x, y in ((-0.03, 0.045), (0.03, 0.045), (0, 0.015), (-0.03, -0.015), (0.03, -0.015))]),
    "Imbrication": Picto("Galets imbriqués", _S, r"imbri\w+",
                         [_curve(x + 0.026 * np.cos(t) * np.cos(0.7) - 0.011 * np.sin(t) * np.sin(0.7), 0.026 * np.cos(t) * np.sin(0.7) + 0.011 * np.sin(t) * np.cos(0.7), "paper")
                          for x in (-0.04, 0, 0.04) for t in [np.linspace(0, 2 * np.pi, 17)]]),
    "Mud clasts": Picto("Galets mous", _S, r"(?:mud|clay|rip[- ]?up) (?:clasts?|chips?|pebbles?)|(?:clastes?|galets?) (?:argileux|d'argile|mous)|intraclastes? argileux",
                        [_curve([-0.055, -0.01, -0.015, -0.05, -0.055], [0.02, 0.035, 0.015, 0.005, 0.02], "ink"), _curve([0.01, 0.05, 0.055, 0.015, 0.01], [-0.005, 0.0, -0.02, -0.025, -0.005], "ink"),
                         _curve([-0.04, -0.005, -0.01, -0.04], [-0.03, -0.028, -0.045, -0.045], "ink")]),
    "Dropstones": Picto("Galets lâchés (dropstones)", _S, r"drop[- ]?stones?|galets? laches?",
                        [_path((-0.06, -0.01), (-0.028, -0.01), (-0.018, -0.035), (0.018, -0.035), (0.028, -0.01), (0.06, -0.01)), _path((-0.06, -0.04), (-0.025, -0.05), (0.025, -0.05), (0.06, -0.04)),
                         _arc(0, 0.0, 0.024, kind="ink")]),
    "Striated clasts": Picto("Galets striés", _S, r"striat\w+|strie\w*|facette\w*",
                             [_arc(0, 0, 0.055, 0.038, kind="paper"), *[_path((x - 0.018, -0.018), (x + 0.018, 0.018)) for x in (-0.022, 0, 0.022)]]),
    # ── Surfaces ──
    "Erosive base": Picto("Base érosive", _U, r"(?:erosi(?:ve|onal)|erode\w*|scoured) (?:bases?|surfaces?|contacts?)|scours?|(?:bases?|surfaces?|contacts?) (?:erosi\w+|ravinan\w+|d'erosion)|ravinements?",
                          [_smooth([-0.06, -0.04, -0.02, 0.0, 0.02, 0.04, 0.06], [0.015, 0.02, -0.015, -0.025, 0.0, 0.015, 0.005]), *[_dot(x, y, 0.007) for x, y in ((-0.012, 0.005), (0.004, -0.003), (0.012, 0.02))]]),
    "Mud cracks": Picto("Fentes de dessiccation", _U, r"(?:mud|desiccation|shrinkage) ?cracks?|fentes? de (?:retrait|dessication)|polygones? de dessiccation|dessiccation",
                        [_level(0.035), *[_closed((x - 0.012, 0.035), (x + 0.012, 0.035), (x, -0.045), kind="ink") for x in (-0.038, 0, 0.038)]]),
    "Hardground": Picto("Surface durcie (hardground)", _U, r"hard[- ]?grounds?|firm[- ]?grounds?|surfaces? (?:durcies?|indurees?)|fonds? indures?",
                        [_path((-0.06, 0.02), (-0.045, 0.02), (-0.045, -0.02), (-0.03, -0.02), (-0.03, 0.02), (0.0, 0.02), (0.0, -0.03), (0.015, -0.03), (0.015, 0.02), (0.035, 0.02), (0.035, -0.012), (0.05, -0.012), (0.05, 0.02), (0.06, 0.02))]),
    "Iron crust": Picto("Croûte ferrugineuse", _U, r"iron[- ]?crusts?|ferr(?:uginous|icrete)\w*(?: crusts?)?|(?:croutes?|encroutements?) (?:ferrugineu\w+|de fer)|ferrugin\w+",
                        [_curve([-0.06, 0.06, 0.06, -0.06], [0.012, 0.012, -0.012, -0.012], "ink"), *[_path((x, 0.012), (x, 0.038)) for x in (-0.045, -0.015, 0.015, 0.045)]], "#A4502A"),
    "Karst": Picto("Karst", _U, r"karst\w*|(?:poches?|cavites?|vides?) de dissolution|dissolution",
                   [_smooth([-0.06, -0.035, -0.03, -0.01, 0.0, 0.02, 0.025, 0.06], [0.04, 0.035, -0.03, -0.045, -0.01, -0.02, 0.035, 0.04]), _arc(0.045, -0.02, 0.013, 0.018)]),
    "Stylolites": Picto("Stylolites", _U, r"stylolit\w*", [_curve(np.linspace(-0.06, 0.06, 13), [0, 0.022, -0.012, 0.03, -0.025, 0.012, -0.018, 0.033, -0.01, 0.018, -0.03, 0.02, 0])]),
    "Fenestrae": Picto("Fenestrae (birdseyes)", _U, r"fenestr\w+|birds?[- ]?eyes?|stromatactis",
                       [_curve([x - 0.02, x, x + 0.02, x, x - 0.02], [y, y + 0.012, y, y - 0.005, y], "ink") for x, y in ((-0.032, 0.03), (0.03, 0.022), (-0.005, -0.004), (-0.036, -0.035), (0.034, -0.03))]),
    "Tepees": Picto("Tepees", _U, r"te+pees?", [_path((-0.06, -0.03), (-0.02, -0.02), (0.0, 0.035), (0.02, -0.02), (0.06, -0.03)), _path((-0.06, -0.05), (-0.015, -0.04), (0.0, 0.01), (0.015, -0.04), (0.06, -0.05))]),
    "Mottling": Picto("Marmorisation", _U, r"mottl\w+|marmoris\w+|gley\w*|hydromorph\w+|bariol\w+",
                      [_smooth([-0.055, -0.035, -0.015, -0.025, -0.045, -0.055], [0.02, 0.04, 0.03, 0.01, 0.005, 0.02]), _smooth([0.005, 0.03, 0.055, 0.04, 0.01, 0.005], [-0.01, 0.01, -0.005, -0.03, -0.035, -0.01]),
                       _smooth([-0.04, -0.02, -0.015, -0.035, -0.04], [-0.03, -0.022, -0.04, -0.047, -0.03])]),
    "Carbonate nodules": Picto("Nodules carbonatés", _U, r"calcrete nodules?|(?:nodules?|poupees?|concretions?) (?:de calcrete|calcaires?|carbonate\w*|pedologiques?)|(?:pedogenic|calcareous) nodules?",
                               [_arc(x, y, 0.02, 0.016, kind="paper") for x, y in ((-0.03, 0.025), (0.03, 0.02), (0, -0.025))] +
                               [_path((x - 0.01, y), (x + 0.01, y)) for x, y in ((-0.03, 0.025), (0.03, 0.02), (0, -0.025))]),
    # ── Volcanic ──
    "Pillows": Picto("Coussins (pillows)", _V, r"pillows?|coussins?", [_arc(-0.03, -0.02, 0.029, 0.021, kind="paper"), _arc(0.03, -0.02, 0.029, 0.021, kind="paper"), _arc(0, 0.021, 0.031, 0.022, kind="paper")]),
    "Vesicles": Picto("Vésicules", _V, r"vesic\w+|bulles?|amygdal\w+", [_arc(x, y, r) for x, y, r in ((-0.035, 0.025, 0.014), (0.02, 0.035, 0.01), (0.035, -0.005, 0.016), (-0.01, -0.005, 0.01), (-0.035, -0.035, 0.01), (0.01, -0.04, 0.013))]),
    "Lapilli": Picto("Lapilli", _V, r"lapill\w+", [_closed((x - 0.014, y - 0.01), (x + 0.014, y - 0.01), (x, y + 0.016), kind="ink") for x, y in ((-0.035, 0.025), (0.03, 0.028), (0, -0.002), (-0.035, -0.033), (0.035, -0.03))]),
    "Fiamme": Picto("Fiammes", _V, r"fiam+es?|soudee?s?|welded", [_curve([x - 0.03, x - 0.01, x + 0.03, x + 0.01, x - 0.03], [y, y + 0.009, y, y - 0.009, y], "ink") for x, y in ((-0.02, 0.035), (0.025, 0.005), (-0.02, -0.03))]),
    "Volcanic bombs": Picto("Bombes volcaniques", _V, r"bomb(?:e|s|es)?|blocs? volcaniques?|(?:volcanic|ballistic) blocks?", [_smooth([-0.055, -0.025, 0.02, 0.055, 0.02, -0.025, -0.055], [0, 0.028, 0.026, 0.008, -0.024, -0.026, 0], "paper"), _path((-0.025, 0.005), (0.02, 0.003))]),
    # ── Traces ──
    "Burrows": Picto("Terriers", _T, r"burrow\w*|bioturb\w+|terriers?", [_arc(0, 0.02, 0.03, 0.05, 180, 360)]),
    "Skolithos": Picto("Skolithos", _T, r"s[kc]olit?h\w*", [_path((x, 0.045), (x, -0.045)) for x in (-0.036, -0.012, 0.012, 0.036)]),
    "Cruziana": Picto("Cruziana", _T, r"cruzian\w*", [_path((0, -0.05), (0, 0.05)), *[_path((-0.03, y + 0.015), (0, y), (0.03, y + 0.015)) for y in (-0.04, -0.015, 0.01, 0.033)]]),
    "Thalassinoides": Picto("Thalassinoides", _T, r"thalassino\w+|ophiomorph\w+", [_path((-0.055, 0.01), (-0.015, 0.01), (0.015, 0.04), (0.05, 0.04)), _path((-0.015, 0.01), (0.012, -0.03), (0.055, -0.03)), _path((0.012, -0.03), (0.0, -0.055))]),
    "Zoophycos": Picto("Zoophycos", _T, r"zoophyc\w+", [_path((0, 0.05), (0, -0.045)), _arc(0, -0.045, 0.055, 0.025, 0, 180), _arc(0, -0.02, 0.04, 0.02, 0, 180), _arc(0, 0.005, 0.025, 0.015, 0, 180)]),
    "Nereites": Picto("Nereites", _T, r"nereit\w+|meandriform traces?|traces? meandriformes?", [_curve([-0.055, -0.055, -0.035, -0.035, -0.015, -0.015, 0.005, 0.005, 0.025, 0.025, 0.045, 0.045], [-0.04, 0.035, 0.035, -0.035, -0.035, 0.035, 0.035, -0.035, -0.035, 0.035, 0.035, -0.04])]),
    "Borings": Picto("Perforations", _T, r"boring\w*|perforat\w+|lithophag\w+|gastrochaen\w+", [_level(0.04), *[_curve([x - 0.006, x - 0.015, x, x + 0.015, x + 0.006], [0.04, -0.015, -0.035, -0.015, 0.04], "ink") for x in (-0.035, 0.0, 0.035)]]),
    "Tracks": Picto("Empreintes de pas", _T, r"(?:foot ?prints?|track ?ways?|tracks?)|empreintes?|pistes? de vertebres?", [_path((0, -0.045), (0, 0.05)), _path((0, -0.03), (-0.035, 0.035)), _path((0, -0.03), (0.035, 0.035))]),
    "Roots": Picto("Racines", _T, r"rootlets?|racin\w+|radicell\w*|rhizo\w+", [_path((0, 0.055), (0, -0.055)), _path((0, 0.01), (-0.035, -0.035)), _path((0, -0.01), (0.035, -0.05))]),
    # ── Fossils ──
    "Shells": Picto("Coquilles", _F, r"coquill\w+|fossil\w*|lumachell\w*|bivalves?|unio|lamellibranch\w+", [_arc(0, -0.02, 0.05, 0.05, 0, 180)]),
    "Shell debris": Picto("Débris coquilliers", _F, r"debris (?:de )?coquill\w+|bioclast\w*|(?:shell|skeletal) (?:fragments?|hash)|fragments? de coquill\w+",
                          [_arc(0, 0, 0.03, 0.03, 0, 112), _curve(0.05 + 0.02 * np.cos(np.linspace(1.2, 3.1, 6)), -0.03 + 0.02 * np.sin(np.linspace(1.2, 3.1, 6)))]),
    "Gastropods": Picto("Gastéropodes", _F, r"gast[er]*ro?pod\w*|escargots?|snails?", [_path((0, 0.055), (-0.035, -0.03), (0.0, -0.05), (0.035, -0.03), (0, 0.055)), _path((-0.012, 0.025), (0.017, 0.012)), _path((-0.024, -0.004), (0.028, -0.015))]),
    "Brachiopods": Picto("Brachiopodes", _F, r"brachiopod\w*", [_smooth([0, -0.035, -0.045, -0.02, 0, 0.02, 0.045, 0.035, 0], [0.045, 0.02, -0.015, -0.035, -0.028, -0.035, -0.015, 0.02, 0.045], "paper"), *[_path((0, 0.04), (x, -0.02)) for x in (-0.025, 0, 0.025)]]),
    "Ammonites": Picto("Ammonites", _F, r"ammon\w+|cephalopod\w*|goniatit\w*", [_spiral(2.5, 0.05)]),
    "Belemnites": Picto("Bélemnites", _F, r"belemnit\w*", [_curve([-0.055, 0.03, 0.055, 0.03, -0.055, -0.055], [0.014, 0.014, 0.0, -0.014, -0.014, 0.014], "paper"), _path((-0.055, 0.008), (-0.02, 0), (-0.055, -0.008))]),
    "Rudists": Picto("Rudistes", _F, r"rudist\w*|hippurit\w*", [_closed((-0.035, 0.03), (0.035, 0.03), (0.008, -0.05), (-0.008, -0.05)), _arc(0, 0.03, 0.035, 0.014, 0, 180), *[_path((x, 0.03), (x / 4, -0.045)) for x in (-0.015, 0.015)]]),
    "Trilobites": Picto("Trilobites", _F, r"trilobit\w*", [_arc(0, 0, 0.033, 0.052, kind="paper"), _path((-0.03, 0.02), (0.03, 0.02)), _path((-0.011, 0.02), (-0.008, -0.045)), _path((0.011, 0.02), (0.008, -0.045)), _path((-0.032, 0), (0.032, 0)), _path((-0.028, -0.02), (0.028, -0.02))]),
    "Graptolites": Picto("Graptolites", _F, r"graptolit\w*", [_path((-0.055, -0.02), (0.055, -0.02)), *[_path((x, -0.02), (x + 0.012, 0.015), (x + 0.02, -0.02)) for x in (-0.055, -0.031, -0.007, 0.017)]]),
    "Echinoids": Picto("Oursins", _F, r"echinoi?d\w*|sea urchins?", [_arc(0, 0, 0.048, kind="paper"), *_star(5, 0.04)]),
    "Crinoids": Picto("Crinoïdes", _F, r"crinoi?d\w*|entroqu\w*|encrin\w*", [_arc(0, 0, 0.045, kind="paper"), _arc(0, 0, 0.013, kind="ink")]),
    "Corals": Picto("Coraux", _F, r"cora(?:l|ux|il)\w*|polypiers?|madrepor\w*", [_path((0, -0.055), (0, -0.01), (-0.035, 0.03), (-0.035, 0.055)), _path((0, -0.01), (0.035, 0.03), (0.035, 0.055)), _path((-0.018, 0.012), (0, 0.035), (0, 0.055))]),
    "Sponges": Picto("Éponges", _F, r"spong\w+|eponges?|spicul\w+", [_smooth([-0.02, -0.04, -0.03, 0.03, 0.04, 0.02], [-0.05, 0.0, 0.045, 0.045, 0.0, -0.05], "paper"), *[_dot(x, y, 0.006) for x, y in ((-0.018, 0.02), (0.018, 0.02), (0, 0), (-0.015, -0.022), (0.015, -0.022))]]),
    "Bryozoans": Picto("Bryozoaires", _F, r"bryozo\w*", [_path((-0.045, -0.05), (0.0, 0.055)), _path((0.0, -0.05), (0.03, 0.045)), *[_path((-0.045 + 0.43 * t, -0.05 + t), (0.3 * t, -0.05 + t)) for t in (0.02, 0.04, 0.06, 0.08)]]),
    "Stromatolites": Picto("Stromatolites", _F, r"stromatolit\w*|(?:microbial|algal) (?:mats?|laminit\w*)|microbialit\w*|(?:tapis|voiles?) (?:microbiens?|algaires?)|thrombolit\w*",
                           [_curve(np.concatenate([x + 0.03 * np.cos(np.linspace(np.pi, 0, 9)) for x in (-0.03, 0.03)]), np.concatenate([y + 0.032 * np.sin(np.linspace(np.pi, 0, 9)) for _ in range(2)])) for y in (-0.05, -0.022, 0.006)]),
    "Algae": Picto("Algues", _F, r"alga\w*|algues?|algaires?|dasyclad\w*|charophyt\w*|rhodolit\w*", [_smooth([-0.02, -0.03, -0.01, -0.02], [-0.055, -0.015, 0.015, 0.055]), _smooth([0.02, 0.01, 0.03, 0.02], [-0.055, -0.015, 0.015, 0.055])]),
    "Foraminifera": Picto("Foraminifères", _F, r"foraminif\w*|forams?|(?:benthic|large) foraminifera|foraminiferes? (?:benthiques?|perfores?)|nummulit\w*|orbitolin\w*|milioli\w*|fusulin\w*",
                          [_arc(0, 0, 0.055, 0.024, kind="paper"), _path((-0.055, 0), (0.055, 0)), *[_path((x, -0.018), (x, 0.018)) for x in (-0.025, 0, 0.025)]]),
    "Planktonic foraminifera": Picto("Foraminifères planctoniques", _F, r"plan[ck]tonic forams?|globiger\w*|globotrunc\w*|coccolit\w*|nannofossil\w*|calpionell\w*",
                                     [_arc(-0.018, -0.012, 0.027, kind="paper"), _arc(0.022, -0.008, 0.02, kind="paper"), _arc(0.004, 0.026, 0.017, kind="paper")]),
    "Ostracods": Picto("Ostracodes", _F, r"ostracod\w*", [_smooth([-0.045, -0.025, 0.02, 0.045, 0.03, -0.03, -0.045], [0, 0.025, 0.025, 0.005, -0.022, -0.022, 0], "ink")]),
    "Radiolarians": Picto("Radiolaires", _F, r"radiolaria(?:ns?)?|radiolaires?", [_arc(0, 0, 0.025, kind="paper"), *[_path((0.025 * np.cos(a), 0.025 * np.sin(a)), (0.052 * np.cos(a), 0.052 * np.sin(a))) for a in np.radians(np.arange(0, 360, 45))]]),
    "Diatoms": Picto("Diatomées", _F, r"diatom(?:s|ees?)?", [_smooth([-0.055, 0, 0.055, 0, -0.055], [0, 0.02, 0, -0.02, 0], "paper"), *[_path((x, -0.011), (x, 0.011)) for x in (-0.02, 0, 0.02)]]),
    "Fish remains": Picto("Restes de poissons", _F, r"fish(?:es)?(?: \w+)?|poissons?|ecailles? de poissons?|dents? de (?:poissons?|requins?)", [_smooth([-0.055, -0.02, 0.02, 0.055], [0, 0.026, 0.018, -0.02]), _smooth([-0.055, -0.02, 0.02, 0.055], [0, -0.026, -0.018, 0.02]), _path((0.055, -0.02), (0.055, 0.02)), _dot(-0.03, 0.004, 0.006)]),
    "Bones": Picto("Ossements", _F, r"bones?|os|osseux|vertebr\w+|ossements?", [_path((-0.035, -0.006), (0.035, -0.006)), _path((-0.035, 0.006), (0.035, 0.006)), *[_arc(x, y, 0.012, kind="paper") for x in (-0.042, 0.042) for y in (-0.011, 0.011)]]),
    "Plant debris": Picto("Débris végétaux", _F, r"plants?|vegeta\w+|debris (?:de )?(?:vegeta\w+|plantes?)|feuilles?|lea(?:f|ves)", [_path((-0.045, -0.015), (0.045, 0.015)), _path((0, 0), (0.02, 0.04))]),
    "Wood": Picto("Bois fossile", _F, r"woods?|bois|troncs?|logs?|charred wood", [_curve([-0.04, 0.05, 0.05, -0.04], [0.02, 0.02, -0.02, -0.02]), _arc(-0.04, 0, 0.013, 0.02, kind="paper"), _path((-0.015, 0.006), (0.04, 0.006)), _path((-0.02, -0.007), (0.03, -0.007))]),
    # ── Grains and minerals ──
    "Ooids": Picto("Ooïdes", _G, r"ooi?d\w*|ooi?lit\w*", [s for x, y in ((-0.03, 0.025), (0.03, 0.025), (0, -0.022)) for s in (_arc(x, y, 0.022, kind="paper"), _arc(x, y, 0.008))]),
    "Oncoids": Picto("Oncoïdes", _G, r"oncoi?d\w*|oncoi?lit\w*", [_smooth([-0.055, -0.03, 0.02, 0.055, 0.035, -0.02, -0.055], [0, 0.036, 0.034, 0.005, -0.034, -0.036, 0], "paper"), _smooth([-0.032, -0.012, 0.018, 0.03, 0.01, -0.02, -0.032], [0, 0.017, 0.017, 0, -0.017, -0.015, 0])]),
    "Peloids": Picto("Péloïdes", _G, r"peloi?d\w*|pellets?|pelets?", [_arc(x, y, 0.014, 0.01, kind="ink") for x, y in ((-0.035, 0.028), (0.025, 0.032), (0, 0), (-0.035, -0.03), (0.035, -0.022))]),
    "Intraclasts": Picto("Intraclastes", _G, r"intraclast\w*|lithoclast\w*|extraclast\w*", [_closed((-0.055, 0.01), (-0.02, 0.04), (0.0, 0.015), (-0.03, -0.005)), _closed((0.01, 0.0), (0.05, 0.015), (0.045, -0.025), (0.015, -0.03)), _closed((-0.04, -0.025), (-0.01, -0.025), (-0.015, -0.05), (-0.04, -0.045))]),
    "Glauconite": Picto("Glauconie", _G, r"glaucon\w+", [_path((-0.025, -0.035), (0.005, 0.035)), _path((0.015, -0.035), (0.045, 0.035))], "#2E8B3D"),
    "Siderite": Picto("Sidérite", _G, r"sider\w+", [_arc(0, 0, 0.042, kind="paper"), _path((-0.028, -0.028), (0.028, 0.028)), _path((-0.028, 0.028), (0.028, -0.028))], "#A9822F"),
    "Pyrite": Picto("Pyrite", _G, r"pyrit\w*|sulfures?|sulph?ides?", [_closed((-0.027, -0.027), (0.027, -0.027), (0.027, 0.027), (-0.027, 0.027), kind="ink")], "#C9A227"),
    "Phosphate": Picto("Phosphate", _G, r"phosphat\w*|phosphorit\w*|(?:nodules?|grains?) phosphat\w+", [_arc(0, 0, 0.042, 0.03, kind="ink")], "#7A4B2A"),
    "Organic matter": Picto("Matière organique", _G, r"organic(?: \w+)?|(?:riche en )?matieres? organiques?|kerogen\w*|charcoals?|charbons? de bois", [_closed((x - 0.024, y), (x + 0.024, y + 0.006), (x + 0.02, y - 0.007), kind="ink") for x, y in ((-0.03, 0.035), (0.025, 0.012), (-0.02, -0.015), (0.03, -0.038))]),
    "Nodules": Picto("Nodules", _G, r"nodul\w*|concretions?|septaria", [_arc(0, 0, 0.06, 0.03)]),
    "Chert nodules": Picto("Nodules de silex", _G, r"(?:flint|chert)(?: nodules?)|flints?|silex|(?:rognons?|nodules?|lits?) (?:de silex|de chert|siliceux)", [_smooth([-0.058, -0.03, 0.005, 0.03, 0.058, 0.03, -0.01, -0.035, -0.058], [0, 0.024, 0.012, 0.024, 0.0, -0.022, -0.012, -0.022, 0], "ink")]),
    "Manganese nodules": Picto("Nodules de manganèse", _G, r"(?:mn|manganese|polymetallic) nodules?|nodules? (?:de mn|polymetalliques?|manganesiferes?)|mangan\w+", [_arc(0, 0, 0.044, kind="ink"), ("paper", *_arc(0, 0, 0.026)[1:]), _dot(0, 0, 0.01)]),
    "Gypsum crystals": Picto("Cristaux de gypse", _G, r"(?:gypsum|selenite)(?: crystals?)|selenite|cristaux gypseux|gypse selenite|fers? de lance", [_closed((0, 0.055), (0.026, 0.03), (0.026, -0.05), (0, -0.025), (-0.026, -0.05), (-0.026, 0.03)), _path((0, 0.055), (0, -0.025))]),
    "Halite crystals": Picto("Cristaux de halite", _G, r"(?:halite|salt) (?:crystals?|casts?|pseudomorphs?|hoppers?)|(?:cristaux|pseudomorphoses?|moules?|tremies?) de (?:sel|halite)", [_closed((-0.042, -0.042), (0.042, -0.042), (0.042, 0.042), (-0.042, 0.042)), _closed((-0.018, -0.018), (0.018, -0.018), (0.018, 0.018), (-0.018, 0.018)), _path((-0.042, -0.042), (-0.018, -0.018)), _path((0.042, 0.042), (0.018, 0.018)), _path((-0.042, 0.042), (-0.018, 0.018)), _path((0.042, -0.042), (0.018, -0.018))]),
    "Anhydrite nodules": Picto("Nodules d'anhydrite", _G, r"chicken[- ]?wires?|enterolith\w*|(?:gypsum|anhydrite) nodules?|nodules? (?:de gypse|sulfates?)", [_arc(x, y, 0.026, 0.021) for x, y in ((-0.03, 0.022), (0.026, 0.024), (0, -0.018), (-0.044, -0.02), (0.046, -0.018))]),
}
WORDS = {name: pattern_of(name, p.french, words=p.words) for name, p in PICTOS.items()}


def draw_picto(ax, name, places, color="black", paper="white", size=1.0, zorder=3.2, clip=None):
    """The same picto at every place, on axes graduated in inches."""
    from matplotlib.collections import PolyCollection
    places = np.atleast_2d(places)
    for i, (kind, xs, ys) in enumerate(PICTOS[name].strokes):
        shape = size * np.column_stack([xs, ys])
        drawn = ax.add_collection(PolyCollection(places[:, None] + shape, closed=kind != "line", gid="reference", capstyle="round", joinstyle="round",
                                                 facecolors=color if kind == "ink" else paper if kind == "paper" else "none",
                                                 edgecolors=color, linewidths=0.3 if kind == "ink" else 0.9 * min(size, 1.4), zorder=zorder + i / 1000), autolim=False)
        if clip is not None:
            drawn.set_clip_path(clip)
