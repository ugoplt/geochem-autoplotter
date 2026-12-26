"""
Python side of the site: one table, its diagrams and its figures.

web/worker.js runs it in the browser (Pyodide) and only passes JSON and bytes.
"""
import io
import re
import sys
import tempfile
import zipfile
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PathCollection

import geochem
from geochem.aliases import ALIASES
from geochem.catalog import (
    CROWDED, DIAGRAMS, EXPORT_FORMATS, FILL_LABELS, MAX_NAMES, OUTLINES, PALETTE_LABELS,
    SHAPE_LABELS, file_name, group_columns,
)
from geochem.customize import PlotConfig, all_offsets, customize
from geochem.diagrams.apatite import deposit_pairs, discriminant, elements_of, halogen_sites, percent_as_ppm, with_metals
from geochem.diagrams.fertility import _is_zircon, is_apatite
from geochem.diagrams.major import HARKER_Y_COLS, total_feo
from geochem.diagrams.normalization import (
    NMORB_SUN1989, PRIMITIVE_MANTLE_SUN1989, REE_ORDER, SPIDER_ORDER_PM,
)
from geochem.diagrams.profile import BAND, MAX_COLUMNS, profile_columns
from geochem.diagrams.ages import chart
from geochem.diagrams.facies import library
from geochem.diagrams.lithology import ROCKS, draw_bed
from geochem.diagrams.strat import COLUMNS as LOG_COLUMNS
from geochem.diagrams.strat import ACCENT as LOG_ACCENT, BAND as LOG_BAND
from geochem.diagrams.reference import comparable_materials
from geochem.diagrams.standards import REE_STANDARDS, SPIDER_STANDARDS, STANDARDS
from geochem.diagrams.stats import (
    _auto_xy, _chemistry_cols, _numeric_cols, _pick_elements, group_colors,
)
from geochem.diagrams.zircon import delta_fmq, ti_in_zircon
from geochem.initial import BABI, EARTH_AGE, ND, SR, initial_ratios, missing_for_age
from geochem.isochron import SYSTEMS, isochron_data, usable_points
from geochem.markers import symbol_chart
from geochem.recognizer import (
    ERROR, ISOTOPES, LEVELS, MAJOR_OXIDES, METADATA, REE, TITLES, TRACES, _coerce_numeric,
)
from geochem.reference_materials import MATERIALS, accuracy_table, materials_of
from geochem.style import palette_colors
from geochem.units import UNITS
from geochem.diagrams.environment import BACKGROUNDS, DEEPEST, METALS, REFERENCES, indices, metals_of, references_of
from geochem.diagrams.thresholds import GUIDELINES, SEDIMENT, limited_metals, over_limit
from geochem.diagrams.water import MAJOR, charge_balance, is_water

SHAPES, FILLS = list(SHAPE_LABELS.values()), list(FILL_LABELS.values())
FONTS = ["sans-serif", "serif", "Carlito"]          # the only ones a browser has for matplotlib
LEGEND_PLACES = ["best", "upper right", "upper left", "lower right", "lower left"]
COLOR = re.compile("#[0-9a-fA-F]{6}")

# Published tables, credited in examples/published/README.md
EXAMPLES = {"grand_canyon": "grand_canyon.csv", "arizona": "arizona_granites.csv",
            "oman": "oman_ophiolite.csv", "stockholm": "stockholm_sediments.csv",
            "yucatan": "yucatan_groundwater.csv", "taurus": "taurus_apatite.csv",
            "arizona_micas": "arizona_micas.csv"}

# Opened first when the data allow it
PROFILE, LOG = "Profil en profondeur", "Log stratigraphique"
FIRST = ["Apatite : type de gisement", "Apatite : F, Cl, OH", "TAS", "Zircon : oxydation et température", "Piper", PROFILE]
INDICES = {"Facteur d'enrichissement": "EF", "Géoaccumulation (Igeo)": "Igeo", "Contamination (CF, PLI)": "CF"}
SEDIMENTS = "Seuils écologiques (TEC, PEC)"
DRINKING = "Eau potable (UE, OMS)"
APATITES = {"Apatite : roche ou gisement": ("DP1-1", "DP1-2"), "Apatite : type de gisement": ("DP2-1-1", "DP2-1-2"),
            "Apatite : porphyres et skarns": ("DP3-1", "DP3-2", "DP3-3")}
HALOGENS = "Apatite : F, Cl, OH"

NEEDS = {
    "TAS": ["SiO2", "Na2O", "K2O"],
    "K₂O vs SiO₂": ["SiO2", "K2O"],
    "Indice de Shand": ["Al2O3", "CaO", "Na2O", "K2O"],
    "MALI (Frost 2001)": ["SiO2", "Na2O", "K2O", "CaO"],
    "(La/Yb)N vs YbN": ["La", "Yb"],
    "Anomalie en Eu": ["Eu", "Sm", "Gd"],
    "Nb/Y vs Zr/Y": ["Nb", "Y", "Zr"],
    "Zr/TiO₂ vs Nb/Y": ["Zr", "TiO2", "Nb", "Y"],
    "Th/Yb vs Nb/Yb (Pearce)": ["Th", "Nb", "Yb"],
    "La/Yb vs Nb/Yb": ["La", "Nb", "Yb"],
    "Cr vs Ni": ["Cr", "Ni"],
    "Zr vs Nb": ["Zr", "Nb"],
    "Pb-Pb": ["206Pb/204Pb", "207Pb/204Pb"],
    "Sr/Y vs Y": ["Sr", "Y"],
    "(La/Yb)N vs Y": ["La", "Yb", "Y"],
    "Sr/Y vs (La/Yb)N": ["Sr", "Y", "La", "Yb"],
    "Zircon : fertilité (Lu et al. 2016)": ["Hf", "Y", "Ce", "Nd", "Sm", "Eu", "Gd", "Dy", "Yb"],
    "Zircon : oxydation et température": ["Hf", "Ce", "U", "Ti"],
    "Piper": MAJOR, "Schoeller": MAJOR, "Balance ionique": MAJOR, "Gibbs": ["Ca", "Na", "HCO3", "Cl"],
}


# ── Settings ────────────────────────────────────────────────────────────────────

def _within(low, high):
    return lambda v: type(v) in (int, float) and low <= v <= high


def _one_of(*values):
    return lambda v: isinstance(v, (str, type(None))) and v in values


def _flag(v):
    return isinstance(v, bool)


def _text(v):
    return isinstance(v, str)


REE_OTHER, SPIDER_OTHER = "Spectre, autre normalisation", "Spider, autre normalisation"
COMPARISON = "Matériaux de référence"

GROUP_RULES = {
    "color": lambda v: isinstance(v, str) and bool(COLOR.fullmatch(v)),
    "shape": _one_of(*SHAPES), "fill": _one_of(*FILLS),
    "size": _within(5, 200), "alpha": _within(0.1, 1),
}
# One sample, by its row in the opened table: name written or not, out of every figure
POINT_RULES = {**GROUP_RULES, "label": _flag, "removed": _flag}


# Centimeters
LOG_SIZES = {"log_height": (5, 60), "log_curve_width": (1.5, 12), "log_bed_width": (1, 8), "log_layer_width": (0.5, 5),
             "log_facies_width": (0.5, 6)}


def _rules(df) -> dict:
    """{setting: test its value has to pass with this table}"""
    numeric = _numeric_cols(df)
    return {
        "group": _one_of(None, *group_columns(df)),
        "palette": _one_of(*PALETTE_LABELS), "shape": _one_of("varied", *SHAPES),
        "fill": _one_of("varied", *FILLS), "color": GROUP_RULES["color"],
        "size": _within(5, 200), "alpha": _within(0.1, 1),
        "outline": _one_of(*OUTLINES), "outline_width": _within(0, 4),
        "names": _flag, "names_col": _one_of(None, *name_columns(df)),
        "named": lambda v: isinstance(v, list) and all(map(_text, v)), "names_size": _within(4, 14),
        "title_size": _within(8, 24), "title_bold": _flag, "font": _one_of(*FONTS),
        "font_size": _within(6, 18), "label_size": _within(6, 20), "tick_size": _within(6, 18),
        "grid": _flag, "legend_loc": _one_of(*LEGEND_PLACES), "legend_size": _within(6, 16),
        "clr": _flag, "age": lambda v: v is None or _within(0, EARTH_AGE)(v), "age_column": _flag,
        "iso_by_group": _flag, "iso_x": _within(0.01, 20), "iso_y": _within(0.0001, 1),
        "norm_ree": _one_of(*REE_STANDARDS), "norm_spider": _one_of(*SPIDER_STANDARDS),
        "density_x": _one_of(None, *numeric), "density_y": _one_of(None, *numeric),
        "look": _one_of("simple", "band"), "band_color": GROUP_RULES["color"],
        "core": _text, "marks": lambda v: _text(v) and len(v) <= 2000, "column_colors": _one_of(*PALETTE_LABELS),
        **dict.fromkeys(("curves", "layers", "beds", "facies", "ages"), lambda v: _text(v) and len(v) <= 6000),
        "log_facies_text": _one_of("auto", "code", "name"), "log_picto_size": _within(0.5, 3),
        "log_language": _one_of("en", "fr"),
        "log_columns": lambda v: v is None or isinstance(v, list) and all(isinstance(c, str) and c in LOG_COLUMNS for c in v),
        "log_points": _flag, "log_colors": _one_of(None, *PALETTE_LABELS),
        "log_key": lambda v: _text(v) and len(v) <= 2000, "log_key_place": _one_of("bottom", "right", "none"),
        **dict.fromkeys(("log_window", "log_scale"), lambda v: _text(v) and len(v) <= 100),
        "log_step": lambda v: v is None or _within(0.0001, 100000)(v),
        **{key: _within(*limits) for key, limits in LOG_SIZES.items()}, "log_line": _within(0.2, 5),
        "log_band": GROUP_RULES["color"], "log_accent": GROUP_RULES["color"],
        "background": _one_of(*BACKGROUNDS, DEEPEST), "reference": _one_of(None, *REFERENCES), "guideline": _one_of(*GUIDELINES),
        "dpi": _within(72, 600),
        "impossible": _flag, "totals": _flag, "total_min": _within(80, 120),
        "total_max": _within(80, 120), "outliers": _one_of(None, "mad", "iqr"),
        "threshold": _within(1.5, 6), "per_group": _flag, "drop": _flag, "hide_materials": _flag,
    }


def default_settings(df, group=None) -> dict:
    crowded = len(df) > CROWDED
    return {
        "group": group, "palette": "Okabe-Ito", "shape": "varied", "fill": "full",
        "color": "#0072B2", "size": 25 if crowded else 50, "alpha": 0.75 if crowded else 1.0,
        "outline": "Noir", "outline_width": 0.8, "groups": {}, "points": {},
        "names": False, "names_col": None, "named": [], "names_size": 7,
        "titles": {}, "title_size": 12, "title_bold": True, "font": "sans-serif",
        "font_size": 10, "label_size": 11, "tick_size": 9, "grid": False,
        "legend_loc": "best", "legend_size": 9,
        "elements": [], "clr": False, "age": None, "age_column": False,
        "norm_ree": "PAAS_McLennan1989", "norm_spider": "CI_Palme2014",
        "iso_by_group": False, "iso_x": 1.0, "iso_y": 0.003, "density_x": None, "density_y": None,
        "look": "simple", "band_color": BAND, "columns": [], "core": "", "marks": "", "column_colors": "Log",
        "curves": "", "layers": "", "beds": "", "facies": "", "ages": "", "log_columns": None, "log_facies_text": "auto", 
        "log_facies_width": 1.4, "log_picto_size": 1, "log_language": "en", "log_points": True, "log_colors": None,
        "log_key": "", "log_key_place": "bottom", "log_window": "", "log_scale": "", "log_step": None,
        "log_height": 16, "log_curve_width": 4.2, "log_bed_width": 2, "log_layer_width": 1.1, "log_line": 1.4,
        "log_band": LOG_BAND, "log_accent": LOG_ACCENT,
        "background": "UCC_Rudnick2003", "reference": None, "metals": [], "guideline": "EU_2020",
        "formats": ["pdf", "png"], "dpi": 300,
        "impossible": False, "totals": False, "total_min": 95, "total_max": 105,
        "outliers": None, "threshold": 3.5, "per_group": False, "drop": False, "hide_materials": False,
    }


def clean_settings(given, defaults: dict, df) -> dict:
    """The usable part of `given` (a page or a file sent it), over the defaults."""
    given = given if isinstance(given, dict) else {}
    kept = dict(defaults)
    kept |= {k: given[k] for k, usable in _rules(df).items() if k in given and usable(given[k])}
    for key, known in (("elements", _chemistry_cols(df)), ("columns", profile_columns(df)), ("metals", METALS), ("formats", EXPORT_FORMATS)):
        if isinstance(given.get(key), list):
            kept[key] = [v for v in known if v in given[key]]
    if isinstance(titles := given.get("titles"), dict):
        kept["titles"] = {k: v for k, v in titles.items() if k in DIAGRAMS and _text(v) and v}
    if isinstance(groups := given.get("groups"), dict):
        kept["groups"] = _styles(groups, GROUP_RULES)
    if isinstance(points := given.get("points"), dict):
        rows = set(map(str, range(len(df))))
        kept["points"] = _styles({r: s for r, s in points.items() if r in rows}, POINT_RULES)
    return kept


def _styles(given: dict, rules: dict) -> dict:
    styles = {str(g): {k: s[k] for k, usable in rules.items() if k in s and usable(s[k])}
              for g, s in given.items() if isinstance(s, dict)}
    return {g: s for g, s in styles.items() if s}


def name_columns(df) -> list:
    text = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    return sorted(text, key=lambda c: c != "Sample")


SUB = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")
SUP = str.maketrans("0123456789+-*", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻*")


def plain_label(text: str) -> str:
    """'SiO$_2$ (wt%)' → 'SiO₂ (wt%)'"""
    def script(found):
        inside = found[2] if found[2] is not None else found[3]
        return inside.translate(SUB if found[1] == "_" else SUP)

    return re.sub(r"[$\\{}]", "", re.sub(r"([_^])(?:\{([^}]*)\}|(\w))", script, text)
                  if "$" in text else text).replace("\n", " ").strip()


def _written(value) -> str:
    """A cell as the file shows it."""
    return f"{value:.12g}" if isinstance(value, (float, np.floating)) else str(value).strip()


# ── One open table ──────────────────────────────────────────────────────────────

class Studio:
    def __init__(self, dataset, df=None, group=None, build=None):
        """
        build : dataset → canonical_df(reset=False), whose index says where each row is in
                the dataset; read_as() uses it again. df : its result, when already there.
        """
        self.build = build or (lambda data: data.canonical_df(keep=data.unknown, reset=False))
        df = self.build(dataset) if df is None else df
        self.automatic, self.changes, self.group = dataset, {}, group
        self.dataset, self.df, self.rows = dataset, df.reset_index(drop=True), list(df.index)
        df = self.df
        self.lines = [dataset.lines[i] if i < len(dataset.lines) else None for i in self.rows]
        self.initial = dataset.initial           # isotope columns already at the age of the rocks
        self.source = None                       # (name, bytes) of a file, to read another sheet
        self.columns = self._columns()
        found = group_columns(df)
        self.settings = default_settings(
            df, next((g for g in (group, "Rock_type", "Group", TITLES) if g in found), None))
        self._cleaned = lru_cache(maxsize=4)(self._clean)

    @classmethod
    def example(cls, name):
        if name == "zircons":
            from examples import zircon_alaska
            return cls(zircon_alaska.load_grains(), group="Période",
                       build=lambda grains: zircon_alaska.load_zircons(grains, reset=False))
        rocks = geochem.load(ROOT / "examples" / "published" / EXAMPLES[name])
        if name == "arizona_micas":                  # five rocks, each with its own age
            studio = cls(rocks, group="Sample", build=lambda data: data.canonical_df(keep=["Mineral"], reset=False))
            studio.settings["iso_by_group"] = True
            return studio
        if name == "stockholm":                      # nine cores
            studio = cls(rocks, group="Site")
            studio.settings |= {"core": "Skurusundet (St. 7)", "columns": ["Pb", "Cd", "Cu", "Zn", "Sb", "Mo"],
                                "look": "band", "font": "Carlito", "palette": "Log"}
            return studio
        return cls(rocks, group={"yucatan": "Zone", "taurus": "Description"}.get(name))

    @classmethod
    def read(cls, name: str, data: bytes, sheet: str | None = None):
        if not data.strip():
            raise ValueError("Ce fichier est vide.")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ("table" + (Path(name).suffix.lower() or ".csv"))
            path.write_bytes(data)
            try:
                dataset = geochem.load(path, sheet)
            except zipfile.BadZipFile as e:
                raise ValueError("Impossible de lire ce fichier : ce n'est pas un vrai classeur Excel. "
                                 "Ouvre-le dans ton tableur et enregistre-le en .xlsx ou en .csv.") from e
            except Exception as e:
                raise ValueError(f"Impossible de lire ce fichier : {e}") from e
        numbers = sum(bool(_coerce_numeric(dataset.df[c.raw_name]).notna().any()) for c in dataset.columns)
        if all(c.group in ("metadata", "unknown") for c in dataset.columns) and numbers < 2:
            raise ValueError("Aucune colonne reconnue : il faut une ligne d'en-têtes avec le nom "
                             "des oxydes ou des éléments (SiO2, La, Sr…).")
        studio = cls(dataset)
        studio.source = name, data
        return studio

    def on_sheet(self, sheet: str):
        """The same workbook, open on another sheet."""
        studio = Studio.read(*self.source, sheet)
        if studio.describe()["first"] is None:
            raise ValueError(f"Feuille « {sheet} » : aucun diagramme n'est possible")
        return studio

    def read_as(self, changes: dict, settings: dict) -> tuple["Studio", dict]:
        """
        The table with these columns read otherwise than automatically, {header: {"name", "unit"}},
        and the settings of the page for it: the rows of the chosen points may have moved.
        """
        def reading(dataset):
            return {c.raw_name: (c.canonical, c.unit) for c in dataset.columns}

        before = reading(self.automatic)
        wanted = {raw: (c.get("name"), c.get("unit")) for raw, c in changes.items()}
        after = reading(self.automatic.read_as(wanted))
        real = {raw: after[raw] for raw in wanted if after[raw] != before[raw]}
        try:
            studio = Studio(self.automatic.read_as({raw: wanted[raw] for raw in real}), None, self.group, self.build)
        except KeyError as e:
            raise ValueError(f"Cet exemple a besoin de sa colonne {e}") from e
        studio.automatic, studio.changes, studio.source = self.automatic, real, self.source
        studio.columns = studio._columns()
        studio.settings["iso_by_group"] = self.settings["iso_by_group"]
        place = {row: i for i, row in enumerate(studio.rows)}
        points = {str(place[self.rows[int(r)]]): own for r, own in self.usable(settings)["points"].items()
                  if self.rows[int(r)] in place}
        settings = studio.usable({**settings, "points": points})
        if studio.describe(settings)["first"] is None:
            raise ValueError("Avec cette lecture, aucun diagramme n'est possible")
        return studio, settings

    def _columns(self) -> list[dict]:
        used, beside = self.dataset.used, {
            header: f"Incertitude de {ratio}" if kind == ERROR else "Corrélation des incertitudes"
            for header, (ratio, kind) in self.dataset.companions.items()}
        return [{"raw": str(c.raw_name), "name": c.canonical, "unit": c.unit or "", "used": c.raw_name in used or c.raw_name in beside,
                 **({"beside": beside[c.raw_name]} if c.raw_name in beside else {}),
                 "changed": c.raw_name in self.changes,
                 "examples": [_written(v) for v in self.dataset.df[c.raw_name].dropna().head(3)]}
                for c in self.dataset.columns]

    def describe(self, settings=None) -> dict:
        """What the page shows around the figure, as plain JSON."""
        settings = self.usable(settings)
        df, report, _ = self.table(settings)
        names = self._names(settings)
        group = self.df[settings["group"]] if settings["group"] else pd.Series("", index=self.df.index)
        diagrams = [{"name": name, "family": family, "why": self.why_not(name, settings)}
                    for name, (_, family, _) in DIAGRAMS.items()]
        possible = [d["name"] for d in diagrams if d["why"] is None]
        return {
            "rows": len(self.df),
            "columns": self.columns,
            "notes": list(self.dataset.notes),
            "sheet": self.dataset.sheet,
            "sheets": self.dataset.sheets,
            "diagrams": diagrams,
            "first": next((n for n in [*FIRST, *possible] if n in possible), None),
            "group_options": [str(c) for c in group_columns(self.df)],
            "groups": self.groups(settings),
            "elements": [c for c in _chemistry_cols(df) if df[c].notna().any()],
            "numeric": _numeric_cols(df),
            "columns_of_profile": profile_columns(df), "level_range": self._level_range(), "level_unit": self.dataset.level_unit or "",
            "metals": metals_of(df, settings["background"]), "references": references_of(df),
            "limited": limited_metals(df),
            "levels": any(c in df.columns and df[c].notna().any() for c in LEVELS),
            "names_cols": name_columns(self.df),
            "samples": [n for n in names.unique() if n],
            # one per row of the opened table
            "names": list(names), "lines": self.lines, "across": self.dataset.across,
            "group_of": list(group.astype(str).where(group.notna(), "")),
            "max_names": MAX_NAMES,
            "cleaning": report,
            "materials": [{"name": MATERIALS[key].name, "count": int(count),
                           "sources": [list(s) for s in MATERIALS[key].sources.items()]}
                          for key, count in self._materials(settings).value_counts().items()],
            "initial": self._initial(df, settings),
            "errors_given": {name: bool(usable_points(self._points(name, df, settings))["given"].all())
                             for name in possible if name.startswith("Isochrone")},
            "settings": settings,
        }

    def sample(self, row: int) -> list[list[str]]:
        """What the file says of one sample: [header, value as written, unit]."""
        cells = self.dataset.df.iloc[self.rows[row]]
        units = {c.raw_name: c.unit for c in self.dataset.columns}

        return [[str(name), _written(value), "" if units.get(name) == "ratio" else units.get(name) or ""]
                for name, value in cells.items() if pd.notna(value) and _written(value)]

    def _names_column(self, s) -> str | None:
        return s["names_col"] or next(iter(name_columns(self.df)), None)

    def _materials(self, s) -> pd.Series:
        """The reference material each row of the opened table is an analysis of, or None."""
        return materials_of(self.df, self._names_column(s))

    def accuracy(self, settings) -> list[list[str]]:
        """Header, then one line per reference material and element, as the file to download has them."""
        s = self._seen_by(COMPARISON, self.usable(settings))
        found = accuracy_table(self.table(s)[0], self._names_column(s))

        def written(value, form=".4g"):
            return "" if pd.isna(value) else np.format_float_positional(
                float(f"{value:{form}}") + 0.0, trim="-").replace(".", ",")

        numbers = [[MATERIALS[key].name, element, str(n), written(mean), written(rsd, ".1f"),
                    written(expected), written(difference, ".1f")]
                   for key, element, n, mean, rsd, expected, difference in found.itertuples(index=False)]
        return [["Matériau", "Élément", "Analyses", "Moyenne", "Dispersion (%, 1σ)", "Valeur recommandée",
                 "Écart (%)"], *numbers]

    @staticmethod
    def _seen_by(name, s) -> dict:
        """The settings for this diagram: the comparison keeps the reference materials."""
        return {**s, "hide_materials": False} if name == COMPARISON else s

    def usable(self, settings) -> dict:
        s = clean_settings(settings, self.settings, self.df)
        if missing_for_age(self.df, 0, self.initial):
            s["age"] = None
        if missing_for_age(self.df, "Age", self.initial):
            s["age_column"] = False
        return s

    # ── Initial isotope ratios ──

    def _age(self, s):
        """What sr_nd takes: the column of the ages, an age in Ma, or None for the ratios as given."""
        return "Age" if s["age_column"] else s["age"]

    def _initial(self, df, s) -> dict:
        """Why each way to give the age is closed, the ratios already initial, and what was corrected."""
        def why(age):
            gone = missing_for_age(self.df, age, self.initial)
            return "Il manque " + ", ".join(gone) if gone else None

        report = None
        if (age := self._age(s)) is not None:
            drawn = df[SR].notna() & df[[c for c in (ND, "eNd") if c in df]].notna().any(axis=1)
            found = initial_ratios(df, age, self.initial)
            done = found[[SR, "eNd"]].notna().all(axis=1)
            report = {"done": int(done.sum()), "total": int(drawn.sum()),
                      "low": int((found[SR][done] < BABI).sum())}
        return {"value": why(0), "column": why("Age"), "given": sorted(self.initial), "report": report}

    # ── Isochrons ──

    def _points(self, name, df, s):
        return isochron_data(df, name.removeprefix("Isochrone "), self.initial, s["iso_x"], s["iso_y"])

    def _why_no_isochron(self, name, df, s):
        parent, daughter, _, elements, _ = SYSTEMS[name.removeprefix("Isochrone ")]
        try:
            points = self._points(name, df, s)
        except ValueError:
            if parent not in df and not set(elements) <= set(df):
                return f"Il manque {parent}, ou {' et '.join(elements)}"
            return (f"Il faut le {daughter} mesuré, pas l'initial" if daughter in df
                    else f"Il manque {daughter}")
        if s["group"]:
            points = points[df[s["group"]].notna()]
        by = s["group"] if s["iso_by_group"] else None
        sets = [p for _, p in points.groupby(df[by])] if by else [points]
        if any(usable_points(p) is not None for p in sets):
            return None
        return f"Il faut au moins 3 analyses aux {parent} différents" + (" dans un groupe" if by else "")

    # ── Table after the quality filter ──

    def table(self, settings) -> tuple[pd.DataFrame, dict | None, list[int]]:
        """The table to draw, what the filter did, and the row of the opened table of each analysis."""
        s = settings
        removed = tuple(self._removed(s))
        if not (s["impossible"] or s["totals"] or s["outliers"] or removed):
            return self.df, None, list(self.df.index)
        return self._cleaned(removed, s["impossible"], s["totals"], s["total_min"], s["total_max"],
                             s["outliers"], s["threshold"],
                             s["group"] if s["per_group"] else None, s["drop"])

    def _removed(self, s) -> list[int]:
        """The rows out of the figures: the analyses taken out one by one, the reference materials."""
        removed = {int(r) for r, own in s["points"].items() if own.get("removed")}
        if s["hide_materials"]:
            found = self._materials(s)
            removed |= set(found.index[found.notna()])
        return sorted(removed)

    def _clean(self, removed, impossible, totals, low, high, outliers, threshold, by, drop):
        rows = [i for i in self.df.index if i not in set(removed)]
        df = self.df.iloc[rows].reset_index(drop=True)
        if not (impossible or totals or outliers):
            return df, None, rows
        df, report = geochem.quality.clean(
            df, remove_impossible=impossible, check_totals=totals, total_range=(low, high),
            outlier_method=outliers, outlier_threshold=threshold, outlier_by=by,
            action="drop" if drop else "nan")
        names = self._names(self.settings)
        reasons = {"impossible value": "valeur impossible", "MAD outlier": "très écartée (MAD)",
                   "IQR outlier": "très écartée (IQR)"}
        flags = [[names[rows[f["row"]]], self.lines[rows[f["row"]]], "Total" if f["column"] == "Σmajors" else str(f["column"]), str(f["value"]),
                  reasons.get(f["reason"], f"total des oxydes hors de {low} à {high} %")]
                 for f in report.flags]
        return df, {"rows": int(report.n_rows_dropped), "cells": int(report.n_cells_nulled),
                    "flags": flags}, [rows[i] for i in report.kept]

    # ── What the data allow ──

    def why_not(self, name, settings) -> str | None:
        """Why this diagram cannot be drawn, in French, or None. Must agree with draw()."""
        settings = self._seen_by(name, settings)
        df = self.table(settings)[0]
        if df.empty:
            return "Toutes les analyses sont retirées"
        if name == COMPARISON:
            names = self._names_column(settings)
            if materials_of(df, names).isna().all():
                return "Aucun matériau de référence reconnu dans les noms (NIST 612, BHVO-2G, Durango…)"
            return None if comparable_materials(df, names) else "Il faut au moins 3 éléments à valeur recommandée"

        def missing(*cols):
            cols = [c for c in cols if c not in df.columns]
            return "Il manque " + ", ".join(cols) if cols else None

        if name in (PROFILE, LOG):
            return self._why_no_profile(df, settings)
        if name in INDICES:
            return self._why_no_index(name, df, settings)
        if name == SEDIMENTS:
            if is_water(df):
                return "Réservé aux sols et aux sédiments"
            return None if set(limited_metals(df)) & set(settings["metals"] or SEDIMENT) else \
                f"Il faut au moins un de ces métaux : {', '.join(SEDIMENT)}"
        if name == DRINKING:
            if not is_water(df):
                return "Réservé aux analyses d'eau : en mg/L ou µg/L, ou avec HCO3"
            return "Il faut au moins un paramètre qui a une limite (NO3, F, As, Pb…)" if over_limit(df, settings["guideline"]).columns.empty else None
        family = DIAGRAMS[name][1]
        if name == "Harker (oxydes vs SiO₂)":
            others = any(c in df.columns for c in HARKER_Y_COLS) or total_feo(df) is not None
            return missing("SiO2") or (None if others else "Il manque un oxyde en plus de SiO2")
        if name == "AFM":
            gone = [c for c in ("Na2O", "K2O", "MgO") if c not in df.columns]
            gone += ["fer total"] if total_feo(df) is None else []
            return "Il manque " + ", ".join(gone) if gone else None
        if name.startswith("Spectre"):
            norm = STANDARDS[settings["norm_ree"]].values if name == REE_OTHER else REE_ORDER
            enough = sum(c in df.columns and c in norm for c in REE_ORDER) >= 3
            return None if enough else "Il faut au moins 3 terres rares"
        if name.startswith("Spider"):
            norm = NMORB_SUN1989 if "MORB" in name else PRIMITIVE_MANTLE_SUN1989
            if name == SPIDER_OTHER:
                norm = STANDARDS[settings["norm_spider"]].values
            found = sum(c in df.columns and c in norm for c in SPIDER_ORDER_PM)
            return None if found >= 3 else "Il faut au moins 3 éléments traces" + (
                " présents dans la normalisation" if name == SPIDER_OTHER else "")
        if name == "Sr-Nd":
            gone = [] if "87Sr/86Sr" in df.columns else ["87Sr/86Sr"]
            gone += [] if {"143Nd/144Nd", "eNd"} & set(df.columns) else ["143Nd/144Nd ou εNd"]
            if gone:
                return "Il manque " + ", ".join(gone)
            if self._age(settings) is not None and not self._initial(df, settings)["report"]["done"]:
                return "Aucune analyse n'a l'âge et les teneurs qu'il faut aux rapports initiaux"
            return None
        if name.startswith("Isochrone"):
            return self._why_no_isochron(name, df, settings)
        if name.startswith("Zircon"):
            if gone := missing(*NEEDS[name]):
                return gone
            if not _is_zircon(df):
                return "Réservé aux zircons"
            if "oxydation" in name and not (delta_fmq(df).notna()
                                            & ti_in_zircon(df["Ti"], 1.0, 0.7).notna()).any():
                return "Il faut des grains avec Ce, U et Ti au-dessus de zéro"
            return None
        if name in APATITES or name == HALOGENS:
            return self._why_no_apatite(name, with_metals(df))
        if family in ("Traces", "Fertilité"):
            mineral = _is_zircon(df) or is_apatite(df) and name not in ("Sr/Y vs Y", "(La/Yb)N vs Y")
            return missing(*NEEDS[name]) or ("Réservé aux roches totales" if mineral else None)
        if family == "Environnement : eaux":
            gone = [c for c in NEEDS[name] if c not in df.columns or df[c].isna().all()]
            if gone:
                return "Il manque " + ", ".join(gone) + ", dissous dans l'eau"
            if name == "Gibbs":
                return None
            return None if charge_balance(df).notna().any() else "Il faut une eau où tous les ions majeurs sont mesurés"
        if family == "Statistiques":
            return self._why_no_statistics(name, df, settings)
        return missing(*NEEDS[name])

    @staticmethod
    def _why_no_apatite(name, df):
        needed = ["F", "Cl"] if name == HALOGENS else elements_of(*APATITES[name])
        if gone := [c for c in needed if c not in df.columns]:
            return "Il manque " + ", ".join(gone)
        if not is_apatite(df):
            return "Réservé aux apatites (P2O5 vers 42 %, ou Zr bien plus bas que Y)"
        if name == HALOGENS:
            if halogen_sites(df)["OH"].isna().all():
                return "Il faut F et Cl dans la même analyse"
            return "F et Cl semblent en % mais sont lus en ppm : change leur unité dans les colonnes" if percent_as_ppm(df) else None
        pairs = {"Apatite : roche ou gisement": [("DP1-1", "DP1-2")], "Apatite : type de gisement": deposit_pairs(df)}.get(
            name, [("DP3-1", "DP3-2"), ("DP3-1", "DP3-3")])
        drawn = any((discriminant(df, x).notna() & discriminant(df, y).notna()).any() for x, y in pairs)
        return None if drawn else "Il faut une analyse où tous ces éléments sont au-dessus de zéro : " + ", ".join(needed)

    def _core(self, s) -> str | None:
        """The one core to draw, when the points are colored by core."""
        return s["core"] if s["group"] and s["core"] in set(self.df[s["group"]].dropna().astype(str)) else None

    def _level_range(self) -> list[float] | None:
        """From the first to the last depth, else height, of the table."""
        level = next((c for c in LEVELS if c in self.df.columns and self.df[c].notna().any()), None)
        return None if level is None else [float(self.df[level].min()), float(self.df[level].max())]

    def _why_no_profile(self, df, s):
        level = next((c for c in LEVELS if c in df.columns and df[c].notna().any()), None)
        if level is None:
            return "Il manque la position des échantillons : une colonne Profondeur, Depth ou Côte"
        if core := self._core(s):
            df = df[df[s["group"]].astype(str) == core]
        df = df[df[level].notna()]
        if df[level].nunique() < 2:
            return "Il faut au moins 2 profondeurs différentes"
        return None if profile_columns(df) else "Il manque des éléments ou des minéraux mesurés"

    def _why_no_index(self, name, df, s):
        """Why no pollution index."""
        kw = self._arguments(name, s)
        if is_water(df):
            return "Réservé aux sols et aux sédiments"
        if kw["background"] == DEEPEST and not any(c in df.columns and df[c].notna().any() for c in LEVELS):
            return "Il manque la profondeur, pour prendre le fond de la carotte comme référence"
        if INDICES[name] == "EF":
            if not references_of(df):
                return "Il manque Al, Fe, Ti ou Sc, pour corriger de la taille des grains"
            if kw["reference"] and kw["reference"] not in references_of(df):
                return f"Il manque {kw['reference']}"
        try:
            found = indices(df, INDICES[name], kw["background"], kw.get("reference") or next(iter(references_of(df)), None),
                            s["group"], kw["elements"])
        except ValueError as e:
            return ("L'unité de l'élément de référence (wt%, ppm) manque dans son en-tête" if "unit" in str(e)
                    else "Il faut au moins un métal mesuré (Pb, Zn, Cu, Cd…) qui a une valeur dans le fond choisi")
        return None if np.isfinite(found.to_numpy(float)).any() else "Il faut un métal et l'élément de référence dans la même analyse"

    def _why_no_statistics(self, name, df, settings):
        kw = self._arguments(name, settings)
        if name == "Densité de points (2D)":
            cols = [c for c in _numeric_cols(df) if df[c].notna().sum() > 2]
            if len(cols) < 2:
                return "Il faut au moins 2 colonnes de nombres"
            x, y = _auto_xy(df, kw["x"], kw["y"])
            if x is None or y is None or len(df[[x, y]].dropna()) < 3:
                return "Il faut au moins 3 analyses avec les deux valeurs"
            return None
        if name in ("Boîtes à moustaches", "Violons", "Histogrammes", "Matrice de nuages"):
            least = 2 if name == "Matrice de nuages" else 1
            found = _pick_elements(df, kw.get("elements"))
            return None if len(found) >= least else f"Il faut au moins {least} élément{'s'[:least - 1]}"
        cols = [c for c in _chemistry_cols(df) if df[c].notna().sum() > 2]
        if kw.get("transform") == "clr":
            cols = [c for c in cols if "/" not in c and c not in ("eNd", "eSr")]
            df = df.assign(**{c: df[c].where(df[c] > 0) for c in cols})
        if len(cols) < 3:
            return "Il faut au moins 3 éléments"
        if name == "Matrice de corrélation":
            return None
        full = df[cols].dropna()
        if len(full) < 3:
            return "Il faut au moins 3 analyses complètes"
        if name == "ACP (biplot)" and (full.std() > 0).sum() < 3:
            return "Il faut au moins 3 éléments qui varient"
        return None

    # ── Figures ──

    def groups(self, settings) -> list[dict]:
        """Style of every group: the defaults of the settings, then its own choices."""
        s = self.usable(settings)
        if not s["group"]:
            return []
        df = self.table(s)[0]
        geochem.apply_publication_style()
        cycle = plt.cycler(color=palette_colors(s["palette"], max(df[s["group"]].nunique(), 1)))
        with plt.rc_context({"axes.prop_cycle": cycle}):
            colors = group_colors(df, s["group"])
        return [{"name": str(g), "color": color,
                 "shape": SHAPES[i % len(SHAPES)] if s["shape"] == "varied" else s["shape"],
                 "fill": FILLS[i % len(FILLS)] if s["fill"] == "varied" else s["fill"],
                 "size": s["size"], "alpha": s["alpha"], **s["groups"].get(str(g), {})}
                for i, (g, color) in enumerate(colors.items())]

    def _names(self, s) -> pd.Series:
        """One name per row of the opened table; the line in the file when no column has names."""
        column = self._names_column(s)
        names = self.df[column] if column else pd.Series(self.lines, index=self.df.index, dtype="Int64")
        return names.astype(str).where(names.notna(), "")       # "" for a nameless sample

    def _by_group(self, df, s, values: list) -> dict[str, list]:
        """One value per row of df, as customize() wants them."""
        if not s["group"]:
            return {"": values}
        return {str(g): [values[i] for i in where] for g, where in df.groupby(s["group"]).indices.items()}

    def _written_names(self, df, rows, s) -> list:
        """One per row of df, None when it is not to be written."""
        every = s["names"] and (s["named"] or len(df) <= MAX_NAMES)
        chosen = set(s["named"])

        def written(name, row):
            asked = every and (not chosen or name in chosen)
            return name if name and s["points"].get(str(row), {}).get("label", asked) else None

        return [written(name, row) for name, row in zip(self._names(s).iloc[rows], rows)]

    def _point_names(self, df, rows, s) -> dict:
        names = self._written_names(df, rows, s)
        return self._by_group(df, s, names) if any(names) else {}

    def _point_styles(self, df, rows, s) -> dict:
        def style(row):
            own = s["points"].get(str(row), {})
            return {"marker" if k == "shape" else k: own[k] for k in GROUP_RULES if k in own}

        if not s["points"]:
            return {}
        return {g: {i: own for i, own in enumerate(styles) if own}
                for g, styles in self._by_group(df, s, [style(row) for row in rows]).items()}

    def _config(self, name, df, rows, s) -> PlotConfig:
        cfg = PlotConfig()
        if s["titles"].get(name):
            cfg.title.text = s["titles"][name]
        cfg.title.fontsize = s["title_size"]
        cfg.title.fontweight = "bold" if s["title_bold"] else "normal"
        cfg.font.family = s["font"]
        for axis in (cfg.x, cfg.y):
            axis.label_fontsize, axis.tick_fontsize = s["label_size"], s["tick_size"]
            if s["grid"] and s["look"] == "simple":
                axis.grid, axis.grid_alpha = True, 0.3
        cfg.marker_size, cfg.marker_alpha = s["size"], s["alpha"]
        if s["group"]:
            cfg.group_styles = {g["name"]: {"color": g["color"], "marker": g["shape"], "fill": g["fill"],
                                            "size": g["size"], "alpha": g["alpha"]}
                                for g in self.groups(s)}
        else:
            cfg.marker_shape = "o" if s["shape"] == "varied" else s["shape"]
            cfg.marker_fill = "full" if s["fill"] == "varied" else s["fill"]
            cfg.marker_color = s["color"]
        cfg.marker_edgecolor, cfg.marker_edgewidth = OUTLINES[s["outline"]], s["outline_width"]
        cfg.point_names, cfg.point_names_fontsize = self._point_names(df, rows, s), s["names_size"]
        cfg.point_styles = self._point_styles(df, rows, s)
        cfg.band_color = s["band_color"] if s["look"] == "band" else None
        cfg.legend.loc, cfg.legend.fontsize = s["legend_loc"], s["legend_size"]
        return cfg

    def _arguments(self, name, s) -> dict:
        kw = dict(DIAGRAMS[name][2])
        if name in ("Boîtes à moustaches", "Violons", "Histogrammes") and s["elements"]:
            kw["elements"] = s["elements"]
        if name == "Matrice de nuages" and len(s["elements"]) > 1:
            kw["elements"] = s["elements"][:6]
        if name == "ACP (biplot)":
            kw["transform"] = "clr" if s["clr"] else "none"
        if name == PROFILE:
            kw |= {"unit": self.dataset.level_unit, "only": self._core(s), "marks": s["marks"], "band": s["band_color"],
                   "elements": s["columns"], "colors": palette_colors(s["column_colors"], MAX_COLUMNS)}
        if name == LOG:
            kw |= {"unit": self.dataset.level_unit, "only": self._core(s), "points": s["log_points"],
                   "colors": palette_colors(s["log_colors"], MAX_COLUMNS) if s["log_colors"] else None,
                   **{k: s[k] for k in ("curves", "layers", "beds", "facies", "ages", "marks")},
                   **{k: s[f"log_{k}"] for k in ("key", "key_place", "window", "scale", "step", "band", "accent",
                                                 "facies_text", "picto_size", "language")},
                   "shown": s["log_columns"],
                   **{k: s[f"log_{of}"] / 2.54 for k, of in (("height", "height"), ("curve_width", "curve_width"),
                                                             ("log_width", "bed_width"), ("layer_width", "layer_width"),
                                                             ("facies_width", "facies_width"))},
                   "line_width": s["log_line"], "text": s["font_size"], "heading": s["label_size"], "key_size": s["legend_size"],
                   "tick_size": s["tick_size"], "names_size": s["names_size"],
                   "header": s["band_color"] if s["look"] == "band" else None}
        if name in INDICES:
            kw |= {"background": s["background"], "elements": s["metals"]}
            if INDICES[name] == "EF":
                kw["reference"] = s["reference"]
        if name == SEDIMENTS:
            kw["elements"] = s["metals"]
        if name == DRINKING:
            kw["guideline"] = s["guideline"]
        if name == COMPARISON:
            kw["names_col"] = self._names_column(s)
        if name == REE_OTHER:
            kw["standard"] = s["norm_ree"]
        if name == SPIDER_OTHER:
            kw["standard"] = s["norm_spider"]
        if name == "Sr-Nd":
            kw |= {"age": self._age(s), "initial": self.initial}
        if name.startswith("Isochrone"):
            kw |= {"by_group": s["iso_by_group"], "x_error": s["iso_x"], "y_error": s["iso_y"],
                   "initial": self.initial}
        if name == "Densité de points (2D)":
            kw |= {"x": s["density_x"], "y": s["density_y"]}
        return kw

    @contextmanager
    def _figure(self, name, settings):
        s = self._seen_by(name, self.usable(settings))
        df, _, rows = self.table(s)
        geochem.apply_publication_style()
        plt.rcParams["font.size"] = s["font_size"]
        kw = self._arguments(name, s)
        if name == LOG:
            kw["names"] = self._written_names(df, rows, s)
        fig = DIAGRAMS[name][0](df, group_col=s["group"], **kw)
        try:
            customize(fig, self._config(name, df, rows, s))
            yield fig, df, rows, s
        finally:
            plt.close(fig)

    def draw(self, name, settings, fmt="png", dpi=150) -> bytes:
        """One figure as a file. ValueError when the data do not allow it."""
        with self._figure(name, settings) as (fig, *_):
            out = io.BytesIO()
            fig.savefig(out, format=fmt, dpi=dpi, bbox_inches="tight")
        return out.getvalue()

    def show(self, name, settings, dpi=110) -> tuple[bytes, dict]:
        """
        The picture of the page, and where each sample is in it:
        points = [x, y, row of the opened table, panel, value on x, value on y], x and y as
        shares of the picture; panels = [name of x, name of y, elements along x of a spider].
        """
        with self._figure(name, settings) as (fig, df, rows, s):
            fig.draw_without_rendering()            # settles the layout, as savefig would
            box = fig.get_tightbbox().padded(plt.rcParams["savefig.pad_inches"])
            panels, points = self._places(fig, box, df, rows, s)
            # names are only written in figures that are not small multiples
            named = name == LOG or any(isinstance(c, PathCollection) and c.get_gid() is None
                        for ax in fig.axes for c in ax.collections)
            out = io.BytesIO()
            fig.savefig(out, format="png", dpi=dpi, bbox_inches=box)
        return out.getvalue(), {"panels": panels, "points": points, "named": named,
                                "ignored": getattr(fig, "_ignored", []), "unread": getattr(fig, "_unread", []), "not_ages": getattr(fig, "_not_ages", []), "hidden_ages": getattr(fig, "_hidden_ages", []), "own_colors": getattr(fig, "_own_colors", False),
                                "log": self._log(fig, box)}

    @staticmethod
    def _log(fig, box):
        """
        Where a click falls on the log: its columns [what they hold, left, right], the top and the bottom of
        its scale, as shares of the picture, and the levels there; ends = the first and the last level drawn;
        curves = what is drawn, as it would be typed.
        """
        if not hasattr(fig, "_zones"):
            return None
        page, scale = ({ax.get_label(): ax for ax in fig.axes}[name] for name in ("page", "scale"))

        def across(x):
            return round(float((page.transData.transform((x, 0))[0] / fig.dpi - box.x0) / box.width), 5)

        def down(y):
            return round(float(1 - (y / fig.dpi - box.y0) / box.height), 5)

        last, first = scale.get_ylim()
        return {"zones": [[kind, across(a), across(b)] for kind, a, b in fig._zones["columns"]],
                "top": down(scale.bbox.y1), "bottom": down(scale.bbox.y0),
                "limits": [float(first), float(last)], "ends": [float(v) for v in fig._zones["ends"]],
                "curves": fig._zones["curves"]}

    @staticmethod
    def _places(fig, box, df, rows, s):
        groups = ({str(g): i for g, i in df.groupby(s["group"]).indices.items()} if s["group"]
                  else {"": np.arange(len(df))})
        corners = [ax.get_position().p0 for ax in fig.axes]
        panels, points = [], []

        def written(ax, side):
            """The name of an axis: its own, or the one at the edge of its row or column."""
            at = int(side == "y")
            here = corners[fig.axes.index(ax)][at]
            near = [a for a, corner in zip(fig.axes, corners) if abs(corner[at] - here) < 1e-3]
            return next((plain_label(t) for a in (ax, *near) if (t := getattr(a, f"get_{side}label")())), "")

        def add(ax, places, who):
            pixels = ax.transData.transform(places)
            shares = (pixels / fig.dpi - (box.x0, box.y0)) / (box.width, box.height)
            points.extend([round(float(x), 5), round(1 - float(y), 5), int(rows[i]), len(panels),
                           float(f"{u:.7g}"), float(f"{v:.7g}")]
                          for (x, y), pixel, i, (u, v) in zip(shares, pixels, who, places)
                          if ax.bbox.contains(*pixel))

        for ax in fig.axes:
            ticks = None
            for dots in ax.collections:
                if not isinstance(dots, PathCollection) or dots.get_gid() in ("reference", "point"):
                    continue
                label, places = str(dots.get_label()), all_offsets(dots)
                if label == "_samples":              # a group alone, without a legend
                    label = dots.get_gid().removeprefix("group:")
                who = groups.get("" if label.startswith("_") else label, ())
                if len(who) == len(places):         # else rows were left out: who is who is lost
                    add(ax, places, who)
            for line in ax.lines:                   # the curves of a group, one after the other
                gid = line.get_gid() or ""
                if not gid.startswith("group:"):
                    continue
                places = line.get_xydata()
                ends = np.isnan(places[:, 0])
                who = groups.get(gid.removeprefix("group:") if s["group"] else "", ())
                if ends.sum() == len(who):
                    add(ax, places[~ends], np.repeat(who, (~ends).sum() // max(len(who), 1)))
                    ticks = [plain_label(t.get_text()) for t in ax.get_xticklabels()]
            panels.append([written(ax, "x"), written(ax, "y"), *([ticks] if ticks else [])]
                          if ax.axison else None)
        return panels, points

    def archive(self, settings, progress=lambda done, total: None) -> bytes:
        """ZIP of every figure the data allow, in the chosen formats."""
        s = self.usable(settings)
        names = [n for n in DIAGRAMS if self.why_not(n, s) is None]
        failed, out = [], io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for i, name in enumerate(names, 1):
                folder = file_name(DIAGRAMS[name][1])
                for fmt in s["formats"]:
                    try:
                        z.writestr(f"{folder}/{file_name(name)}.{fmt}",
                                   self.draw(name, s, fmt, s["dpi"]))
                    except Exception as e:
                        failed.append(f"{name} ({fmt}) : {e}")
                progress(i, len(names))
            if self._materials(s).notna().any():
                z.writestr("materiaux_de_reference.csv", "\ufeff" + "\n".join(map(";".join, self.accuracy(s))))
            if removed := self._removed(s):
                names, where = self._names(s), "colonne" if self.dataset.across else "ligne"
                z.writestr("analyses_retirees.txt", "\n".join(
                    f"{names[r]} ({where} {self.lines[r]})" if self.lines[r] else names[r]
                    for r in removed))
            if self.changes:
                z.writestr("lecture_corrigee.txt", "\n".join(
                    f"« {raw} » : " + ("pas lue" if name is None else f"lue comme {name}"
                                       + (f", en {unit}" if unit in UNITS else ""))
                    for raw, (name, unit) in self.changes.items()))
            if failed:
                z.writestr("figures_manquantes.txt", "\n".join(failed))
        return out.getvalue()


def symbols() -> bytes:
    """Picture of every shape with every fill."""
    geochem.apply_publication_style()
    fig = symbol_chart(names={code: label.split(" ", 1)[1] for label, code in SHAPE_LABELS.items()},
                       fill_names={code: label.split(" ", 1)[1].replace(" ", "\n")
                                   for label, code in FILL_LABELS.items()})
    out = io.BytesIO()
    fig.savefig(out, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    return out.getvalue()


def rocks() -> bytes:
    """Picture of the pattern of each rock, one under the other, in the order of OPTIONS: 40 by 24 each."""
    fig = plt.figure(figsize=(0.4, 0.24 * len(ROCKS)))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, 0.4), ylim=(0, 0.24 * len(ROCKS)))
    ax.axis("off")
    for i, name in enumerate(reversed(ROCKS)):
        draw_bed(ax, 0.01, 0.24 * i + 0.01, 0.39, 0.24 * i + 0.23, name)
    out = io.BytesIO()
    with plt.rc_context({"savefig.bbox": None}):
        fig.savefig(out, format="png", dpi=300)
    plt.close(fig)
    return out.getvalue()


def _name_choices() -> list:
    """[[family, [[label, canonical name], …]], …] : what a column can be read as."""
    labels = {"Sample": "Nom de l'échantillon", "Rock_type": "Lithologie", "Age": "Âge (Ma)", "LOI": "Perte au feu",
              "pH": "pH", "HCO3": "Bicarbonate (HCO₃⁻)", "CO3": "Carbonate (CO₃²⁻)", "SO4": "Sulfate (SO₄²⁻)", "NO3": "Nitrate (NO₃⁻)", "NO2": "Nitrite (NO₂⁻)", "NH4": "Ammonium (NH₄⁺)", "EC": "Conductivité", "TDS": "Solides dissous (TDS)", "Depth": "Profondeur", "Height": "Côte (hauteur dans la coupe)",
              "FeOT": "FeO total", "Fe2O3T": "Fe2O3 total", "eNd": "εNd", "eSr": "εSr"}
    families = {"Échantillon": METADATA, "Majeurs": MAJOR_OXIDES, "Terres rares": REE, "Traces": TRACES,
                "Rapports isotopiques": ISOTOPES}
    return [[family, [[labels.get(name, name), name] for name in (ALIASES if family != "Traces" else sorted(names))
                      if name in names]] for family, names in families.items()]


def _standard_choices(usable) -> list:
    """[family, [[key, label, where it comes from], …]], …"""
    families = {}
    for key in usable:
        s = STANDARDS[key]
        families.setdefault(s.family, []).append([key, f"{s.label}, {s.reference}", s.source])
    return [[family, sets] for family, sets in families.items()]


OPTIONS = {
    "standards": {"norm_ree": _standard_choices(REE_STANDARDS), "norm_spider": _standard_choices(SPIDER_STANDARDS)},
    "guidelines": [[key, g.label, g.source] for key, g in GUIDELINES.items()],
    "backgrounds": [[key, b.label, b.source] for key, b in BACKGROUNDS.items()],
    "names": _name_choices(), "units": list(UNITS),
    "palettes": [[label, name, [matplotlib.colors.to_hex(c) for c in palette_colors(name, 6)]]
                 for name, label in PALETTE_LABELS.items()],
    "shapes": [[label, code] for label, code in SHAPE_LABELS.items()],
    "fills": [[label, code] for label, code in FILL_LABELS.items()],
    "facies": library(), "ages": chart(), "outlines": list(OUTLINES), "formats": EXPORT_FORMATS,
}
