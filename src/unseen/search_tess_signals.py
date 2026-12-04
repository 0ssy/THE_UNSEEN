
"""Blind search for periodic transit-like signals in processed TESS light curves.

This is an exploratory candidate search, not an automated planet confirmation
pipeline. It searches a broad period range without assuming a known planet.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from astropy.timeseries import BoxLeastSquares


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed" / "tess"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "tess_signal_search"

# Transit durations tested by BLS, in hours.
DEFAULT_DURATIONS_HOURS = [1.0, 2.0, 3.0, 4.0, 5.0]


def load_light_curves(data_dir: Path) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Load and combine all processed sector CSV files."""

    if not data_dir.exists():
        raise FileNotFoundError(
            f"Processed TESS directory was not found: {data_dir}"
        )

    csv_files = sorted(data_dir.glob("*.csv"))

    if not csv_files:
        raise FileNotFoundError(
            f"No processed CSV files were found in {data_dir}"
        )

    time_parts = []
    flux_parts = []
    loaded_files = []

    for file_path in csv_files:
        frame = pd.read_csv(file_path)

        required_columns = {"time", "relative_flux"}
        missing = required_columns - set(frame.columns)

        if missing:
            print(
                f"Skipping {file_path.name}: missing columns "
                f"{', '.join(sorted(missing))}"
            )
            continue

        time = pd.to_numeric(frame["time"], errors="coerce").to_numpy()
        flux = pd.to_numeric(
            frame["relative_flux"], errors="coerce"
        ).to_numpy()

        valid = np.isfinite(time) & np.isfinite(flux)

        # Respect the preprocessing selection mask when it is available.
        if "usable_for_initial_analysis" in frame.columns:
            usable = (
                frame["usable_for_initial_analysis"]
                .fillna(False)
                .astype(bool)
                .to_numpy()
            )
            valid &= usable
        elif "usable_for_analysis" in frame.columns:
            usable = (
                frame["usable_for_analysis"]
                .fillna(False)
                .astype(bool)
                .to_numpy()
            )
            valid &= usable

        time = time[valid]
        flux = flux[valid]

        if len(time) == 0:
            print(f"Skipping {file_path.name}: no usable cadences")
            continue

        time_parts.append(time)
        flux_parts.append(flux)
        loaded_files.append(file_path.name)

        print(
            f"Loaded {file_path.name}: "
            f"{len(time):,} usable cadences"
        )

    if not time_parts:
        raise ValueError(
            "No usable light-curve data was loaded. "
            "Check the processed CSV column names and selection masks."
        )

    combined_time = np.concatenate(time_parts)
    combined_flux = np.concatenate(flux_parts)

    order = np.argsort(combined_time)
    combined_time = combined_time[order]
    combined_flux = combined_flux[order]

    # Remove duplicate timestamps, if any.
    unique_time, unique_indices = np.unique(
        combined_time, return_index=True
    )
    combined_flux = combined_flux[unique_indices]
    combined_time = unique_time

    return combined_time, combined_flux, loaded_files


def find_local_maxima(values: np.ndarray) -> np.ndarray:
    """Return indices of local maxima without requiring SciPy."""

    if len(values) < 3:
        return np.array([], dtype=int)

    left = values[1:-1] > values[:-2]
    right = values[1:-1] >= values[2:]

    return np.flatnonzero(left & right) + 1


def is_harmonic_of_existing(
    period: float,
    existing_periods: list[float],
    tolerance: float = 0.01,
) -> bool:
    """Flag candidates close to simple period harmonics."""

    for existing in existing_periods:
        ratio = period / existing

        for harmonic in (0.5, 1.0, 2.0, 3.0, 1.0 / 3.0):
            if abs(ratio - harmonic) / harmonic <= tolerance:
                return True

    return False


def count_observed_transits(
    time: np.ndarray,
    period: float,
    transit_time: float,
) -> int:
    """Count distinct predicted transit events with observed cadences."""

    transit_numbers = np.floor(
        (time - transit_time) / period + 0.5
    ).astype(int)

    return int(len(np.unique(transit_numbers)))


def run_search(
    data_dir: Path,
    output_dir: Path,
    minimum_period: float,
    maximum_period: float,
    top_n: int,
    frequency_factor: float,
) -> None:
    """Run a broad BLS search and save ranked candidate peaks."""

    if minimum_period <= 0:
        raise ValueError("Minimum period must be greater than zero.")

    if maximum_period <= minimum_period:
        raise ValueError(
            "Maximum period must be greater than minimum period."
        )

    time, flux, loaded_files = load_light_curves(data_dir)

    baseline = float(np.max(time) - np.min(time))

    if baseline <= 0:
        raise ValueError("The combined time baseline is not positive.")

    if maximum_period > baseline / 2:
        print(
            "WARNING: The requested maximum period is longer than "
            "half the combined time baseline. Such periods may have "
            "too few observed transits for reliable interpretation."
        )

    print("\nCombined light curve")
    print(f"Usable cadences: {len(time):,}")
    print(f"Time baseline: {baseline:.3f} days")
    print(
        f"Searching periods from {minimum_period:.3f} "
        f"to {maximum_period:.3f} days"
    )

    durations = np.array(DEFAULT_DURATIONS_HOURS) / 24.0

    model = BoxLeastSquares(time, flux)

    periods = model.autoperiod(
        durations,
        minimum_period=minimum_period,
        maximum_period=maximum_period,
        minimum_n_transit=3,
        frequency_factor=frequency_factor,
    )

    print(f"BLS period grid: {len(periods):,} trial periods")
    print("Running BLS period search...")

    results = model.power(
        periods,
        durations,
        objective="snr",
        oversample=10,
    )

    power = np.asarray(results.power, dtype=float)
    finite = np.isfinite(power)

    if not np.any(finite):
        raise RuntimeError("BLS returned no finite periodogram values.")

    local_peaks = find_local_maxima(power)
    local_peaks = local_peaks[finite[local_peaks]]

    # Include the global maximum even if it lies at a grid boundary.
    global_peak = int(np.nanargmax(power))
    peak_indices = np.unique(
        np.concatenate([local_peaks, np.array([global_peak])])
    )

    # Rank peaks by BLS signal-to-noise.
    depth_snr = np.asarray(results.depth_snr, dtype=float)
    peak_indices = sorted(
        peak_indices,
        key=lambda index: (
            depth_snr[index]
            if np.isfinite(depth_snr[index])
            else -np.inf
        ),
        reverse=True,
    )

    candidates = []
    accepted_periods = []

    for index in peak_indices:
        period = float(results.period[index])
        duration = float(results.duration[index])
        transit_time = float(results.transit_time[index])
        depth = float(results.depth[index])
        depth_err = float(results.depth_err[index])
        snr = float(depth_snr[index])
        bls_power = float(power[index])

        if not np.isfinite(snr) or not np.isfinite(depth):
            continue

        if depth <= 0:
            continue

        harmonic_flag = is_harmonic_of_existing(
            period, accepted_periods
        )

        observed_transits = count_observed_transits(
            time, period, transit_time
        )

        candidates.append(
            {
                "candidate_id": f"CANDIDATE_{len(candidates) + 1:02d}",
                "period_days": period,
                "period_hours": period * 24.0,
                "transit_duration_hours": duration * 24.0,
                "transit_depth_fraction": depth,
                "transit_depth_percent": depth * 100.0,
                "depth_uncertainty": depth_err,
                "depth_snr": snr,
                "bls_power": bls_power,
                "reference_transit_time_btjd": transit_time,
                "observed_transit_events": observed_transits,
                "possible_harmonic_of_higher_ranked_candidate": harmonic_flag,
            }
        )

        if not harmonic_flag:
            accepted_periods.append(period)

        if len(candidates) >= top_n:
            break

    output_dir.mkdir(parents=True, exist_ok=True)

    results_path = output_dir / "tess_blind_search_candidates.csv"
    summary_path = output_dir / "tess_blind_search_summary.json"

    candidate_frame = pd.DataFrame(candidates)
    candidate_frame.to_csv(results_path, index=False)

    summary = {
        "search_type": "Blind periodic transit-like signal search",
        "method": "Astropy BoxLeastSquares",
        "input_directory": str(data_dir),
        "input_files": loaded_files,
        "usable_cadences": int(len(time)),
        "time_baseline_days": baseline,
        "minimum_period_days": minimum_period,
        "maximum_period_days": maximum_period,
        "duration_grid_hours": DEFAULT_DURATIONS_HOURS,
        "frequency_factor": frequency_factor,
        "period_grid_size": int(len(periods)),
        "candidate_count": int(len(candidates)),
        "important_limitations": [
            "This is an exploratory transit-like signal search, not planet confirmation.",
            "The search uses one combined light curve from the available TESS sectors.",
            "The BLS periodogram can contain aliases, harmonics, and instrumental signals.",
            "The candidate list requires independent vetting and catalogue comparison.",
            "The period range and duration grid limit which signals can be found.",
            "The current search does not establish detection completeness or false-alarm rates.",
        ],
        "candidate_results_csv": str(results_path),
    }

    with summary_path.open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)

    print("\nSearch completed.")
    print(f"Candidate results: {results_path}")
    print(f"Search summary: {summary_path}")

    if candidate_frame.empty:
        print("No candidate peaks were produced.")
        return

    print("\nTop transit-like candidate peaks:")
    display_columns = [
        "candidate_id",
        "period_days",
        "transit_depth_percent",
        "transit_duration_hours",
        "depth_snr",
        "observed_transit_events",
        "possible_harmonic_of_higher_ranked_candidate",
    ]

    print(
        candidate_frame[display_columns].to_string(
            index=False,
            formatters={
                "period_days": "{:.6f}".format,
                "transit_depth_percent": "{:.4f}".format,
                "transit_duration_hours": "{:.2f}".format,
                "depth_snr": "{:.2f}".format,
            },
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Blindly search processed TESS light curves "
            "for periodic transit-like signals."
        )
    )

    parser.add_argument(
        "--data-dir",
        type=Path,
        default=PROCESSED_DIR,
        help="Directory containing processed sector CSV files.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUT_DIR,
        help="Directory for candidate CSV and summary JSON.",
    )

    parser.add_argument(
        "--min-period",
        type=float,
        default=0.5,
        help="Minimum period in days. Default: 0.5.",
    )

    parser.add_argument(
        "--max-period",
        type=float,
        default=13.0,
        help="Maximum period in days. Default: 13.0.",
    )

    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Maximum number of candidate peaks to report.",
    )

    parser.add_argument(
        "--frequency-factor",
        type=float,
        default=1.0,
        help="BLS period-grid spacing factor. Smaller is finer.",
    )

    args = parser.parse_args()

    if args.top < 1:
        parser.error("--top must be at least 1.")

    if args.frequency_factor <= 0:
        parser.error("--frequency-factor must be greater than zero.")

    run_search(
        data_dir=args.data_dir,
        output_dir=args.output_dir,
        minimum_period=args.min_period,
        maximum_period=args.max_period,
        top_n=args.top,
        frequency_factor=args.frequency_factor,
    )


if __name__ == "__main__":
    main()
