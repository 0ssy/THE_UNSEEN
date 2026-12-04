
"""Comprehensive diagnostic vetting of a blind-search TESS candidate.

Checks:
1. Individual transit events and their measured depths.
2. Actual observational coverage of predicted events.
3. Odd/even transit depth comparison.
4. Possible secondary eclipse near orbital phase 0.5.
5. Out-of-transit variability and residual scatter.
6. Combined plots, CSV results and JSON report.

Important:
- This is an exploratory diagnostic, not formal planet validation.
- The period and epoch were selected by the blind search.
- No-data events are labelled unobserved, not missed detections.
- Noise estimates do not account fully for correlated noise.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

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
    / "tess_candidate_vetting"
)

MAD_FACTOR = 1.4826

# Transit event measurements use this baseline region.
BASELINE_INNER_DURATIONS = 1.5
BASELINE_OUTER_DURATIONS = 4.0

# Minimum data required for an event depth measurement.
MIN_IN_TRANSIT_POINTS = 3
MIN_BASELINE_POINTS = 5

# Event coverage is estimated from the expected number of
# cadences during the transit, using the observed cadence interval.
COVERAGE_THRESHOLD = 0.50

# Plotting and secondary eclipse settings.
PLOT_WINDOW_HOURS = 6.0
PHASE_BIN_HOURS = 0.10
MIN_BIN_POINTS = 3
SECONDARY_WINDOW_HOURS = 6.0

# Out-of-transit variability is summarized in one-day bins.
VARIABILITY_BIN_DAYS = 1.0


def robust_scatter(values):
    """Robust scatter estimated using the median absolute deviation."""

    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]

    if len(values) == 0:
        return float("nan")

    median = np.median(values)

    return float(
        MAD_FACTOR * np.median(np.abs(values - median))
    )


def safe_float(value):
    """Convert values to JSON-safe finite floats."""

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


def extract_sector(filename):
    match = re.search(
        r"sector[_-](\d+)",
        filename,
        re.IGNORECASE,
    )

    if match:
        return int(match.group(1))

    return None


def usable_mask(frame):
    """Read the preprocessing selection flag."""

    for column in (
        "usable_for_initial_analysis",
        "usable_for_analysis",
    ):
        if column not in frame.columns:
            continue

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


def load_light_curves():
    """Load all processed sectors and retain sector identity."""

    files = sorted(DATA_DIR.glob("*.csv"))

    if not files:
        raise FileNotFoundError(
            f"No processed sector CSV files found in {DATA_DIR}"
        )

    frames = []

    for path in files:
        frame = pd.read_csv(path)

        required = {"time", "relative_flux"}
        missing = required - set(frame.columns)

        if missing:
            raise ValueError(
                f"{path.name} is missing columns: {missing}"
            )

        time = pd.to_numeric(
            frame["time"], errors="coerce"
        ).to_numpy(dtype=float)

        flux = pd.to_numeric(
            frame["relative_flux"], errors="coerce"
        ).to_numpy(dtype=float)

        valid = np.isfinite(time) & np.isfinite(flux)
        valid &= usable_mask(frame)

        time = time[valid]
        flux = flux[valid]

        order = np.argsort(time)
        time = time[order]
        flux = flux[order]

        if len(time) == 0:
            continue

        sector_number = extract_sector(path.name)

        if sector_number is None:
            sector_name = path.stem
        else:
            sector_name = f"Sector {sector_number}"

        frames.append(
            pd.DataFrame(
                {
                    "time": time,
                    "flux": flux,
                    "sector": sector_name,
                }
            )
        )

        print(
            f"Loaded {sector_name}: "
            f"{len(time):,} usable cadences"
        )

    if not frames:
        raise ValueError("No usable light-curve data was loaded.")

    combined = pd.concat(
        frames,
        ignore_index=True,
    )

    # Sort observations and remove duplicate timestamps.
    combined = combined.sort_values("time")
    combined = combined.drop_duplicates(
        subset=["time"],
        keep="first",
    )

    return combined.reset_index(drop=True), frames


def load_candidate():
    if not CANDIDATE_FILE.exists():
        raise FileNotFoundError(CANDIDATE_FILE)

    candidates = pd.read_csv(CANDIDATE_FILE)

    if candidates.empty:
        raise ValueError("Candidate file is empty.")

    candidate = candidates.iloc[0]

    required = [
        "period_days",
        "reference_transit_time_btjd",
        "transit_duration_hours",
    ]

    for column in required:
        if column not in candidates.columns:
            raise ValueError(
                f"Candidate file is missing column: {column}"
            )

    period = float(candidate["period_days"])
    epoch = float(candidate["reference_transit_time_btjd"])
    duration_hours = float(
        candidate["transit_duration_hours"]
    )

    if period <= 0 or duration_hours <= 0:
        raise ValueError(
            "Candidate period and duration must be positive."
        )

    return candidate, period, epoch, duration_hours


def transit_phase_hours(time, period, epoch):
    """Phase relative to primary transit centre, in hours."""

    phase_days = (
        (time - epoch + period / 2) % period
    ) - period / 2

    return phase_days * 24.0


def secondary_phase_hours(time, period, epoch):
    """Phase relative to secondary eclipse at orbital phase 0.5."""

    phase = ((time - epoch) / period) % 1.0

    phase_offset = (
        (phase - 0.5 + 0.5) % 1.0
    ) - 0.5

    return phase_offset * period * 24.0


def estimate_cadence_days(time):
    """Estimate normal cadence while excluding large observational gaps."""

    time = np.sort(np.unique(np.asarray(time, dtype=float)))

    differences = np.diff(time)
    differences = differences[differences > 0]

    if len(differences) == 0:
        raise ValueError("Cannot estimate cadence from the data.")

    median = float(np.median(differences))

    # Restrict to normal cadence intervals.
    normal = differences[differences < median * 3]

    if len(normal) == 0:
        return median

    return float(np.median(normal))


def generate_event_table(
    frame,
    period,
    epoch,
    duration_hours,
    cadence_days,
):
    """Measure individual events and distinguish coverage from non-detection."""

    duration_days = duration_hours / 24.0

    minimum_time = float(frame["time"].min())
    maximum_time = float(frame["time"].max())

    first_number = int(
        np.floor((minimum_time - epoch) / period)
    ) - 1

    last_number = int(
        np.ceil((maximum_time - epoch) / period)
    ) + 1

    event_numbers = np.arange(
        first_number,
        last_number + 1,
    )

    times = frame["time"].to_numpy(dtype=float)
    fluxes = frame["flux"].to_numpy(dtype=float)

    records = []

    for event_number in event_numbers:
        centre = epoch + event_number * period

        # Ignore events whose transit window is completely
        # outside this observation's time span.
        if (
            centre + duration_days / 2 < minimum_time
            or centre - duration_days / 2 > maximum_time
        ):
            continue

        relative_time = times - centre

        in_transit = (
            np.abs(relative_time) <= duration_days / 2
        )

        baseline = (
            (np.abs(relative_time)
             >= duration_days * BASELINE_INNER_DURATIONS)
            &
            (np.abs(relative_time)
             <= duration_days * BASELINE_OUTER_DURATIONS)
        )

        transit_values = fluxes[in_transit]
        baseline_values = fluxes[baseline]

        in_count = len(transit_values)
        baseline_count = len(baseline_values)

        expected_points = max(
            1.0,
            duration_days / cadence_days,
        )

        coverage_fraction = min(
            1.0,
            in_count / expected_points,
        )

        if in_count == 0:
            status = "unobserved"
        elif coverage_fraction >= COVERAGE_THRESHOLD:
            status = "covered"
        else:
            status = "partially_covered"

        depth = float("nan")
        depth_error = float("nan")

        if (
            in_count >= MIN_IN_TRANSIT_POINTS
            and baseline_count >= MIN_BASELINE_POINTS
        ):
            transit_median = float(
                np.median(transit_values)
            )

            baseline_median = float(
                np.median(baseline_values)
            )

            depth = baseline_median - transit_median

            # Approximate uncertainty of the difference of
            # medians under an independent-noise assumption.
            transit_scatter = robust_scatter(transit_values)
            baseline_scatter = robust_scatter(baseline_values)

            transit_error = (
                1.253
                * transit_scatter
                / np.sqrt(in_count)
            )

            baseline_error = (
                1.253
                * baseline_scatter
                / np.sqrt(baseline_count)
            )

            depth_error = float(
                np.sqrt(
                    transit_error ** 2
                    + baseline_error ** 2
                )
            )

        records.append(
            {
                "event_number": int(event_number),
                "parity": (
                    "odd"
                    if event_number % 2
                    else "even"
                ),
                "transit_centre_btjd": centre,
                "coverage_status": status,
                "in_transit_cadences": in_count,
                "expected_cadences_approx": expected_points,
                "coverage_fraction_approx": coverage_fraction,
                "baseline_cadences": baseline_count,
                "depth_fraction": depth,
                "depth_percent": depth * 100,
                "depth_error_fraction_approx": depth_error,
                "depth_snr_approx": (
                    depth / depth_error
                    if np.isfinite(depth_error) and depth_error > 0
                    else float("nan")
                ),
            }
        )

    return pd.DataFrame(records)


def summarize_event_coverage(events):
    """Summarize observed, partial and unobserved predicted events."""

    if events.empty:
        return {
            "predicted_events_in_time_baseline": 0,
            "covered_events": 0,
            "partially_covered_events": 0,
            "unobserved_events": 0,
        }

    counts = events["coverage_status"].value_counts()

    return {
        "predicted_events_in_time_baseline": int(len(events)),
        "covered_events": int(counts.get("covered", 0)),
        "partially_covered_events": int(
            counts.get("partially_covered", 0)
        ),
        "unobserved_events": int(
            counts.get("unobserved", 0)
        ),
    }


def odd_even_analysis(events):
    """Compare event depths for odd and even transit numbers."""

    measurable = events[
        np.isfinite(events["depth_fraction"])
    ].copy()

    result = {}

    for parity in ("odd", "even"):
        values = measurable.loc[
            measurable["parity"] == parity,
            "depth_fraction",
        ].to_numpy(dtype=float)

        result[parity] = {
            "event_count": int(len(values)),
            "median_depth_percent": (
                float(np.median(values) * 100)
                if len(values)
                else None
            ),
            "depth_scatter_percent": (
                float(robust_scatter(values) * 100)
                if len(values)
                else None
            ),
        }

    odd = result["odd"]["median_depth_percent"]
    even = result["even"]["median_depth_percent"]

    if odd is not None and even is not None:
        difference = abs(odd - even)

        result["absolute_depth_difference_percentage_points"] = (
            difference
        )
    else:
        result["absolute_depth_difference_percentage_points"] = None

    result["interpretation"] = (
        "Descriptive comparison only. A difference may arise from "
        "noise, incomplete coverage, stellar variability or an "
        "eclipsing binary. This is not a formal odd-even significance test."
    )

    return result


def secondary_eclipse_analysis(
    frame,
    period,
    epoch,
    duration_hours,
):
    """Measure flux near phase 0.5 and compare it with nearby baseline."""

    time = frame["time"].to_numpy(dtype=float)
    flux = frame["flux"].to_numpy(dtype=float)

    phase_hours = secondary_phase_hours(
        time,
        period,
        epoch,
    )

    in_secondary = (
        np.abs(phase_hours) <= duration_hours / 2
    )

    baseline = (
        (np.abs(phase_hours) >= duration_hours)
        &
        (np.abs(phase_hours) <= SECONDARY_WINDOW_HOURS)
    )

    secondary_values = flux[in_secondary]
    baseline_values = flux[baseline]

    if (
        len(secondary_values) < MIN_IN_TRANSIT_POINTS
        or len(baseline_values) < MIN_BASELINE_POINTS
    ):
        return {
            "available": False,
            "secondary_cadences": int(len(secondary_values)),
            "baseline_cadences": int(len(baseline_values)),
            "interpretation": (
                "Insufficient data around phase 0.5 for a reliable "
                "descriptive comparison."
            ),
        }

    secondary_median = float(
        np.median(secondary_values)
    )

    baseline_median = float(
        np.median(baseline_values)
    )

    # Positive depth means a dip at secondary phase.
    depth = baseline_median - secondary_median

    return {
        "available": True,
        "secondary_cadences": int(len(secondary_values)),
        "baseline_cadences": int(len(baseline_values)),
        "secondary_median_flux": secondary_median,
        "baseline_median_flux": baseline_median,
        "secondary_depth_fraction": depth,
        "secondary_depth_percent": depth * 100,
        "secondary_robust_scatter": robust_scatter(
            secondary_values
        ),
        "baseline_robust_scatter": robust_scatter(
            baseline_values
        ),
        "interpretation": (
            "A possible phase-0.5 brightness dip is a diagnostic "
            "observation, not proof of a secondary eclipse. "
            "No significant detection is claimed by this script."
        ),
    }


def out_of_transit_variability(
    frame,
    period,
    epoch,
    duration_hours,
):
    """Measure residual scatter and one-day median variability."""

    time = frame["time"].to_numpy(dtype=float)
    flux = frame["flux"].to_numpy(dtype=float)

    phase_hours = transit_phase_hours(
        time,
        period,
        epoch,
    )

    outside = (
        np.abs(phase_hours) > duration_hours
    )

    outside_time = time[outside]
    outside_flux = flux[outside]

    if len(outside_flux) < 10:
        return {
            "available": False,
            "cadences": int(len(outside_flux)),
        }

    daily = pd.DataFrame(
        {
            "time": outside_time,
            "flux": outside_flux,
        }
    )

    daily["time_bin"] = np.floor(
        daily["time"] / VARIABILITY_BIN_DAYS
    )

    daily_medians = (
        daily.groupby("time_bin")["flux"]
        .median()
        .to_numpy(dtype=float)
    )

    return {
        "available": True,
        "cadences": int(len(outside_flux)),
        "out_of_transit_standard_deviation": float(
            np.std(outside_flux)
        ),
        "out_of_transit_robust_scatter": robust_scatter(
            outside_flux
        ),
        "one_day_median_bin_count": int(len(daily_medians)),
        "one_day_median_robust_scatter": robust_scatter(
            daily_medians
        ),
        "interpretation": (
            "These measurements describe residual variability. "
            "They do not separate stellar variability from instrumental "
            "systematics or establish independent noise."
        ),
    }


def phase_bins(phase, flux, window_hours):
    edges = np.arange(
        -window_hours,
        window_hours + PHASE_BIN_HOURS,
        PHASE_BIN_HOURS,
    )

    centres = []
    medians = []

    for left, right in zip(edges[:-1], edges[1:]):
        selected = (
            (phase >= left)
            & (phase < right)
        )

        if np.count_nonzero(selected) < MIN_BIN_POINTS:
            continue

        centres.append((left + right) / 2)
        medians.append(float(np.median(flux[selected])))

    return centres, medians


def make_plots(
    frame,
    events,
    period,
    epoch,
    duration_hours,
):
    """Create a four-panel candidate diagnostic figure."""

    time = frame["time"].to_numpy(dtype=float)
    flux = frame["flux"].to_numpy(dtype=float)

    primary_phase = transit_phase_hours(
        time,
        period,
        epoch,
    )

    secondary_phase = secondary_phase_hours(
        time,
        period,
        epoch,
    )

    fig, axes = plt.subplots(
        2,
        2,
        figsize=(15, 11),
    )

    # Panel 1: primary transit.
    ax = axes[0, 0]

    selected = (
        np.abs(primary_phase) <= PLOT_WINDOW_HOURS
    )

    ax.scatter(
        primary_phase[selected],
        flux[selected],
        s=3,
        alpha=0.12,
        label="Individual cadences",
    )

    x, y = phase_bins(
        primary_phase[selected],
        flux[selected],
        PLOT_WINDOW_HOURS,
    )

    ax.plot(
        x,
        y,
        linewidth=2,
        label="Phase-bin median",
    )

    ax.axvline(
        -duration_hours / 2,
        linestyle="--",
    )

    ax.axvline(
        duration_hours / 2,
        linestyle="--",
    )

    ax.axvline(0, linestyle=":")

    ax.set_title("Primary transit")
    ax.set_xlabel("Hours from transit centre")
    ax.set_ylabel("Relative flux")
    ax.legend()
    ax.grid(alpha=0.2)

    # Panel 2: individual event depths.
    ax = axes[0, 1]

    measurable = events[
        np.isfinite(events["depth_percent"])
    ]

    if not measurable.empty:
        odd = measurable["parity"] == "odd"
        even = ~odd

        ax.scatter(
            measurable.loc[odd, "event_number"],
            measurable.loc[odd, "depth_percent"],
            label="Odd events",
            marker="o",
        )

        ax.scatter(
            measurable.loc[even, "event_number"],
            measurable.loc[even, "depth_percent"],
            label="Even events",
            marker="s",
        )

        ax.axhline(
            np.median(measurable["depth_percent"]),
            linestyle="--",
            label="Median event depth",
        )

        ax.legend()

    ax.set_title("Individual transit-event depths")
    ax.set_xlabel("Transit event number")
    ax.set_ylabel("Measured depth (%)")
    ax.grid(alpha=0.2)

    # Panel 3: odd-even folded comparison.
    ax = axes[1, 0]

    if not measurable.empty:
        for parity in ("odd", "even"):
            selected_events = measurable[
                measurable["parity"] == parity
            ]

            numbers = selected_events[
                "event_number"
            ].to_numpy(dtype=int)

            # Stack event measurements in a common local
            # transit-time coordinate.
            all_local_phase = []
            all_local_flux = []

            for number in numbers:
                centre = epoch + number * period

                local_time = time - centre
                local_phase = local_time * 24

                mask = (
                    np.abs(local_phase) <= PLOT_WINDOW_HOURS
                )

                all_local_phase.extend(
                    local_phase[mask]
                )

                all_local_flux.extend(
                    flux[mask]
                )

            if all_local_phase:
                all_local_phase = np.asarray(
                    all_local_phase
                )

                all_local_flux = np.asarray(
                    all_local_flux
                )

                x, y = phase_bins(
                    all_local_phase,
                    all_local_flux,
                    PLOT_WINDOW_HOURS,
                )

                if x:
                    ax.plot(
                        x,
                        y,
                        linewidth=1.8,
                        label=f"{parity.title()} events",
                    )

    ax.axvline(
        -duration_hours / 2,
        linestyle="--",
    )

    ax.axvline(
        duration_hours / 2,
        linestyle="--",
    )

    ax.axvline(0, linestyle=":")

    ax.set_title("Odd-even phase-folded comparison")
    ax.set_xlabel("Hours from transit centre")
    ax.set_ylabel("Relative flux")
    ax.legend()
    ax.grid(alpha=0.2)

    # Panel 4: possible secondary eclipse.
    ax = axes[1, 1]

    selected = (
        np.abs(secondary_phase) <= SECONDARY_WINDOW_HOURS
    )

    ax.scatter(
        secondary_phase[selected],
        flux[selected],
        s=3,
        alpha=0.12,
        label="Individual cadences",
    )

    x, y = phase_bins(
        secondary_phase[selected],
        flux[selected],
        SECONDARY_WINDOW_HOURS,
    )

    if x:
        ax.plot(
            x,
            y,
            linewidth=2,
            label="Phase-bin median",
        )

    ax.axvline(
        -duration_hours / 2,
        linestyle="--",
    )

    ax.axvline(
        duration_hours / 2,
        linestyle="--",
    )

    ax.axvline(0, linestyle=":")

    ax.set_title("Secondary-eclipse diagnostic (phase 0.5)")
    ax.set_xlabel("Hours from secondary phase centre")
    ax.set_ylabel("Relative flux")
    ax.legend()
    ax.grid(alpha=0.2)

    fig.suptitle(
        "TESS Blind-Search Candidate: Diagnostic Vetting\n"
        f"Period = {period:.9f} days",
        fontsize=15,
    )

    fig.tight_layout(rect=(0, 0, 1, 0.95))

    output = OUTPUT_DIR / "candidate_vetting_diagnostics.png"

    fig.savefig(
        output,
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    return output


def main():
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    candidate, period, epoch, duration_hours = (
        load_candidate()
    )

    print("\nTESS CANDIDATE DIAGNOSTIC VETTING")
    print("=" * 75)
    print(f"Candidate: {candidate.get('candidate_id', 'Unknown')}")
    print(f"Period: {period:.9f} days")
    print(f"Epoch: {epoch:.9f} BTJD")
    print(f"Duration: {duration_hours:.3f} hours")

    frame, sector_frames = load_light_curves()

    cadence_days = estimate_cadence_days(
        frame["time"].to_numpy()
    )

    print(
        f"\nEstimated normal cadence: "
        f"{cadence_days * 24 * 60:.2f} minutes"
    )

    print("\n1. INDIVIDUAL TRANSIT EVENTS")
    print("-" * 75)

    events = generate_event_table(
        frame,
        period,
        epoch,
        duration_hours,
        cadence_days,
    )

    if events.empty:
        raise ValueError("No predicted transit events were found.")

    event_csv = OUTPUT_DIR / "individual_transit_events.csv"
    events.to_csv(event_csv, index=False)

    coverage = summarize_event_coverage(events)

    for key, value in coverage.items():
        print(f"{key}: {value}")

    print("\n2. EVENT DEPTH CONSISTENCY")
    print("-" * 75)

    measurable = events[
        np.isfinite(events["depth_percent"])
    ]

    if len(measurable):
        median_depth = float(
            np.median(measurable["depth_percent"])
        )

        event_depth_scatter = robust_scatter(
            measurable["depth_percent"]
        )

        print(f"Measurable events: {len(measurable)}")
        print(f"Median event depth: {median_depth:.5f}%")
        print(
            "Robust event-depth scatter: "
            f"{event_depth_scatter:.5f} percentage points"
        )
    else:
        median_depth = None
        event_depth_scatter = None
        print("Insufficient events for depth comparison.")

    print("\n3. ODD-EVEN COMPARISON")
    print("-" * 75)

    odd_even = odd_even_analysis(events)

    print(json.dumps(odd_even, indent=4))

    print("\n4. SECONDARY ECLIPSE DIAGNOSTIC")
    print("-" * 75)

    secondary = secondary_eclipse_analysis(
        frame,
        period,
        epoch,
        duration_hours,
    )

    print(json.dumps(secondary, indent=4))

    print("\n5. OUT-OF-TRANSIT VARIABILITY")
    print("-" * 75)

    variability = out_of_transit_variability(
        frame,
        period,
        epoch,
        duration_hours,
    )

    print(json.dumps(variability, indent=4))

    print("\n6. SECTOR-LEVEL EVENT COVERAGE")
    print("-" * 75)

    sector_results = {}

    for sector_frame in sector_frames:
        sector_name = str(
            sector_frame["sector"].iloc[0]
        )

        sector_events = generate_event_table(
            sector_frame,
            period,
            epoch,
            duration_hours,
            cadence_days,
        )

        sector_results[sector_name] = (
            summarize_event_coverage(sector_events)
        )

        sector_measurable = sector_events[
            np.isfinite(sector_events["depth_percent"])
        ]

        sector_results[sector_name][
            "measurable_event_count"
        ] = int(len(sector_measurable))

        if len(sector_measurable):
            sector_results[sector_name][
                "median_event_depth_percent"
            ] = float(
                np.median(
                    sector_measurable["depth_percent"]
                )
            )
        else:
            sector_results[sector_name][
                "median_event_depth_percent"
            ] = None

        print(
            f"{sector_name}: "
            f"{sector_results[sector_name]}"
        )

    print("\n7. GENERATING DIAGNOSTIC PLOTS")
    print("-" * 75)

    plot_path = make_plots(
        frame,
        events,
        period,
        epoch,
        duration_hours,
    )

    summary = {
        "candidate": {
            "candidate_id": str(
                candidate.get("candidate_id", "Unknown")
            ),
            "period_days": period,
            "epoch_btjd": epoch,
            "duration_hours": duration_hours,
        },
        "data": {
            "usable_cadences": int(len(frame)),
            "sector_count": int(
                frame["sector"].nunique()
            ),
            "estimated_cadence_minutes": (
                cadence_days * 24 * 60
            ),
        },
        "event_coverage": coverage,
        "event_depth_consistency": {
            "measurable_event_count": int(len(measurable)),
            "median_event_depth_percent": median_depth,
            "robust_event_depth_scatter_percentage_points": (
                event_depth_scatter
            ),
        },
        "odd_even_comparison": odd_even,
        "secondary_eclipse_diagnostic": secondary,
        "out_of_transit_variability": variability,
        "sector_results": sector_results,
        "limitations": [
            "The candidate period and epoch were selected by a blind search.",
            "The event measurements are not independent of candidate selection.",
            "Events without in-transit observations are unobserved, not non-detections.",
            "Partial event coverage may bias individual depth estimates.",
            "Depth uncertainties use an approximate independent-noise assumption.",
            "Correlated noise and stellar variability are not fully modelled.",
            "Odd-even differences are descriptive and not a formal significance test.",
            "The secondary eclipse measurement is exploratory.",
            "No formal false-alarm probability is calculated.",
            "This script does not confirm a planet or rule out an eclipsing binary.",
        ],
    }

    summary_path = (
        OUTPUT_DIR / "candidate_vetting_summary.json"
    )

    with summary_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            summary,
            file,
            indent=4,
            allow_nan=False,
            default=lambda value: (
                safe_float(value)
                if isinstance(value, (float, np.floating))
                else int(value)
                if isinstance(value, np.integer)
                else str(value)
            ),
        )

    print("\nOUTPUT FILES")
    print("=" * 75)
    print(event_csv)
    print(summary_path)
    print(plot_path)

    print("\nVETTING SCRIPT COMPLETED")
    print(
        "Interpret the results as diagnostics, not independent "
        "planet confirmation."
    )


if __name__ == "__main__":
    main()
