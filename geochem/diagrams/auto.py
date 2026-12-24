"""
Auto-plot engine: detects available data and generates all relevant diagrams.
"""
from __future__ import annotations
from pathlib import Path
import matplotlib.pyplot as plt

from ..recognizer import RecognizedDataset
from ..style import apply_publication_style, save_figure
from . import (
    harker, tas, afm, k2o_sio2, anorthite_alkali, shand,
    ree_pattern, la_yb_yb, eu_anomaly,
    spider_pm, spider_morb,
    nb_y_zr_y, zr_ti, th_yb_nb_yb, la_yb_nb_yb, cr_ni, zr_nb,
    sr_nd, pb_pb, rb_sr_isochron, sm_nd_isochron,
    sr_y, la_yb, fertility_crossplot, zircon_fertility, zircon_redox,
    apatite_source, apatite_deposit, apatite_porphyry, apatite_halogens,
    boxplot, violin, histogram, correlation_heatmap,
    scatter_matrix, pca_biplot, dendrogram, density_scatter,
    measured_vs_recommended, depth_profile, strat_log,
    enrichment_factor, geoaccumulation, contamination, sediment_quality, piper, schoeller, gibbs, ionic_balance, drinking_water,
)


def auto_plot_all(dataset: RecognizedDataset,
                  output_dir: str | Path = "figures",
                  group_col: str = None,
                  formats: tuple = ("pdf", "png"),
                  publication_style: bool = True,
                  age: float | str | None = None) -> list[Path]:
    """
    Auto-detect available geochemical data and generate all relevant diagrams.

    Parameters
    ----------
    dataset      : RecognizedDataset from geochem.load()
    output_dir   : folder for saved figures
    group_col    : column to color-code groups, as named in the spreadsheet or
                   canonical ("Rock_type"). ValueError if there is no such column.
    formats      : output file formats
    publication_style : apply publication-ready matplotlib settings
    age          : draw initial Sr and Nd ratios, at this age in Ma or at the age of
                   each sample ("Age"). By default the ratios as given.

    Returns list of saved file paths.
    """
    grp = dataset.resolve_group(group_col)
    df = dataset.canonical_df(keep=[grp])
    if publication_style:
        apply_publication_style()

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    saved = []

    def _try(name: str, fn, **kw):
        try:
            fig = fn(df, group_col=grp, **kw)
            path = out / name
            save_figure(fig, str(path), formats=formats)
            plt.close(fig)
            saved.append(path)
            print(f"[OK]  {name}")
        except ValueError as e:
            print(f"[SKIP] {name}: {e}")
        except Exception as e:
            print(f"[ERR]  {name}: {e}")

    print("\n=== Auto-generating geochemical diagrams ===\n")

    # ── Major elements
    _try("harker",          harker)
    _try("tas",             tas)
    _try("afm",             afm)
    _try("k2o_sio2",        k2o_sio2)
    _try("shand_index",     shand)
    _try("mali_frost",      anorthite_alkali)

    # ── REE
    _try("ree_chondrite_mcdonough", ree_pattern,
         normalization="mcdonough1995")
    _try("ree_chondrite_boynton",   ree_pattern,
         normalization="boynton1984")
    _try("la_yb_vs_yb",     la_yb_yb)
    _try("eu_anomaly",      eu_anomaly)

    # ── Spider diagrams
    _try("spider_primitive_mantle", spider_pm)
    _try("spider_nmorb",            spider_morb)

    # ── Trace element discrimination
    _try("nb_y_zr_y",       nb_y_zr_y)
    _try("zr_ti",           zr_ti)
    _try("th_yb_nb_yb",     th_yb_nb_yb)
    _try("la_yb_nb_yb",     la_yb_nb_yb)
    _try("cr_ni",           cr_ni)
    _try("zr_nb",           zr_nb)

    # ── Isotopes
    _try("sr_nd_isotopes",  sr_nd, age=age, initial=dataset.initial)
    _try("pb_pb_isotopes",  pb_pb)
    _try("rb_sr_isochron",  rb_sr_isochron, initial=dataset.initial)
    _try("sm_nd_isochron",  sm_nd_isochron, initial=dataset.initial)

    # ── Fertility
    _try("fertility_sr_y",        sr_y)
    _try("fertility_la_yb",       la_yb)
    _try("fertility_crossplot",   fertility_crossplot)
    _try("fertility_zircon",      zircon_fertility)
    _try("zircon_redox",          zircon_redox)

    # ── Apatite
    _try("apatite_source",        apatite_source)
    _try("apatite_deposit",       apatite_deposit)
    _try("apatite_porphyry",      apatite_porphyry)
    _try("apatite_halogens",      apatite_halogens)

    # ── Along a core or a section
    _try("depth_profile",         depth_profile, unit=dataset.level_unit)
    _try("strat_log",             strat_log, unit=dataset.level_unit)

    # ── Environment: soils and sediments, waters
    _try("env_enrichment_factor", enrichment_factor)
    _try("env_geoaccumulation",   geoaccumulation)
    _try("env_contamination",     contamination)
    _try("env_sediment_quality",  sediment_quality)
    _try("water_piper",           piper)
    _try("water_schoeller",       schoeller)
    _try("water_gibbs",           gibbs)
    _try("water_ionic_balance",   ionic_balance)
    _try("water_drinking",        drinking_water)

    # ── Statistics
    _try("stat_boxplot",        boxplot)
    _try("stat_violin",         violin)
    _try("stat_histogram",      histogram)
    _try("stat_correlation",    correlation_heatmap)
    _try("stat_scatter_matrix", scatter_matrix)
    _try("stat_pca_biplot",     pca_biplot)
    _try("stat_dendrogram",     dendrogram)
    _try("stat_density_scatter", density_scatter)

    # ── Quality of the measurements
    _try("reference_materials", measured_vs_recommended)

    print(f"\n{len(saved)} figure(s) saved to '{out.resolve()}'\n")
    return saved
