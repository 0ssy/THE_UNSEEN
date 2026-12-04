
import json
from pathlib import Path

import numpy as np
import pandas as pd
from astropy.timeseries import BoxLeastSquares


DURATION_GRID_HOURS = [1.0, 2.0, 3.0, 4.0]
PERIOD_SEARCH_HALF_WIDTH = 0.05
PERIOD_GRID_SIZE = 4000
RECOVERY_TOLERANCE = 0.01


def run_bls(time, flux, expected_period):
    """Search for a periodic transit near the injected period."""

    time = np.asarray(time, dtype=float)
    flux = np.asarray(flux, dtype=float)

    valid = np.isfinite(time) & np.isfinite(flux)

    time = time[valid]
    flux = flux[valid]

    if len(time) < 100:
        raise ValueError("Too few valid cadences for BLS.")

    baseline = float(np.max(time) - np.min(time))

    if baseline <= 0:
        raise ValueError("Invalid observation time baseline.")

    lower_period = expected_period * (
        1.0 - PERIOD_SEARCH_HALF_WIDTH
    )
    upper_period = expected_period * (
        1.0 + PERIOD_SEARCH_HALF_WIDTH
    )

    periods = np.linspace(
        lower_period,
        upper_period,
        PERIOD_GRID_SIZE,
    )

    durations = (
        np.asarray(DURATION_GRID_HOURS, dtype=float) / 24.0
    )

    model = BoxLeastSquares(time, flux)

    result = model.power(
        periods,
        durations,
        objective="likelihood",
    )

    # Astropy returns one best-fit result per trial period.
    # The duration array is searched internally.
    best_index = int(np.nanargmax(result.power))

    return {
        "best_period_days": float(
            result.period[best_index]
        ),
        "best_duration_hours": float(
            result.duration[best_index] * 24.0
        ),
        "best_depth_fraction": float(
            result.depth[best_index]
        ),
        "best_transit_time": float(
            result.transit_time[best_index]
        ),
        "best_power": float(
            result.power[best_index]
        ),
        "valid_cadences": int(len(time)),
        "baseline_days": baseline,
    }


def main():
    root = Path(__file__).resolve().parents[2]

    injection_dir = (
        root / "data" / "processed" / "tess_injections"
    )

    original_dir = (
        root / "data" / "processed" / "tess"
    )

    output_dir = (
        root / "data" / "processed" / "tess_recovery"
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = (
        injection_dir / "injection_manifest.json"
    )

    if not manifest_path.exists():
        raise SystemExit(
            "Injection manifest not found. "
            "Run the injection script first."
        )

    with open(manifest_path, "r", encoding="utf-8") as file:
        manifest = json.load(file)

    results = []

    print("\nTHE UNSEEN — TESS INJECTION RECOVERY")
    print("=" * 70)

    for experiment in manifest["experiments"]:

        injection_path = (
            injection_dir / experiment["injection_file"]
        )

        original_path = (
            original_dir / experiment["source_file"]
        )

        if not injection_path.exists():
            print(f"SKIPPED: {injection_path.name}")
            continue

        if not original_path.exists():
            print(
                f"SKIPPED: original file missing: "
                f"{original_path.name}"
            )
            continue

        injected_df = pd.read_csv(injection_path)
        original_df = pd.read_csv(original_path)

        period = float(experiment["period_days"])
        depth = float(experiment["depth_fraction"])

        injected_mask = (
            injected_df["usable_for_analysis"].astype(bool)
            & np.isfinite(injected_df["time"])
            & np.isfinite(
                injected_df["injected_relative_flux"]
            )
        )

        original_mask = (
            original_df[
                "usable_for_initial_analysis"
            ].astype(bool)
            & np.isfinite(original_df["time"])
            & np.isfinite(original_df["relative_flux"])
        )

        try:
            injected_result = run_bls(
                injected_df.loc[
                    injected_mask, "time"
                ].to_numpy(),

                injected_df.loc[
                    injected_mask, "injected_relative_flux"
                ].to_numpy(),

                period,
            )

            control_result = run_bls(
                original_df.loc[
                    original_mask, "time"
                ].to_numpy(),

                original_df.loc[
                    original_mask, "relative_flux"
                ].to_numpy(),

                period,
            )

            recovered_period = (
                injected_result["best_period_days"]
            )

            recovered_depth = (
                injected_result["best_depth_fraction"]
            )

            period_error = (
                abs(recovered_period - period) / period
            )

            recovered = (
                period_error <= RECOVERY_TOLERANCE
            )

            depth_ratio = (
                recovered_depth / depth
                if depth > 0
                else np.nan
            )

            row = {
                "source_file": experiment["source_file"],
                "injection_file": experiment["injection_file"],
                "injected_period_days": period,
                "injected_depth_fraction": depth,
                "injected_depth_percent": depth * 100.0,
                "injected_duration_hours": float(
                    experiment["duration_hours"]
                ),
                "observed_transit_cadences": int(
                    experiment[
                        "in_transit_cadences_observed"
                    ]
                ),
                "recovered_period_days": recovered_period,
                "recovered_depth_fraction": recovered_depth,
                "recovered_depth_percent": (
                    recovered_depth * 100.0
                ),
                "recovered_duration_hours": (
                    injected_result["best_duration_hours"]
                ),
                "relative_period_error": period_error,
                "recovered_within_1pct": recovered,
                "recovered_to_injected_depth_ratio": (
                    depth_ratio
                ),
                "injected_bls_power": (
                    injected_result["best_power"]
                ),
                "original_control_bls_power": (
                    control_result["best_power"]
                ),
                "bls_power_increase": (
                    injected_result["best_power"]
                    - control_result["best_power"]
                ),
                "usable_cadences": (
                    injected_result["valid_cadences"]
                ),
                "baseline_days": (
                    injected_result["baseline_days"]
                ),
                "status": "evaluated",
            }

        except Exception as error:
            row = {
                "source_file": experiment["source_file"],
                "injection_file": experiment["injection_file"],
                "injected_period_days": period,
                "injected_depth_fraction": depth,
                "status": f"error: {error}",
            }

        results.append(row)

        if row["status"] == "evaluated":
            print(
                f"{experiment['source_file']} | "
                f"P={period:g} days | "
                f"Depth={depth * 100:g}% | "
                f"Recovered P="
                f"{row['recovered_period_days']:.5f} days | "
                f"Within 1%="
                f"{row['recovered_within_1pct']}"
            )
        else:
            print(
                f"{experiment['injection_file']} | "
                f"{row['status']}"
            )

    results_df = pd.DataFrame(results)

    csv_path = (
        output_dir / "tess_injection_recovery_results.csv"
    )

    results_df.to_csv(csv_path, index=False)

    successful_rows = results_df[
        results_df["status"] == "evaluated"
    ].copy()

    summary = {
        "project": "THE UNSEEN",
        "evaluation": "TESS synthetic transit injection recovery",
        "method": "Astropy BoxLeastSquares",
        "experiments_attempted": int(len(results_df)),
        "experiments_evaluated": int(len(successful_rows)),
        "recovery_tolerance_relative_period_error": (
            RECOVERY_TOLERANCE
        ),
        "recovery_definition": (
            "Recovered when the strongest BLS period within "
            "the local search window is within 1% of the "
            "injected period."
        ),
        "scientific_caution": (
            "This is a controlled injection-recovery pilot. "
            "Recovery does not establish that a real astronomical "
            "object is a planet. BLS power differences are diagnostic "
            "and are not calibrated false-alarm probabilities."
        ),
    }

    if not successful_rows.empty:

        summary["recovered_experiments"] = int(
            successful_rows["recovered_within_1pct"].sum()
        )

        summary["recovery_rate"] = float(
            successful_rows["recovered_within_1pct"].mean()
        )

        summary["mean_relative_period_error"] = float(
            successful_rows["relative_period_error"].mean()
        )

        summary["results_by_depth"] = {}

        for depth_value, group in successful_rows.groupby(
            "injected_depth_percent"
        ):
            summary["results_by_depth"][str(depth_value)] = {
                "experiments": int(len(group)),
                "recovered": int(
                    group["recovered_within_1pct"].sum()
                ),
                "recovery_rate": float(
                    group["recovered_within_1pct"].mean()
                ),
            }

        summary["results_by_period"] = {}

        for period_value, group in successful_rows.groupby(
            "injected_period_days"
        ):
            summary["results_by_period"][str(period_value)] = {
                "experiments": int(len(group)),
                "recovered": int(
                    group["recovered_within_1pct"].sum()
                ),
                "recovery_rate": float(
                    group["recovered_within_1pct"].mean()
                ),
            }

    summary_path = (
        output_dir / "tess_injection_recovery_summary.json"
    )

    with open(summary_path, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)

    print("\n" + "=" * 70)
    print("RECOVERY EVALUATION COMPLETE")
    print(f"Experiments attempted: {len(results_df)}")
    print(f"Experiments evaluated: {len(successful_rows)}")

    if not successful_rows.empty:
        print(
            "Recovery rate: "
            f"{summary['recovery_rate']:.1%}"
        )

    print(f"CSV results: {csv_path}")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
