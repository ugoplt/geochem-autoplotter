"""
Python side of the site: one table, its diagrams and its figures.

web/worker.js runs it in the browser (Pyodide) and only passes JSON and bytes.
"""
import io
import re
import sys
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

import geochem
from geochem.catalog import (
    CROWDED, DIAGRAMS, EXPORT_FORMATS, FILL_LABELS, MAX_NAMES, OUTLINES, PALETTE_LABELS,
    SHAPE_LABELS, file_name, group_columns,
)
from geochem.customize import PlotConfig, customize
from geochem.diagrams.fertility import _is_zircon
from geochem.diagrams.major import HARKER_Y_COLS, total_feo
from geochem.diagrams.normalization import (
    NMORB_SUN1989, PRIMITIVE_MANTLE_SUN1989, REE_ORDER, SPIDER_ORDER_PM,
)
from geochem.diagrams.stats import (
    _auto_xy, _chemistry_cols, _numeric_cols, _pick_elements, group_colors,
)
from geochem.diagrams.zircon import delta_fmq, ti_in_zircon
from geochem.initial import BABI, EARTH_AGE, ND, SR, initial_ratios, missing_for_age
from geochem.isochron import SYSTEMS, isochron_data, usable_points
from geochem.markers import symbol_chart
from geochem.recognizer import TITLES
from geochem.style import palette_colors

SHAPES, FILLS = list(SHAPE_LABELS.values()), list(FILL_LABELS.values())
FONTS = ["sans-serif", "serif"]          # the only ones a browser has for matplotlib
LEGEND_PLACES = ["best", "upper right", "upper left", "lower right", "lower left"]
COLOR = re.compile("#[0-9a-fA-F]{6}")

# Published tables, credited in examples/published/README.md
EXAMPLES = {"grand_canyon": "grand_canyon.csv", "arizona": "arizona_granites.csv",
            "oman": "oman_ophiolite.csv", "arizona_micas": "arizona_micas.csv"}

# Opened first when the data allow it
FIRST = ["TAS", "Zircon : oxydation et température"]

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


GROUP_RULES = {
    "color": lambda v: isinstance(v, str) and bool(COLOR.fullmatch(v)),
    "shape": _one_of(*SHAPES), "fill": _one_of(*FILLS),
    "size": _within(5, 200), "alpha": _within(0.1, 1),
}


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
        "density_x": _one_of(None, *numeric), "density_y": _one_of(None, *numeric),
        "dpi": _within(72, 600),
        "impossible": _flag, "totals": _flag, "total_min": _within(80, 120),
        "total_max": _within(80, 120), "outliers": _one_of(None, "mad", "iqr"),
        "threshold": _within(1.5, 6), "per_group": _flag, "drop": _flag,
    }


def default_settings(df, group=None) -> dict:
    crowded = len(df) > CROWDED
    return {
        "group": group, "palette": "Okabe-Ito", "shape": "varied", "fill": "full",
        "color": "#0072B2", "size": 25 if crowded else 50, "alpha": 0.75 if crowded else 1.0,
        "outline": "Noir", "outline_width": 0.8, "groups": {},
        "names": False, "names_col": None, "named": [], "names_size": 7,
        "titles": {}, "title_size": 12, "title_bold": True, "font": "sans-serif",
        "font_size": 10, "label_size": 11, "tick_size": 9, "grid": False,
        "legend_loc": "best", "legend_size": 9,
        "elements": [], "clr": False, "age": None, "age_column": False,
        "iso_by_group": False, "iso_x": 1.0, "iso_y": 0.003, "density_x": None, "density_y": None,
        "formats": ["pdf", "png"], "dpi": 300,
        "impossible": False, "totals": False, "total_min": 95, "total_max": 105,
        "outliers": None, "threshold": 3.5, "per_group": False, "drop": False,
    }


def clean_settings(given, defaults: dict, df) -> dict:
    """The usable part of `given` (a page or a file sent it), over the defaults."""
    given = given if isinstance(given, dict) else {}
    kept = dict(defaults)
    kept |= {k: given[k] for k, usable in _rules(df).items() if k in given and usable(given[k])}
    for key, known in (("elements", _chemistry_cols(df)), ("formats", EXPORT_FORMATS)):
        if isinstance(given.get(key), list):
            kept[key] = [v for v in known if v in given[key]]
    if isinstance(titles := given.get("titles"), dict):
        kept["titles"] = {k: v for k, v in titles.items() if k in DIAGRAMS and _text(v) and v}
    if isinstance(groups := given.get("groups"), dict):
        styles = {str(g): {k: s[k] for k, usable in GROUP_RULES.items() if k in s and usable(s[k])}
                  for g, s in groups.items() if isinstance(s, dict)}
        kept["groups"] = {g: s for g, s in styles.items() if s}
    return kept


def name_columns(df) -> list:
    text = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    return sorted(text, key=lambda c: c != "Sample")


# ── One open table ──────────────────────────────────────────────────────────────

class Studio:
    def __init__(self, dataset, df, group=None):
        self.dataset, self.df = dataset, df
        self.initial = dataset.initial           # isotope columns already at the age of the rocks
        self.source = None                       # (name, bytes) of a file, to read another sheet
        found = group_columns(df)
        self.settings = default_settings(
            df, next((g for g in (group, "Rock_type", "Group", TITLES) if g in found), None))
        self._cleaned = lru_cache(maxsize=4)(self._clean)

    @classmethod
    def example(cls, name):
        if name == "zircons":
            from examples import zircon_alaska
            grains = zircon_alaska.load_grains()
            return cls(grains, zircon_alaska.load_zircons(grains), "Période")
        rocks = geochem.load(ROOT / "examples" / "published" / EXAMPLES[name])
        if name == "arizona_micas":                  # five rocks, each with its own age
            studio = cls(rocks, rocks.canonical_df(keep=["Mineral"]), "Sample")
            studio.settings["iso_by_group"] = True
            return studio
        return cls(rocks, rocks.canonical_df(keep=rocks.unknown))

    @classmethod
    def read(cls, name: str, data: bytes, sheet: str | None = None):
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
        if all(c.group in ("metadata", "unknown") for c in dataset.columns):
            raise ValueError("Aucune colonne reconnue : il faut une ligne d'en-têtes avec le nom "
                             "des oxydes ou des éléments (SiO2, La, Sr…).")
        studio = cls(dataset, dataset.canonical_df(keep=dataset.unknown))
        studio.source = name, data
        return studio

    def on_sheet(self, sheet: str):
        """The same workbook, open on another sheet."""
        studio = Studio.read(*self.source, sheet)
        if studio.describe()["first"] is None:
            raise ValueError(f"Feuille « {sheet} » : aucun diagramme n'est possible")
        return studio

    def describe(self, settings=None) -> dict:
        """What the page shows around the figure, as plain JSON."""
        settings = self.usable(settings)
        df, report = self.table(settings)
        diagrams = [{"name": name, "family": family, "why": self.why_not(name, settings)}
                    for name, (_, family, _) in DIAGRAMS.items()]
        possible = [d["name"] for d in diagrams if d["why"] is None]
        return {
            "rows": len(self.df),
            "columns": [{"raw": str(c.raw_name), "name": c.canonical, "unit": c.unit or ""}
                        for c in self.dataset.columns],
            "notes": list(self.dataset.notes),
            "sheet": self.dataset.sheet,
            "sheets": self.dataset.sheets,
            "diagrams": diagrams,
            "first": next((n for n in [*FIRST, *possible] if n in possible), None),
            "group_options": [str(c) for c in group_columns(self.df)],
            "groups": self.groups(settings),
            "elements": [c for c in _chemistry_cols(df) if df[c].notna().any()],
            "numeric": _numeric_cols(df),
            "names_cols": name_columns(self.df),
            "samples": [n for n in self._names(self.df, settings).unique() if n],
            "max_names": MAX_NAMES,
            "cleaning": report,
            "initial": self._initial(df, settings),
            "errors_given": {name: bool(usable_points(self._points(name, df, settings))["given"].all())
                             for name in possible if name.startswith("Isochrone")},
            "settings": settings,
        }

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

    def table(self, settings) -> tuple[pd.DataFrame, dict | None]:
        s = settings
        if not (s["impossible"] or s["totals"] or s["outliers"]):
            return self.df, None
        return self._cleaned(s["impossible"], s["totals"], s["total_min"], s["total_max"],
                             s["outliers"], s["threshold"],
                             s["group"] if s["per_group"] else None, s["drop"])

    def _clean(self, impossible, totals, low, high, outliers, threshold, by, drop):
        df, report = geochem.quality.clean(
            self.df, remove_impossible=impossible, check_totals=totals, total_range=(low, high),
            outlier_method=outliers, outlier_threshold=threshold, outlier_by=by,
            action="drop" if drop else "nan")
        names = self._names(self.df, self.settings)
        reasons = {"impossible value": "valeur impossible", "MAD outlier": "très écartée (MAD)",
                   "IQR outlier": "très écartée (IQR)"}
        flags = [[names[f["row"]], "Total" if f["column"] == "Σmajors" else str(f["column"]), str(f["value"]),
                  reasons.get(f["reason"], f"total des oxydes hors de {low} à {high} %")]
                 for f in report.flags]
        return df, {"rows": int(report.n_rows_dropped), "cells": int(report.n_cells_nulled),
                    "flags": flags}

    # ── What the data allow ──

    def why_not(self, name, settings) -> str | None:
        """Why this diagram cannot be drawn, in French, or None. Must agree with draw()."""
        df = self.table(settings)[0]

        def missing(*cols):
            cols = [c for c in cols if c not in df.columns]
            return "Il manque " + ", ".join(cols) if cols else None

        family = DIAGRAMS[name][1]
        if name == "Harker (oxydes vs SiO₂)":
            others = any(c in df.columns for c in HARKER_Y_COLS) or total_feo(df) is not None
            return missing("SiO2") or (None if others else "Il manque un oxyde en plus de SiO2")
        if name == "AFM":
            gone = [c for c in ("Na2O", "K2O", "MgO") if c not in df.columns]
            gone += ["fer total"] if total_feo(df) is None else []
            return "Il manque " + ", ".join(gone) if gone else None
        if name.startswith("Spectre"):
            enough = sum(c in df.columns for c in REE_ORDER) >= 3
            return None if enough else "Il faut au moins 3 terres rares"
        if name.startswith("Spider"):
            norm = NMORB_SUN1989 if "MORB" in name else PRIMITIVE_MANTLE_SUN1989
            found = sum(c in df.columns and c in norm for c in SPIDER_ORDER_PM)
            return None if found >= 3 else "Il faut au moins 3 éléments traces"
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
        if family in ("Traces", "Fertilité"):
            return missing(*NEEDS[name]) or ("Réservé aux roches totales" if _is_zircon(df) else None)
        if family == "Statistiques":
            return self._why_no_statistics(name, df, settings)
        return missing(*NEEDS[name])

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

    def _names(self, df, s):
        column = s["names_col"] or next(iter(name_columns(df)), None)
        names = df[column] if column else df.index.to_series()
        return names.astype(str).where(names.notna(), "")       # "" for a nameless sample

    def _point_names(self, df, s) -> dict:
        if not s["names"] or (not s["named"] and len(df) > MAX_NAMES):
            return {}
        names, chosen = self._names(df, s), set(s["named"])

        def written(rows):
            return [n if n and (not chosen or n in chosen) else None for n in names[rows]]

        if not s["group"]:
            return {"": written(df.index)}
        return {str(g): written(i) for g, i in df.groupby(s["group"]).groups.items()}

    def _config(self, name, df, s) -> PlotConfig:
        cfg = PlotConfig()
        if s["titles"].get(name):
            cfg.title.text = s["titles"][name]
        cfg.title.fontsize = s["title_size"]
        cfg.title.fontweight = "bold" if s["title_bold"] else "normal"
        cfg.font.family = s["font"]
        for axis in (cfg.x, cfg.y):
            axis.label_fontsize, axis.tick_fontsize = s["label_size"], s["tick_size"]
            if s["grid"]:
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
        cfg.point_names, cfg.point_names_fontsize = self._point_names(df, s), s["names_size"]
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
        if name == "Sr-Nd":
            kw |= {"age": self._age(s), "initial": self.initial}
        if name.startswith("Isochrone"):
            kw |= {"by_group": s["iso_by_group"], "x_error": s["iso_x"], "y_error": s["iso_y"],
                   "initial": self.initial}
        if name == "Densité de points (2D)":
            kw |= {"x": s["density_x"], "y": s["density_y"]}
        return kw

    def draw(self, name, settings, fmt="png", dpi=150) -> bytes:
        """One figure as a file. ValueError when the data do not allow it."""
        s = self.usable(settings)
        df = self.table(s)[0]
        geochem.apply_publication_style()
        plt.rcParams["font.size"] = s["font_size"]
        fig = DIAGRAMS[name][0](df, group_col=s["group"], **self._arguments(name, s))
        try:
            customize(fig, self._config(name, df, s))
            out = io.BytesIO()
            fig.savefig(out, format=fmt, dpi=dpi, bbox_inches="tight")
        finally:
            plt.close(fig)
        return out.getvalue()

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


OPTIONS = {
    "palettes": [[label, name, [matplotlib.colors.to_hex(c) for c in palette_colors(name, 6)]]
                 for name, label in PALETTE_LABELS.items()],
    "shapes": [[label, code] for label, code in SHAPE_LABELS.items()],
    "fills": [[label, code] for label, code in FILL_LABELS.items()],
    "outlines": list(OUTLINES), "formats": EXPORT_FORMATS,
}
