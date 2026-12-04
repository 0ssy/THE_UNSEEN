
import json
from pathlib import Path

import numpy as np
import pandas as pd


def inspect_file(path):
    df = pd.read_csv(path)

    # Lightkurve exports time as the CSV index.
    time_column = "time" if "time" in df.columns else None

    if time_column is None:
        time = pd.to_numeric(df.iloc[:, 0], errors="coerce")
    else:
        time = pd.to_numeric(df[time_column], errors="coerce")

    flux_column = next(
        (c for c in df.columns if c.lower() in ("flux", "pdcsap_flux", "sap_flux")),
        None,
    )

    quality_column = next(
        (c for c in df.columns if c.lower() == "quality"),
        None,
    )

    report = {
        "file": path.name,
        "rows": len(df),
        "columns": list(df.columns),
        "flux_column": flux_column,
        "quality_column": quality_column,
        "missing_time": int(time.isna().sum()),
        "duplicate_times": int(time.duplicated().sum()),
    }

    valid_time = time.dropna().sort_values()
    gaps = valid_time.diff().dropna()

    if len(gaps):
        report["median_cadence_days"] = float(gaps.median())
        report["largest_gap_days"] = float(gaps.max())
        report["time_span_days"] = float(
            valid_time.max() - valid_time.min()
        )
    else:
        report["median_cadence_days"] = None
        report["largest_gap_days"] = None
        report["time_span_days"] = None

    if flux_column:
        flux = pd.to_numeric(df[flux_column], errors="coerce")
        report["missing_flux"] = int(flux.isna().sum())
        report["valid_flux"] = int(flux.notna().sum())
        report["flux_min"] = (
            float(flux.min()) if flux.notna().any() else None
        )
        report["flux_max"] = (
            float(flux.max()) if flux.notna().any() else None
        )
    else:
        report["missing_flux"] = None
        report["valid_flux"] = None

    if quality_column:
        quality = pd.to_numeric(df[quality_column], errors="coerce")
        report["flagged_cadences"] = int(
            ((quality.notna()) & (quality != 0)).sum()
        )
        report["quality_values"] = {
            str(k): int(v)
            for k, v in quality.value_counts(dropna=False).items()
        }
    else:
        report["flagged_cadences"] = None
        report["quality_values"] = None

    return report


def main():
    project_root = Path(__file__).resolve().parents[2]
    raw_dir = project_root / "data" / "raw"

    files = sorted(
        raw_dir.glob("TIC_25155310_SPOC_sector_*.csv")
    )

    if not files:
        raise SystemExit(
            "No downloaded TESS CSV files found in data/raw."
        )

    reports = []

    for path in files:
        report = inspect_file(path)
        reports.append(report)

        print("\n" + "=" * 65)
        print(f"FILE: {report['file']}")
        print(f"Rows: {report['rows']}")
        print(f"Columns: {report['columns']}")
        print(f"Flux column: {report['flux_column']}")
        print(f"Quality column: {report['quality_column']}")
        print(f"Missing flux: {report['missing_flux']}")
        print(f"Valid flux: {report['valid_flux']}")
        print(f"Flagged cadences: {report['flagged_cadences']}")
        print(f"Median cadence (days): {report['median_cadence_days']}")
        print(f"Largest time gap (days): {report['largest_gap_days']}")
        print(f"Time span (days): {report['time_span_days']}")

        if report["quality_values"] is not None:
            print("Quality flag distribution:")
            print(report["quality_values"])

    output_dir = project_root / "data" / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "tess_quality_inspection.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(reports, file, indent=4)

    print("\n" + "=" * 65)
    print(f"Files inspected: {len(reports)}")
    print(f"Inspection report saved to: {output_path}")


if __name__ == "__main__":
    main()
