"""Bài 1 CLI. Profile an order CSV and optionally write the EDA outputs."""

import argparse
import csv
import json
from io import BytesIO
from pathlib import Path

from src.audit.charts import make_eda_figure
from src.audit.clean import audit_orders
from src.audit.csv_io import load_orders_csv
from src.audit.export import build_outputs, verify_destinations, write_artifacts
from src.audit.stats import profile_orders
from src.config import CONFIG_PATH, ROOT, load_config


def main(argv: list[str] | None = None) -> int:
    """Run the audit using the selected CSV, configuration and output policy."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=ROOT / "data" / "orders.csv")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--output-dir", type=Path, help="Defaults to outputs/.")
    parser.add_argument("--figure", type=Path, help="Defaults to asserts/orders_eda.png, or inside --output-dir.")
    write_mode = parser.add_mutually_exclusive_group()
    write_mode.add_argument("--preview", action="store_true", help="Print statistics without writing any files.")
    write_mode.add_argument("--overwrite", action="store_true", help="Replace existing files at output paths.")
    args = parser.parse_args(argv)

    try:
        rules = load_config(args.config).audit
    except (OSError, ValueError) as exc:
        parser.exit(2, f"INVALID_CONFIG: {exc}\n")
    try:
        orders = load_orders_csv(args.input)
        clean, excluded = audit_orders(orders, rules)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"INVALID_CSV_INPUT: {exc}\n")

    profile = profile_orders(orders, clean, excluded, rules)
    if not args.preview:
        directory = args.output_dir or ROOT / "outputs"
        figure_path = args.figure or (args.output_dir or ROOT / "asserts") / "orders_eda.png"
        files = build_outputs(directory, clean, excluded)
        try:
            verify_destinations(
                [*files, figure_path], protected=(args.input, args.config), overwrite=args.overwrite,
            )
            image = BytesIO()
            make_eda_figure(orders, clean, excluded).savefig(image, format="png", dpi=150)
            files[figure_path] = image.getvalue()
            write_artifacts(files, overwrite=args.overwrite)
        except (OSError, ValueError) as exc:
            parser.exit(2, f"OUTPUT_ERROR: {exc}\n")
    print(json.dumps(profile, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
