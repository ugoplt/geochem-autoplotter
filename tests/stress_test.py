"""
Robustness stress-test.

Generates many varied spreadsheets (messy headers, dirty cells, edge cases,
different formats) and runs each through the FULL pipeline:
    load → recognize → every diagram

Reports every failure with a category so we can see what's robust and what bugs.
Scenarios run in parallel, one process per core.

Run:
    python tests/stress_test.py            # everything
    python tests/stress_test.py --jobs 2
"""
from __future__ import annotations
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # one process per core already

import argparse, io, sys, tempfile, warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import geochem
from geochem import recognizer
from geochem.customize import customize
from geochem.diagrams import (
    harker, tas, afm, k2o_sio2, anorthite_alkali, shand,
    ree_pattern, ree_normalized, la_yb_yb, eu_anomaly, spider_pm, spider_morb, spider_normalized,
    nb_y_zr_y, zr_ti, th_yb_nb_yb, la_yb_nb_yb, cr_ni, zr_nb, sr_nd, pb_pb,
    rb_sr_isochron, sm_nd_isochron,
    sr_y, la_yb, fertility_crossplot, zircon_fertility, zircon_redox,
    apatite_source, apatite_deposit, apatite_porphyry, apatite_halogens,
    boxplot, violin, histogram, correlation_heatmap,
    scatter_matrix, pca_biplot, dendrogram, density_scatter,
    measured_vs_recommended, depth_profile, strat_log,
    enrichment_factor, geoaccumulation, contamination, sediment_quality, piper, schoeller, gibbs, ionic_balance, drinking_water,
)

ALL_DIAGRAMS = {
    "harker": (harker, {}), "tas": (tas, {}), "afm": (afm, {}),
    "k2o_sio2": (k2o_sio2, {}), "shand": (shand, {}), "mali": (anorthite_alkali, {}),
    "ree_mcd": (ree_pattern, {"normalization": "mcdonough1995"}),
    "ree_boy": (ree_pattern, {"normalization": "boynton1984"}),
    "ree_other": (ree_normalized, {}), "spider_other": (spider_normalized, {}),
    "la_yb_yb": (la_yb_yb, {}), "eu_anom": (eu_anomaly, {}),
    "spider_pm": (spider_pm, {}), "spider_morb": (spider_morb, {}),
    "nb_y_zr_y": (nb_y_zr_y, {}), "zr_ti": (zr_ti, {}),
    "th_yb_nb_yb": (th_yb_nb_yb, {}), "la_yb_nb_yb": (la_yb_nb_yb, {}),
    "cr_ni": (cr_ni, {}), "zr_nb": (zr_nb, {}),
    "sr_nd": (sr_nd, {}), "pb_pb": (pb_pb, {}),
    "rb_sr_isochron": (rb_sr_isochron, {}), "sm_nd_isochron": (sm_nd_isochron, {}),
    "fert_sr_y": (sr_y, {}), "fert_la_yb": (la_yb, {}),
    "fert_crossplot": (fertility_crossplot, {}), "fert_zircon": (zircon_fertility, {}),
    "redox_zircon": (zircon_redox, {}),
    "apatite_source": (apatite_source, {}), "apatite_deposit": (apatite_deposit, {}),
    "apatite_porphyry": (apatite_porphyry, {}), "apatite_halogens": (apatite_halogens, {}),
    "boxplot": (boxplot, {}), "violin": (violin, {}), "histogram": (histogram, {}),
    "correlation": (correlation_heatmap, {}), "scatter_matrix": (scatter_matrix, {}),
    "pca": (pca_biplot, {}), "dendrogram": (dendrogram, {}),
    "density_scatter": (density_scatter, {}),
    "reference_materials": (measured_vs_recommended, {}),
    "depth_profile": (depth_profile, {"marks": "3-5 : F"}),
    "strat_log": (strat_log, {"marks": "3-5 : F\nPb | 4 : I\nPb | 5 - 3 : II", "beds": "0-4 : sand, shells\n4-9 : clay, roots",
                              "layers": "Unit\n0-9 : U1", "curves": "Pb #C4302B + Zn tirets : 20\nSr/Y [0 - 50]\nLa log",
                              "key": "shells : Unio #1F6FB2", "shown": ["era", "epoch", "environment", "beds", "pictos"], "ages": "1 - 3 : Turonian\n3 - 3.05 : Albian\n4 - 6 : mine", "facies": "1 - 3 : prodelta, burrows\n3 - 3.1 : St\n3.1 - 6 : mine", "key_place": "right", "window": "1 - 8", "header": "#FBBA95"}),
    "enrichment": (enrichment_factor, {}), "geoaccumulation": (geoaccumulation, {}), "contamination": (contamination, {}),
    "sediment_quality": (sediment_quality, {}),
    "piper": (piper, {}), "schoeller": (schoeller, {}), "gibbs": (gibbs, {}), "ionic_balance": (ionic_balance, {}), "drinking_water": (drinking_water, {}),
}

# Expected-failure: ValueError("...required") means "not enough data" — that's OK.
def _is_expected_skip(exc: Exception) -> bool:
    m = str(exc).lower()
    return isinstance(exc, ValueError) and any(k in m for k in (
        "whole-rock diagram", "required", "need at least", "not enough", "missing",
        "no numeric", "complete samples",
    ))


# ─────────────────────────────────────────────────────────────────────────────
# Dataset generators — each returns (name, csv_bytes_or_df, kwargs)
# ─────────────────────────────────────────────────────────────────────────────

def _base_frame(n=8, seed=0):
    rng = np.random.default_rng(seed)
    sio2 = np.linspace(48, 75, n)
    base_types = ["Basalt", "Andesite", "Dacite", "Rhyolite"]
    rock = [base_types[min(int(i / max(n, 1) * 4), 3)] for i in range(n)]
    return pd.DataFrame({
        "SiO2": sio2,
        "TiO2": np.clip(2.0 - 0.02*sio2 + rng.normal(0,0.05,n), 0.1, None),
        "Al2O3": 14 + rng.normal(0,0.5,n),
        "Fe2O3": np.clip(12 - 0.13*sio2, 1, None),
        "MnO": 0.15 - 0.001*sio2,
        "MgO": np.clip(9 - 0.11*sio2, 0.2, None),
        "CaO": np.clip(11 - 0.12*sio2, 1, None),
        "Na2O": 2.5 + 0.02*sio2,
        "K2O": np.clip(0.02*sio2 - 0.2, 0.3, None),
        "P2O5": 0.2 - 0.002*sio2,
        "Rb": 10 + sio2, "Sr": 400 - 3*sio2, "Ba": 100 + 8*sio2,
        "Nb": 5 + 0.4*sio2, "Zr": 80 + 3*sio2, "Y": 30 - 0.2*sio2,
        "La": 5 + 0.5*sio2, "Ce": 12 + 1.1*sio2, "Nd": 8 + 0.4*sio2,
        "Sm": 3 + 0.05*sio2, "Eu": 1.5 - 0.01*sio2, "Gd": 4 + 0.02*sio2,
        "Yb": 3 - 0.02*sio2, "Lu": 0.45 - 0.003*sio2,
        "Th": 1 + 0.15*sio2, "Ni": np.clip(120 - 1.5*sio2, 2, None),
        "Cr": np.clip(250 - 3*sio2, 4, None),
        "Rock_type": rock,
    })


def gen_datasets():
    ds = []

    # 1. Clean canonical
    ds.append(("01_clean_canonical", _base_frame(), {"group": "Rock_type"}))

    # 2. Messy headers (units, parens, mixed case, French)
    df = _base_frame()
    df = df.rename(columns={
        "SiO2": "SiO2 (wt.%)", "TiO2": "TiO2_wt%", "Al2O3": "Al2O3 [%]",
        "Fe2O3": "Fe2O3T", "MgO": "MgO  ", "Na2O": "Na2O (wt%)",
        "Rb": "Rb_ppm", "Sr": "Sr (ppm)", "Ni": "Nickel", "Cr": "Chrome",
        "Rock_type": "Lithologie",
    })
    ds.append(("02_messy_headers", df, {"group": "Lithologie"}))

    # 3. Element names spelled out
    df = _base_frame().rename(columns={
        "Nb": "Niobium", "Zr": "Zirconium", "La": "Lanthanum",
        "Ce": "Cerium", "Th": "Thorium",
    })
    ds.append(("03_spelled_out", df, {"group": "Rock_type"}))

    # 4. Only majors (no traces/REE)
    df = _base_frame()[["SiO2","TiO2","Al2O3","Fe2O3","MnO","MgO","CaO","Na2O","K2O","P2O5","Rock_type"]]
    ds.append(("04_only_majors", df, {"group": "Rock_type"}))

    # 5. Only REE
    df = _base_frame()[["La","Ce","Nd","Sm","Eu","Gd","Yb","Lu","Rock_type"]]
    ds.append(("05_only_ree", df, {"group": "Rock_type"}))

    # 6. Only traces, no SiO2
    df = _base_frame()[["Rb","Sr","Ba","Nb","Zr","Y","Th","Ni","Cr","Rock_type"]]
    ds.append(("06_only_traces", df, {"group": "Rock_type"}))

    # 7. Single sample (1 row)
    ds.append(("07_single_row", _base_frame(n=1), {"group": "Rock_type"}))

    # 8. No grouping column at all
    df = _base_frame().drop(columns=["Rock_type"])
    ds.append(("08_no_group", df, {"group": None}))

    # 9. NaN / missing cells scattered
    df = _base_frame().copy()
    rng = np.random.default_rng(3)
    for col in ["SiO2","La","Nb","Yb","K2O"]:
        idx = rng.choice(df.index, 2, replace=False)
        df.loc[idx, col] = np.nan
    ds.append(("09_scattered_nan", df, {"group": "Rock_type"}))

    # 10. Below-detection-limit markers ("<0.01", "b.d.l.", "n.d.")
    df = _base_frame().astype(object)
    df.loc[0, "Nb"] = "<0.5"
    df.loc[1, "Th"] = "b.d.l."
    df.loc[2, "Lu"] = "n.d."
    df.loc[3, "La"] = "<1"
    df.loc[4, "Yb"] = "-"
    ds.append(("10_detection_limits", df, {"group": "Rock_type"}))

    # 11. Decimal comma (European) via CSV bytes
    df = _base_frame()
    csv = df.to_csv(index=False).replace(".", ",")  # crude: commas as decimals
    # but this also breaks the comma separator → use semicolon sep
    csv = df.to_csv(index=False, sep=";", decimal=",")
    ds.append(("11_decimal_comma_semicolon", csv.encode(), {"group": "Rock_type", "sep": ";", "decimal": ","}))

    # 12. Zeros and negatives (log-scale hazard)
    df = _base_frame().copy()
    df.loc[0, "Nb"] = 0.0
    df.loc[1, "La"] = 0.0
    df.loc[2, "Yb"] = -0.5  # impossible but let's see
    ds.append(("12_zeros_negatives", df, {"group": "Rock_type"}))

    # 13. Duplicate canonical mapping (two cols → SiO2)
    df = _base_frame()
    df["SiO2 wt%"] = df["SiO2"]  # second column mapping to SiO2
    ds.append(("13_duplicate_mapping", df, {"group": "Rock_type"}))

    # 14. Extra unrecognized columns
    df = _base_frame()
    df["Analyst"] = "JD"
    df["Comment"] = "fresh"
    df["RandomXYZ"] = 1.23
    ds.append(("14_extra_unknown", df, {"group": "Rock_type"}))

    # 15. Isotopes present
    df = _base_frame()
    df["87Sr/86Sr"] = np.linspace(0.703, 0.706, len(df))
    df["143Nd/144Nd"] = np.linspace(0.5130, 0.5124, len(df))
    df["206Pb/204Pb"] = np.linspace(18.0, 19.5, len(df))
    df["207Pb/204Pb"] = np.linspace(15.5, 15.7, len(df))
    df["208Pb/204Pb"] = np.linspace(38.0, 39.5, len(df))
    ds.append(("15_isotopes", df, {"group": "Rock_type"}))

    # 16. Whitespace / trailing spaces / weird casing in headers
    df = _base_frame().rename(columns={
        "SiO2": "  sio2  ", "K2O": "k2o", "Na2O": "NA2O", "MgO": "Mgo",
    })
    ds.append(("16_whitespace_case", df, {"group": "Rock_type"}))

    # 17. Group column with NaN values
    df = _base_frame().copy()
    df.loc[[2,5], "Rock_type"] = np.nan
    ds.append(("17_group_nan", df, {"group": "Rock_type"}))

    # 18. All-NaN element column (recognized but empty)
    df = _base_frame().copy()
    df["Eu"] = np.nan
    ds.append(("18_allnan_column", df, {"group": "Rock_type"}))

    # 19. Huge & tiny magnitudes
    df = _base_frame().copy()
    df["Ba"] = df["Ba"] * 1e4
    df["Lu"] = df["Lu"] * 1e-3
    ds.append(("19_extreme_magnitudes", df, {"group": "Rock_type"}))

    # 20. Numeric-looking text junk in a numeric column
    df = _base_frame().astype(object)
    df.loc[0, "SiO2"] = "n/a"
    df.loc[1, "MgO"] = "?"
    ds.append(("20_text_junk", df, {"group": "Rock_type"}))

    # 21. Two rows only (degenerate medians)
    ds.append(("21_two_rows", _base_frame(n=2), {"group": "Rock_type"}))

    # 22. Many groups (color cycling)
    df = _base_frame(n=24)
    df["Rock_type"] = [f"unit_{i//2}" for i in range(24)]
    ds.append(("22_many_groups", df, {"group": "Rock_type"}))

    # Zircon analyses (LA-ICP-MS): no oxides, about 1 % Hf
    df = _base_frame(n=12)
    df = df.drop(columns=["SiO2", "TiO2", "Al2O3", "MgO", "CaO", "Na2O", "K2O", "P2O5"])
    df["Hf"] = 10000.0
    df["Dy"] = df["Gd"] * 4
    df["U"], df["Ti"] = 300.0, 8.0
    ds.append(("45_zircon", df, {"group": "Rock_type"}))

    # Apatite: laser traces with gaps, and a microprobe for F, Cl and the oxides
    spread = np.geomspace(0.5, 2, 24)
    df = pd.DataFrame({"Grain": [f"ap{i}" for i in range(24)], "Rock_type": ["Porphyry", "Skarn"] * 12,
                       "P2O5 (wt%)": 41.5, "CaO (wt%)": 54.2, "MgO (wt%)": 0.02 * spread,
                       "F (wt%)": np.linspace(0, 4, 24), "Cl (wt%)": np.linspace(1.5, 0, 24)})
    for e, v in {"Mn": 900, "Sr": 500, "Y": 800, "La": 1500, "Ce": 3000, "Nd": 1400, "Sm": 200, "Eu": 20, "Gd": 180,
                 "Dy": 140, "Yb": 60, "Pb": 5, "Th": 40, "U": 20}.items():
        df[f"{e} (ppm)"] = v * np.roll(spread, len(e) + v % 7)
    df["Pb (ppm)"] = df["Pb (ppm)"].astype(object)
    df.loc[[2, 9], "Pb (ppm)"] = ["<0.5", None]
    ds.append(("48_apatite", df, {"group": "Rock_type"}))

    # Two cores with their depths, some of them missing, and minerals
    df = _base_frame(n=24)
    df["Depth (cm)"] = [f"{i}-{i + 1}" if i % 7 else None for i in range(12)] * 2
    df["Rock_type"] = ["Core A"] * 12 + ["Core B"] * 12
    df["Illite (%)"] = np.linspace(5, 30, 24)
    ds.append(("46_cores", df, {"group": "Rock_type"}))

    # Waters, two units, with zeros, blanks and values under the detection limit
    ds.append(("47_waters", pd.DataFrame({
        "Well": [f"W{i}" for i in range(20)], "Aquifer": ["Karst"] * 10 + ["Coast"] * 10,
        "Ca2+ (mg/L)": np.linspace(20, 150, 20), "Mg2+ (mg/L)": np.linspace(2, 60, 20),
        "Na+ (mg/L)": np.geomspace(3, 3000, 20), "K+ (mg/L)": [None, "<0.5"] * 10,
        "HCO3- (meq/L)": np.linspace(2, 6, 20), "SO42- (mg/L)": [0, *np.linspace(1, 400, 19)],
        "Cl- (mg/L)": np.geomspace(4, 5000, 20), "As (µg/L)": np.linspace(0.1, 30, 20)}), {"group": "Aquifer"}))

    return ds


# ─────────────────────────────────────────────────────────────────────────────
# TRICKY FILE scenarios — written as REAL files, loaded via geochem.load()
# These exercise the file-format / loader path, not just in-memory frames.
# ─────────────────────────────────────────────────────────────────────────────

def gen_file_datasets(tmp: Path):
    """Yield (name, filepath, kwargs) for real files on disk."""
    out = []
    tmp.mkdir(parents=True, exist_ok=True)

    # 23. Excel, data on the SECOND sheet (first sheet is a readme)
    p = tmp / "23_excel_second_sheet.xlsx"
    with pd.ExcelWriter(p) as xl:
        pd.DataFrame({"Info": ["Projet Géode", "Analyste: JD"]}).to_excel(xl, sheet_name="ReadMe", index=False)
        _base_frame().to_excel(xl, sheet_name="Data", index=False)
    out.append(("23_excel_second_sheet", p, {"group": "Rock_type"}))

    # 24. Two-row header: row1 = element, row2 = unit
    p = tmp / "24_two_row_header.csv"
    df = _base_frame(n=6)
    units = {c: ("wt%" if c in ("SiO2","TiO2","Al2O3","Fe2O3","MnO","MgO","CaO","Na2O","K2O","P2O5")
                 else "" if c == "Rock_type" else "ppm") for c in df.columns}
    with open(p, "w") as f:
        f.write(",".join(df.columns) + "\n")
        f.write(",".join(units[c] for c in df.columns) + "\n")
        df.to_csv(f, header=False, index=False)
    out.append(("24_two_row_header", p, {"group": "Rock_type"}))

    # 25. Comment / metadata lines BEFORE the header
    p = tmp / "25_preamble_rows.csv"
    with open(p, "w") as f:
        f.write("# Geochemical dataset — La Geode\n")
        f.write("# Generated 2026\n")
        f.write("\n")
        _base_frame(n=6).to_csv(f, index=False)
    out.append(("25_preamble_rows", p, {"group": "Rock_type"}))

    # 26. Tab-separated (.tsv-style) but named .csv
    p = tmp / "26_tab_separated.csv"
    _base_frame(n=6).to_csv(p, sep="\t", index=False)
    out.append(("26_tab_separated", p, {"group": "Rock_type"}))

    # 27. Semicolon + decimal comma, no hint
    p = tmp / "27_semicolon_comma.csv"
    _base_frame(n=6).to_csv(p, sep=";", decimal=",", index=False)
    out.append(("27_semicolon_comma", p, {"group": "Rock_type"}))

    # 28. Units embedded in every cell ("49.2 wt%", "12 ppm", "55%")
    p = tmp / "28_units_in_cells.csv"
    df = _base_frame(n=6).astype(object)
    for c in ["SiO2","Al2O3","MgO"]:
        df[c] = df[c].map(lambda v: f"{v:.2f} wt%")
    for c in ["Rb","Sr","Nb","Zr"]:
        df[c] = df[c].map(lambda v: f"{v:.1f} ppm")
    df["K2O"] = df["K2O"].map(lambda v: f"{v:.2f}%")
    df.to_csv(p, index=False)
    out.append(("28_units_in_cells", p, {"group": "Rock_type"}))

    # 29. Thousands separators ("1,234.5")
    p = tmp / "29_thousands_sep.csv"
    df = _base_frame(n=6)
    df["Ba"] = df["Ba"] * 100
    s = df.copy().astype(object)
    s["Ba"] = df["Ba"].map(lambda v: f"{v:,.1f}")  # "12,345.6"
    s.to_csv(p, index=False)
    out.append(("29_thousands_sep", p, {"group": "Rock_type"}))

    # 30. Scientific notation
    p = tmp / "30_scientific.csv"
    df = _base_frame(n=6)
    df["Lu"] = df["Lu"].map(lambda v: f"{v:.3e}")
    df["Th"] = df["Th"].map(lambda v: f"{v:.2E}")
    df.to_csv(p, index=False)
    out.append(("30_scientific", p, {"group": "Rock_type"}))

    # 31. UTF-8 BOM + accented headers
    p = tmp / "31_bom_accents.csv"
    df = _base_frame(n=6).rename(columns={"Rock_type": "Lithologie", "Ni": "Échantillon_Ni"})
    df.to_csv(p, index=False, encoding="utf-8-sig")
    out.append(("31_bom_accents", p, {"group": "Lithologie"}))

    # 32. Blank rows interspersed in the data
    p = tmp / "32_blank_rows.csv"
    df = _base_frame(n=6)
    lines = df.to_csv(index=False).splitlines()
    lines.insert(3, "")
    lines.insert(6, ",,,,,,,,,,,,,,,,,,,,,,,,,,,,")
    with open(p, "w") as f:
        f.write("\n".join(lines) + "\n")
    out.append(("32_blank_rows", p, {"group": "Rock_type"}))

    # 33. Duplicate RAW header names (two literal "Sr" columns)
    p = tmp / "33_dup_raw_header.csv"
    df = _base_frame(n=6)
    txt = df.to_csv(index=False)
    header, rest = txt.split("\n", 1)
    header = header.replace("Sr", "Sr,Sr_dup", 1)  # add an extra col label
    # actually inject a duplicate Sr column of data
    df2 = df.copy()
    df2.insert(list(df.columns).index("Sr")+1, "Sr ", df["Sr"]*1.01)  # "Sr " trailing space
    df2.to_csv(p, index=False)
    out.append(("33_dup_raw_header", p, {"group": "Rock_type"}))

    # 34. Excel with only one sheet but trailing empty columns
    p = tmp / "34_excel_trailing_cols.xlsx"
    df = _base_frame(n=6)
    df["Unnamed_extra"] = np.nan
    df["  "] = np.nan
    df.to_excel(p, index=False)
    out.append(("34_excel_trailing", p, {"group": "Rock_type"}))

    # ── EXTREME scenarios ───────────────────────────────────────────────────────

    # 35. TRANSPOSED table: elements as rows, samples as columns
    p = tmp / "35_transposed.csv"
    df = _base_frame(n=5).drop(columns=["Rock_type"])
    df.index = [f"S{i+1}" for i in range(len(df))]
    df.T.to_csv(p)  # first column = element names, columns = samples
    out.append(("35_transposed", p, {"group": None}))

    # 36. Whitespace-delimited .txt file
    p = tmp / "36_whitespace.txt"
    df = _base_frame(n=6).drop(columns=["Rock_type"])
    with open(p, "w") as f:
        f.write("  ".join(df.columns) + "\n")
        for _, row in df.iterrows():
            f.write("  ".join(f"{v:.3f}" for v in row) + "\n")
    out.append(("36_whitespace_txt", p, {"group": None}))

    # 37. .dat file, single-space delimited
    p = tmp / "37_data.dat"
    df = _base_frame(n=6).drop(columns=["Rock_type"])
    df.to_csv(p, sep=" ", index=False)
    out.append(("37_dat_file", p, {"group": None}))

    # 38. Windows CRLF line endings
    p = tmp / "38_crlf.csv"
    txt = _base_frame(n=6).to_csv(index=False)
    p.write_bytes(txt.replace("\n", "\r\n").encode())
    out.append(("38_crlf", p, {"group": "Rock_type"}))

    # 39. Negatives written as "(0.5)" accounting style (should become NaN, not crash)
    p = tmp / "39_paren_negatives.csv"
    df = _base_frame(n=6).astype(object)
    df.loc[0, "Eu"] = "(0.5)"
    df.to_csv(p, index=False)
    out.append(("39_paren_negatives", p, {"group": "Rock_type"}))

    # 40. Columns in totally random order
    p = tmp / "40_random_order.csv"
    df = _base_frame(n=6)
    cols = list(df.columns)
    np.random.default_rng(7).shuffle(cols)
    df[cols].to_csv(p, index=False)
    out.append(("40_random_order", p, {"group": "Rock_type"}))

    # 41. GIANT file (5000 rows) — performance / memory
    p = tmp / "41_giant.csv"
    big = pd.concat([_base_frame(n=8, seed=i) for i in range(625)], ignore_index=True)
    big.to_csv(p, index=False)
    out.append(("41_giant_5000rows", p, {"group": "Rock_type"}))

    # 42. All-text file with no numeric data (must fail gracefully → empty)
    p = tmp / "42_all_text.csv"
    pd.DataFrame({"Sample": ["A","B"], "Notes": ["fresh","altered"]}).to_csv(p, index=False)
    out.append(("42_all_text", p, {"group": None}))

    # 43. Quoted fields containing the delimiter
    p = tmp / "43_quoted_fields.csv"
    df = _base_frame(n=6)
    df["Rock_type"] = ['Basalt, vesicular']*2 + ['Andesite, porphyritic']*2 + ['Dacite, glassy']*2
    df.to_csv(p, index=False)  # pandas quotes automatically
    out.append(("43_quoted_fields", p, {"group": "Rock_type"}))

    # 44. Subscript-unicode headers (SiO₂, Al₂O₃)
    p = tmp / "44_unicode_subscripts.csv"
    df = _base_frame(n=6).rename(columns={"SiO2": "SiO₂", "Al2O3": "Al₂O₃", "Na2O": "Na₂O"})
    df.to_csv(p, index=False, encoding="utf-8")
    out.append(("44_unicode_subscripts", p, {"group": "Rock_type"}))

    return out


# ─────────────────────────────────────────────────────────────────────────────
# Pipeline runner
# ─────────────────────────────────────────────────────────────────────────────

def _to_df(payload, kwargs):
    """Resolve a dataset payload to a DataFrame (via the real load path if bytes)."""
    if isinstance(payload, pd.DataFrame):
        # round-trip through CSV to exercise the loader too
        bio = io.BytesIO(payload.to_csv(index=False).encode())
        return pd.read_csv(bio)
    if isinstance(payload, (bytes, bytearray)):
        bio = io.BytesIO(payload)
        return pd.read_csv(bio, sep=kwargs.get("sep", ","),
                           decimal=kwargs.get("decimal", "."))
    raise TypeError(type(payload))


def _run_one(name, df, group, diagrams, results):
    """Run these diagrams on an already-loaded canonical DataFrame."""
    grp = group if (group and group in df.columns) else None
    for dname in diagrams:
        fn, dkw = ALL_DIAGRAMS[dname]
        with warnings.catch_warnings(record=True) as wlist:
            warnings.simplefilter("always")
            try:
                fig = fn(df, group_col=grp, **dkw)
                customize(fig, marker_size=45)
                # verify BOTH export formats produce valid files
                png = io.BytesIO(); fig.savefig(png, format="png", dpi=60)
                pdf = io.BytesIO(); fig.savefig(pdf, format="pdf")
                plt.close(fig)
                png_ok = png.getvalue().startswith(b"\x89PNG")
                pdf_ok = pdf.getvalue().startswith(b"%PDF")
                if not (png_ok and pdf_ok):
                    miss = []
                    if not png_ok: miss.append("PNG")
                    if not pdf_ok: miss.append("PDF")
                    results.append((name, dname, "EXPORT_FAIL", "+".join(miss)))
                    continue
                bad_w = [str(w.message) for w in wlist
                         if any(k in str(w.message).lower()
                                for k in ("log", "nan", "invalid", "divide"))]
                if bad_w:
                    results.append((name, dname, "WARN", bad_w[0]))
                else:
                    results.append((name, dname, "OK", ""))
            except Exception as e:
                plt.close("all")
                if _is_expected_skip(e):
                    results.append((name, dname, "skip", str(e)[:60]))
                else:
                    results.append((name, dname, "CRASH", f"{type(e).__name__}: {e}"))


def _load(payload, kwargs) -> pd.DataFrame:
    """Canonical DataFrame of a scenario: a file on disk, or an in-memory table."""
    if isinstance(payload, Path):
        return geochem.load(payload).canonical_df()
    df_raw = _to_df(payload, kwargs)
    cols = [recognizer.ColumnInfo(raw_name=raw, canonical=canon,
                                  group=recognizer._detect_group(canon),
                                  unit=recognizer._detect_unit(canon, raw))
            for raw, canon in recognizer.recognize_dataframe(df_raw).items()]
    return recognizer.RecognizedDataset(df=df_raw, columns=cols).canonical_df()


def _run_scenario(job):
    """One scenario with some of the diagrams → [(dataset, stage, status, detail)]"""
    name, payload, kwargs, diagrams = job
    geochem.apply_publication_style()
    results = []
    try:
        df = _load(payload, kwargs)
    except Exception as e:
        return [(name, "LOAD/RECOGNIZE", "CRASH", f"{type(e).__name__}: {e}")]
    _run_one(name, df, kwargs.get("group"), diagrams, results)
    return results


def run(jobs=None):
    with tempfile.TemporaryDirectory(prefix="geochem_stress_") as tmp:
        scenarios = gen_datasets() + gen_file_datasets(Path(tmp))
        names = list(ALL_DIAGRAMS)
        chunks = [names[i::4] for i in range(4)]
        # the 5000-row file first: it is the longest
        todo = sorted(((*s, chunk) for s in scenarios for chunk in chunks),
                      key=lambda job: "giant" not in job[0])
        with ProcessPoolExecutor(max_workers=jobs or os.cpu_count()) as pool:
            return [r for part in pool.map(_run_scenario, todo) for r in part]


def report(results):
    crashes = [r for r in results if r[2] == "CRASH"]
    exfail  = [r for r in results if r[2] == "EXPORT_FAIL"]
    warns   = [r for r in results if r[2] == "WARN"]
    ok      = [r for r in results if r[2] == "OK"]
    skips   = [r for r in results if r[2] == "skip"]

    print("\n" + "="*70)
    print(f"STRESS TEST RESULTS — {len(results)} pipeline runs")
    print(f"  OK:          {len(ok)}  (rendered + PDF&PNG export verified)")
    print(f"  skip:        {len(skips)}  (expected: insufficient data)")
    print(f"  WARN:        {len(warns)}")
    print(f"  EXPORT_FAIL: {len(exfail)}")
    print(f"  CRASH:       {len(crashes)}")
    print("="*70)

    if crashes:
        print("\n### CRASHES (must fix) ###")
        for name, stage, _, detail in crashes:
            print(f"  ✗ [{name}] {stage}: {detail}")

    if exfail:
        print("\n### EXPORT FAILURES (PDF/PNG) ###")
        for name, stage, _, detail in exfail:
            print(f"  ✗ [{name}] {stage}: missing {detail}")

    if warns:
        print("\n### WARNINGS (numerical hazards) ###")
        seen = set()
        for name, stage, _, detail in warns:
            key = (name, detail[:50])
            if key in seen: continue
            seen.add(key)
            print(f"  ⚠ [{name}] {stage}: {detail[:90]}")

    print()
    return len(crashes), len(warns)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Robustness stress-test")
    parser.add_argument("--jobs", type=int, default=None, help="processes (default: all cores)")
    res = run(parser.parse_args().jobs)
    report(res)
    n_fail = sum(1 for r in res if r[2] in ("CRASH", "EXPORT_FAIL"))
    sys.exit(1 if n_fail else 0)
