
"""Validate a blind-search TESS candidate across individual sectors.

This script:
- Loads the processed TESS sector light curves.
- Reads the strongest candidate from the blind-search results.
- Phase-folds each sector using the same period and epoch.
- Measures sector-level transit depth and robust scatter.
- Counts observed and expected transit events.
- Compares individual sectors with the combined light curve.
- Saves plots, CSV results and a JSON report.

These are diagnostic measurements, not formal planet confirmation
or false-alarm probability calculations.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib.pyplot as plt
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

OUTPUT_DIR = (
    ROOT
    / "data"
    / "processed"
    / "tess_sector_validation"
)

MAD_FACTOR = 1.4826

PHASE_WINDOW_HOURS = 6.0
BIN_WIDTH_HOURS = 0.10
MIN_POINTS_PER_BIN = 3


def json_safe(value):
    """Convert NumPy values and non-finite floats to JSON-safe values."""

    if isinstance(value, (np.integer,)):
        return int(value)

    if isinstance(value, (np.floating, float)):
        if not np.isfinite(value):
            return None
        return float(value)

    if isinstance(value, (np.bool_,)):
        return bool(value)

    return value


def robust_scatter(values):
    """Calculate robust scatter using the median absolute deviation."""

    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]

    if len(values) == 0:
        return float("nan")

    median = np.median(values)

    return float(
        MAD_FACTOR * np.median(np.abs(values - median))
    )


def read_usable_mask(frame):
    """Interpret the optional preprocessing selection column safely."""

    for column in (
        "usable_for_initial_analysis",
        "usable_for_analysis",
    ):
        if column in frame.columns:
            values = frame[column]

            if pd.api.types.is_bool_dtype(values):
                return values.fillna(False).to_numpy(dtype=bool)

            return (
                values.astype(str)
                .str.strip()
                .str.lower()
                .isin(["true", "1", "yes"])
                .to_numpy()
            )

    return np.ones(len(frame), dtype=bool)


def extract_sector_number(filename):
    """Extract sector number from a processed TESS filename."""

    match = re.search(r"sector[_-](\d+)", filename, re.IGNORECASE)

    if match:
        return int(match.group(1))

    return None


def load_sector(file_path):
    """Load one processed sector and apply its usability mask."""

    frame = pd.read_csv(file_path)

    required = {"time", "relative_flux"}
    missing = required - set(frame.columns)

    if missing:
        raise ValueError(
            f"{file_path.name} is missing columns: "
            f"{', '.join(sorted(missing))}"
        )

    time = pd.to_numeric(
        frame["time"], errors="coerce"
    ).to_numpy(dtype=float)

    flux = pd.to_numeric(
        frame["relative_flux"], errors="coerce"
    ).to_numpy(dtype=float)

    valid = np.isfinite(time) & np.isfinite(flux)
    valid &= read_usable_mask(frame)

    time = time[valid]
    flux = flux[valid]

    order = np.argsort(time)

    return time[order], flux[order]


def calculate_phase(time, period, epoch):
    """Calculate phase in hours relative to predicted transit centre."""

    phase_days = (
        (time - epoch + period / 2) % period
    ) - period / 2

    return phase_days * 24.0


def count_transit_events(
    time,
    period,
    epoch,
    duration_days,
):
    """Count predicted transit events with observed in-transit cadences."""

    if len(time) == 0:
        return 0, 0

    first_number = int(
        np.floor((np.min(time) - epoch) / period)
    ) - 1

    last_number = int(
        np.ceil((np.max(time) - epoch) / period)
    ) + 1

    transit_numbers = np.arange(
        first_number,
        last_number + 1,
    )

    transit_centres = epoch + transit_numbers * period

    expected = (
        (transit_centres >= np.min(time))
        & (transit_centres <= np.max(time))
    )

    expected_count = int(np.count_nonzero(expected))

    nearest_numbers = np.rint(
        (time - epoch) / period
    ).astype(int)

    nearest_centres = epoch + nearest_numbers * period

    in_transit = (
        np.abs(time - nearest_centres)
        <= duration_days / 2
    )

    observed_count = int(
        len(np.unique(nearest_numbers[in_transit]))
    )

    return observed_count, expected_count


def calculate_sector_metrics(
    name,
    time,
    flux,
    period,
    epoch,
    duration_hours,
):
    """Calculate transit and noise measurements for one sector."""

    duration_days = duration_hours / 24.0

    phase_hours = calculate_phase(
        time, period, epoch
    )

    in_transit = (
        np.abs(phase_hours) <= duration_hours / 2
    )

    local_window = (
        np.abs(phase_hours) <= PHASE_WINDOW_HOURS
    )

    local_out = local_window & ~in_transit
    local_in = local_window & in_transit

    in_flux = flux[local_in]
    out_flux = flux[local_out]

    if len(in_flux) > 0 and len(out_flux) > 0:
        in_median = float(np.median(in_flux))
        out_median = float(np.median(out_flux))

        depth = out_median - in_median

        local_out_scatter = robust_scatter(out_flux)
        in_scatter = robust_scatter(in_flux)

        # This is only a white-noise diagnostic approximation.
        approximate_depth_error = (
            local_out_scatter
            * np.sqrt(
                1 / len(in_flux) + 1 / len(out_flux)
            )
        )

        if approximate_depth_error > 0:
            approximate_snr = (
                depth / approximate_depth_error
            )
        else:
            approximate_snr = float("nan")

    else:
        in_median = float("nan")
        out_median = float("nan")
        depth = float("nan")
        local_out_scatter = float("nan")
        in_scatter = float("nan")
        approximate_depth_error = float("nan")
        approximate_snr = float("nan")

    observed_events, expected_events = count_transit_events(
        time,
        period,
        epoch,
        duration_days,
    )

    if expected_events > 0:
        event_coverage = observed_events / expected_events
    else:
        event_coverage = float("nan")

    return {
        "sector": name,
        "cadences": len(time),
        "time_start_btjd": float(np.min(time)),
        "time_end_btjd": float(np.max(time)),
        "time_baseline_days": float(np.max(time) - np.min(time)),
        "observed_transit_events": observed_events,
        "expected_transit_events": expected_events,
        "transit_event_coverage": event_coverage,
        "in_transit_cadences_local": len(in_flux),
        "out_of_transit_cadences_local": len(out_flux),
        "transit_median_flux": in_median,
        "out_of_transit_median_flux": out_median,
        "measured_depth_fraction": depth,
        "measured_depth_percent": depth * 100,
        "in_transit_robust_scatter": in_scatter,
        "out_of_transit_robust_scatter": local_out_scatter,
        "approximate_depth_error_white_noise": approximate_depth_error,
        "approximate_depth_snr_white_noise": approximate_snr,
    }


def phase_bin(phase_hours, flux):
    """Calculate phase-bin medians for plotting."""

    edges = np.arange(
        -PHASE_WINDOW_HOURS,
        PHASE_WINDOW_HOURS + BIN_WIDTH_HOURS,
        BIN_WIDTH_HOURS,
    )

    centres = []
    medians = []
    counts = []

    for left, right in zip(edges[:-1], edges[1:]):
        selected = (
            (phase_hours >= left)
            & (phase_hours < right)
        )

        count = int(np.count_nonzero(selected))

        if count < MIN_POINTS_PER_BIN:
            continue

        centres.append((left + right) / 2)
        medians.append(float(np.median(flux[selected])))
        counts.append(count)

    return centres, medians, counts


def plot_sector(
    axis,
    name,
    time,
    flux,
    period,
    epoch,
    duration_hours,
    metrics,
):
    """Plot individual observations and phase-bin medians."""

    phase_hours = calculate_phase(
        time, period, epoch
    )

    selected = (
        np.abs(phase_hours) <= PHASE_WINDOW_HOURS
    )

    plot_phase = phase_hours[selected]
    plot_flux = flux[selected]

    axis.scatter(
        plot_phase,
        plot_flux,
        s=3,
        alpha=0.15,
        label="Individual cadences",
    )

    centres, medians, _ = phase_bin(
        plot_phase,
        plot_flux,
    )

    if centres:
        axis.plot(
            centres,
            medians,
            linewidth=1.8,
            label="Phase-bin median",
        )

    axis.axvline(
        -duration_hours / 2,
        linestyle="--",
        linewidth=1,
    )

    axis.axvline(
        duration_hours / 2,
        linestyle="--",
        linewidth=1,
    )

    axis.axvline(
        0,
        linestyle=":",
        linewidth=1,
    )

    depth = metrics["measured_depth_percent"]
    events = metrics["observed_transit_events"]
    expected = metrics["expected_transit_events"]

    axis.set_title(
        f"{name}: {events}/{expected} events, "
        f"depth={depth:.3f}%"
        if np.isfinite(depth)
        else f"{name}: insufficient local coverage"
    )

    axis.set_xlim(
        -PHASE_WINDOW_HOURS,
        PHASE_WINDOW_HOURS,
    )

    axis.set_xlabel("Hours from predicted transit centre")
    axis.set_ylabel("Relative flux")
    axis.grid(alpha=0.25)


def run_validation():
    if not DATA_DIR.exists():
        raise FileNotFoundError(
            f"Processed TESS directory not found: {DATA_DIR}"
        )

    if not CANDIDATE_FILE.exists():
        raise FileNotFoundError(
            f"Candidate file not found: {CANDIDATE_FILE}"
        )

    candidates = pd.read_csv(CANDIDATE_FILE)

    if candidates.empty:
        raise ValueError("Candidate file is empty.")

    candidate = candidates.iloc[0]

    period = float(candidate["period_days"])
    epoch = float(
        candidate["reference_transit_time_btjd"]
    )
    duration_hours = float(
        candidate["transit_duration_hours"]
    )

    if period <= 0 or duration_hours <= 0:
        raise ValueError("Candidate period and duration must be positive.")

    files = sorted(DATA_DIR.glob("*.csv"))

    if not files:
        raise FileNotFoundError(
            f"No processed sector CSV files found in {DATA_DIR}"
        )

    sectors = []
    all_times = []
    all_fluxes = []

    print("\nTESS CANDIDATE SECTOR VALIDATION")
    print("=" * 75)
    print(f"Candidate period: {period:.9f} days")
    print(f"Transit epoch: {epoch:.9f} BTJD")
    print(f"Transit duration: {duration_hours:.3f} hours")

    for file_path in files:
        time, flux = load_sector(file_path)

        if len(time) == 0:
            print(f"Skipping {file_path.name}: no usable cadences")
            continue

        sector_number = extract_sector_number(file_path.name)

        if sector_number is not None:
            name = f"Sector {sector_number}"
        else:
            name = file_path.stem

        metrics = calculate_sector_metrics(
            name,
            time,
            flux,
            period,
            epoch,
            duration_hours,
        )

        sectors.append({
            "name": name,
            "time": time,
            "flux": flux,
            "metrics": metrics,
        })

        all_times.append(time)
        all_fluxes.append(flux)

        print(
            f"\n{name}: {len(time):,} cadences, "
            f"{metrics['observed_transit_events']}/"
            f"{metrics['expected_transit_events']} observed events"
        )

    if not sectors:
        raise ValueError("No usable sector data was loaded.")

    combined_time = np.concatenate(all_times)
    combined_flux = np.concatenate(all_fluxes)

    order = np.argsort(combined_time)
    combined_time = combined_time[order]
    combined_flux = combined_flux[order]

    # Remove duplicate timestamps.
    unique_time, unique_indices = np.unique(
        combined_time,
        return_index=True,
    )

    combined_time = unique_time
    combined_flux = combined_flux[unique_indices]

    combined_metrics = calculate_sector_metrics(
        "Combined",
        combined_time,
        combined_flux,
        period,
        epoch,
        duration_hours,
    )

    metrics_rows = [
        sector["metrics"] for sector in sectors
    ]

    metrics_rows.append(combined_metrics)

    metrics_frame = pd.DataFrame(metrics_rows)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    csv_path = (
        OUTPUT_DIR / "tess_sector_validation_metrics.csv"
    )

    json_path = (
        OUTPUT_DIR / "tess_sector_validation_summary.json"
    )

    plot_path = (
        OUTPUT_DIR / "tess_sector_validation.png"
    )

    metrics_frame.to_csv(csv_path, index=False)

    # Six panels: five sectors and the combined data.
    fig, axes = plt.subplots(
        3,
        2,
        figsize=(15, 15),
        sharex=True,
    )

    flat_axes = axes.flatten()

    for index, sector in enumerate(sectors):
        plot_sector(
            flat_axes[index],
            sector["name"],
            sector["time"],
            sector["flux"],
            period,
            epoch,
            duration_hours,
            sector["metrics"],
        )

    plot_sector(
        flat_axes[len(sectors)],
        "Combined",
        combined_time,
        combined_flux,
        period,
        epoch,
        duration_hours,
        combined_metrics,
    )

    # Hide unused panels if fewer than five sectors are present.
    for index in range(len(sectors) + 1, len(flat_axes)):
        flat_axes[index].set_visible(False)

    handles, labels = flat_axes[0].get_legend_handles_labels()

    if handles:
        fig.legend(
            handles,
            labels,
            loc="upper center",
            ncol=2,
        )

    fig.suptitle(
        "TESS transit-candidate validation across sectors\n"
        f"Period = {period:.8f} days",
        fontsize=15,
    )

    fig.tight_layout(rect=(0, 0, 1, 0.96))

    fig.savefig(
        plot_path,
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    sector_depths = [
        sector["metrics"]["measured_depth_percent"]
        for sector in sectors
        if np.isfinite(
            sector["metrics"]["measured_depth_percent"]
        )
    ]

    if sector_depths:
        median_sector_depth = float(
            np.median(sector_depths)
        )

        sector_depth_spread = float(
            np.max(sector_depths) - np.min(sector_depths)
        )
    else:
        median_sector_depth = float("nan")
        sector_depth_spread = float("nan")

    summary = {
        "candidate": {
            "period_days": period,
            "epoch_btjd": epoch,
            "duration_hours": duration_hours,
            "source_candidate_id": str(
                candidate.get("candidate_id", "Unknown")
            ),
        },
        "analysis": {
            "sector_count": len(sectors),
            "combined_usable_cadences": len(combined_time),
            "phase_window_hours_each_side": PHASE_WINDOW_HOURS,
            "phase_bin_width_hours": BIN_WIDTH_HOURS,
            "median_sector_depth_percent": median_sector_depth,
            "sector_depth_range_percent": sector_depth_spread,
        },
        "sector_results": metrics_rows,
        "combined_result": combined_metrics,
        "interpretation_limits": [
            "A phase-folded dip is not by itself proof of a planet.",
            "The period and epoch were selected by the blind search.",
            "Sector depth estimates are descriptive measurements.",
            "Approximate depth errors assume independent white noise.",
            "Correlated noise and instrumental effects may affect measurements.",
            "Transit-event coverage counts predicted events with observed in-transit cadences.",
            "This analysis does not calculate a formal false-alarm probability.",
            "Independent candidate vetting is still required.",
        ],
    }

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(
            summary,
            file,
            indent=4,
            default=json_safe,
            allow_nan=False,
        )

    print("\nSECTOR COMPARISON")
    print("=" * 75)

    display_columns = [
        "sector",
        "cadences",
        "observed_transit_events",
        "expected_transit_events",
        "transit_event_coverage",
        "measured_depth_percent",
        "out_of_transit_robust_scatter",
    ]

    print(
        metrics_frame[display_columns].to_string(
            index=False,
            formatters={
                "transit_event_coverage": (
                    lambda value: f"{value:.3f}"
                    if np.isfinite(value)
                    else "N/A"
                ),
                "measured_depth_percent": (
                    lambda value: f"{value:.4f}"
                    if np.isfinite(value)
                    else "N/A"
                ),
                "out_of_transit_robust_scatter": (
                    lambda value: f"{value:.7f}"
                    if np.isfinite(value)
                    else "N/A"
                ),
            },
        )
    )

    print("\nCOMBINED RESULTS")
    print("=" * 75)
    print(
        f"Combined measured depth: "
        f"{combined_metrics['measured_depth_percent']:.4f}%"
    )
    print(
        f"Combined observed events: "
        f"{combined_metrics['observed_transit_events']}/"
        f"{combined_metrics['expected_transit_events']}"
    )
    print(
        f"Median individual-sector depth: "
        f"{median_sector_depth:.4f}%"
    )
    print(
        f"Individual-sector depth range: "
        f"{sector_depth_spread:.4f} percentage points"
    )

    print("\nFILES SAVED")
    print("=" * 75)
    print(csv_path)
    print(json_path)
    print(plot_path)

    print(
        "\nValidation completed. These measurements are diagnostic, "
        "not independent planet confirmation."
    )


if __name__ == "__main__":
    run_validation()
