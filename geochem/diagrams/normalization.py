"""
Reference normalization values for geochemical diagrams.
All values in ppm unless noted.
"""

# McDonough & Sun (1995) — Chondrite CI
CHONDRITE_MCDONOUGH1995 = {
    "La": 0.237, "Ce": 0.613, "Pr": 0.0928, "Nd": 0.457,
    "Sm": 0.148, "Eu": 0.0563, "Gd": 0.199, "Tb": 0.0361,
    "Dy": 0.246, "Ho": 0.0546, "Er": 0.160, "Tm": 0.0247,
    "Yb": 0.161, "Lu": 0.0246,
}

# Sun & McDonough (1989) — Primitive Mantle
# Pb: 0.071, the value the paper recommends for normalized diagrams (0.185 in Table 1)
PRIMITIVE_MANTLE_SUN1989 = {
    "Rb": 0.635, "Ba": 6.989, "Th": 0.085, "U": 0.021,
    "Nb": 0.713, "Ta": 0.041, "La": 0.687, "Ce": 1.775,
    "Pb": 0.071, "Pr": 0.276, "Nd": 1.354, "Sr": 21.1,
    "Zr": 11.2, "Hf": 0.309, "Sm": 0.444, "Eu": 0.168,
    "Ti": 1300, "Gd": 0.596, "Tb": 0.108, "Dy": 0.737,
    "Ho": 0.164, "Er": 0.480, "Tm": 0.074, "Yb": 0.493,
    "Lu": 0.074, "Y": 4.55,
}

# Sun & McDonough (1989) — N-MORB
NMORB_SUN1989 = {
    "Rb": 0.56, "Ba": 6.3, "Th": 0.12, "U": 0.047,
    "Nb": 2.33, "Ta": 0.132, "La": 2.5, "Ce": 7.5,
    "Pb": 0.30, "Pr": 1.32, "Nd": 7.3, "Sr": 90,
    "Zr": 74, "Hf": 2.05, "Sm": 2.63, "Eu": 1.02,
    "Ti": 7600, "Gd": 3.68, "Tb": 0.67, "Dy": 4.55,
    "Ho": 1.01, "Er": 2.97, "Tm": 0.456, "Yb": 3.05,
    "Lu": 0.455, "Y": 28,
}

# Boynton (1984) — Chondrite (widely used alternative)
CHONDRITE_BOYNTON1984 = {
    "La": 0.310, "Ce": 0.808, "Pr": 0.122, "Nd": 0.600,
    "Sm": 0.195, "Eu": 0.0735, "Gd": 0.259, "Tb": 0.0474,
    "Dy": 0.322, "Ho": 0.0718, "Er": 0.210, "Tm": 0.0324,
    "Yb": 0.209, "Lu": 0.0322,
}

# REE order for plots
REE_ORDER = ["La", "Ce", "Pr", "Nd", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu"]

# Spider diagram element order (Sun & McDonough 1989 style)
SPIDER_ORDER_PM = [
    "Rb", "Ba", "Th", "U", "Nb", "Ta", "La", "Ce",
    "Pb", "Pr", "Nd", "Sr", "Zr", "Hf", "Sm", "Eu",
    "Ti", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu", "Y",
]

SPIDER_ORDER_MORB = SPIDER_ORDER_PM  # same order, different normalization
