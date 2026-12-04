
import json
from pathlib import Path

import numpy as np
import pandas as pd


def process_sector(path, output_dir):
    df = pd.read_csv(path)

    required = ["time", "pdcsap_flux", "quality"]

    missing_columns = [
        column for column in required if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{path.name} is missing required columns: {missing_columns}"
        )

    time = pd.to_numeric(df["time"], errors="coerce")
    flux = pd.to_numeric(df["pdcsap_flux"], errors="coerce")
    quality = pd.to_numeric(df["quality"], errors="coerce")

    valid_time = np.isfinite(time)
    valid_flux = np.isfinite(flux)
    quality_zero = quality.eq(0)

    # Initial conservative analysis selection.
    usable = valid_time & valid_flux & quality_zero

    if usable.sum() == 0:
        raise ValueError(f"No usable measurements in {path.name}")

    baseline = float(flux[usable].median())

    if not np.isfinite(baseline) or baseline == 0:
        raise ValueError(f"Invalid flux baseline in {path.name}")

    # Retain all original rows. Only selected measurements receive
    # normalized values; excluded measurements remain NaN.
    df["usable_for_initial_analysis"] = usable
    df["normalized_pdcsap_flux"] = np.nan
    df["relative_flux"] = np.nan

    df.loc[usable, "normalized_pdcsap_flux"] = (
        flux[usable] / baseline
    )

    df.loc[usable, "relative_flux"] = (
        flux[usable] / baseline
    ) - 1.0

    df["exclusion_reason"] = ""

    df.loc[~valid_time, "exclusion_reason"] += "invalid_time;"

    df.loc[
        valid_time & ~valid_flux,
        "exclusion_reason"
    ] += "invalid_flux;"

    df.loc[
        valid_time & valid_flux & ~quality_zero,
        "exclusion_reason"
    ] += "nonzero_quality;"

    # Check flux uncertainty separately; do not silently remove
    # measurements from the initial selection because of this field.
    if "pdcsap_flux_err" in df.columns:
        flux_error = pd.to_numeric(
            df["pdcsap_flux_err"], errors="coerce"
        )
        error_valid = (
            np.isfinite(flux_error) & (flux_error > 0)
        )
        usable_with_error = usable & error_valid
    else:
        usable_with_error = pd.Series(
            False, index=df.index
        )

    output_path = output_dir / (
        path.stem + "_processed.csv"
    )

    df.to_csv(output_path, index=False)

    selected_times = time[usable].sort_values()
    gaps = selected_times.diff().dropna()

    report = {
        "source_file": path.name,
        "processed_file": output_path.name,
        "total_cadences": int(len(df)),
        "valid_time": int(valid_time.sum()),
        "valid_pdcsap_flux": int(valid_flux.sum()),
        "quality_zero": int(quality_zero.sum()),
        "selected_cadences": int(usable.sum()),
        "excluded_cadences": int((~usable).sum()),
        "selected_with_valid_flux_error": int(
            usable_with_error.sum()
        ),
        "normalization_baseline": baseline,
        "median_cadence_days": (
            float(gaps.median()) if len(gaps) else None
        ),
        "largest_gap_days": (
            float(gaps.max()) if len(gaps) else None
        ),
        "time_span_days": (
            float(selected_times.max() - selected_times.min())
            if len(selected_times) > 1 else None
        ),
        "normalization": "pdcsap_flux / sector_median - 1",
        "quality_filter": "QUALITY == 0",
        "interpolation_applied": False,
    }

    return report


def main():
    project_root = Path(__file__).resolve().parents[2]
    raw_dir = project_root / "data" / "raw"
    output_dir = project_root / "data" / "processed" / "tess"

    output_dir.mkdir(parents=True, exist_ok=True)

    files = sorted(
        raw_dir.glob("TIC_25155310_SPOC_sector_*.csv")
    )

    if not files:
        raise SystemExit(
            "No TIC 25155310 TESS source CSV files found."
        )

    reports = []

    for path in files:
        report = process_sector(path, output_dir)
        reports.append(report)

        print("\n" + "=" * 60)
        print(f"Sector source: {report['source_file']}")
        print(f"Total cadences: {report['total_cadences']}")
        print(f"Selected cadences: {report['selected_cadences']}")
        print(f"Excluded cadences: {report['excluded_cadences']}")
        print(
            "Selected with valid flux error: "
            f"{report['selected_with_valid_flux_error']}"
        )
        print(
            "Normalization baseline: "
            f"{report['normalization_baseline']:.6f}"
        )
        print(
            "Largest selected-data gap: "
            f"{report['largest_gap_days']}"
        )
        print(f"Saved: {report['processed_file']}")

    manifest_path = output_dir / "tess_preprocessing_manifest.json"

    with open(manifest_path, "w", encoding="utf-8") as file:
        json.dump(reports, file, indent=4)

    print("\n" + "=" * 60)
    print("TESS PREPROCESSING COMPLETE")
    print(f"Sectors processed: {len(reports)}")
    print(f"Output directory: {output_dir}")
    print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
