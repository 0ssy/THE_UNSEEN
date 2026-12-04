
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def safe_filename(value):
    """Convert a value into a filesystem-safe filename."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value)).strip("_")


def main():
    parser = argparse.ArgumentParser(
        description="Download and preserve TESS light curves from MAST."
    )

    parser.add_argument(
        "--target",
        required=True,
        help='Verified TIC identifier or target name, e.g. "TIC 25155310"',
    )

    parser.add_argument(
        "--author",
        default=None,
        help="Optional pipeline author, e.g. SPOC or QLP",
    )

    parser.add_argument(
        "--max-products",
        type=int,
        default=5,
        help="Maximum number of light-curve products to download (default: 5)",
    )

    args = parser.parse_args()

    if args.max_products < 1:
        raise SystemExit("--max-products must be at least 1.")

    try:
        import lightkurve as lk
    except ImportError as exc:
        raise SystemExit(
            "Lightkurve is not installed. Run: pip install lightkurve"
        ) from exc

    project_root = Path(__file__).resolve().parents[2]
    raw_dir = project_root / "data" / "raw"
    fits_dir = raw_dir / "mast_downloads"

    raw_dir.mkdir(parents=True, exist_ok=True)
    fits_dir.mkdir(parents=True, exist_ok=True)

    target_safe = safe_filename(args.target)

    print(f"Searching MAST for TESS light curves: {args.target}")

    search = lk.search_lightcurve(
        args.target,
        mission="TESS",
        author=args.author,
    )

    if len(search) == 0:
        raise SystemExit(
            "No matching TESS light curves found. "
            "Verify the target and search MAST."
        )

    print(f"\nMatching products found: {len(search)}")
    print(search[: min(10, len(search))])

    selected_search = search[: args.max_products]

    print(
        f"\nDownloading up to {len(selected_search)} "
        "light-curve products..."
    )

    downloaded = selected_search.download_all(
        download_dir=str(fits_dir),
        quality_bitmask="none",
    )

    if downloaded is None or len(downloaded) == 0:
        raise SystemExit(
            "Search results existed, but no light curves were downloaded."
        )

    provenance = {
        "project": "THE UNSEEN",
        "dataset": "TESS",
        "target": args.target,
        "requested_author": args.author,
        "download_date_utc": datetime.now(timezone.utc).isoformat(),
        "lightkurve_version": lk.__version__,
        "quality_bitmask": "none",
        "missing_values_removed": False,
        "products": [],
    }

    for index, lc in enumerate(downloaded, start=1):

        metadata = dict(lc.meta)

        sector = metadata.get("SECTOR", "unknown")
        author = metadata.get("AUTHOR", "unknown")
        mission = metadata.get("MISSION", "TESS")

        filename = (
            f"{target_safe}_"
            f"{safe_filename(author)}_"
            f"sector_{safe_filename(sector)}_"
            f"{index}.csv"
        )

        output_path = raw_dir / filename

        # Preserve all cadences, including missing measurements.
        dataframe = lc.to_pandas()
        dataframe.to_csv(output_path, index_label="time")

        product_record = {
            "product_number": index,
            "csv_file": str(output_path.relative_to(project_root)),
            "target": args.target,
            "mission": str(mission),
            "sector": str(sector),
            "author": str(author),
            "cadence_count": len(lc),
            "metadata": metadata,
        }

        provenance["products"].append(product_record)

        print(f"\nSaved light curve {index}: {output_path}")
        print(f"Sector: {sector}")
        print(f"Pipeline: {author}")
        print(f"Cadences: {len(lc)}")

    # Preserve the MAST search-result table.
    search_path = raw_dir / f"{target_safe}_mast_search.csv"
    selected_search.table.write(
        search_path,
        format="csv",
        overwrite=True,
    )

    provenance["search_results_file"] = str(
        search_path.relative_to(project_root)
    )

    # Save a provenance record for reproducibility.
    provenance_path = raw_dir / f"{target_safe}_provenance.json"

    with open(provenance_path, "w", encoding="utf-8") as file:
        json.dump(provenance, file, indent=4, default=str)

    print("\n======= TESS DOWNLOAD COMPLETE =======")
    print(f"Products downloaded: {len(downloaded)}")
    print(f"Raw data directory: {raw_dir}")
    print(f"MAST search record: {search_path}")
    print(f"Provenance record: {provenance_path}")
    print("\nMissing measurements and quality flags have been preserved.")


if __name__ == "__main__":
    main()
