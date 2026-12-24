"""
Fertilité de zircons publiés : est de l'Alaska, 54 échantillons (USGS, CC0).

    python examples/zircon_alaska.py

Les tables sont celles de l'USGS, sans retouche. Le script retire les grains que les
auteurs écartent (inclusions), rattache l'âge de chaque échantillon et groupe par
période. Voir examples/usgs_yukon_tanana/README.md pour la citation.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import geochem
from geochem.diagrams import ree_pattern, zircon_fertility, zircon_redox
from geochem.diagrams.fertility import LU2016
from geochem.diagrams.ree import eu_ratio

DATA = ROOT / "examples" / "usgs_yukon_tanana"
# lettre en tête : les groupes sont tracés par ordre alphabétique
PERIODS = {"A. 55-57 Ma": (50, 60), "B. 66-74 Ma": (60, 80), "C. 95-112 Ma": (90, 115),
           "D. 116-133 Ma": (115, 140), "E. 181-199 Ma": (175, 205)}


def load_grains() -> geochem.RecognizedDataset:
    return geochem.load(DATA / "geochronology_SHRIMP-RG_yukonTananaUpland_kreiner.csv")


def load_zircons(grains=None, reset=True) -> pd.DataFrame:
    """Un grain par ligne, avec l'âge et la période de son échantillon. reset : voir canonical_df."""
    grains = grains or load_grains()
    df = grains.canonical_df(keep=["Excluded_median"], reset=False)
    df = df[df["Excluded_median"].isna()].drop(columns="Excluded_median")

    samples = geochem.load(DATA / "geochronology_sampleSummary_yukonTananaUpland_kreiner.csv")
    ages = samples.canonical_df()
    # "18ADk013" dans une table, "18ADK013" dans l'autre
    age = df["Sample"].str.upper().map(ages.set_index(ages["Sample"].str.upper())["Age"])
    df["Age"] = age
    df["Période"] = None
    for name, (low, high) in PERIODS.items():
        df.loc[age.between(low, high), "Période"] = name
    return df.reset_index(drop=True) if reset else df


def share_of_fertile_grains(df: pd.DataFrame) -> pd.DataFrame:
    """Part des grains (%) qui remplissent chaque critère de Lu et al. (2016)."""
    eu = eu_ratio(df)
    met = pd.DataFrame({
        "Eu/Eu* > 0,3": eu > LU2016["Eu/Eu*"],
        "10⁴(Eu/Eu*)/Y > 1": 1e4 * eu / df["Y"] > LU2016["10000*(Eu/Eu*)/Y"],
        "(Ce/Nd)/Y > 0,01": df["Ce"] / df["Nd"] / df["Y"] > LU2016["(Ce/Nd)/Y"],
        "Dy/Yb < 0,3": df["Dy"] / df["Yb"] < LU2016["Dy/Yb"],
    })
    table = met.groupby(df["Période"]).mean().mul(100).round().astype(int)
    table.insert(0, "grains", df["Période"].value_counts())
    return table


if __name__ == "__main__":
    geochem.apply_publication_style()
    zircons = load_zircons()
    print(share_of_fertile_grains(zircons).to_string())
    out = ROOT / "examples" / "figures"
    out.mkdir(exist_ok=True)
    for name, diagram in [("zircon_fertility", zircon_fertility),
                          ("zircon_redox", zircon_redox), ("zircon_ree", ree_pattern)]:
        geochem.save_figure(diagram(zircons, group_col="Période"), str(out / name),
                            formats=("png", "pdf"))
