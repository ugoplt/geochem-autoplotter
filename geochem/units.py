"""
Concentration units: read them from headers and cells, convert between them.

Every value handed to the diagrams is in the canonical unit of its column:
wt% for oxides, ppm for elements.
"""
from __future__ import annotations

import re
import unicodedata

TO_PPM = {"wt%": 1e4, "ppm": 1.0, "ppb": 1e-3, "ppt": 1e-6,
          # of water, where a liter is a kilogram; seawater is 3 % heavier
          "g/L": 1e3, "mg/L": 1.0, "µg/L": 1e-3, "ng/L": 1e-6}

# Molar mass of what waters are analysed for, in g/mol, and charge of the ions
IONS = {
    "Ca": (40.078, 2), "Mg": (24.305, 2), "Na": (22.990, 1), "K": (39.098, 1), "NH4": (18.039, 1),
    "HCO3": (61.016, -1), "CO3": (60.008, -2), "SO4": (96.06, -2), "Cl": (35.45, -1), "NO3": (62.004, -1),
    "NO2": (46.005, -1), "F": (18.998, -1), "Br": (79.904, -1), "Sr": (87.62, 2), "Ba": (137.327, 2), "Li": (6.94, 1),
}
_NEUTRAL = {"Si": 28.085, "Fe": 55.845, "Mn": 54.938, "Al": 26.982, "B": 10.81}

# Amounts: {unit: millimoles, or milliequivalents, per liter}
AMOUNTS = {"meq/L": 1.0, "mmol/L": 1.0, "µmol/L": 1e-3}
UNITS = (*TO_PPM, *AMOUNTS)

# Spellings, once lowercased, with spaces and dots removed and "µ" written "u"
_SPELLINGS = {
    "wt%": ("wt%", "%wt", "wt", "%", "pct", "wtpct", "wt_percent", "wtpercent", "weight%", "mass%", "%m/m", "g/100g"),
    "ppm": ("ppm", "mg/kg", "ug/g", "g/t"),
    "ppb": ("ppb", "ng/g", "ug/kg", "mg/t"),
    "ppt": ("ppt", "pg/g", "ng/kg"),
    "g/L": ("g/l", "gl-1"), "mg/L": ("mg/l", "mgl-1", "mg_l"), "µg/L": ("ug/l", "ugl-1", "ug_l"), "ng/L": ("ng/l", "ngl-1"),
    "meq/L": ("meq/l", "meql-1", "meq_l"), "mmol/L": ("mmol/l", "mmoll-1"), "µmol/L": ("umol/l", "umoll-1"),
}
_UNIT_OF = {s: unit for unit, spellings in _SPELLINGS.items() for s in spellings}

_BRACKETED = re.compile(r"\s*[(\[]([^()\[\]]*)[)\]]")
_TOKEN = (r"wt[_\s]?percent|wt\.?\s*%|%\s*wt|wt|%|pct|ppm|ppb|ppt|"
          r"g/100\s*g|(?:g|mg|ug|ng|meq|mmol|umol)(?:/l|[\s.]l-1)|mg/kg|ug/kg|ng/kg|ug/g|ng/g|pg/g|mg/t|g/t")
# after a separator ("Sr_ppm", "Mg24_ppm_mean"), or glued for unambiguous ones ("SiO2%")
_TRAILING = re.compile(rf"(?:[\s_,;-]+({_TOKEN})|(wt\.?\s*%|%|ppm|ppb))(?:_(?:mean|median))?$")
_LEADING = re.compile(r"^(wt\.?\s*%|%)\s*(?=\S)")


def clean_text(text) -> str:
    """Lowercase, plain digits for ₂ and ⁸⁷, one single way to write "µ"."""
    s = unicodedata.normalize("NFKC", str(text)).strip().lower()
    # "µ" and the open "ɛ" of phonetics, typed for the Greek "ε"
    return s.replace("\u03bc", "u").replace("\u00b5", "u").replace("\u025b", "\u03b5")


def parse_unit(text) -> str | None:
    """'mg/kg' → 'ppm', '(wt. %)' → 'wt%', anything else → None."""
    return _UNIT_OF.get(re.sub(r"[\s.()\[\]]", "", clean_text(text)))


def split_unit(header) -> tuple[str, str | None]:
    """'Sr (mg/kg)' → ('sr', 'ppm'); 'Fe2O3(T)' → ('fe2o3(t)', None)."""
    s = clean_text(header)
    for m in _BRACKETED.finditer(s):
        unit = parse_unit(m.group(1))
        if unit:
            return (s[:m.start()] + s[m.end():]).strip(), unit
    m = _TRAILING.search(s) or _LEADING.search(s)
    if m and m.group(0) != s:
        unit = parse_unit(next(g for g in m.groups() if g))
        return (s[:m.start()] + s[m.end():]).strip(), unit
    return s, None


def factor(unit: str | None, target: str | None, name: str | None = None) -> float | None:
    """
    Multiplier from `unit` to `target`; 1 when either is not a concentration. None for an
    amount ("meq/L") of something whose mass, or charge, is not known.
    """
    if unit in AMOUNTS:
        mass, charge = IONS.get(name, (_NEUTRAL.get(name), None))
        if mass is None or unit == "meq/L" and charge is None:
            return None
        return AMOUNTS[unit] * mass / (abs(charge) if unit == "meq/L" else 1) / TO_PPM.get(target, 1.0)
    if unit not in TO_PPM or target not in TO_PPM:
        return 1.0
    return TO_PPM[unit] / TO_PPM[target]
