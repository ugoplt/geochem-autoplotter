"""
Published compositions to normalize to, in ppm: the elements of the REE and spider
diagrams only.

The values were typed by others, then compared here: pyrolite (CSIRO, MIT), the tables
of GCDkit 6.3 and georunes. Where two of them give a set, they agree within
rounding, but for Nb of the McDonough & Sun mantle (0.658 in pyrolite and GCDkit, 0.685
in georunes). About twenty are in one of them only. Sets with an evident slip or no clear
article are left out.

Known oddities, kept on purpose:
- Nakamura (1974) did not measure Pr, Tb, Ho and Tm: these are the values GCDkit uses.
- Primitive mantle of Sun & McDonough (1989): Pb is 0.071, see normalization.py.
- Rudnick & Gao (2003): Ti comes from their TiO2.
"""
from __future__ import annotations
from typing import NamedTuple

from .normalization import (
    CHONDRITE_BOYNTON1984, NMORB_SUN1989, PRIMITIVE_MANTLE_SUN1989, REE_ORDER,
)


class Standard(NamedTuple):
    family: str       # in the list, in French
    label: str        # in the list, in French
    name: str         # on the figure
    reference: str
    source: str       # DOI, or where to find it
    values: dict


STANDARDS = {
    # ── Chondrites
    "CI_McDonough1995": Standard(
        "Chondrites", "Chondrite CI", "CI chondrite", "McDonough & Sun (1995)", "10.1016/0009-2541(94)00140-4",
        {
            "Rb": 2.3, "Ba": 2.41, "Th": 0.029, "U": 0.0074, "Nb": 0.24, "Ta": 0.0136, "La": 0.237,
            "Ce": 0.613, "Pb": 2.47, "Pr": 0.0928, "Nd": 0.457, "Sr": 7.25, "Zr": 3.82, "Hf": 0.103,
            "Sm": 0.148, "Eu": 0.0563, "Ti": 440, "Gd": 0.199, "Tb": 0.0361, "Dy": 0.246, "Ho": 0.0546,
            "Er": 0.16, "Tm": 0.0247, "Yb": 0.161, "Lu": 0.0246, "Y": 1.57,
        }),
    "CI_Sun1989": Standard(
        "Chondrites", "Chondrite CI", "CI chondrite", "Sun & McDonough (1989)", "10.1144/GSL.SP.1989.042.01.19",
        {
            "Rb": 2.32, "Ba": 2.41, "Th": 0.029, "U": 0.008, "Nb": 0.246, "Ta": 0.014, "La": 0.237,
            "Ce": 0.612, "Pb": 2.47, "Pr": 0.095, "Nd": 0.467, "Sr": 7.26, "Zr": 3.87, "Hf": 0.1066,
            "Sm": 0.153, "Eu": 0.058, "Ti": 445, "Gd": 0.2055, "Tb": 0.0374, "Dy": 0.254, "Ho": 0.0566,
            "Er": 0.1655, "Tm": 0.0255, "Yb": 0.17, "Lu": 0.0254, "Y": 1.57,
        }),
    "CI_Palme2014": Standard(
        "Chondrites", "Chondrite CI", "CI chondrite", "Palme & O'Neill (2014)", "10.1016/B978-0-08-095975-7.00201-1",
        {
            "Rb": 2.32, "Ba": 2.42, "Th": 0.03, "U": 0.0081, "Nb": 0.283, "Ta": 0.015, "La": 0.2414,
            "Ce": 0.6194, "Pb": 2.62, "Pr": 0.0939, "Nd": 0.4737, "Sr": 7.79, "Zr": 3.63, "Hf": 0.1065,
            "Sm": 0.1536, "Eu": 0.05883, "Ti": 447, "Gd": 0.2069, "Tb": 0.03797, "Dy": 0.2558, "Ho": 0.05644,
            "Er": 0.1655, "Tm": 0.02609, "Yb": 0.1687, "Lu": 0.02503, "Y": 1.46,
        }),
    "CI_ONeill2016": Standard(
        "Chondrites", "Chondrite CI", "CI chondrite", "O'Neill (2016)", "10.1093/petrology/egw047",
        {
            "La": 0.2472, "Ce": 0.6308, "Pr": 0.095, "Nd": 0.4793, "Sm": 0.15419, "Eu": 0.0592, "Gd": 0.2059,
            "Tb": 0.0375, "Dy": 0.254, "Ho": 0.0554, "Er": 0.1645, "Tm": 0.0258, "Yb": 0.1684, "Lu": 0.0251,
        }),
    "CI_Anders1989": Standard(
        "Chondrites", "Chondrite CI", "CI chondrite", "Anders & Grevesse (1989)", "10.1016/0016-7037(89)90286-X",
        {
            "La": 0.2347, "Ce": 0.6032, "Pr": 0.0891, "Nd": 0.4524, "Sm": 0.1471, "Eu": 0.056, "Gd": 0.1966,
            "Tb": 0.0363, "Dy": 0.2427, "Ho": 0.0556, "Er": 0.1589, "Tm": 0.0242, "Yb": 0.1625, "Lu": 0.0243,
        }),
    "Chondrite_Boynton1984": Standard(
        "Chondrites", "Chondrite", "Chondrite", "Boynton (1984)", "Rare Earth Element Geochemistry, Elsevier, 63-114",
        CHONDRITE_BOYNTON1984),
    "Chondrite_Nakamura1974": Standard(
        "Chondrites", "Chondrite", "Chondrite", "Nakamura (1974)", "10.1016/0016-7037(74)90149-5",
        {
            "La": 0.33, "Ce": 0.865, "Pr": 0.112, "Nd": 0.63, "Sm": 0.203, "Eu": 0.077, "Gd": 0.276,
            "Tb": 0.047, "Dy": 0.343, "Ho": 0.07, "Er": 0.225, "Tm": 0.03, "Yb": 0.22, "Lu": 0.034,
        }),
    "Chondrite_Thompson1982": Standard(
        "Chondrites", "Chondrite", "Chondrite", "Thompson (1982)", "10.1144/sjg18010049",
        {
            "Rb": 0.35, "Ba": 6.9, "Th": 0.042, "Nb": 0.35, "Ta": 0.02, "La": 0.329, "Ce": 0.865,
            "Nd": 0.63, "Sr": 11.8, "Zr": 6.84, "Hf": 0.2, "Sm": 0.203, "Ti": 620, "Tb": 0.052,
            "Tm": 0.034, "Yb": 0.22, "Y": 2,
        }),
    # ── Manteau
    "PM_Sun1989": Standard(
        "Manteau", "Manteau primitif", "Primitive mantle", "Sun & McDonough (1989)", "10.1144/GSL.SP.1989.042.01.19",
        PRIMITIVE_MANTLE_SUN1989),
    "PM_McDonough1995": Standard(
        "Manteau", "Manteau primitif", "Primitive mantle", "McDonough & Sun (1995)", "10.1016/0009-2541(94)00140-4",
        {
            "Rb": 0.6, "Ba": 6.6, "Th": 0.0795, "U": 0.0203, "Nb": 0.658, "Ta": 0.037, "La": 0.648,
            "Ce": 1.675, "Pb": 0.15, "Pr": 0.254, "Nd": 1.25, "Sr": 19.9, "Zr": 10.5, "Hf": 0.283,
            "Sm": 0.406, "Eu": 0.154, "Ti": 1205, "Gd": 0.544, "Tb": 0.099, "Dy": 0.674, "Ho": 0.149,
            "Er": 0.438, "Tm": 0.068, "Yb": 0.441, "Lu": 0.0675, "Y": 4.3,
        }),
    "PM_Palme2014": Standard(
        "Manteau", "Manteau primitif", "Primitive mantle", "Palme & O'Neill (2014)", "10.1016/B978-0-08-095975-7.00201-1",
        {
            "Rb": 0.605, "Ba": 6.85, "Th": 0.0849, "U": 0.0229, "Nb": 0.595, "Ta": 0.043, "La": 0.6832,
            "Ce": 1.7529, "Pb": 0.185, "Pr": 0.2657, "Nd": 1.341, "Sr": 22, "Zr": 10.3, "Hf": 0.3014,
            "Sm": 0.4347, "Eu": 0.1665, "Ti": 1265, "Gd": 0.5855, "Tb": 0.1075, "Dy": 0.7239, "Ho": 0.1597,
            "Er": 0.4684, "Tm": 0.07383, "Yb": 0.4774, "Lu": 0.07083, "Y": 4.13,
        }),
    "DMM_Workman2005": Standard(
        "Manteau", "Manteau appauvri (DMM)", "DMM", "Workman & Hart (2005)", "10.1016/j.epsl.2004.12.005",
        {
            "Rb": 0.05, "Ba": 0.563, "Th": 0.0079, "U": 0.0032, "Nb": 0.1485, "Ta": 0.0096, "La": 0.192,
            "Ce": 0.55, "Pb": 0.018, "Pr": 0.107, "Nd": 0.581, "Sr": 7.664, "Zr": 5.082, "Hf": 0.157,
            "Sm": 0.239, "Eu": 0.096, "Ti": 716.3, "Gd": 0.358, "Tb": 0.07, "Dy": 0.505, "Ho": 0.115,
            "Er": 0.348, "Yb": 0.365, "Lu": 0.058, "Y": 3.328,
        }),
    "DM_Salters2004": Standard(
        "Manteau", "Manteau appauvri", "Depleted mantle", "Salters & Stracke (2004)", "10.1029/2003GC000597",
        {
            "Rb": 0.088, "Ba": 1.2, "Th": 0.0137, "U": 0.0047, "Nb": 0.21, "Ta": 0.0138, "La": 0.234,
            "Ce": 0.772, "Pb": 0.0232, "Pr": 0.131, "Nd": 0.713, "Sr": 9.8, "Zr": 7.95, "Hf": 0.199,
            "Sm": 0.27, "Eu": 0.107, "Ti": 798, "Gd": 0.395, "Tb": 0.075, "Dy": 0.531, "Ho": 0.122,
            "Er": 0.371, "Tm": 0.06, "Yb": 0.401, "Lu": 0.063, "Y": 4.07,
        }),
    # ── Basaltes et granites océaniques
    "NMORB_Sun1989": Standard(
        "Basaltes et granites océaniques", "N-MORB", "N-MORB", "Sun & McDonough (1989)", "10.1144/GSL.SP.1989.042.01.19",
        NMORB_SUN1989),
    "EMORB_Sun1989": Standard(
        "Basaltes et granites océaniques", "E-MORB", "E-MORB", "Sun & McDonough (1989)", "10.1144/GSL.SP.1989.042.01.19",
        {
            "Rb": 5.04, "Ba": 57, "Th": 0.6, "U": 0.18, "Nb": 8.3, "Ta": 0.47, "La": 6.3,
            "Ce": 15, "Pb": 0.6, "Pr": 2.05, "Nd": 9, "Sr": 155, "Zr": 73, "Hf": 2.03,
            "Sm": 2.6, "Eu": 0.91, "Ti": 6000, "Gd": 2.97, "Tb": 0.53, "Dy": 3.55, "Ho": 0.79,
            "Er": 2.31, "Tm": 0.356, "Yb": 2.37, "Lu": 0.354, "Y": 22,
        }),
    "OIB_Sun1989": Standard(
        "Basaltes et granites océaniques", "OIB", "OIB", "Sun & McDonough (1989)", "10.1144/GSL.SP.1989.042.01.19",
        {
            "Rb": 31, "Ba": 350, "Th": 4, "U": 1.02, "Nb": 48, "Ta": 2.7, "La": 37,
            "Ce": 80, "Pb": 3.2, "Pr": 9.7, "Nd": 38.5, "Sr": 660, "Zr": 280, "Hf": 7.8,
            "Sm": 10, "Eu": 3, "Ti": 17200, "Gd": 7.62, "Tb": 1.05, "Dy": 5.6, "Ho": 1.06,
            "Er": 2.62, "Tm": 0.35, "Yb": 2.16, "Lu": 0.3, "Y": 29,
        }),
    "MORB_Gale2013": Standard(
        "Basaltes et granites océaniques", "MORB moyen", "Mean MORB", "Gale et al. (2013)", "10.1029/2012GC004334",
        {
            "Rb": 2.15, "Ba": 23.1, "Th": 0.292, "U": 0.095, "Nb": 4.11, "Ta": 0.27, "La": 4.51,
            "Ce": 12.99, "Pb": 0.53, "Pr": 2.05, "Nd": 10.81, "Sr": 129, "Zr": 100.7, "Hf": 2.44,
            "Sm": 3.49, "Eu": 1.25, "Ti": 9229.8, "Gd": 4.51, "Tb": 0.82, "Dy": 5.43, "Ho": 1.16,
            "Er": 3.37, "Yb": 3.23, "Lu": 0.48, "Y": 32.6,
        }),
    "NMORB_Gale2013": Standard(
        "Basaltes et granites océaniques", "N-MORB", "N-MORB", "Gale et al. (2013)", "10.1029/2012GC004334",
        {
            "Rb": 1.84, "Ba": 19.6, "Th": 0.252, "U": 0.083, "Nb": 3.62, "Ta": 0.24, "La": 4.19,
            "Ce": 12.42, "Pb": 0.51, "Pr": 1.98, "Nd": 10.66, "Sr": 128, "Zr": 101.9, "Hf": 2.46,
            "Sm": 3.48, "Eu": 1.26, "Ti": 9169.9, "Gd": 4.55, "Tb": 0.82, "Dy": 5.5, "Ho": 1.18,
            "Er": 3.42, "Tm": 0.52, "Yb": 3.28, "Lu": 0.48, "Y": 33.2,
        }),
    "DMORB_Gale2013": Standard(
        "Basaltes et granites océaniques", "D-MORB", "D-MORB", "Gale et al. (2013)", "10.1029/2012GC004334",
        {
            "Rb": 1.05, "Ba": 11.4, "Th": 0.156, "U": 0.055, "Nb": 2.4, "Ta": 0.17, "La": 3.12,
            "Ce": 10.01, "Pb": 0.43, "Pr": 1.71, "Nd": 9.46, "Sr": 111, "Zr": 92.6, "Hf": 2.31,
            "Sm": 3.32, "Eu": 1.21, "Ti": 9050, "Gd": 4.43, "Tb": 0.82, "Dy": 5.48, "Ho": 1.19,
            "Er": 3.46, "Tm": 0.52, "Yb": 3.31, "Lu": 0.5, "Y": 33.2,
        }),
    "MORB_Pearce1983": Standard(
        "Basaltes et granites océaniques", "MORB", "MORB", "Pearce (1983)", "Continental Basalts and Mantle Xenoliths, Shiva, 230-249",
        {
            "Rb": 2, "Ba": 20, "Th": 0.2, "Nb": 3.5, "Ta": 0.18, "Ce": 10, "Sr": 120,
            "Zr": 90, "Hf": 2.4, "Sm": 3.3, "Ti": 8992, "Yb": 3.4, "Y": 30,
        }),
    "ORG_Pearce1984": Standard(
        "Basaltes et granites océaniques", "Granite de dorsale (ORG)", "ORG", "Pearce et al. (1984)", "10.1093/petrology/25.4.956",
        {
            "Rb": 4, "Ba": 50, "Th": 0.8, "Nb": 10, "Ta": 0.7, "Ce": 35, "Zr": 340,
            "Hf": 9, "Sm": 9, "Yb": 8, "Y": 70,
        }),
    # ── Croûte continentale
    "UCC_Rudnick2003": Standard(
        "Croûte continentale", "Croûte supérieure", "Upper crust", "Rudnick & Gao (2003)", "10.1016/B0-08-043751-6/03016-4",
        {
            "Rb": 84, "Ba": 628, "Th": 10.5, "U": 2.7, "Nb": 12, "Ta": 0.9, "La": 31,
            "Ce": 63, "Pb": 17, "Pr": 7.1, "Nd": 27, "Sr": 320, "Zr": 193, "Hf": 5.3,
            "Sm": 4.7, "Eu": 1, "Ti": 3836.2, "Gd": 4, "Tb": 0.7, "Dy": 3.9, "Ho": 0.83,
            "Er": 2.3, "Tm": 0.3, "Yb": 2, "Lu": 0.31, "Y": 21,
        }),
    "MCC_Rudnick2003": Standard(
        "Croûte continentale", "Croûte moyenne", "Middle crust", "Rudnick & Gao (2003)", "10.1016/B0-08-043751-6/03016-4",
        {
            "Rb": 65, "Ba": 532, "Th": 6.5, "U": 1.3, "Nb": 10, "Ta": 0.6, "La": 24,
            "Ce": 53, "Pb": 15.2, "Pr": 5.8, "Nd": 25, "Sr": 282, "Zr": 149, "Hf": 4.4,
            "Sm": 4.6, "Eu": 1.4, "Ti": 4135.9, "Gd": 4, "Tb": 0.7, "Dy": 3.8, "Ho": 0.82,
            "Er": 2.3, "Tm": 0.32, "Yb": 2.2, "Lu": 0.4, "Y": 20,
        }),
    "LCC_Rudnick2003": Standard(
        "Croûte continentale", "Croûte inférieure", "Lower crust", "Rudnick & Gao (2003)", "10.1016/B0-08-043751-6/03016-4",
        {
            "Rb": 11, "Ba": 259, "Th": 1.2, "U": 0.2, "Nb": 5, "Ta": 0.6, "La": 8,
            "Ce": 20, "Pb": 4, "Pr": 2.4, "Nd": 11, "Sr": 348, "Zr": 68, "Hf": 1.9,
            "Sm": 2.8, "Eu": 1.1, "Ti": 4915.1, "Gd": 3.1, "Tb": 0.48, "Dy": 3.1, "Ho": 0.68,
            "Er": 1.9, "Tm": 0.24, "Yb": 1.5, "Lu": 0.25, "Y": 16,
        }),
    "BCC_Rudnick2003": Standard(
        "Croûte continentale", "Croûte totale", "Bulk crust", "Rudnick & Gao (2003)", "10.1016/B0-08-043751-6/03016-4",
        {
            "Rb": 49, "Ba": 456, "Th": 5.6, "U": 1.3, "Nb": 8, "Ta": 0.7, "La": 20,
            "Ce": 43, "Pb": 11, "Pr": 4.9, "Nd": 20, "Sr": 320, "Zr": 132, "Hf": 3.7,
            "Sm": 3.9, "Eu": 1.1, "Ti": 4315.7, "Gd": 3.7, "Tb": 0.6, "Dy": 3.6, "Ho": 0.77,
            "Er": 2.1, "Tm": 0.28, "Yb": 1.9, "Lu": 0.3, "Y": 19,
        }),
    "UCC_McLennan2001": Standard(
        "Croûte continentale", "Croûte supérieure", "Upper crust", "McLennan (2001)", "10.1029/2000GC000109",
        {
            "Rb": 112, "Ba": 550, "Th": 10.7, "U": 2.8, "Nb": 12, "Ta": 1, "La": 30,
            "Ce": 64, "Pb": 17, "Pr": 7.1, "Nd": 26, "Sr": 350, "Zr": 190, "Hf": 5.8,
            "Sm": 4.5, "Eu": 0.88, "Ti": 4100, "Gd": 3.8, "Tb": 0.64, "Dy": 3.5, "Ho": 0.8,
            "Er": 2.3, "Tm": 0.33, "Yb": 2.2, "Lu": 0.32, "Y": 22,
        }),
    "LCC_McLennan2001": Standard(
        "Croûte continentale", "Croûte inférieure", "Lower crust", "McLennan (2001)", "10.1029/2000GC000109",
        {
            "Rb": 12, "Ba": 150, "Th": 2, "U": 0.53, "Nb": 6.7, "Ta": 0.73, "La": 11,
            "Ce": 23, "Pb": 5, "Pr": 2.8, "Nd": 12.7, "Sr": 230, "Zr": 70, "Hf": 2.1,
            "Sm": 3.17, "Eu": 1.17, "Ti": 5800, "Gd": 3.13, "Tb": 0.59, "Dy": 3.6, "Ho": 0.77,
            "Er": 2.2, "Tm": 0.32, "Yb": 2.2, "Lu": 0.29, "Y": 19,
        }),
    "BCC_McLennan2001": Standard(
        "Croûte continentale", "Croûte totale", "Bulk crust", "McLennan (2001)", "10.1029/2000GC000109",
        {
            "Rb": 37, "Ba": 250, "Th": 4.2, "U": 1.1, "Nb": 8, "Ta": 0.8, "La": 16,
            "Ce": 33, "Pb": 8, "Pr": 3.9, "Nd": 16, "Sr": 260, "Zr": 100, "Hf": 3,
            "Sm": 3.5, "Eu": 1.1, "Ti": 5400, "Gd": 3.3, "Tb": 0.6, "Dy": 3.7, "Ho": 0.78,
            "Er": 2.2, "Tm": 0.32, "Yb": 2.2, "Lu": 0.3, "Y": 20,
        }),
    "UCC_Taylor1995": Standard(
        "Croûte continentale", "Croûte supérieure", "Upper crust", "Taylor & McLennan (1995)", "10.1029/95RG00262",
        {
            "Rb": 112, "Ba": 550, "Th": 10.7, "U": 2.8, "Nb": 25, "Ta": 2.2, "La": 30,
            "Ce": 64, "Pr": 7.1, "Nd": 26, "Sr": 350, "Zr": 190, "Hf": 5.8, "Sm": 4.5,
            "Eu": 0.88, "Ti": 3000, "Gd": 3.8, "Tb": 0.64, "Dy": 3.5, "Ho": 0.8, "Er": 2.3,
            "Tm": 0.33, "Yb": 2.2, "Lu": 0.32, "Y": 22,
        }),
    "LCC_Taylor1995": Standard(
        "Croûte continentale", "Croûte inférieure", "Lower crust", "Taylor & McLennan (1995)", "10.1029/95RG00262",
        {
            "Rb": 5.3, "Ba": 150, "Th": 1.06, "U": 0.28, "Nb": 6, "Ta": 0.6, "La": 11,
            "Ce": 23, "Nd": 12.7, "Sr": 230, "Zr": 70, "Hf": 2.1, "Sm": 3.17, "Ti": 6000,
            "Tb": 0.59, "Tm": 0.32, "Yb": 2.2, "Y": 19,
        }),
    "BCC_Taylor1995": Standard(
        "Croûte continentale", "Croûte totale", "Bulk crust", "Taylor & McLennan (1995)", "10.1029/95RG00262",
        {
            "Rb": 32, "Ba": 250, "Th": 3.5, "U": 0.91, "Nb": 11, "Ta": 1, "La": 16,
            "Ce": 33, "Nd": 16, "Sr": 260, "Zr": 100, "Hf": 3, "Sm": 3.5, "Ti": 5400,
            "Tb": 0.6, "Tm": 0.32, "Yb": 2.2, "Y": 20,
        }),
    "BCC_Weaver1984": Standard(
        "Croûte continentale", "Croûte totale", "Average crust", "Weaver & Tarney (1984)", "10.1038/310575a0",
        {
            "Rb": 61, "Ba": 707, "Th": 5.7, "U": 1.3, "Nb": 13, "La": 28, "Ce": 57,
            "Nd": 23, "Sr": 503, "Zr": 210, "Hf": 4.7, "Sm": 4.1, "Ti": 3597, "Tb": 0.53,
            "Tm": 0.24, "Yb": 1.53, "Y": 14,
        }),
    "TTG_Moyen2012": Standard(
        "Croûte continentale", "TTG archéenne", "Archean TTG", "Moyen & Martin (2012)", "Lithos 148, 312-336",
        {
            "Rb": 83.98, "Ba": 717.29, "Th": 10.93, "U": 1.96, "Nb": 8.4, "Ta": 0.9, "La": 37.59,
            "Ce": 72.39, "Nd": 29.87, "Sr": 455.56, "Zr": 162.61, "Hf": 4.73, "Sm": 5.07, "Eu": 1.2,
            "Gd": 4.42, "Dy": 3.48, "Er": 1.68, "Yb": 1.37, "Lu": 0.23, "Y": 15.82,
        }),
    # ── Sédiments
    "PAAS_McLennan1989": Standard(
        "Sédiments", "PAAS", "PAAS", "McLennan (1989)", "Reviews in Mineralogy 21, 169-200",
        {
            "La": 38.2, "Ce": 79.6, "Pr": 8.83, "Nd": 33.9, "Sm": 5.55, "Eu": 1.08, "Gd": 4.66,
            "Tb": 0.774, "Dy": 4.68, "Ho": 0.991, "Er": 2.85, "Tm": 0.405, "Yb": 2.82, "Lu": 0.433,
        }),
    "PAAS_Taylor1985": Standard(
        "Sédiments", "PAAS", "PAAS", "Taylor & McLennan (1985)", "The Continental Crust: Its Composition and Evolution, Blackwell",
        {
            "Rb": 160, "Ba": 650, "Th": 14.6, "U": 3.1, "Nb": 18, "Ta": 1.28, "La": 38.2,
            "Ce": 80, "Pb": 20, "Pr": 8.9, "Nd": 32, "Sr": 200, "Zr": 210, "Hf": 5,
            "Sm": 5.6, "Eu": 1.1, "Ti": 5993.4, "Gd": 4.7, "Tb": 0.77, "Dy": 4.4, "Ho": 1,
            "Er": 2.9, "Tm": 0.4, "Yb": 2.8, "Lu": 0.43, "Y": 27,
        }),
    "PAAS_Pourmand2012": Standard(
        "Sédiments", "PAAS", "PAAS", "Pourmand et al. (2012)", "10.1016/j.chemgeo.2011.08.011",
        {
            "La": 44.56, "Ce": 88.25, "Pr": 10.15, "Nd": 37.32, "Sm": 6.884, "Eu": 1.215, "Gd": 6.043,
            "Tb": 0.8914, "Dy": 5.325, "Ho": 1.053, "Er": 3.075, "Tm": 0.451, "Yb": 3.012, "Lu": 0.4386,
            "Y": 27.31,
        }),
    "NASC_Gromet1984": Standard(
        "Sédiments", "NASC", "NASC", "Gromet et al. (1984)", "10.1016/0016-7037(84)90298-9",
        {
            "Rb": 125, "Ba": 636, "Th": 12.3, "U": 2.7, "Nb": 13, "Ta": 1.12, "La": 32,
            "Ce": 67, "Pb": 20, "Pr": 7.9, "Nd": 27.4, "Sr": 142, "Zr": 200, "Hf": 6.3,
            "Sm": 5.6, "Eu": 1.2, "Ti": 4195.4, "Gd": 5.2, "Tb": 0.85, "Dy": 5.8, "Ho": 1.04,
            "Er": 3.4, "Tm": 0.5, "Yb": 3.1, "Lu": 0.46, "Y": 35,
        }),
    "EUS_Bau2018": Standard(
        "Sédiments", "Schiste européen (EUS)", "EUS", "Bau et al. (2018)", "10.1016/j.apgeochem.2018.01.008",
        {
            "La": 44.3, "Ce": 88.5, "Pr": 10.6, "Nd": 39.5, "Sm": 7.3, "Eu": 1.48, "Gd": 6.34,
            "Tb": 0.944, "Dy": 5.86, "Ho": 1.17, "Er": 3.43, "Tm": 0.492, "Yb": 3.26, "Lu": 0.485,
            "Y": 31.9,
        }),
    "MUQ_Kamber2005": Standard(
        "Sédiments", "Alluvions du Queensland (MUQ)", "MUQ", "Kamber et al. (2005)", "10.1016/j.gca.2004.08.020",
        {
            "Rb": 79.51, "Ba": 396, "Th": 11.13, "U": 2.83, "Nb": 15.33, "Ta": 1.12, "La": 32.51,
            "Ce": 71.09, "Pb": 20.44, "Pr": 8.46, "Nd": 32.91, "Sr": 142, "Zr": 199, "Hf": 5.32,
            "Sm": 6.88, "Eu": 1.57, "Ti": 8151, "Gd": 6.36, "Tb": 0.99, "Dy": 5.89, "Ho": 1.22,
            "Er": 3.37, "Tm": 0.51, "Yb": 3.25, "Lu": 0.49, "Y": 31.85,
        }),
    "GLOSS2_Plank2014": Standard(
        "Sédiments", "Sédiment subduit (GLOSS-II)", "GLOSS-II", "Plank (2014)", "Treatise on Geochemistry, 2e éd., vol. 4, chap. 17",
        {
            "Rb": 83.7, "Ba": 786, "Th": 8.1, "U": 1.73, "Nb": 9.42, "Ta": 0.698, "La": 29.1,
            "Ce": 57.6, "Pb": 21.2, "Pr": 7.15, "Nd": 27.6, "Sr": 302, "Zr": 129, "Hf": 3.42,
            "Sm": 6, "Eu": 1.37, "Ti": 3836.8, "Gd": 5.81, "Tb": 0.92, "Dy": 5.43, "Ho": 1.1,
            "Er": 3.09, "Yb": 3.01, "Lu": 0.459, "Y": 33.3,
        }),
}

# A curve of three points says nothing: each diagram offers the sets that fill it
REE_STANDARDS = [k for k, s in STANDARDS.items() if len(set(REE_ORDER) & set(s.values)) >= 10]
SPIDER_STANDARDS = [k for k, s in STANDARDS.items() if len(set(s.values) - set(REE_ORDER)) >= 8]


def standard_of(key: str, usable: list) -> Standard:
    if key not in usable:
        raise ValueError(f"A known normalization is required, not {key!r}: {', '.join(usable)}")
    return STANDARDS[key]
