"""
What the first page shows before any file is opened: for each published example, a few
lines of the table as it is written, and the figure drawn from it by the tool itself.

    python web/accueil.py            writes web/exemples.js and web/vues/

Run it again when an example, or the look of these eight diagrams, changes.
"""
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "web")]

import matplotlib.pyplot as plt                                          # noqa: E402
import studio                                                            # noqa: E402

REE = ["La", "Ce", "Pr", "Nd", "Sm", "Eu"]
# example: (its button, its diagram, columns shown before those the diagram reads, those it reads)
SHOWN = {
    "grand_canyon": ("Classification des roches", "TAS", ["Sample", "Group"], ["SiO2", "Na2O", "K2O"]),
    "oman": ("Terres rares", "Spectre, chondrite (McDonough & Sun)", ["Sample ID", "Lithology"], REE),
    "arizona": ("Porphyres à cuivre", "Sr/Y vs Y", ["Sample", "Locality", "SiO2"], ["Sr", "Y"]),
    "arizona_micas": ("Isochrones", "Isochrone Rb-Sr", ["Sample", "Mineral"],
                      ["87Rb/86Sr", "87Rb/86Sr 2SE", "87Sr/86Sr", "87Sr/86Sr 2SE"]),
    "zircons": ("Zircons", "Zircon : oxydation et température", ["Sample", "Spot_ID"],
                ["Ti_ppm", "Ce_ppm", "U_ppm"]),
    "taurus": ("Apatites", "Apatite : type de gisement", ["Sample", "Description"],
               ["Mn (ppm)", "Sr (ppm)", "Y (ppm)", "La (ppm)", "Ce (ppm)"]),
    "stockholm": ("Carottes de sédiments", "Profil en profondeur", ["Site"],
                  ["Sediment depth (cm)", "Pb (mg/kg)", "Cd (mg/kg)", "Cu (mg/kg)", "Zn (mg/kg)"]),
    "yucatan": ("Eaux souterraines", "Piper", ["Sample", "Zone", "pH"],
                ["Ca (mg/L)", "Mg (mg/L)", "SO4 (mg/L)", "Cl (mg/L)"]),
}
LINES = 4
ZIRCONS = ROOT / "examples/usgs_yukon_tanana/geochronology_SHRIMP-RG_yukonTananaUpland_kreiner.csv"


def excerpt(name) -> dict:
    """The first lines of the file where these columns are filled, written as they are in it."""
    title, diagram, before, read = SHOWN[name]
    path = ZIRCONS if name == "zircons" else ROOT / "examples/published" / studio.EXAMPLES[name]
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:   # odd bytes in long descriptions
        head, *rows = csv.reader(f)
    at = [head.index(c) for c in before + read]
    def filled(row):
        return all(row[i].strip() not in ("", "nan") for i in at)
    start = next(i for i in range(len(rows)) if all(map(filled, rows[i:i + LINES])))
    return {"id": name, "title": title, "diagram": diagram, "lines": len(rows), "width": len(head),
            "columns": before + read, "read": len(read),
            "rows": [[start + i + 2, *(rows[start + i][c] for c in at)] for i in range(LINES)]}


def script() -> str:
    """The module the page reads."""
    lines = ",\n".join("  " + json.dumps(excerpt(name), ensure_ascii=False) for name in SHOWN)
    return f"// Written by accueil.py: a few lines of each published example\nexport const SHOWN = [\n{lines},\n];\n"


if __name__ == "__main__":
    os.environ["SOURCE_DATE_EPOCH"] = "0"                       # no date in the pictures
    (ROOT / "web/exemples.js").write_text(script(), encoding="utf-8")
    (ROOT / "web/vues").mkdir(exist_ok=True)
    for name, (_, diagram, *_) in SHOWN.items():
        example = studio.Studio.example(name)
        with plt.rc_context({"svg.hashsalt": name}):            # the same file each time
            picture = example.draw(diagram, example.settings, "svg")
        (ROOT / f"web/vues/{name}.svg").write_bytes(picture)
