
import json
from pathlib import Path

import numpy as np
import pandas as pd


PERIODS_DAYS = [2.0, 4.0, 7.0]
DEPTHS = [0.001, 0.003, 0.005]
DURATION_HOURS = 2.0


def inject_transit(df, period, depth, duration_hours):
    time = pd.to_numeric(df["time"], errors="coerce")
    original_flux = pd.to_numeric(
        df["relative_flux"], errors="coerce"
    )

    usable = (
        df["usable_for_initial_analysis"].astype(bool)
        & np.isfinite(time)
        & np.isfinite(original_flux)
    )

    valid_times = time[np.isfinite(time)]

    if len(valid_times) == 0:
        raise ValueError("No valid observation times found.")

    # Deterministic epoch, positioned within the observation window.
    epoch = float(valid_times.min() + 0.37 * period)

    duration_days = duration_hours / 24.0

    # Distance from the nearest periodic transit centre.
    phase = (
        (time - epoch + period / 2.0) % period
    ) - period / 2.0

    in_transit = (
        np.isfinite(time)
        & (np.abs(phase) <= duration_days / 2.0)
    )

    injected_flux = pd.Series(
        np.nan, index=df.index, dtype=float
    )

    # Convert relative flux back to normalized flux, apply the
    # multiplicative transit depth, then return to relative flux.
    normalized_flux = 1.0 + original_flux[usable]

    selected_in_transit = usable & in_transit

    injected_flux.loc[usable] = normalized_flux - 1.0

    injected_flux.loc[selected_in_transit] = (
        normalized_flux.loc[selected_in_transit]
        * (1.0 - depth)
        - 1.0
    )

    result = pd.DataFrame({
        "time": time,
        "original_relative_flux": original_flux,
        "injected_relative_flux": injected_flux,
        "usable_for_analysis": usable,
        "in_transit": in_transit,
    })

    metadata = {
        "period_days": period,
        "depth_fraction": depth,
        "depth_percent": depth * 100.0,
        "duration_hours": duration_hours,
        "epoch_btjd": epoch,
        "usable_cadences": int(usable.sum()),
        "in_transit_cadences_observed": int(
            (usable & in_transit).sum()
        ),
        "total_transit_cadences": int(
            in_transit.sum()
        ),
    }

    return result, metadata


def main():
    project_root = Path(__file__).resolve().parents[2]

    input_dir = project_root / "data" / "processed" / "tess"
    output_dir = project_root / "data" / "processed" / "tess_injections"

    output_dir.mkdir(parents=True, exist_ok=True)

    source_files = sorted(
        input_dir.glob("*_processed.csv")
    )

    if not source_files:
        raise SystemExit(
            "No processed TESS files found. "
            "Run preprocess_tess first."
        )

    manifest = {
        "project": "THE UNSEEN",
        "experiment": "TESS synthetic transit injection pilot",
        "signal_model": "Periodic box-shaped transit",
        "duration_hours": DURATION_HOURS,
        "periods_days": PERIODS_DAYS,
        "depths_fraction": DEPTHS,
        "source_files": [],
        "experiments": [],
        "scientific_note": (
            "Injected signals are controlled artificial signals, "
            "not confirmed astronomical transits. "
            "Original observations and timestamps are retained. "
            "Only initially selected cadences receive injected flux."
        ),
    }

    for source_path in source_files:
        df = pd.read_csv(source_path)

        required = [
            "time",
            "relative_flux",
            "usable_for_initial_analysis",
        ]

        missing = [
            column for column in required if column not in df.columns
        ]

        if missing:
            raise ValueError(
                f"{source_path.name} is missing: {missing}"
            )

        manifest["source_files"].append(source_path.name)

        print(f"\nProcessing: {source_path.name}")

        for period in PERIODS_DAYS:
            for depth in DEPTHS:

                result, metadata = inject_transit(
                    df,
                    period,
                    depth,
                    DURATION_HOURS,
                )

                sector_name = source_path.stem.replace(
                    "_processed", ""
                )

                filename = (
                    f"{sector_name}"
                    f"_P{period:g}"
                    f"_D{depth * 100:g}pct"
                    f"_injected.csv"
                )

                output_path = output_dir / filename
                result.to_csv(output_path, index=False)

                experiment = {
                    "source_file": source_path.name,
                    "injection_file": filename,
                    **metadata,
                }

                manifest["experiments"].append(experiment)

                print(
                    f"  Period={period:g} days | "
                    f"Depth={depth * 100:g}% | "
                    f"Observed transit cadences="
                    f"{metadata['in_transit_cadences_observed']}"
                )

    manifest_path = output_dir / "injection_manifest.json"

    with open(manifest_path, "w", encoding="utf-8") as file:
        json.dump(manifest, file, indent=4)

    print("\n" + "=" * 65)
    print("TESS INJECTION EXPERIMENTS COMPLETE")
    print(f"Source sectors: {len(source_files)}")
    print(f"Injection experiments: {len(manifest['experiments'])}")
    print(f"Output directory: {output_dir}")
    print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
