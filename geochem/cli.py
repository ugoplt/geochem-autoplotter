"""
geochem-autoplotter, command line.
Usage:
    geochem-autoplotter data.xlsx
    geochem-autoplotter data.csv --group Rock_type --out figures/ --fmt pdf png
"""
import argparse
import geochem


def main():
    parser = argparse.ArgumentParser(
        prog="geochem-autoplotter",
        description="Auto-generate geochemical diagrams from a spreadsheet."
    )
    parser.add_argument("file", help="Input CSV or Excel file")
    parser.add_argument("--group", default=None,
                        help="Column to color by, as named in the spreadsheet (e.g. 'Lithologie')")
    parser.add_argument("--sheet", default=None,
                        help="Sheet of the workbook to read (default: the richest one)")
    parser.add_argument("--age", default=None, metavar="MA",
                        help="Draw initial Sr-Nd ratios: one age in Ma, or 'Age' for the ages of the table")
    parser.add_argument("--out", default="figures",
                        help="Output directory (default: figures/)")
    parser.add_argument("--fmt", nargs="+", default=["pdf", "png"],
                        help="Output formats: pdf png svg eps (default: pdf png)")
    parser.add_argument("--no-pub-style", action="store_true",
                        help="Disable publication-quality style")
    parser.add_argument("--summary", action="store_true",
                        help="Print column recognition summary and exit")
    args = parser.parse_args()

    try:
        dataset = geochem.load(args.file, args.sheet)
        dataset.resolve_group(args.group)
        age = args.age if args.age in (None, "Age") else float(args.age.replace(",", "."))
    except (OSError, ValueError) as e:
        parser.error(str(e))
    print(dataset.summary())
    for note in dataset.notes:
        print(f"! {note}")

    if args.summary:
        return

    geochem.diagrams.auto_plot_all(
        dataset,
        output_dir=args.out,
        group_col=args.group,
        formats=tuple(args.fmt),
        publication_style=not args.no_pub_style,
        age=age,
    )


if __name__ == "__main__":
    main()
