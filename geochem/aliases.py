"""
Alias dictionary for geochemical column recognition.
Maps any variant of an element/oxide name to a canonical key.
"""

# Canonical name → list of known aliases (lowercase, no spaces, no units)
ALIASES = {

    # ── MAJOR OXIDES ──────────────────────────────────────────────────────────
    "SiO2": [
        "sio2", "si02", "siо2", "sio₂", "silice", "silicon dioxide",
        "silicon oxide", "silicium", "silica", "sio2_wt", "sio2wt",
        "%sio2", "sio2(%)", "sio2(wt%)", "sio2wt%", "wt%sio2",
    ],
    "TiO2": [
        "tio2", "ti02", "tio₂", "titanium dioxide", "titanium oxide",
        "titane", "titanium", "tio2_wt", "tio2wt", "%tio2",
    ],
    "Al2O3": [
        "al2o3", "al203", "al₂o₃", "aluminium oxide", "aluminum oxide",
        "alumine", "alumina", "al2o3_wt", "%al2o3", "aluminaoxide",
    ],
    "Fe2O3": [
        "fe2o3", "fe203", "fe₂o₃", "iron oxide", "ferric oxide",
        "fer ferrique", "feot", "fe2o3t", "fe2o3_tot", "total iron",
        "fet", "feo*", "feot_wt", "%fe2o3", "fe2o3(t)", "fer total",
    ],
    "FeO": [
        "feo", "ferrous oxide", "iron ii oxide", "fer ferreux",
        "feo_wt", "%feo", "feo(t)",
    ],
    "MnO": [
        "mno", "mn0", "manganese oxide", "oxyde de manganèse",
        "manganèse", "manganese", "mno_wt", "%mno",
    ],
    "MgO": [
        "mgo", "mg0", "magnesium oxide", "magnésie", "magnesia",
        "magnesium", "magnésium", "mgo_wt", "%mgo",
    ],
    "CaO": [
        "cao", "ca0", "calcium oxide", "chaux", "lime", "calcium",
        "cao_wt", "%cao",
    ],
    "Na2O": [
        "na2o", "na20", "na₂o", "sodium oxide", "soude", "sodium",
        "na2o_wt", "%na2o", "na2owt",
    ],
    "K2O": [
        "k2o", "k20", "k₂o", "potassium oxide", "potasse", "potassium",
        "k2o_wt", "%k2o", "k2owt",
    ],
    "P2O5": [
        "p2o5", "p205", "p₂o₅", "phosphorus pentoxide", "phosphorus oxide",
        "phosphore", "phosphorus", "p2o5_wt", "%p2o5",
    ],
    "Cr2O3": [
        "cr2o3", "cr203", "cr₂o₃", "chromium oxide", "chrome",
        "chromium", "cr2o3_wt", "%cr2o3",
    ],
    "NiO": [
        "nio", "ni0", "nickel oxide", "nickel oxyde", "%nio",
    ],
    "LOI": [
        "loi", "pf", "perte au feu", "loss on ignition", "loss_on_ignition",
        "loi_wt", "%loi", "volatile", "volatiles",
    ],
    "Total": [
        "total", "tot", "sum", "somme", "total_wt", "%total",
    ],

    # ── ALKALI & TRANSITION TRACES (ppm unless noted) ─────────────────────────
    "Li": ["li", "lithium", "li_ppm", "li(ppm)"],
    "Be": ["be", "beryllium", "be_ppm", "be(ppm)"],
    "Sc": ["sc", "scandium", "sc_ppm", "sc(ppm)"],
    "V":  ["v",  "vanadium",  "v_ppm",  "v(ppm)"],
    "Cr": ["cr", "chromium", "chrome", "cr_ppm", "cr(ppm)"],
    "Co": ["co", "cobalt", "co_ppm", "co(ppm)"],
    "Ni": ["ni", "nickel", "ni_ppm", "ni(ppm)"],
    "Cu": ["cu", "copper", "cuivre", "cu_ppm", "cu(ppm)"],
    "Zn": ["zn", "zinc", "zn_ppm", "zn(ppm)"],
    "Ga": ["ga", "gallium", "ga_ppm", "ga(ppm)"],
    "Rb": ["rb", "rubidium", "rb_ppm", "rb(ppm)"],
    "Sr": ["sr", "strontium", "sr_ppm", "sr(ppm)"],
    "Y":  ["y",  "yttrium",   "y_ppm",  "y(ppm)"],
    "Zr": ["zr", "zirconium", "zr_ppm", "zr(ppm)"],
    "Nb": ["nb", "niobium", "columbium", "cb", "nb_ppm", "nb(ppm)"],
    "Mo": ["mo", "molybdenum", "molybdène", "mo_ppm", "mo(ppm)"],
    "Sn": ["sn", "tin", "étain", "sn_ppm", "sn(ppm)"],
    "Cs": ["cs", "caesium", "cesium", "cs_ppm", "cs(ppm)"],
    "Ba": ["ba", "barium", "ba_ppm", "ba(ppm)"],
    "Hf": ["hf", "hafnium", "hf_ppm", "hf(ppm)"],
    "Ta": ["ta", "tantalum", "tantale", "ta_ppm", "ta(ppm)"],
    "W":  ["w",  "tungsten", "tungstène", "wolfram", "w_ppm", "w(ppm)"],
    "Pb": ["pb", "lead", "plomb", "pb_ppm", "pb(ppm)"],
    "Th": ["th", "thorium", "th_ppm", "th(ppm)"],
    "U":  ["u",  "uranium",  "u_ppm",  "u(ppm)"],
    "Tl": ["tl", "thallium", "tl_ppm"],
    "Bi": ["bi", "bismuth", "bi_ppm"],
    "In": ["in", "indium", "in_ppm"],
    "Cd": ["cd", "cadmium", "cd_ppm"],
    "Ag": ["ag", "silver", "argent", "ag_ppm"],
    "Au": ["au", "gold", "or", "au_ppm", "au_ppb"],

    # ── RARE EARTH ELEMENTS (REE) ─────────────────────────────────────────────
    "La": ["la", "lanthanum", "lanthane", "la_ppm", "la(ppm)"],
    "Ce": ["ce", "cerium", "cérium", "ce_ppm", "ce(ppm)"],
    "Pr": ["pr", "praseodymium", "praséodyme", "pr_ppm", "pr(ppm)"],
    "Nd": ["nd", "neodymium", "néodyme", "nd_ppm", "nd(ppm)"],
    "Sm": ["sm", "samarium", "sm_ppm", "sm(ppm)"],
    "Eu": ["eu", "europium", "eu_ppm", "eu(ppm)"],
    "Gd": ["gd", "gadolinium", "gd_ppm", "gd(ppm)"],
    "Tb": ["tb", "terbium", "tb_ppm", "tb(ppm)"],
    "Dy": ["dy", "dysprosium", "dy_ppm", "dy(ppm)"],
    "Ho": ["ho", "holmium", "ho_ppm", "ho(ppm)"],
    "Er": ["er", "erbium", "er_ppm", "er(ppm)"],
    "Tm": ["tm", "thulium", "tm_ppm", "tm(ppm)"],
    "Yb": ["yb", "ytterbium", "yb_ppm", "yb(ppm)"],
    "Lu": ["lu", "lutetium", "lutécium", "lu_ppm", "lu(ppm)"],

    # ── ISOTOPES & RATIOS ─────────────────────────────────────────────────────
    "87Sr/86Sr": [
        "87sr/86sr", "sr87/sr86", "sr_ratio", "87sr86sr",
        "sr isotope", "rapportsrisotopique",
    ],
    "143Nd/144Nd": [
        "143nd/144nd", "nd143/nd144", "nd_ratio", "143nd144nd",
        "nd isotope", "εnd",
    ],
    "206Pb/204Pb": ["206pb/204pb", "pb206/pb204", "pb_ratio1"],
    "207Pb/204Pb": ["207pb/204pb", "pb207/pb204", "pb_ratio2"],
    "208Pb/204Pb": ["208pb/204pb", "pb208/pb204", "pb_ratio3"],
    "eNd": ["end", "εnd", "epsilon_nd", "epsilonnd", "epsilon nd"],
    "eSr": ["esr", "εsr", "epsilon_sr", "epsilonsr"],

    # ── METADATA ──────────────────────────────────────────────────────────────
    "Sample": [
        "sample", "échantillon", "echantillon", "sample_id", "sampleid",
        "sample_name", "id", "nom", "name", "label", "numéro", "numero",
    ],
    "Latitude": [
        "latitude", "lat", "lati", "y_coord", "y coord", "lat_dd",
    ],
    "Longitude": [
        "longitude", "lon", "long", "lng", "x_coord", "x coord", "lon_dd",
    ],
    "Altitude": [
        "altitude", "elevation", "élévation", "alt", "elev", "z", "height",
    ],
    "Rock_type": [
        "rock_type", "rock type", "lithology", "lithologie", "type",
        "roche", "rock", "facies", "faciès", "lithotype",
    ],
    "Age": [
        "age", "âge", "age_ma", "age(ma)", "age_ga", "date", "dating",
    ],
}

# Elemental forms of the major-element formers (LA-ICP-MS / EPMA report these as
# elements in ppm, not as oxides). Symbol-only aliases to avoid colliding with the
# oxide full-word aliases above.
ELEMENT_FORMS = {
    "Mg": ["mg"], "Al": ["al"], "Si": ["si"], "P": ["p"], "K": ["k"],
    "Ca": ["ca"], "Ti": ["ti"], "Mn": ["mn"], "Fe": ["fe"], "Na": ["na"],
}
for _el, _vars in ELEMENT_FORMS.items():
    ALIASES.setdefault(_el, _vars)

# Build reverse lookup: alias → canonical
_REVERSE: dict[str, str] = {}
for canonical, variants in ALIASES.items():
    for v in variants:
        _REVERSE.setdefault(v, canonical)   # first definition wins (oxide word forms keep priority)


def normalize(raw: str) -> str:
    """Lowercase, strip whitespace and common suffixes/units."""
    import re
    s = raw.lower().strip()
    # remove units in parentheses or after underscore at end
    s = re.sub(r"\s*[\(\[]\s*(wt%|ppm|ppb|wt\.?%?|%|pct)\s*[\)\]]", "", s)
    s = re.sub(r"[_\s]+(wt%?|ppm|ppb|%|pct)$", "", s)
    s = re.sub(r"\s+", "", s)
    return s


# Substrings that mark a column as uncertainty / detection-limit / derived ratio /
# geochronology age — i.e. NOT a concentration value. Such columns are ignored.
_REJECT_SUBSTR = (
    "2se", "2sd", "se(int)", "se(prop)", "_se", "se_", "_2s", "(int)", "(prop)",
    "lod", "rsd", "stdev", "std_", "_sd", "rho ", "rho_", " age", "age_", "age(",
    "final ", "final_", "/", "duration", "interpret", "comment",
)

# LA-ICP-MS / iolite style:  El[mass]_unit[_mean]  e.g.  Mg24_ppm_mean, P31_ppm
import re as _re
_LAICPMS_RE = _re.compile(r"^\s*([A-Za-z]{1,2})\d{0,3}_(?:ppm|ppb|wt%?|pct|mass)(?:_mean)?\s*$", _re.I)


def _recognize_laicpms(raw: str) -> str | None:
    """Recognize 'Mg24_ppm_mean'-style concentration headers → element symbol."""
    m = _LAICPMS_RE.match(str(raw))
    if not m:
        return None
    sym = m.group(1).capitalize()          # 'AL'→'Al', 'mg'→'Mg', 'p'→'P'
    return sym if sym in ALIASES else None


def recognize(raw: str) -> str | None:
    """
    Return canonical element name for a column header, or None if unrecognized.
    Order: reject uncertainty/derived columns → exact match → LA-ICP-MS pattern → fuzzy.
    """
    from difflib import get_close_matches
    low = str(raw).lower()
    if any(tok in low for tok in _REJECT_SUBSTR):
        return None
    key = normalize(raw)
    if key in _REVERSE:
        return _REVERSE[key]
    hit = _recognize_laicpms(raw)
    if hit:
        return hit
    # fuzzy fallback (cutoff 0.82 to avoid false positives)
    matches = get_close_matches(key, _REVERSE.keys(), n=1, cutoff=0.82)
    if matches:
        return _REVERSE[matches[0]]
    return None


def recognize_dataframe(df) -> dict[str, str | None]:
    """
    Given a pandas DataFrame, return a dict mapping each column → canonical name.
    Unrecognized columns map to None.
    """
    return {col: recognize(col) for col in df.columns}
