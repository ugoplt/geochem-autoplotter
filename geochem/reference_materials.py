"""
Reference materials of the laboratories (glasses, minerals): their recommended values,
and how to spot their analyses among the samples of a table.

Oxides in wt%, elements in ppm. Provenance of the values, typed by others and compared here:
- NIST SRM 610, 612, 614: Jochum et al. (2011), as in latools and iolite, which agree.
- NIST SRM 616, USGS and MPI-DING glasses: preferred values of GeoReM, as in lasertram.
  BCR-2G, BHVO-2G, GSD-1G and NIST 616 agree with iolite within 2 % (but Re of BHVO-2G,
  0.00047 or 0.0005); the others are in lasertram only.
  Left out: Ti of BIR-1G (5400 ppm), at odds with its TiO2 (1.04 %).
- Natural apatites and zircons are not the same from one crystal to the next: each value is
  the mean of the studies in `sources`, and `spread` holds the published analyses (all of
  them when an article gives less than nine, else from the 10th to the 90th percentile).
  Mao: solution ICP-MS. Chappell: core and rim of two crystals. Dremel: laser spots. Apen:
  the laser spots used as controls, trace elements calibrated on glasses; its U and Th of
  91500 and Madagascar, on which the uranium was calibrated, are not counted. iolite: the
  record of the software, which names the article.
  Left out: what repeats badly (Zn, Ba, W of Durango; Mg, As of Madagascar), light rare
  earths of 91500 close to the detection limit. Plešovice is zoned: compare U, Th and Ti
  with care.
- CTA-AC-1: certified values, as quoted by Mao et al. (2016).
- Titanites and rutiles: tables of the articles, as in upb-standards. Of KNW, only the
  elements known within 25 %.
Rock powders (BHVO-2, BCR-2…) are not the glasses made from them, and are not here.
"""
from __future__ import annotations
import re
import unicodedata
from typing import NamedTuple

import pandas as pd


class Material(NamedTuple):
    kind: str         # in the list, in French
    name: str         # on the figure
    pattern: str      # of its name in a table: lower case, "-" for anything but letters and digits
    sources: dict     # {reference: DOI}
    values: dict
    spread: dict = {}  # {element: (lowest, highest)} published, for the natural minerals

    @property
    def reference(self) -> str:
        return next(iter(self.sources)) if len(self.sources) == 1 else f"mean of {len(self.sources)} sources"


MATERIALS = {
    "Durango": Material(
        "Apatites", "Durango apatite", r"dur(?:ango)?(?:-?ap(?:atite)?)?-?\d*",
        {
         "Mao et al. (2016)": "10.2113/econgeo.111.5.1187",
         "Apen (2022)": "10.25349/D94K79",
         "Chappell et al. (2022)": "10.2138/am-2022-8589",
         "Dremel et al. (2026)": "10.5281/zenodo.18661110"},
        {
            "Mg": 117, "V": 43.8, "Mn": 97.2, "Fe": 290, "As": 1180, "Sr": 515, "Y": 802, "Zr": 0.9,
            "La": 3800, "Ce": 5100, "Pr": 438, "Nd": 1450, "Sm": 197, "Eu": 18.6, "Gd": 186,
            "Tb": 24.8, "Dy": 139, "Ho": 28, "Er": 76.9, "Tm": 9.48, "Yb": 48.1, "Lu": 6.03,
            "Pb": 0.733, "Th": 290, "U": 13.3,
        },
        {
            "Mg": (107, 130), "V": (20.3, 58.9), "Mn": (93, 103), "Fe": (278, 304),
            "As": (665, 1570), "Sr": (477, 548), "Y": (631, 1090), "La": (2870, 5020),
            "Ce": (4480, 5740), "Pr": (393, 508), "Nd": (1290, 1710), "Sm": (167, 257),
            "Eu": (15.8, 21.9), "Gd": (151, 236), "Tb": (20.6, 29.9), "Dy": (118, 178),
            "Ho": (23.6, 34.7), "Er": (65.3, 96.3), "Tm": (7.96, 11.5), "Yb": (40, 61.7),
            "Lu": (5.2, 6.68), "Pb": (0.7, 0.8), "Th": (183, 395), "U": (9.38, 20.6),
        }),
    "Madagascar": Material(
        "Apatites", "Madagascar apatite", r"mad(?:-?ucsb|-?ap(?:atite)?)?-?\d*|madagascar-apatite|apatite-madagascar",
        {
         "Mao et al. (2016)": "10.2113/econgeo.111.5.1187",
         "Apen (2022)": "10.25349/D94K79"},
        {
            "V": 32, "Mn": 243, "Sr": 2050, "Y": 284, "Zr": 19, "La": 2040, "Ce": 4360, "Pr": 481,
            "Nd": 1420, "Sm": 191, "Eu": 28.2, "Gd": 120, "Tb": 12.3, "Dy": 57.5, "Ho": 9.79,
            "Er": 24.3, "Tm": 2.98, "Yb": 16.1, "Lu": 2.28, "Pb": 26.3, "Th": 674, "U": 26.3,
        },
        {
            "Mn": (241, 245), "Sr": (1940, 2290), "Y": (252, 301), "La": (1880, 2130),
            "Ce": (4040, 4840), "Pr": (403, 520), "Nd": (1360, 1480), "Sm": (171, 205),
            "Eu": (25.1, 30), "Gd": (113, 130), "Tb": (11, 13.2), "Dy": (54, 59.5), "Ho": (9, 10.4),
            "Er": (22.1, 25.8), "Tm": (2.71, 3.19), "Yb": (14.4, 17), "Lu": (2, 2.43),
            "Pb": (26, 27), "Th": (654, 709), "U": (26, 27),
        }),
    "McClure": Material(
        "Apatites", "McClure Mountain apatite", r"mcclure(?:-?(?:mountain|mtn|mt))?(?:-apatite)?-?\d*",
        {"Apen (2022)": "10.25349/D94K79"},
        {
            "Sr": 4040, "Y": 212, "La": 1520, "Ce": 2860, "Pr": 266, "Nd": 817, "Sm": 95.5,
            "Eu": 34.5, "Gd": 74.9, "Tb": 8.13, "Dy": 40, "Ho": 7.11, "Er": 19.1, "Tm": 2.46,
            "Yb": 13.3, "Lu": 1.95, "Th": 44.5, "U": 14.4,
        },
        {
            "Sr": (3600, 4350), "Y": (146, 279), "La": (1290, 1840), "Ce": (2230, 3320),
            "Pr": (200, 330), "Nd": (664, 1050), "Sm": (75.2, 134), "Eu": (25.9, 43.2),
            "Gd": (57.4, 110), "Tb": (5.35, 11.6), "Dy": (26.9, 58.3), "Ho": (5.15, 10.4),
            "Er": (13.5, 26.4), "Tm": (1.74, 3.28), "Yb": (9.95, 16.6), "Lu": (1.5, 2.58),
            "Th": (25.4, 85.5), "U": (9.24, 25.8),
        }),
    "OD306": Material(
        "Apatites", "OD306", r"od-?306",
        {"Apen (2022)": "10.25349/D94K79"},
        {
            "Sr": 192, "Y": 1260, "La": 2620, "Ce": 7440, "Pr": 820, "Nd": 2690, "Sm": 338,
            "Eu": 45, "Gd": 278, "Tb": 33.8, "Dy": 188, "Ho": 37.5, "Er": 107, "Tm": 15, "Yb": 86.2,
            "Lu": 14.8, "Th": 90.7, "U": 23.3,
        },
        {
            "Sr": (180, 212), "Y": (1040, 1420), "La": (2340, 2780), "Ce": (6610, 8100),
            "Pr": (702, 886), "Nd": (2400, 2870), "Sm": (300, 382), "Eu": (39.8, 47.7),
            "Gd": (255, 331), "Tb": (29.3, 40.7), "Dy": (163, 222), "Ho": (32.8, 44.8),
            "Er": (92.2, 126), "Tm": (12.8, 17), "Yb": (76.6, 102), "Lu": (12.5, 17.3),
            "Th": (79.6, 100), "U": (21.4, 24.7),
        }),
    "CTA-AC-1": Material(
        "Apatites", "CTA-AC-1", r"cta-?ac-?1",
        {"Dybczynski et al. (1991), in Mao et al. (2016)": "10.2113/econgeo.111.5.1187"},
        {
            "V": 104, "Mn": 317, "Cu": 54, "Zn": 38, "Sr": 20000, "Y": 272, "Zr": 51, "Ba": 767,
            "La": 2176, "Ce": 3326, "Sm": 162, "Eu": 46.7, "Gd": 124, "Yb": 11, "Th": 21.8, "U": 4.4,
        }),
    "91500": Material(
        "Zircons", "91500", r"z?-?91500",
        {
         "iolite, d'après Wiedenbeck et al. (1995) et GeoReM": "10.1111/j.1751-908X.1995.tb00147.x",
         "Apen (2022)": "10.25349/D94K79"},
        {
            "Y": 139, "Nb": 0.79, "Ti": 4.8, "Ce": 2.6, "Eu": 0.22, "Gd": 2.21, "Tb": 0.85,
            "Dy": 11.7, "Ho": 4.78, "Er": 25.1, "Tm": 6.55, "Yb": 69.8, "Lu": 12.7, "Hf": 5900,
            "Th": 30, "U": 80,
        },
        {
            "Y": (129, 178), "Ti": (2.33, 6.97), "Ce": (2.17, 3.33), "Eu": (0.105, 0.357),
            "Gd": (1.54, 3.37), "Tb": (0.666, 1.11), "Dy": (9.5, 14.3), "Ho": (4.31, 6.02),
            "Er": (22.4, 31.8), "Tm": (5.62, 8.03), "Yb": (61.2, 85.6), "Lu": (10.9, 16.6),
            "Hf": (5440, 7790),
        }),
    "GJ-1": Material(
        "Zircons", "GJ-1", r"gj-?1",
        {
         "iolite, d'après Liu et al. (2010)": "10.1007/s11434-010-3052-4",
         "Apen (2022)": "10.25349/D94K79"},
        {
            "Y": 253, "Nb": 1.51, "Ti": 3.82, "Ce": 16.8, "Nd": 0.657, "Sm": 1.62, "Eu": 1.09,
            "Gd": 7.4, "Tb": 2.06, "Dy": 21.1, "Ho": 7.3, "Er": 30.7, "Tm": 6.73, "Yb": 64.4,
            "Lu": 12.9, "Hf": 6760, "Th": 10.2, "U": 288,
        },
        {
            "Y": (239, 346), "Ti": (2.5, 6.3), "Ce": (15.1, 22.2), "Nd": (0.349, 1.19),
            "Sm": (1.15, 2.57), "Eu": (0.843, 1.55), "Gd": (6.23, 10.4), "Tb": (1.79, 3.05),
            "Dy": (18.8, 28.3), "Ho": (6.51, 9.47), "Er": (27.6, 41.4), "Tm": (5.94, 8.84),
            "Yb": (60.3, 87.7), "Lu": (11.3, 17.4), "Hf": (6340, 9090), "Th": (9.51, 11.4),
            "U": (281, 296),
        }),
    "Plesovice": Material(
        "Zircons", "Plešovice", r"ples(?:ovice)?-?\d*",
        {
         "Apen (2022)": "10.25349/D94K79",
         "iolite, d'après Sláma et al. (2008)": "10.1016/j.chemgeo.2007.11.005"},
        {
            "Y": 473, "Ti": 45.6, "Ce": 2.54, "Nd": 2.21, "Sm": 3.22, "Eu": 0.865, "Gd": 12.3,
            "Tb": 4.59, "Dy": 51, "Ho": 14.3, "Er": 50.1, "Tm": 8.68, "Yb": 64.8, "Lu": 8.13,
            "Hf": 12100, "Th": 70.2, "U": 673,
        },
        {
            "Y": (436, 508), "Ti": (31.8, 54.4), "Ce": (1.93, 4.04), "Nd": (1.18, 3.58),
            "Sm": (2.36, 4.4), "Eu": (0.585, 1.08), "Gd": (9.64, 14.5), "Tb": (4.1, 5.25),
            "Dy": (45.2, 55.9), "Ho": (12.8, 15.7), "Er": (45.6, 55.6), "Tm": (8.06, 9.49),
            "Yb": (58.3, 70.5), "Lu": (7.29, 9.38), "Hf": (11200, 16200), "Th": (49.2, 78),
            "U": (492, 755),
        }),
    "NIST610": Material(
        "Verres NIST", "NIST SRM 610", r"(?:nist-?|srm-?)+610",
        {"Jochum et al. (2011)": "10.1111/j.1751-908X.2011.00120.x"},
        {
            "SiO2": 69.7, "Al2O3": 1.95, "CaO": 11.4, "Na2O": 13.4, "Li": 468, "Be": 476, "B": 350,
            "F": 304, "Mg": 432, "P": 413, "S": 575, "Cl": 274, "K": 464, "Sc": 455, "Ti": 452,
            "V": 450, "Cr": 408, "Mn": 444, "Fe": 458, "Co": 410, "Ni": 458.7, "Cu": 441, "Zn": 460,
            "Ga": 433, "Ge": 447, "As": 325, "Se": 138, "Br": 93, "Rb": 425.7, "Sr": 515.5,
            "Y": 462, "Zr": 448, "Nb": 465, "Mo": 417, "Rh": 1.29, "Pd": 1.21, "Ag": 251, "Cd": 270,
            "In": 434, "Sn": 430, "Sb": 396, "Te": 302, "Cs": 366, "Ba": 452, "La": 440, "Ce": 453,
            "Pr": 448, "Nd": 430, "Sm": 453, "Eu": 447, "Gd": 449, "Tb": 437, "Dy": 437, "Ho": 449,
            "Er": 455, "Tm": 435, "Yb": 450, "Lu": 439, "Hf": 435, "Ta": 446, "W": 444, "Re": 49.9,
            "Pt": 3.12, "Au": 23.6, "Tl": 59.6, "Pb": 426, "Bi": 384, "Th": 457.2, "U": 461.5,
        }),
    "NIST612": Material(
        "Verres NIST", "NIST SRM 612", r"(?:nist-?|srm-?)+612",
        {"Jochum et al. (2011)": "10.1111/j.1751-908X.2011.00120.x"},
        {
            "SiO2": 72.1, "Al2O3": 2.03, "CaO": 11.9, "Na2O": 13.7, "Li": 40.2, "Be": 37.5,
            "B": 34.3, "F": 80, "Mg": 68, "P": 46.6, "S": 377, "Cl": 142, "K": 62.3, "Sc": 39.9,
            "Ti": 44, "V": 38.8, "Cr": 36.4, "Mn": 38.7, "Fe": 51, "Co": 35.5, "Ni": 38.8,
            "Cu": 37.8, "Zn": 39.1, "Ga": 36.9, "Ge": 36.1, "As": 35.7, "Se": 16.3, "Rb": 31.4,
            "Sr": 78.4, "Y": 38.3, "Zr": 37.9, "Nb": 38.9, "Mo": 37.4, "Rh": 0.91, "Pd": 1.05,
            "Ag": 22, "Cd": 28.1, "In": 38.9, "Sn": 38.6, "Sb": 34.7, "Cs": 42.7, "Ba": 39.3,
            "La": 36, "Ce": 38.4, "Pr": 37.9, "Nd": 35.5, "Sm": 37.7, "Eu": 35.6, "Gd": 37.3,
            "Tb": 37.6, "Dy": 35.5, "Ho": 38.3, "Er": 38, "Tm": 36.8, "Yb": 39.2, "Lu": 37,
            "Hf": 36.7, "Ta": 37.6, "W": 38, "Re": 6.63, "Ir": 0.0045, "Pt": 2.51, "Au": 4.77,
            "Tl": 14.9, "Pb": 38.57, "Bi": 30.2, "Th": 37.79, "U": 37.38,
        }),
    "NIST614": Material(
        "Verres NIST", "NIST SRM 614", r"(?:nist-?|srm-?)+614",
        {"Jochum et al. (2011)": "10.1111/j.1751-908X.2011.00120.x"},
        {
            "SiO2": 72.1, "Al2O3": 2.04, "CaO": 11.9, "Na2O": 13.7, "Li": 1.69, "Be": 0.753,
            "B": 1.49, "F": 6.2, "Mg": 33.8, "P": 11.4, "S": 291, "Cl": 102, "K": 30, "Sc": 0.74,
            "Ti": 3.61, "V": 1.01, "Cr": 1.19, "Mn": 1.42, "Fe": 18.8, "Co": 0.79, "Ni": 1.1,
            "Cu": 1.37, "Zn": 2.79, "Ga": 1.31, "Ge": 0.942, "As": 0.74, "Se": 0.4, "Rb": 0.855,
            "Sr": 45.8, "Y": 0.79, "Zr": 0.848, "Nb": 0.824, "Mo": 0.8, "Rh": 1.54, "Pd": 2.05,
            "Ag": 0.42, "Cd": 0.56, "In": 0.79, "Sn": 1.68, "Sb": 0.79, "Cs": 0.664, "Ba": 3.2,
            "La": 0.72, "Ce": 0.813, "Pr": 0.768, "Nd": 0.752, "Sm": 0.754, "Eu": 0.77, "Gd": 0.763,
            "Tb": 0.739, "Dy": 0.746, "Ho": 0.749, "Er": 0.74, "Tm": 0.732, "Yb": 0.777,
            "Lu": 0.732, "Hf": 0.711, "Ta": 0.808, "W": 0.806, "Re": 0.17, "Ir": 0.002, "Pt": 2.36,
            "Au": 0.48, "Tl": 0.273, "Pb": 2.32, "Bi": 0.581, "Th": 0.748, "U": 0.823,
        }),
    "NIST616": Material(
        "Verres NIST", "NIST SRM 616", r"(?:nist-?|srm-?)+616",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 72.5, "Na2O": 1.37, "Li": 0.895, "Be": 0.028, "B": 0.94, "Mg": 34.7,
            "Si": 338892, "P": 13, "K": 29, "Sc": 0.026, "Ti": 2.65, "V": 0.228, "Cr": 0.4,
            "Mn": 0.609, "Fe": 16, "Co": 0.051, "Ni": 0.435, "Cu": 0.7, "Zn": 1.33, "Ga": 0.5,
            "Ge": 0.283, "As": 0.2, "Se": 0.22, "Rb": 0.104, "Sr": 41.72, "Y": 0.0288, "Zr": 0.0951,
            "Nb": 0.0194, "Mo": 0.0879, "Ag": 0.048, "Cd": 0.036, "In": 0.0302, "Sn": 1.18,
            "Sb": 0.076, "Cs": 0.027, "Ba": 2.31, "La": 0.0298, "Ce": 0.0292, "Pr": 0.015,
            "Nd": 0.0227, "Sm": 0.0164, "Eu": 0.0146, "Gd": 0.0162, "Tb": 0.0145, "Dy": 0.0173,
            "Ho": 0.0169, "Er": 0.0157, "Tm": 0.0144, "Yb": 0.0171, "Lu": 0.0145, "Hf": 0.0154,
            "Ta": 0.0299, "W": 0.043, "Re": 0.0036, "Au": 0.189, "Tl": 0.0081, "Pb": 1.85,
            "Bi": 0.021, "Th": 0.0252, "U": 0.0721,
        }),
    "BCR-2G": Material(
        "Verres USGS", "BCR-2G", r"bcr-?2-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 54.4, "TiO2": 2.27, "Al2O3": 13.4, "FeOT": 12.4, "MnO": 0.19, "MgO": 3.56,
            "CaO": 7.06, "Na2O": 3.23, "K2O": 1.74, "P2O5": 0.37, "Li": 9, "Be": 2.3, "B": 6,
            "Na": 23961.4, "Mg": 21469.1, "Al": 70918.2, "Si": 254301, "P": 1614.59, "K": 14900,
            "Ca": 50457.4, "Sc": 33, "Ti": 14100, "V": 425, "Cr": 17, "Mn": 1550, "Fe": 96385.5,
            "Co": 38, "Ni": 13, "Cu": 21, "Zn": 125, "Ga": 23, "Ge": 1.5, "Rb": 47, "Sr": 342,
            "Y": 35, "Zr": 184, "Nb": 12.5, "Mo": 270, "Ag": 0.5, "Cd": 0.2, "In": 0.11, "Sn": 2.6,
            "Sb": 0.35, "Cs": 1.16, "Ba": 683, "La": 24.7, "Ce": 53.3, "Pr": 6.7, "Nd": 28.9,
            "Sm": 6.59, "Eu": 1.97, "Gd": 6.71, "Tb": 1.02, "Dy": 6.44, "Ho": 1.27, "Er": 3.7,
            "Tm": 0.51, "Yb": 3.39, "Lu": 0.503, "Hf": 4.84, "Ta": 0.78, "W": 0.5, "Re": 0.0062,
            "Tl": 0.3, "Pb": 11, "Bi": 0.05, "Th": 5.9, "U": 1.69,
        }),
    "BHVO-2G": Material(
        "Verres USGS", "BHVO-2G", r"bhvo-?2-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 49.3, "TiO2": 2.79, "Al2O3": 13.6, "FeOT": 11.3, "MnO": 0.17, "MgO": 7.13,
            "CaO": 11.4, "Na2O": 2.4, "K2O": 0.51, "P2O5": 0.29, "Li": 4.4, "Be": 1.3,
            "Na": 17804.2, "Mg": 42998.4, "Al": 71976.7, "Si": 230460, "P": 1265.49, "K": 4270,
            "Ca": 81475.1, "Sc": 33, "Ti": 16300, "V": 308, "Cr": 293, "Mn": 1316.6, "Fe": 87835.2,
            "Co": 44, "Ni": 116, "Cu": 127, "Zn": 102, "Ga": 22, "Ge": 1.6, "Rb": 9.2, "Sr": 396,
            "Y": 26, "Zr": 170, "Nb": 18.3, "Mo": 3.8, "Cd": 0.1, "In": 0.1, "Sn": 2.6, "Sb": 0.3,
            "Cs": 0.1, "Ba": 131, "La": 15.2, "Ce": 37.6, "Pr": 5.35, "Nd": 24.5, "Sm": 6.1,
            "Eu": 2.07, "Gd": 6.16, "Tb": 0.92, "Dy": 5.28, "Ho": 0.98, "Er": 2.56, "Tm": 0.34,
            "Yb": 2.01, "Lu": 0.279, "Hf": 4.32, "Ta": 1.15, "W": 0.23, "Re": 0.00047, "Pb": 1.7,
            "Bi": 0.01, "Th": 1.22, "U": 0.403,
        }),
    "BIR-1G": Material(
        "Verres USGS", "BIR-1G", r"bir-?1-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 47.5, "TiO2": 1.04, "Al2O3": 15.5, "FeOT": 10.4, "MnO": 0.19, "MgO": 9.4,
            "CaO": 13.3, "Na2O": 1.85, "P2O5": 0.027, "Li": 3, "Be": 0.1, "Na": 13724, "Mg": 56688,
            "Al": 82032.3, "Si": 222046, "P": 117.822, "K": 183, "Ca": 95054.3, "Sc": 43, "V": 326,
            "Cr": 392, "Mn": 1471.5, "Fe": 80839.5, "Co": 52, "Ni": 178, "Cu": 119, "Zn": 78,
            "Ga": 15, "Ge": 1.2, "Rb": 0.197, "Sr": 109, "Y": 14.3, "Zr": 14, "Nb": 0.52,
            "Mo": 0.075, "Cd": 0.14, "In": 0.086, "Sn": 2.3, "Sb": 0.56, "Cs": 0.007, "Ba": 6.5,
            "La": 0.609, "Ce": 1.89, "Pr": 0.37, "Nd": 2.37, "Sm": 1.09, "Eu": 0.517, "Gd": 1.85,
            "Tb": 0.35, "Dy": 2.55, "Ho": 0.56, "Er": 1.7, "Tm": 0.24, "Yb": 1.64, "Lu": 0.248,
            "Hf": 0.57, "Ta": 0.036, "Re": 0.00053, "Pb": 3.7, "Bi": 0.009, "Th": 0.03, "U": 0.023,
        }),
    "GSA-1G": Material(
        "Verres USGS", "GSA-1G", r"gsa-?1-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 51.2, "TiO2": 1.52, "Al2O3": 13.7, "FeOT": 14.2, "MgO": 3.5, "CaO": 7.77,
            "Na2O": 3.6, "K2O": 2.7, "Li": 1.7, "Be": 0.085, "B": 23, "Na": 26706.2, "Mg": 21107.2,
            "Al": 72506, "Si": 239342, "P": 56, "K": 23100, "Ca": 55531.7, "Sc": 0.4, "Ti": 9112.16,
            "V": 1.08, "Cr": 6.4, "Mn": 155, "Fe": 110377, "Co": 1.6, "Ni": 15.1, "Cu": 2.5,
            "Zn": 9.6, "Ga": 6.4, "Ge": 0.6, "As": 0.51, "Rb": 0.98, "Sr": 28.1, "Y": 0.26,
            "Zr": 5.8, "Nb": 27, "Mo": 0.37, "Ag": 1.6, "Cd": 0.15, "In": 0.016, "Sn": 2.7,
            "Sb": 7.5, "Cs": 0.022, "Ba": 57.8, "La": 0.87, "Ce": 0.43, "Pr": 0.052, "Nd": 0.185,
            "Sm": 0.031, "Eu": 0.007, "Gd": 0.029, "Tb": 0.0045, "Dy": 0.029, "Ho": 0.0055,
            "Er": 0.015, "Tm": 0.0019, "Yb": 0.012, "Lu": 0.0022, "Hf": 0.18, "Ta": 1.5, "W": 0.34,
            "Au": 0.9, "Tl": 0.03, "Pb": 11.4, "Bi": 0.07, "Th": 0.11, "U": 0.172,
        }),
    "GSC-1G": Material(
        "Verres USGS", "GSC-1G", r"gsc-?1-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 52.6, "TiO2": 1.37, "Al2O3": 13.5, "FeOT": 13.7, "MgO": 3.6, "CaO": 7.1,
            "Na2O": 3.6, "Li": 5.9, "Be": 4.5, "B": 26, "Na": 26706.2, "Mg": 21710.3, "Al": 71447.5,
            "Si": 245886, "P": 1000, "K": 25700, "Ca": 50743.3, "Sc": 5.4, "Ti": 8212.94, "V": 5.4,
            "Cr": 10.3, "Mn": 176, "Fe": 106490, "Co": 5.9, "Ni": 21, "Cu": 16, "Zn": 12.7,
            "Ga": 10, "Ge": 4, "As": 3.2, "Se": 0.2, "Rb": 4.92, "Sr": 32.3, "Y": 4.8, "Zr": 6.8,
            "Nb": 4.5, "Mo": 4.6, "Ag": 4.1, "Cd": 1.9, "In": 4.5, "Sn": 5.3, "Sb": 5.3, "Cs": 3.5,
            "Ba": 34.8, "La": 4.36, "Ce": 4.62, "Pr": 4.8, "Nd": 4.72, "Sm": 5, "Eu": 4.4,
            "Gd": 5.29, "Tb": 5.1, "Dy": 5.41, "Ho": 5.1, "Er": 3.72, "Tm": 5.2, "Yb": 5.29,
            "Lu": 5.33, "Hf": 4.3, "Ta": 4.4, "W": 4.5, "Au": 6, "Tl": 0.27, "Pb": 14, "Bi": 3.4,
            "Th": 4.2, "U": 4.7,
        }),
    "GSD-1G": Material(
        "Verres USGS", "GSD-1G", r"gsd-?1-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 53.2, "TiO2": 1.24, "Al2O3": 13.4, "FeOT": 13.3, "MgO": 3.6, "CaO": 7.2,
            "Na2O": 3.6, "K2O": 3, "Li": 43, "Be": 46, "B": 50, "Na": 26706.2, "Mg": 21710.3,
            "Al": 70918.2, "Si": 248691, "P": 860, "K": 25300, "Ca": 51458, "Sc": 52, "Ti": 7433.61,
            "V": 44, "Cr": 42, "Mn": 220, "Fe": 103381, "Co": 40, "Ni": 58, "Cu": 42, "Zn": 54,
            "Ga": 54, "Ge": 32, "As": 27, "Se": 2, "Rb": 37.3, "Sr": 69.4, "Y": 42, "Zr": 42,
            "Nb": 42, "Mo": 39, "Ag": 23, "Cd": 18, "In": 38, "Sn": 29, "Sb": 43, "Cs": 32,
            "Ba": 67, "La": 39.1, "Ce": 41.4, "Pr": 45, "Nd": 44.7, "Sm": 47.8, "Eu": 41,
            "Gd": 50.7, "Tb": 47, "Dy": 51.2, "Ho": 49, "Er": 40.1, "Tm": 49, "Yb": 50.9,
            "Lu": 51.5, "Hf": 39, "Ta": 40, "W": 43, "Au": 4, "Tl": 0.9, "Pb": 50, "Bi": 35,
            "Th": 41, "U": 41,
        }),
    "GSE-1G": Material(
        "Verres USGS", "GSE-1G", r"gse-?1-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 53.7, "TiO2": 0.075, "Al2O3": 13, "FeOT": 12.7, "MgO": 3.5, "CaO": 7.4,
            "Na2O": 3.9, "K2O": 2.6, "Li": 430, "Be": 490, "B": 330, "Na": 28931.8, "Mg": 21107.2,
            "Al": 68801.3, "Si": 251028, "P": 70, "K": 21800, "Ca": 52887.4, "Sc": 530,
            "Ti": 449.613, "V": 440, "Cr": 400, "Mn": 590, "Fe": 98717.5, "Co": 380, "Ni": 440,
            "Cu": 380, "Zn": 460, "Ga": 490, "Ge": 320, "As": 260, "Se": 20, "Rb": 356, "Sr": 447,
            "Y": 410, "Zr": 410, "Nb": 420, "Mo": 390, "Ag": 200, "Cd": 160, "In": 370, "Sn": 280,
            "Sb": 450, "Cs": 310, "Ba": 427, "La": 392, "Ce": 414, "Pr": 460, "Nd": 453, "Sm": 488,
            "Eu": 410, "Gd": 514, "Tb": 480, "Dy": 524, "Ho": 501, "Er": 595, "Tm": 500, "Yb": 520,
            "Lu": 518, "Hf": 395, "Ta": 390, "W": 430, "Re": 120, "Au": 7, "Tl": 2, "Pb": 378,
            "Bi": 320, "Th": 380, "U": 420,
        }),
    "ATHO-G": Material(
        "Verres MPI-DING", "ATHO-G", r"atho-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 75.6, "TiO2": 0.255, "Al2O3": 12.2, "FeOT": 3.27, "MnO": 0.106, "MgO": 0.103,
            "CaO": 1.7, "Na2O": 3.75, "K2O": 2.64, "P2O5": 0.025, "Li": 28.6, "Be": 3.2, "B": 5.7,
            "F": 0.7, "Na": 27819, "Mg": 621.155, "Al": 64567.3, "Si": 353403, "P": 109.094,
            "S": 0.6, "Cl": 430, "K": 21916, "Ca": 12149.8, "Sc": 7, "Ti": 1528.69, "V": 3.91,
            "Cr": 6.1, "Mn": 820.942, "Fe": 25417.8, "Co": 2.13, "Ni": 13, "Cu": 18.6, "Zn": 141,
            "Ga": 25.3, "Ge": 1.8, "As": 1.4, "Se": 0.1, "Br": 1.2, "Rb": 65.3, "Sr": 94.1,
            "Y": 94.5, "Zr": 512, "Nb": 62.4, "Mo": 4.8, "Ag": 0.3, "Cd": 0.5, "In": 0.17,
            "Sn": 5.41, "Sb": 0.32, "Cs": 1.08, "Ba": 547, "La": 55.6, "Ce": 121, "Pr": 14.6,
            "Nd": 60.9, "Sm": 14.2, "Eu": 2.76, "Gd": 15.3, "Tb": 2.51, "Dy": 16.2, "Ho": 3.43,
            "Er": 10.3, "Tm": 1.52, "Yb": 10.5, "Lu": 1.54, "Hf": 13.7, "Ta": 3.9, "W": 9.3,
            "Re": 0.0005, "Au": 0.03, "Tl": 0.07, "Pb": 5.67, "Bi": 0.05, "Th": 7.4, "U": 2.37,
        }),
    "BM90/21-G": Material(
        "Verres MPI-DING", "BM90/21-G", r"bm-?90-?21-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 53.1, "TiO2": 0.062, "Al2O3": 2.33, "FeOT": 6.8, "MnO": 0.109, "MgO": 34.3,
            "CaO": 2.1, "Na2O": 0.115, "K2O": 0.00372, "P2O5": 0.0004, "Li": 2.2, "Be": 0.01,
            "B": 4.2, "F": 2.6, "Na": 853.116, "Mg": 206851, "Al": 12331.3, "Si": 248224,
            "P": 1.74551, "S": 1.2, "Cl": 0.7, "K": 30.8816, "Ca": 15008.6, "Sc": 13.3,
            "Ti": 371.68, "V": 61, "Cr": 2190, "Mn": 844.176, "Fe": 52856.6, "Co": 97.6, "Ni": 1900,
            "Cu": 37.9, "Zn": 39.9, "Ga": 2.3, "Ge": 0.44, "As": 0.03, "Se": 0.009, "Br": 0.1,
            "Rb": 0.374, "Sr": 0.78, "Y": 2.18, "Zr": 20, "Nb": 0.039, "Mo": 19, "Ag": 0.3,
            "Cd": 0.1, "In": 0.19, "Sn": 0.4, "Sb": 0.037, "Cs": 1.07, "Ba": 0.533, "La": 0.223,
            "Ce": 0.471, "Pr": 0.075, "Nd": 0.367, "Sm": 0.147, "Eu": 0.053, "Gd": 0.253,
            "Tb": 0.051, "Dy": 0.361, "Ho": 0.083, "Er": 0.264, "Tm": 0.041, "Yb": 0.28,
            "Lu": 0.045, "Hf": 0.52, "Ta": 0.0031, "W": 0.49, "Re": 0.0008, "Au": 0.064,
            "Tl": 0.006, "Pb": 0.57, "Bi": 0.0015, "Th": 0.054, "U": 0.084,
        }),
    "GOR128-G": Material(
        "Verres MPI-DING", "GOR128-G", r"gor-?128-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 46.1, "TiO2": 0.288, "Al2O3": 9.91, "FeOT": 9.81, "MnO": 0.176, "MgO": 26,
            "CaO": 6.24, "Na2O": 0.574, "K2O": 0.036, "P2O5": 0.025, "Li": 10.4, "Be": 0.034,
            "B": 23.5, "F": 25, "Na": 4258.16, "Mg": 156797, "Al": 52447.7, "Si": 215501,
            "P": 109.094, "S": 4.3, "Cl": 12, "K": 298.854, "Ca": 44596.9, "Sc": 32.1,
            "Ti": 1726.52, "V": 189, "Cr": 2272, "Mn": 1363.07, "Fe": 76253.4, "Co": 92.4,
            "Ni": 1074, "Cu": 63.8, "Zn": 74.7, "Ga": 8.67, "Ge": 0.96, "As": 0.1, "Se": 0.03,
            "Br": 0.3, "Rb": 0.406, "Sr": 30, "Y": 11.8, "Zr": 10, "Nb": 0.099, "Mo": 0.71,
            "Ag": 0.5, "Cd": 0.072, "In": 0.067, "Sn": 0.224, "Sb": 0.01, "Cs": 0.24, "Ba": 1.06,
            "La": 0.121, "Ce": 0.45, "Pr": 0.1, "Nd": 0.784, "Sm": 0.525, "Eu": 0.264, "Gd": 1.17,
            "Tb": 0.248, "Dy": 1.98, "Ho": 0.443, "Er": 1.4, "Tm": 0.204, "Yb": 1.41, "Lu": 0.206,
            "Hf": 0.349, "Ta": 0.019, "W": 15.5, "Re": 0.0006, "Au": 0.024, "Tl": 0.003,
            "Pb": 0.345, "Bi": 0.0009, "Th": 0.008, "U": 0.0121,
        }),
    "GOR132-G": Material(
        "Verres MPI-DING", "GOR132-G", r"gor-?132-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 45.5, "TiO2": 0.306, "Al2O3": 11, "FeOT": 10.1, "MnO": 0.154, "MgO": 22.4,
            "CaO": 8.45, "Na2O": 0.83, "K2O": 0.0308, "P2O5": 0.036, "Li": 8.9, "Be": 0.08,
            "B": 17.2, "F": 22, "Na": 6157.27, "Mg": 135086, "Al": 58216.5, "Si": 212696,
            "P": 157.095, "S": 1.8, "Cl": 6.2, "K": 255.687, "Ca": 60391.7, "Sc": 36.5,
            "Ti": 1834.42, "V": 214, "Cr": 2528, "Mn": 1192.69, "Fe": 78507.6, "Co": 92.7,
            "Ni": 1187, "Cu": 205, "Zn": 76.8, "Ga": 10.4, "Ge": 0.68, "As": 0.16, "Se": 0.03,
            "Br": 0.2, "Rb": 2.1, "Sr": 15.3, "Y": 12.9, "Zr": 9.9, "Nb": 0.073, "Mo": 30.5,
            "Ag": 0.04, "Cd": 0.08, "In": 0.09, "Sn": 0.34, "Sb": 0.06, "Cs": 7.45, "Ba": 0.815,
            "La": 0.0842, "Ce": 0.393, "Pr": 0.089, "Nd": 0.689, "Sm": 0.508, "Eu": 0.255,
            "Gd": 1.19, "Tb": 0.269, "Dy": 2.15, "Ho": 0.507, "Er": 1.56, "Tm": 0.234, "Yb": 1.61,
            "Lu": 0.237, "Hf": 0.357, "Ta": 0.031, "W": 25.4, "Re": 0.0009, "Au": 0.11, "Tl": 0.001,
            "Pb": 19.5, "Bi": 0.007, "Th": 0.009, "U": 0.048,
        }),
    "KL2-G": Material(
        "Verres MPI-DING", "KL2-G", r"kl-?2-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 50.3, "TiO2": 2.56, "Al2O3": 13.3, "FeOT": 10.7, "MnO": 0.165, "MgO": 7.34,
            "CaO": 10.9, "Na2O": 2.35, "K2O": 0.48, "P2O5": 0.232, "Li": 5.1, "Be": 0.88, "B": 2.73,
            "F": 177, "Na": 17433.2, "Mg": 44264.9, "Al": 70389, "Si": 235135, "P": 1012.39,
            "S": 7.7, "Cl": 26, "K": 3984.73, "Ca": 77901.7, "Sc": 31.8, "Ti": 15346.8, "V": 309,
            "Cr": 294, "Mn": 1277.88, "Fe": 83171.4, "Co": 41.2, "Ni": 112, "Cu": 87.9, "Zn": 110,
            "Ga": 20, "Ge": 1.3, "As": 0.17, "Se": 0.07, "Rb": 8.7, "Sr": 356, "Y": 25.4, "Zr": 152,
            "Nb": 15, "Mo": 3.6, "Ag": 0.15, "Cd": 0.09, "In": 0.24, "Sn": 1.54, "Sb": 0.14,
            "Cs": 0.115, "Ba": 123, "La": 13.1, "Ce": 32.4, "Pr": 4.6, "Nd": 21.6, "Sm": 5.54,
            "Eu": 1.92, "Gd": 5.92, "Tb": 0.89, "Dy": 5.22, "Ho": 0.961, "Er": 2.54, "Tm": 0.331,
            "Yb": 2.1, "Lu": 0.285, "Hf": 3.93, "Ta": 0.961, "W": 0.37, "Re": 0.0007, "Au": 0.4,
            "Pb": 2.07, "Bi": 0.036, "Th": 1.02, "U": 0.548,
        }),
    "ML3B-G": Material(
        "Verres MPI-DING", "ML3B-G", r"ml-?3b-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 51.4, "TiO2": 2.13, "Al2O3": 13.6, "FeOT": 10.9, "MnO": 0.17, "MgO": 6.59,
            "CaO": 10.5, "Na2O": 2.4, "K2O": 0.385, "P2O5": 0.23, "Li": 4.5, "Be": 0.62, "B": 2.5,
            "F": 70, "Na": 17804.2, "Mg": 39741.9, "Al": 71976.7, "Si": 240277, "P": 1003.67,
            "S": 1.2, "Cl": 7.5, "K": 3196.08, "Ca": 75042.9, "Sc": 31.6, "Ti": 12769, "V": 268,
            "Cr": 177, "Mn": 1316.6, "Fe": 84726, "Co": 41.2, "Ni": 107, "Cu": 112, "Zn": 108,
            "Ga": 19.6, "Ge": 1.1, "As": 0.28, "Se": 0.06, "Br": 0.2, "Rb": 5.8, "Sr": 312,
            "Y": 23.9, "Zr": 122, "Nb": 8.61, "Mo": 16.7, "Ag": 0.03, "Cd": 0.1, "In": 0.2,
            "Sn": 1.14, "Sb": 0.11, "Cs": 0.14, "Ba": 80.1, "La": 8.99, "Ce": 23.1, "Pr": 3.43,
            "Nd": 16.7, "Sm": 4.75, "Eu": 1.67, "Gd": 5.26, "Tb": 0.797, "Dy": 4.84, "Ho": 0.906,
            "Er": 2.44, "Tm": 0.324, "Yb": 2.06, "Lu": 0.286, "Hf": 3.22, "Ta": 0.555, "W": 0.35,
            "Re": 0.0007, "Au": 0.065, "Tl": 0.008, "Pb": 1.38, "Bi": 0.006, "Th": 0.548, "U": 0.442,
        }),
    "StHs6/80-G": Material(
        "Verres MPI-DING", "StHs6/80-G", r"sths-?6-?80-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 63.7, "TiO2": 0.703, "Al2O3": 17.8, "FeOT": 4.37, "MnO": 0.076, "MgO": 1.97,
            "CaO": 5.28, "Na2O": 4.44, "K2O": 1.29, "P2O5": 0.164, "Li": 20.7, "Be": 1.2, "B": 11.8,
            "F": 320, "Na": 32937.7, "Mg": 11880.4, "Al": 94204.8, "Si": 297775, "P": 715.657,
            "S": 2.7, "Cl": 231, "K": 10708.9, "Ca": 37735.8, "Sc": 11.5, "Ti": 4214.38, "V": 90.3,
            "Cr": 16.9, "Mn": 588.6, "Fe": 33968.1, "Co": 13.2, "Ni": 23.7, "Cu": 41.5, "Zn": 67,
            "Ga": 20.9, "Ge": 1.1, "As": 2.73, "Se": 0.04, "Br": 0.8, "Rb": 30.7, "Sr": 482,
            "Y": 11.4, "Zr": 118, "Nb": 6.94, "Mo": 2, "Ag": 0.02, "Cd": 0.1, "In": 0.5, "Sn": 1.1,
            "Sb": 0.2, "Cs": 1.75, "Ba": 298, "La": 12, "Ce": 26.1, "Pr": 3.2, "Nd": 13, "Sm": 2.78,
            "Eu": 0.953, "Gd": 2.59, "Tb": 0.371, "Dy": 2.22, "Ho": 0.42, "Er": 1.18, "Tm": 0.172,
            "Yb": 1.13, "Lu": 0.168, "Hf": 3.07, "Ta": 0.42, "W": 0.47, "Re": 0.0009, "Au": 0.048,
            "Tl": 0.11, "Pb": 10.3, "Bi": 0.11, "Th": 2.28, "U": 1.01,
        }),
    "T1-G": Material(
        "Verres MPI-DING", "T1-G", r"t-?1-?g",
        {"GeoReM, Jochum et al. (2005)": "10.1111/j.1751-908X.2005.tb00904.x"},
        {
            "SiO2": 58.6, "TiO2": 0.755, "Al2O3": 17.1, "FeOT": 6.44, "MnO": 0.127, "MgO": 3.75,
            "CaO": 7.1, "Na2O": 3.13, "K2O": 1.96, "P2O5": 0.168, "Li": 19.9, "Be": 2, "B": 4.1,
            "F": 321, "Na": 23219.6, "Mg": 22614.9, "Al": 90500.1, "Si": 273934, "P": 733.112,
            "S": 2.6, "Cl": 113, "K": 16271, "Ca": 50743.3, "Sc": 26.9, "Ti": 4526.11, "V": 190,
            "Cr": 20.9, "Mn": 983.581, "Fe": 50058.3, "Co": 18.9, "Ni": 10.6, "Cu": 18.8, "Zn": 74,
            "Ga": 19.4, "Ge": 1.8, "As": 0.96, "Se": 0.05, "Br": 0.3, "Rb": 79.7, "Sr": 284,
            "Y": 23.9, "Zr": 144, "Nb": 8.87, "Mo": 4.2, "Ag": 0.1, "Cd": 0.2, "In": 0.3, "Sn": 2,
            "Sb": 0.25, "Cs": 2.69, "Ba": 388, "La": 70.4, "Ce": 127, "Pr": 12.4, "Nd": 41.4,
            "Sm": 6.57, "Eu": 1.21, "Gd": 5.31, "Tb": 0.773, "Dy": 4.5, "Ho": 0.86, "Er": 2.49,
            "Tm": 0.354, "Yb": 2.38, "Lu": 0.354, "Hf": 3.88, "Ta": 0.464, "W": 0.69, "Re": 0.0018,
            "Au": 0.1, "Tl": 0.13, "Pb": 11.6, "Bi": 0.1, "Th": 31.3, "U": 1.71,
        }),
    "MKED1": Material(
        "Titanites", "MKED1", r"mked-?1?",
        {"Droubi et al. (2023)": "10.1111/ggr.12488"},
        {
            "Si": 141000, "Ti": 221800, "Sr": 8.47, "Y": 875, "Zr": 236, "Nb": 923, "La": 467,
            "Ce": 2134, "Pr": 351, "Nd": 1742, "Sm": 375, "Eu": 68.6, "Gd": 304, "Tb": 44.2,
            "Dy": 246, "Ho": 43, "Er": 108, "Tm": 13.1, "Yb": 71, "Lu": 6.8, "Hf": 14.1, "Ta": 71,
            "Th": 369, "U": 131,
        }),
    "BLR-1": Material(
        "Titanites", "BLR-1", r"blr-?1",
        {"Droubi et al. (2023)": "10.1111/ggr.12488"},
        {
            "Si": 139400, "Ti": 197900, "Sr": 71.5, "Y": 3670, "Zr": 1470, "Nb": 4060, "La": 403,
            "Ce": 1610, "Pr": 258, "Nd": 1520, "Sm": 497, "Eu": 76.6, "Gd": 536, "Tb": 122,
            "Dy": 807, "Ho": 187, "Er": 471, "Tm": 71.5, "Yb": 353, "Lu": 29.8, "Hf": 54.5,
            "Ta": 199, "Th": 192, "U": 320,
        }),
    "R632": Material(
        "Rutiles", "R632", r"r-?632",
        {"Axelsson et al. (2018)": "10.1111/ggr.12213"},
        {
            "V": 1179, "Cr": 212, "Fe": 3220, "Zr": 4294, "Nb": 630, "Mo": 18.2, "Sn": 289,
            "Sb": 1.3, "Hf": 107.7, "Ta": 37.9, "W": 1235,
        }),
    "KNW": Material(
        "Rutiles", "KNW", r"knw",
        {"Meng et al. (2024)": "10.1039/D4JA00190G"},
        {
            "Sc": 79.8, "V": 6622, "Cr": 1762, "Zr": 1183, "Nb": 1261, "Hf": 51.9,
        }),
}

# "USGS BCR-2G", "zircon GJ-1"
_BEFORE = "(?:(?:standard|std|ref|usgs|mpi-ding|glass|verre|apatite|titanite|sphene|rutile|zircon)-)*"
# "NIST612_5", "GJ-1 - 5", but not "GJ-12" nor "R632a"
_PATTERNS = {key: re.compile(f"{_BEFORE}(?:{m.pattern})(?![a-z0-9])") for key, m in MATERIALS.items()}

# The order of the elements in the figures and the tables
ATOMIC_ORDER = (
    "SiO2 TiO2 Al2O3 Cr2O3 FeOT MnO MgO CaO Na2O K2O P2O5 "
    "Li Be B F Na Mg Al Si P S Cl K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Rb Sr Y Zr Nb Mo "
    "Ru Rh Pd Ag Cd In Sn Sb Te I Cs Ba La Ce Pr Nd Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir "
    "Pt Au Hg Tl Pb Bi Th U").split()


def find_material(written) -> str | None:
    """The key in MATERIALS of the material a sample is named after: "NIST612_5" → "NIST612"."""
    if not isinstance(written, str):
        return None
    plain = unicodedata.normalize("NFKD", written.lower()).encode("ascii", "ignore").decode()
    name = re.sub("[^a-z0-9]+", "-", plain).strip("-")
    return next((key for key, pattern in _PATTERNS.items() if pattern.match(name)), None)


def materials_of(df: pd.DataFrame, names_col: str = "Sample") -> pd.Series:
    """The material each row is an analysis of, None for the samples."""
    if names_col not in df:
        return pd.Series(None, index=df.index, dtype=object)
    found = {name: find_material(name) for name in df[names_col].dropna().unique()}
    return pd.Series([found.get(name) for name in df[names_col]], index=df.index, dtype=object)


def shared_elements(df: pd.DataFrame, key: str) -> list[str]:
    """What was measured in these analyses and has a recommended value."""
    values = MATERIALS[key].values
    return [e for e in ATOMIC_ORDER if e in values and e in df and df[e].notna().any()]


def accuracy_table(df: pd.DataFrame, names_col: str = "Sample") -> pd.DataFrame:
    """Per material and element: number of analyses, mean, scatter, and distance to the recommended value."""
    rows = []
    for key, analyses in df.groupby(materials_of(df, names_col)):
        for element in shared_elements(analyses, key):
            measured, expected = analyses[element].dropna(), MATERIALS[key].values[element]
            mean = measured.mean()
            rows.append([key, element, len(measured), mean, 100 * measured.std() / mean if mean else float("nan"),
                         expected, 100 * (mean / expected - 1)])
    return pd.DataFrame(rows, columns=["material", "element", "n", "mean", "rsd_%", "recommended", "difference_%"])
