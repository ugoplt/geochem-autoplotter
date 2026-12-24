"""
Concentration units: read them from headers and cells, convert between them.

Every value handed to the diagrams is in the canonical unit of its column:
wt% for oxides, ppm for elements.
"""
from __future__ import annotations

import re
import unicodedata

TO_PPM = {"wt%": 1e4, "ppm": 1.0, "ppb": 1e-3, "ppt": 1e-6}

# Spellings, once lowercased, with spaces and dots removed and "µ" written "u"
_SPELLINGS = {
    "wt%": ("wt%", "%wt", "wt", "%", "pct", "wtpct", "wt_percent", "wtpercent", "weight%", "mass%", "%m/m", "g/100g"),
    "ppm": ("ppm", "mg/kg", "ug/g", "g/t"),
    "ppb": ("ppb", "ng/g", "ug/kg", "mg/t"),
    "ppt": ("ppt", "pg/g", "ng/kg"),
}
_UNIT_OF = {s: unit for unit, spellings in _SPELLINGS.items() for s in spellings}

_BRACKETED = re.compile(r"\s*[(\[]([^()\[\]]*)[)\]]")
_TOKEN = (r"wt[_\s]?percent|wt\.?\s*%|%\s*wt|wt|%|pct|ppm|ppb|ppt|"
          r"g/100\s*g|mg/kg|ug/kg|ng/kg|ug/g|ng/g|pg/g|mg/t|g/t")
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


def factor(unit: str | None, target: str | None) -> float:
    """Multiplier from `unit` to `target`; 1 when either is not a concentration."""
    if unit not in TO_PPM or target not in TO_PPM:
        return 1.0
    return TO_PPM[unit] / TO_PPM[target]
