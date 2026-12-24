"""
Alias dictionary for geochemical column recognition.
Maps any variant of an element/oxide name to a canonical key.
"""
import re
from difflib import get_close_matches

from .units import clean_text, split_unit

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
    # Fe2O3 / FeO: as reported. Totals have their own name, see geochem/iron.py
    "Fe2O3": [
        "fe2o3", "fe203", "fe₂o₃", "iron oxide", "ferric oxide",
        "fer ferrique", "%fe2o3",
    ],
    "FeO": [
        "feo", "ferrous oxide", "iron ii oxide", "fer ferreux",
        "feo_wt", "%feo",
    ],
    "Fe2O3T": [
        "fe2o3t", "fe2o3_t", "fe2o3(t)", "fe2o3tot", "fe2o3_tot", "fe2o3(tot)",
        "fe2o3total", "fe2o3_total", "fe2o3(total)", "fe2o3*", "tfe2o3",
        "totalfe2o3",
    ],
    "FeOT": [
        "feot", "feo_t", "feo(t)", "feotot", "feo_tot", "feo(tot)", "feototal",
        "feo_total", "feo(total)", "feo*", "feot_wt", "tfeo", "totalfeo",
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
        "cr2o3", "cr203", "cr₂o₃", "chromium oxide", "oxyde de chrome",
        "cr2o3_wt", "%cr2o3",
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
    "B":  ["b", "boron", "bore"],
    "F":  ["f", "fluorine", "fluor"],
    "Cl": ["cl", "chlorine", "chlore"],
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

    "As": ["as", "arsenic"],
    "Sb": ["sb", "antimony", "antimoine"],
    "Ge": ["ge", "germanium"],
    "Se": ["se", "selenium", "sélénium"],
    "Te": ["te", "tellurium", "tellure"],
    "Br": ["br", "bromine", "brome"],
    "S":  ["s", "sulfur", "sulphur", "soufre"],
    "I":  ["i", "iodine", "iode"],
    "Hg": ["hg", "mercury", "mercure"],
    "Re": ["re", "rhenium", "rhénium"],
    "Os": ["os", "osmium"],
    "Ir": ["ir", "iridium"],
    "Ru": ["ru", "ruthenium", "ruthénium"],
    "Rh": ["rh", "rhodium"],
    "Pd": ["pd", "palladium"],
    "Pt": ["pt", "platinum", "platine"],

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
    # and every way to write the two masses, added below
    "87Sr/86Sr": ["sr_ratio", "sr isotope", "rapportsrisotopique"],
    "143Nd/144Nd": ["nd_ratio", "nd isotope"],
    "206Pb/204Pb": ["pb_ratio1"],
    "207Pb/204Pb": ["pb_ratio2"],
    "208Pb/204Pb": ["pb_ratio3"],
    "87Rb/86Sr": [], "147Sm/144Nd": [],
    "eNd": [name + time for name in ("end", "εnd", "epsilonnd", "epsilon_nd")
            for time in ("", "(t)", "(i)", "(0)", "_t", "_i", "_0")],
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
        "altitude", "elevation", "élévation", "alt", "elev", "z",
    ],
    "Depth": [
        "depth", "profondeur",               # down a core, and _LEVEL_RE below
    ],
    "Height": [
        "height", "hauteur", "cote", "côte",  # up a section
    ],
    # ── WATERS ────────────────────────────────────────────────────────────────
    "HCO3": ["hco3"], "CO3": ["co3"], "SO4": ["so4"], "NO3": ["no3"], "NO2": ["no2"], "NH4": ["nh4"],
    "TDS": ["tds", "total dissolved solids", "solides dissous", "matières dissoutes"],
    "pH": ["ph", "ph_field", "field ph", "ph field", "ph_lab", "ph terrain"],
    "EC": ["ec", "conductivity", "conductivité", "conductivite", "electrical conductivity", "specific conductance",
           "conductivité électrique"],
    "Rock_type": [
        "rock_type", "rock type", "lithology", "lithologie", "type",
        "roche", "rock", "facies", "faciès", "lithotype",
    ],
    "Age": [
        "age", "âge",                       # and _AGE_RE below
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

# Element names that, without a unit, mean the oxide in a table of majors.
# With a ppm unit they mean the element itself.
_ELEMENT_WORDS = {
    "silicium": "Si", "silicon": "Si", "titanium": "Ti", "titane": "Ti",
    "aluminium": "Al", "aluminum": "Al", "iron": "Fe", "fer": "Fe",
    "manganese": "Mn", "manganèse": "Mn", "magnesium": "Mg", "magnésium": "Mg",
    "calcium": "Ca", "sodium": "Na", "potassium": "K",
    "phosphorus": "P", "phosphore": "P",
}

# The salts, in waters only: "Carbonate (%)" is a mineral
_ION_WORDS = {
    "bicarbonate": "HCO3", "hydrogenocarbonate": "HCO3", "hydrogénocarbonate": "HCO3", "carbonate": "CO3",
    "sulfate": "SO4", "sulphate": "SO4", "nitrate": "NO3", "nitrite": "NO2", "ammonium": "NH4",
    "chloride": "Cl", "chlorure": "Cl", "fluoride": "F", "fluorure": "F", "bromide": "Br", "bromure": "Br",
}
_FORMULA = r"(ca|mg|na|k|nh4|hco3|co3|so4|no3|no2|cl|f|br|sr|ba|li)"
# "HCO3-", "Ca2+", "Ca++", "SO4 2-", "SO4--", and "Calcium (Ca2+)", whatever sign was typed
_ION_RE = re.compile(rf"(?:[^\W\d]+\s*[(\[]\s*)?{_FORMULA}\s*(?:\d?[+-]|[+-]\d|\+\+|--)\s*[)\]]?$")

# Published in %, ppm or ppb alike: without its unit, the column is not read rather than
# read a thousand times too high. "Pt" and "I" are also a point and a numeral.
NEEDS_UNIT = {"S", "I", "Hg", "Re", "Os", "Ir", "Ru", "Rh", "Pd", "Pt"}

# The masses measured for the whole element. S10 is a sample; 187Re and 187Os, a clock.
_MASSES = {
    "S": {"32", "33", "34"}, "As": {"75"}, "Sb": {"121", "123"}, "Ge": {"72", "73", "74"},
    "Se": {"77", "78", "80", "82"}, "Te": {"125", "126", "128", "130"}, "Br": {"79", "81"},
    "I": {"127"}, "Hg": {"200", "201", "202"}, "Re": {"185"}, "Os": {"189"}, "Ir": {"191", "193"},
    "Ru": {"99", "101", "102"}, "Rh": {"103"}, "Pd": {"105", "106", "108"}, "Pt": {"194", "195"},
}

# Total iron without saying whether it is expressed as FeO or Fe2O3: 11 % apart,
# so the column is reported as unrecognized rather than guessed.
_AMBIGUOUS = {"fet", "fe_t", "fe(t)", "fetot", "fe_tot", "fetotal", "fe_total",
              "totaliron", "irontotal", "fertotal"}

ISOTOPE_RATIOS = ("87Sr/86Sr", "143Nd/144Nd",
                  "206Pb/204Pb", "207Pb/204Pb", "208Pb/204Pb",
                  "87Rb/86Sr", "147Sm/144Nd")

for _ratio in ISOTOPE_RATIOS:
    _heavy, _light = re.findall(r"(\d+)([A-Z][a-z])", _ratio)
    for _sep in ("/", "_", "-", ""):
        ALIASES[_ratio] += ["".join(_heavy) + _sep + "".join(_light),
                            "".join(_heavy[::-1]) + _sep + "".join(_light[::-1])]

OXIDES = {c for c in ALIASES if re.fullmatch(r"[A-Z][a-z]?\d?O\d?", c)}

# The only names where a typing error is forgiven. A formula is read, never guessed:
# SO2 is not SiO2, εHf is not εNd, chlorite is not chlorine.
_WORDS = {"Sample", "Latitude", "Longitude", "Altitude", "Rock_type", "Total", "LOI"}

# Build reverse lookup: alias → canonical. Keys carry no space, like normalize().
_REVERSE: dict[str, str] = {}
for canonical, variants in ALIASES.items():
    for v in variants:
        # first definition wins (oxide word forms keep priority)
        _REVERSE.setdefault(clean_text(v).replace(" ", ""), canonical)

_WORD_ALIASES = [alias for alias, canonical in _REVERSE.items() if canonical in _WORDS and len(alias) > 4]


def normalize(raw: str) -> str:
    """Lowercase, without unit nor whitespace."""
    return re.sub(r"\s+", "", split_unit(raw)[0])


# Substrings that mark a column as uncertainty / detection-limit / derived ratio /
# geochronology age — i.e. NOT a concentration value. Such columns are ignored.
_REJECT_SUBSTR = (
    "2se", "2sd", "se(int)", "se(prop)", "_se", "se_", "_2s", "(int)", "(prop)",
    "lod", "rsd", "stdev", "std_", "_sd", "rho ", "rho_", " age", "age_", "age(",
    "final ", "final_", "/", "duration", "interpret", "comment",
)

# LA-ICP-MS / iolite style:  El[mass]_unit[_mean]  e.g.  Mg24_ppm_mean, P31_ppm
# and, once the unit is known, the mass alone: "49Ti", "La139"
_MASS_RE = re.compile(r"(?:\d{2,3}|[79])([a-z]{1,2})|([a-z]{1,2})(?:\d{2,3}|[79])")
_LAICPMS_RE = re.compile(r"^\s*([A-Za-z]{1,2})(\d{0,3})_(?:ppm|ppb|wt%?|pct|mass)(?:_(?:mean|median))?\s*$", re.I)

# "Age", "Age (Ma)": the age of the sample. Spot ages, errors and dates are not.
_AGE_RE = re.compile(r"[aâ]ge[\s_]*(\(?ma\)?)?$")

# "Sediment depth (cm)", "Côte (m)", "mbsf": where the sample is in a core or a section.
# Not the depth of the water, nor the bottom of an interval whose top is there too.
_LEVEL_RE = re.compile(
    r"(?:(?P<up>(?:strat(?:igraphic|\.)?\s*)?height|hauteur|c[oô]te)"
    r"|(?:(?:mid|mean|average|top|sample|sampling|sediment|core|soil)[\s_-]*)?depth(?:[\s_-]*(?:top|mid))?"
    r"|profondeur|prof\.?)"
    r"[\s_]*[(\[]?(?P<unit>mm|cm|m|ft|mbsf|cmbsf|mcd|mbgs|cmbgs)?[)\]]?$")
_LEVEL_UNITS = ("mbsf", "cmbsf", "mcd")

# "(87Sr/86Sr)i", "143Nd/144Nd initial"
_RATIO_SUFFIX_RE = re.compile(r"(initial|init|measured|meas|i|m|t|0)$")

# "SiO2b", "87Sr/86Sr(i)d", "K2O*": the note is under the table. Not h, FeOH is a formula
_FOOTNOTE_RE = re.compile(r"[a-g*#†‡]$")


def _recognize_laicpms(raw: str) -> str | None:
    """Recognize 'Mg24_ppm_mean'-style concentration headers → element symbol."""
    m = _LAICPMS_RE.match(str(raw))
    if not m:
        return None
    sym = m.group(1).capitalize()          # 'AL'→'Al', 'mg'→'Mg', 'p'→'P'
    if sym in _MASSES and m.group(2) and m.group(2) not in _MASSES[sym]:
        return None
    return sym if sym in ALIASES else None


def _recognize_mass(key: str) -> str | None:
    """'49ti' → 'Ti'. 206Pb or 235U are parts of the lead and the uranium, not the content."""
    m = _MASS_RE.fullmatch(key)
    symbol = next(filter(None, m.groups())).capitalize() if m else None
    if symbol not in ALIASES or {"Pb": "208", "U": "238"}.get(symbol, "") not in key:
        return None
    if symbol in _MASSES and re.sub(r"\D", "", key) not in _MASSES[symbol]:
        return None
    return symbol


def _recognize_isotope_ratio(name: str) -> str | None:
    """Exact spellings only: 206Pb/238U or a ±2s column must not slip through."""
    key = re.sub(r"[\s()\[\]_]", "", name)
    for spelling in (key, _FOOTNOTE_RE.sub("", key)):
        hit = _REVERSE.get(spelling) or _REVERSE.get(_RATIO_SUFFIX_RE.sub("", spelling))
        if hit in ISOTOPE_RATIOS:
            return hit
    return None


def recognize_level(raw: str) -> tuple[str, str] | None:
    """'Côte (m)' → ('Height', 'm'); 'Depth' → ('Depth', '')."""
    text = clean_text(raw)
    if text in _LEVEL_UNITS:
        return "Depth", text
    found = _LEVEL_RE.match(text)
    return ("Height" if found["up"] else "Depth", found["unit"] or "") if found else None


def _recognize_ion(name: str, unit: str | None) -> str | None:
    name = re.sub("[−–]", "-", name)
    if found := _ION_RE.match(name):
        return _REVERSE[found[1]]
    if unit not in (None, "wt%"):
        return _ION_WORDS.get(name.removesuffix("s"))
    return None


def recognize(raw: str) -> str | None:
    """
    Return canonical element name for a column header, or None if unrecognized.
    Order: isotope ratio → reject uncertainty/derived columns → exact match →
    LA-ICP-MS pattern → typing errors in plain words.
    """
    name, unit = split_unit(raw)
    if re.match(r"(ec|conductivit[yeé]+)\s*[(\[]?\s*[um]?s[/.\s]*[cm]*m(-1)?[)\]]?$", name):
        return "EC"                                              # "EC (µS/cm)"
    if "/" in name:                                              # "Sample/Spot"
        first = _REVERSE.get(name.split("/")[0].strip())
        return "Sample" if first == "Sample" else _recognize_isotope_ratio(name)
    if _AGE_RE.match(clean_text(raw)):
        return "Age"
    if level := recognize_level(raw):
        return level[0]
    if ion := _recognize_ion(name, unit):
        return ion
    if any(tok in name for tok in _REJECT_SUBSTR):
        return None
    key = re.sub(r"_(mean|median)$", "", re.sub(r"\s+", "", name))
    key = re.sub(r"^\[([a-z]+)\]$", r"\1", key)                 # "[U]", a concentration
    if key in _AMBIGUOUS:
        return None
    if unit not in (None, "wt%") and key in _ELEMENT_WORDS:
        return _ELEMENT_WORDS[key]
    if key == "se" and not ("Se" in str(raw) or unit and "se" in str(raw)):
        return None                                              # "SE", the standard error
    if key in _REVERSE:
        return _REVERSE[key] if unit or _REVERSE[key] not in NEEDS_UNIT else None
    hit = _recognize_laicpms(raw) or (_recognize_mass(key) if unit else None)
    if hit:
        return hit
    # "SiO[2]", "SiO_2"
    formula = re.sub(r"(?<=[a-z])[\[_](\d)\]?", r"\1", key)
    for oxide in (formula, _FOOTNOTE_RE.sub("", formula)):
        if _REVERSE.get(oxide) in OXIDES | {"LOI", "eNd"}:
            return _REVERSE[oxide]
    close = get_close_matches(key, _WORD_ALIASES, n=1, cutoff=0.82)
    return _REVERSE[close[0]] if close else None


def recognize_dataframe(df) -> dict[str, str | None]:
    """
    Given a pandas DataFrame, return a dict mapping each column → canonical name.
    Unrecognized columns map to None.
    """
    return {col: recognize(col) for col in df.columns}
