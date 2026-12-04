"""
THE UNSEEN - TESS candidate diagnostic master script

Runs the current diagnostic checks for one blind-search candidate:
- loads all processed TESS sectors
- checks predicted transit-event coverage
- measures individual event depths
- compares event depths and odd/even events
- checks the phase-0.5 secondary-eclipse region
- measures out-of-transit variability
- checks depth/uncertainty units and recomputes a descriptive ratio
- writes CSV, JSON and a four-panel diagnostic figure

Important:
This is a diagnostic/vetting tool, not a formal false-alarm-probability
calculation or an independent planet-confirmation pipeline.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


PROJECT_ROOT = Path.cwd()
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SECTOR_DIR = PROCESSED_DIR / "tess"
CANDIDATE_FILE = PROCESSED_DIR / "tess_signal_search" / "tess_blind_search_candidates.csv"
VETTING_FILE = PROCESSED_DIR / "tess_candidate_vetting" / "candidate_vetting_summary.json"
OUTPUT_DIR = PROCESSED_DIR / "tess_master_validation"


def robust_scatter(values: np.ndarray) -> float:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return float("nan")
    median = np.median(values)
    return float(1.4826 * np.median(np.abs(values - median)))


def first_present(record: dict[str, Any], names: list[str], default=None):
    for name in names:
        if name in record and pd.notna(record[name]):
            return record[name]
    return default


def load_candidate(candidate_id: str | None):
    if not CANDIDATE_FILE.exists():
        raise FileNotFoundError(
            f"Candidate file not found: {CANDIDATE_FILE}\n"
            "Run the blind-search script first."
        )

    candidates = pd.read_csv(CANDIDATE_FILE)
    if candidates.empty:
        raise ValueError("The blind-search candidate CSV is empty.")

    if candidate_id:
        matches = candidates[candidates["candidate_id"].astype(str) == candidate_id]
        if matches.empty:
            raise ValueError(f"Candidate {candidate_id!r} was not found in {CANDIDATE_FILE}.")
        row = matches.iloc[0].to_dict()
    else:
        row = candidates.iloc[0].to_dict()

    summary = {}
    if VETTING_FILE.exists():
        try:
            summary = json.loads(VETTING_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            summary = {}

    summary_candidate = summary.get("candidate", {}) if isinstance(summary, dict) else {}

    period = first_present(row, ["period_days", "period"])
    epoch = first_present(
        row,
        ["epoch_btjd", "transit_epoch_btjd", "transit_time_btjd", "epoch", "transit_time"],
        summary_candidate.get("epoch_btjd"),
    )
    duration = first_present(
        row,
        ["transit_duration_hours", "duration_hours", "duration"],
        summary_candidate.get("duration_hours"),
    )

    if period is None or epoch is None or duration is None:
        raise ValueError(
            "Could not determine period, epoch and duration. "
            "The candidate CSV must contain period_days and an epoch/duration column, "
            "or the existing candidate_vetting_summary.json must provide epoch_btjd "
            "and duration_hours."
        )

    return {
        "candidate_id": str(first_present(row, ["candidate_id"], "CANDIDATE_01")),
        "period_days": float(period),
        "epoch_btjd": float(epoch),
        "duration_hours": float(duration),
        "source_row": row,
    }


def parse_bool_series(series: pd.Series) -> np.ndarray:
    if series.dtype == bool:
        return series.to_numpy(dtype=bool)
    values = series.astype(str).str.strip().str.lower()
    return values.isin(["true", "1", "yes", "y"]).to_numpy(dtype=bool)


def load_sector_file(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)

    time_col = next((c for c in ["time", "TIME", "btjd", "time_btjd"] if c in df.columns), None)
    flux_col = next((c for c in ["relative_flux", "normalized_flux", "flux_relative"] if c in df.columns), None)

    if time_col is None or flux_col is None:
        raise ValueError(
            f"{path.name} must contain a time column and relative_flux column. "
            f"Columns found: {list(df.columns)}"
        )

    time = pd.to_numeric(df[time_col], errors="coerce").to_numpy(dtype=float)
    flux = pd.to_numeric(df[flux_col], errors="coerce").to_numpy(dtype=float)
    mask = np.isfinite(time) & np.isfinite(flux)

    usable_col = next(
        (c for c in ["usable_for_initial_analysis", "usable_for_analysis", "usable"] if c in df.columns),
        None,
    )
    if usable_col:
        mask &= parse_bool_series(df[usable_col])
    elif "QUALITY" in df.columns:
        quality = pd.to_numeric(df["QUALITY"], errors="coerce").fillna(1).to_numpy()
        mask &= quality == 0
    elif "quality" in df.columns:
        quality = pd.to_numeric(df["quality"], errors="coerce").fillna(1).to_numpy()
        mask &= quality == 0

    result = pd.DataFrame({"time": time[mask], "flux": flux[mask]})
    result = result.dropna().sort_values("time").drop_duplicates("time").reset_index(drop=True)
    if result.empty:
        raise ValueError(f"No usable time/flux rows found in {path}")
    return result


def load_all_sectors() -> list[tuple[str, pd.DataFrame]]:
    if not SECTOR_DIR.exists():
        raise FileNotFoundError(
            f"Processed TESS directory not found: {SECTOR_DIR}\n"
            "Expected processed sector CSVs under data/processed/tess/."
        )

    paths = sorted(SECTOR_DIR.glob("*_processed.csv"))
    if not paths:
        raise FileNotFoundError(f"No *_processed.csv files found in {SECTOR_DIR}")

    sectors = []
    for path in paths:
        frame = load_sector_file(path)
        sectors.append((path.name, frame))
        print(f"Loaded {path.name}: {len(frame):,} usable cadences")
    return sectors


def expected_centres(start: float, end: float, epoch: float, period: float) -> np.ndarray:
    first_n = math.ceil((start - epoch) / period)
    last_n = math.floor((end - epoch) / period)
    if last_n < first_n:
        return np.array([], dtype=float)
    ns = np.arange(first_n, last_n + 1, dtype=int)
    return epoch + ns * period


def event_measurement(
    frame: pd.DataFrame,
    centre: float,
    duration_days: float,
    event_number: int,
) -> dict[str, Any]:
    t = frame["time"].to_numpy()
    y = frame["flux"].to_numpy()

    half = duration_days / 2.0
    in_mask = np.abs(t - centre) <= half
    baseline_mask = (np.abs(t - centre) >= 1.5 * half) & (np.abs(t - centre) <= 4.0 * half)

    in_values = y[in_mask]
    baseline_values = y[baseline_mask]

    cadence_days = np.median(np.diff(t)) if len(t) > 1 else np.nan
    expected_cadences = max(1.0, duration_days / cadence_days) if np.isfinite(cadence_days) and cadence_days > 0 else np.nan
    coverage_fraction = min(1.0, len(in_values) / expected_cadences) if np.isfinite(expected_cadences) else 0.0

    depth_percent = float("nan")
    if len(in_values) >= 3 and len(baseline_values) >= 5:
        depth_percent = float((np.median(baseline_values) - np.median(in_values)) * 100.0)

    return {
        "event_number": int(event_number),
        "transit_centre_btjd": float(centre),
        "in_transit_cadences": int(len(in_values)),
        "baseline_cadences": int(len(baseline_values)),
        "estimated_coverage_fraction": float(coverage_fraction),
        "event_depth_percent": depth_percent,
        "event_depth_measurable": bool(np.isfinite(depth_percent)),
        "event_type": "odd" if event_number % 2 else "even",
    }


def phase_hours(time: np.ndarray, epoch: float, period: float, phase_offset: float = 0.0) -> np.ndarray:
    phase = ((time - epoch) / period - phase_offset + 0.5) % 1.0 - 0.5
    return phase * period * 24.0


def phase_profile(time: np.ndarray, flux: np.ndarray, x_hours: np.ndarray, bins: int = 100):
    edges = np.linspace(float(np.min(x_hours)), float(np.max(x_hours)), bins + 1)
    centres = (edges[:-1] + edges[1:]) / 2.0
    medians = np.full(bins, np.nan)
    for i in range(bins):
        mask = (x_hours >= edges[i]) & (x_hours < edges[i + 1])
        if np.any(mask):
            medians[i] = np.median(flux[mask])
    return centres, medians


def main():
    parser = argparse.ArgumentParser(description="Run consolidated TESS candidate diagnostic checks.")
    parser.add_argument("--candidate", default=None, help="Candidate ID; defaults to the first blind-search candidate.")
    parser.add_argument("--period", type=float, default=None, help="Optional period override in days.")
    parser.add_argument("--epoch", type=float, default=None, help="Optional transit epoch override in BTJD.")
    parser.add_argument("--duration", type=float, default=None, help="Optional duration override in hours.")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    candidate = load_candidate(args.candidate)
    if args.period is not None:
        candidate["period_days"] = args.period
    if args.epoch is not None:
        candidate["epoch_btjd"] = args.epoch
    if args.duration is not None:
        candidate["duration_hours"] = args.duration

    period = candidate["period_days"]
    epoch = candidate["epoch_btjd"]
    duration_hours = candidate["duration_hours"]
    duration_days = duration_hours / 24.0

    print("\nTHE UNSEEN - TESS MASTER CANDIDATE DIAGNOSTICS")
    print("=" * 76)
    print(f"Candidate: {candidate['candidate_id']}")
    print(f"Period: {period:.9f} days")
    print(f"Epoch: {epoch:.6f} BTJD")
    print(f"Duration: {duration_hours:.3f} hours\n")

    sectors = load_all_sectors()
    all_frames = []
    event_rows = []
    sector_rows = []

    for sector_name, frame in sectors:
        all_frames.append(frame)
        start, end = float(frame["time"].min()), float(frame["time"].max())
        centres = expected_centres(start, end, epoch, period)
        local_events = []

        for n, centre in enumerate(centres):
            measurement = event_measurement(frame, centre, duration_days, int(round((centre - epoch) / period)))
            local_events.append(measurement)
            event_rows.append({"sector": sector_name, **measurement})

        covered = sum(e["estimated_coverage_fraction"] >= 0.80 for e in local_events)
        partial = sum(0 < e["estimated_coverage_fraction"] < 0.80 for e in local_events)
        unobserved = sum(e["estimated_coverage_fraction"] <= 0 for e in local_events)
        measurable = [e["event_depth_percent"] for e in local_events if e["event_depth_measurable"]]
        sector_rows.append({
            "sector": sector_name,
            "usable_cadences": int(len(frame)),
            "predicted_events": int(len(centres)),
            "fully_covered_events": int(covered),
            "partially_covered_events": int(partial),
            "unobserved_events": int(unobserved),
            "measurable_events": int(len(measurable)),
            "median_event_depth_percent": float(np.median(measurable)) if measurable else None,
            "event_depth_robust_scatter_percentage_points": robust_scatter(np.array(measurable)) if measurable else None,
        })

    combined = pd.concat(all_frames, ignore_index=True).sort_values("time").reset_index(drop=True)
    t = combined["time"].to_numpy()
    y = combined["flux"].to_numpy()

    events_df = pd.DataFrame(event_rows)
    measurable_df = events_df[events_df["event_depth_measurable"]].copy()
    depths = measurable_df["event_depth_percent"].to_numpy(dtype=float)

    if len(depths):
        median_depth = float(np.median(depths))
        depth_scatter = robust_scatter(depths)
        # Descriptive uncertainty of the median, not a formal correlated-noise error.
        median_depth_uncertainty = float(1.253 * depth_scatter / np.sqrt(len(depths)))
    else:
        median_depth = float("nan")
        depth_scatter = float("nan")
        median_depth_uncertainty = float("nan")

    odd = measurable_df[measurable_df["event_type"] == "odd"]["event_depth_percent"].to_numpy(dtype=float)
    even = measurable_df[measurable_df["event_type"] == "even"]["event_depth_percent"].to_numpy(dtype=float)
    odd_median = float(np.median(odd)) if len(odd) else None
    even_median = float(np.median(even)) if len(even) else None
    odd_even_difference = abs(odd_median - even_median) if odd_median is not None and even_median is not None else None

    # Transit mask and secondary phase-0.5 mask.
    transit_x = phase_hours(t, epoch, period, 0.0)
    secondary_x = phase_hours(t, epoch, period, 0.5)
    in_transit = np.abs(transit_x) <= duration_hours / 2.0
    secondary_mask = np.abs(secondary_x) <= duration_hours / 2.0
    secondary_baseline_mask = (np.abs(secondary_x) >= 1.5 * duration_hours / 2.0) & (np.abs(secondary_x) <= 4.0 * duration_hours / 2.0)

    secondary_depth_percent = None
    if np.sum(secondary_mask) >= 3 and np.sum(secondary_baseline_mask) >= 5:
        secondary_depth_percent = float(
            (np.median(y[secondary_baseline_mask]) - np.median(y[secondary_mask])) * 100.0
        )

    out_mask = ~in_transit
    out_flux = y[out_mask]
    out_scatter = robust_scatter(out_flux)
    out_std = float(np.std(out_flux)) if len(out_flux) else float("nan")

    # One-day medians provide a descriptive view of slower residual variability.
    day_bins = np.floor(t[out_mask] - np.min(t)).astype(int)
    daily_medians = []
    for day in np.unique(day_bins):
        values = out_flux[day_bins == day]
        if len(values) >= 10:
            daily_medians.append(float(np.median(values)))
    daily_scatter = robust_scatter(np.array(daily_medians)) if daily_medians else float("nan")

    # Unit audit of the original blind-search uncertainty and SNR fields.
    source_row = candidate["source_row"]
    original_depth = first_present(source_row, ["transit_depth_percent", "depth_percent"])
    original_uncertainty = first_present(source_row, ["depth_uncertainty", "transit_depth_uncertainty"])
    original_snr = first_present(source_row, ["depth_snr", "snr"])
    unit_audit = {
        "original_transit_depth_percent": float(original_depth) if original_depth is not None else None,
        "original_depth_uncertainty_value": float(original_uncertainty) if original_uncertainty is not None else None,
        "original_depth_snr_value": float(original_snr) if original_snr is not None else None,
        "ratio_depth_percent_divided_by_uncertainty_value": (
            float(original_depth) / float(original_uncertainty)
            if original_depth is not None and original_uncertainty not in (None, 0) else None
        ),
        "note": (
            "The CSV depth and uncertainty appear to be in matching percentage-point units if "
            "the ratio above is dimensionless. This is a unit-consistency audit only; it is not "
            "a formal detection significance."
        ),
    }

    total_predicted = sum(r["predicted_events"] for r in sector_rows)
    total_full = sum(r["fully_covered_events"] for r in sector_rows)
    total_partial = sum(r["partially_covered_events"] for r in sector_rows)
    total_unobserved = sum(r["unobserved_events"] for r in sector_rows)

    summary = {
        "candidate": {
            "candidate_id": candidate["candidate_id"],
            "period_days": period,
            "epoch_btjd": epoch,
            "duration_hours": duration_hours,
        },
        "data": {
            "sector_count": len(sectors),
            "usable_cadences": int(len(combined)),
            "time_baseline_days": float(np.max(t) - np.min(t)),
        },
        "event_coverage": {
            "predicted_events_across_sector_time_ranges": int(total_predicted),
            "fully_covered_events": int(total_full),
            "partially_covered_events": int(total_partial),
            "unobserved_events": int(total_unobserved),
            "measurable_event_depths": int(len(depths)),
        },
        "event_depth_consistency": {
            "median_event_depth_percent": median_depth,
            "robust_event_depth_scatter_percentage_points": depth_scatter,
            "descriptive_median_uncertainty_percentage_points": median_depth_uncertainty,
        },
        "odd_even_comparison": {
            "odd_event_count": int(len(odd)),
            "odd_median_depth_percent": odd_median,
            "even_event_count": int(len(even)),
            "even_median_depth_percent": even_median,
            "absolute_depth_difference_percentage_points": odd_even_difference,
            "interpretation": "Descriptive only; not a formal odd-even significance test.",
        },
        "secondary_eclipse_diagnostic": {
            "secondary_cadences": int(np.sum(secondary_mask)),
            "baseline_cadences": int(np.sum(secondary_baseline_mask)),
            "secondary_depth_percent": secondary_depth_percent,
            "interpretation": "Exploratory phase-0.5 diagnostic; not proof of a secondary eclipse.",
        },
        "out_of_transit_variability": {
            "cadences": int(len(out_flux)),
            "standard_deviation": out_std,
            "robust_scatter": out_scatter,
            "one_day_median_count": int(len(daily_medians)),
            "one_day_median_robust_scatter": daily_scatter,
            "interpretation": "Descriptive residual variability; correlated noise and stellar variability are not fully modelled.",
        },
        "blind_search_depth_uncertainty_unit_audit": unit_audit,
        "sector_results": sector_rows,
        "limitations": [
            "Candidate parameters were selected by the blind search; these diagnostics are not independent of candidate selection.",
            "Events without observations are unobserved, not non-detections.",
            "Partial event coverage can bias measured event depths.",
            "Depth uncertainty summaries use descriptive robust scatter and do not fully model correlated noise.",
            "Odd-even and secondary-phase checks are exploratory diagnostics.",
            "No formal false-alarm probability is calculated.",
            "This script does not independently confirm a planet or rule out an eclipsing binary.",
        ],
    }

    # Save tabular results.
    events_path = OUTPUT_DIR / "master_transit_event_measurements.csv"
    sectors_path = OUTPUT_DIR / "master_sector_summary.csv"
    summary_path = OUTPUT_DIR / "master_validation_summary.json"
    events_df.to_csv(events_path, index=False)
    pd.DataFrame(sector_rows).to_csv(sectors_path, index=False)
    summary_path.write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")

    # Four-panel plot.
    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    fig.suptitle(
        f"THE UNSEEN - TESS Candidate Diagnostic Summary\n"
        f"{candidate['candidate_id']} | Period = {period:.9f} days",
        fontsize=15,
    )

    # Transit phase fold.
    ax = axes[0, 0]
    x = transit_x
    view = np.abs(x) <= 6.0
    ax.scatter(x[view], y[view], s=2, alpha=0.12, label="Individual cadences")
    bx, by = phase_profile(t[view], y[view], x[view], bins=100)
    ax.plot(bx, by, linewidth=1.8, label="Phase-bin median")
    ax.axvline(-duration_hours / 2, linestyle="--", linewidth=1)
    ax.axvline(duration_hours / 2, linestyle="--", linewidth=1)
    ax.axvline(0, linestyle=":", linewidth=1)
    ax.set_title("Primary transit")
    ax.set_xlabel("Hours from transit centre")
    ax.set_ylabel("Relative flux")
    ax.legend()

    # Event depths.
    ax = axes[0, 1]
    if len(measurable_df):
        odd_df = measurable_df[measurable_df["event_type"] == "odd"]
        even_df = measurable_df[measurable_df["event_type"] == "even"]
        ax.scatter(odd_df["event_number"], odd_df["event_depth_percent"], label="Odd events")
        ax.scatter(even_df["event_number"], even_df["event_depth_percent"], marker="s", label="Even events")
        ax.axhline(median_depth, linestyle="--", label="Median event depth")
    ax.set_title("Individual transit-event depths")
    ax.set_xlabel("Transit event number")
    ax.set_ylabel("Measured depth (%)")
    ax.legend()

    # Odd/even phase-folded curves.
    ax = axes[1, 0]
    for label, subset in [("Odd events", odd), ("Even events", even)]:
        event_numbers = measurable_df.loc[measurable_df["event_type"] == ("odd" if label.startswith("Odd") else "even"), "event_number"].to_numpy()
        if len(event_numbers):
            mask = np.isin(np.rint((t - epoch) / period).astype(int), event_numbers)
            local_x = transit_x[mask]
            local_y = y[mask]
            local_view = np.abs(local_x) <= 6.0
            px, py = phase_profile(t[mask][local_view], local_y[local_view], local_x[local_view], bins=80)
            ax.plot(px, py, label=label)
    ax.axvline(-duration_hours / 2, linestyle="--", linewidth=1)
    ax.axvline(duration_hours / 2, linestyle="--", linewidth=1)
    ax.axvline(0, linestyle=":", linewidth=1)
    ax.set_title("Odd-even phase-folded comparison")
    ax.set_xlabel("Hours from transit centre")
    ax.set_ylabel("Relative flux")
    ax.legend()

    # Secondary phase.
    ax = axes[1, 1]
    sec_view = np.abs(secondary_x) <= 6.0
    ax.scatter(secondary_x[sec_view], y[sec_view], s=2, alpha=0.12, label="Individual cadences")
    sx, sy = phase_profile(t[sec_view], y[sec_view], secondary_x[sec_view], bins=100)
    ax.plot(sx, sy, linewidth=1.8, label="Phase-bin median")
    ax.axvline(-duration_hours / 2, linestyle="--", linewidth=1)
    ax.axvline(duration_hours / 2, linestyle="--", linewidth=1)
    ax.axvline(0, linestyle=":", linewidth=1)
    ax.set_title("Secondary-phase diagnostic (phase 0.5)")
    ax.set_xlabel("Hours from secondary phase centre")
    ax.set_ylabel("Relative flux")
    ax.legend()

    for ax in axes.flat:
        ax.grid(True, alpha=0.25)

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    plot_path = OUTPUT_DIR / "master_validation_diagnostics.png"
    fig.savefig(plot_path, dpi=180, bbox_inches="tight")
    plt.close(fig)

    print("\nMASTER DIAGNOSTIC RESULTS")
    print("=" * 76)
    print(f"Predicted events across sector ranges: {total_predicted}")
    print(f"Fully covered events:                 {total_full}")
    print(f"Partially covered events:             {total_partial}")
    print(f"Unobserved events:                    {total_unobserved}")
    print(f"Measurable event depths:              {len(depths)}")
    print(f"Median event depth:                   {median_depth:.5f}%")
    print(f"Robust event-depth scatter:           {depth_scatter:.5f} percentage points")
    print(f"Odd/even median-depth difference:     {odd_even_difference if odd_even_difference is not None else float('nan'):.5f} percentage points")
    print(f"Out-of-transit robust scatter:        {out_scatter:.7f}")
    print("\nSECTOR SUMMARY")
    print("-" * 76)
    for item in sector_rows:
        print(
            f"{item['sector']}: {item['usable_cadences']:,} cadences | "
            f"{item['fully_covered_events']}/{item['predicted_events']} fully covered | "
            f"{item['partially_covered_events']} partial | "
            f"{item['unobserved_events']} unobserved | "
            f"median depth={item['median_event_depth_percent']}"
        )

    print("\nFILES SAVED")
    print("-" * 76)
    print(events_path.resolve())
    print(sectors_path.resolve())
    print(summary_path.resolve())
    print(plot_path.resolve())
    print("\nCompleted. These are consolidated diagnostics, not a formal false-alarm")
    print("calculation or independent planet confirmation.")


if __name__ == "__main__":
    main()
