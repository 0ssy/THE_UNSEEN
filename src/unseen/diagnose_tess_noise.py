
"""Diagnose noise and transit-depth measurements in processed TESS data."""

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data" / "processed" / "tess"
CANDIDATE_FILE = (
    ROOT
    / "data"
    / "processed"
    / "tess_signal_search"
    / "tess_blind_search_candidates.csv"
)

MAD_FACTOR = 1.4826


def robust_scatter(values):
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]

    if len(values) == 0:
        return float("nan")

    median = np.median(values)
    return float(MAD_FACTOR * np.median(np.abs(values - median)))


def load_sector(file_path):
    frame = pd.read_csv(file_path)

    time = pd.to_numeric(frame["time"], errors="coerce")
    flux = pd.to_numeric(frame["relative_flux"], errors="coerce")

    valid = np.isfinite(time) & np.isfinite(flux)

    if "usable_for_initial_analysis" in frame.columns:
        valid &= (
            frame["usable_for_initial_analysis"]
            .fillna(False)
            .astype(bool)
        )
    elif "usable_for_analysis" in frame.columns:
        valid &= (
            frame["usable_for_analysis"]
            .fillna(False)
            .astype(bool)
        )

    return (
        time[valid].to_numpy(dtype=float),
        flux[valid].to_numpy(dtype=float),
    )


def main():
    if not DATA_DIR.exists():
        raise FileNotFoundError(f"Missing directory: {DATA_DIR}")

    if not CANDIDATE_FILE.exists():
        raise FileNotFoundError(
            f"Missing candidate results: {CANDIDATE_FILE}"
        )

    candidates = pd.read_csv(CANDIDATE_FILE)

    if candidates.empty:
        raise ValueError("Candidate file contains no candidates.")

    candidate = candidates.iloc[0]

    period = float(candidate["period_days"])
    duration_hours = float(candidate["transit_duration_hours"])
    transit_epoch = float(
        candidate["reference_transit_time_btjd"]
    )

    duration_days = duration_hours / 24.0

    print("\nCandidate used for diagnostic")
    print(f"Period: {period:.9f} days")
    print(f"Duration: {duration_hours:.3f} hours")
    print(f"Reference transit time: {transit_epoch:.9f}")

    all_times = []
    all_fluxes = []

    print("\nSECTOR NOISE SUMMARY")
    print("-" * 85)

    files = sorted(DATA_DIR.glob("*.csv"))

    for file_path in files:
        time, flux = load_sector(file_path)

        if len(time) == 0:
            continue

        scatter = robust_scatter(flux)
        standard_deviation = float(np.std(flux))
        median_flux = float(np.median(flux))

        all_times.append(time)
        all_fluxes.append(flux)

        print(
            f"{file_path.name}\n"
            f"  Cadences: {len(time):,}\n"
            f"  Median relative flux: {median_flux:.8f}\n"
            f"  Standard deviation: {standard_deviation:.8f}\n"
            f"  Robust scatter (MAD): {scatter:.8f}\n"
        )

    if not all_times:
        raise ValueError("No usable light curves were found.")

    time = np.concatenate(all_times)
    flux = np.concatenate(all_fluxes)

    order = np.argsort(time)
    time = time[order]
    flux = flux[order]

    phase = ((time - transit_epoch + period / 2) % period) - period / 2

    in_transit = np.abs(phase) <= duration_days / 2
    out_of_transit = ~in_transit

    transit_flux = flux[in_transit]
    outside_flux = flux[out_of_transit]

    if len(transit_flux) == 0 or len(outside_flux) == 0:
        raise ValueError("Insufficient transit or out-of-transit data.")

    baseline_flux = float(np.median(outside_flux))
    transit_median = float(np.median(transit_flux))

    measured_depth = baseline_flux - transit_median

    outside_scatter = robust_scatter(outside_flux)
    transit_scatter = robust_scatter(transit_flux)

    print("\nCOMBINED LIGHT-CURVE DIAGNOSTIC")
    print("-" * 85)
    print(f"Total cadences: {len(time):,}")
    print(f"In-transit cadences: {len(transit_flux):,}")
    print(f"Out-of-transit cadences: {len(outside_flux):,}")
    print(f"Out-of-transit median flux: {baseline_flux:.8f}")
    print(f"In-transit median flux: {transit_median:.8f}")
    print(f"Measured median depth: {measured_depth:.8f}")
    print(f"Measured depth percent: {measured_depth * 100:.6f}%")
    print(f"Out-of-transit robust scatter: {outside_scatter:.8f}")
    print(f"In-transit robust scatter: {transit_scatter:.8f}")

    if outside_scatter > 0:
        simple_depth_ratio = measured_depth / outside_scatter
        print(
            "Depth / out-of-transit scatter "
            f"(diagnostic only): {simple_depth_ratio:.4f}"
        )

    print("\nIMPORTANT")
    print(
        "These are descriptive scatter measurements, not a formal "
        "transit detection significance or false-alarm probability."
    )
    print(
        "The phase-window calculation uses the candidate's fitted "
        "period, epoch and duration. It is not an independent validation."
    )


if __name__ == "__main__":
    main()
