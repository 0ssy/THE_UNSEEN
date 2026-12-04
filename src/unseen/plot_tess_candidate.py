
"""Plot the phase-folded light curve for the strongest blind-search candidate."""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data" / "processed" / "tess"
CANDIDATE_FILE = (
    ROOT / "data" / "processed" / "tess_signal_search"
    / "tess_blind_search_candidates.csv"
)
OUTPUT_DIR = ROOT / "data" / "processed" / "tess_signal_search"


def load_data():
    times = []
    fluxes = []

    for path in sorted(DATA_DIR.glob("*.csv")):
        frame = pd.read_csv(path)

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

        times.extend(time[valid].to_numpy())
        fluxes.extend(flux[valid].to_numpy())

    time = np.asarray(times, dtype=float)
    flux = np.asarray(fluxes, dtype=float)

    order = np.argsort(time)

    return time[order], flux[order]


def main():
    if not CANDIDATE_FILE.exists():
        raise FileNotFoundError(CANDIDATE_FILE)

    candidates = pd.read_csv(CANDIDATE_FILE)

    if candidates.empty:
        raise ValueError("No candidate rows found.")

    candidate = candidates.iloc[0]

    period = float(candidate["period_days"])
    epoch = float(candidate["reference_transit_time_btjd"])
    duration_hours = float(candidate["transit_duration_hours"])

    time, flux = load_data()

    phase = ((time - epoch + period / 2) % period) - period / 2
    phase_hours = phase * 24.0

    order = np.argsort(phase_hours)
    phase_hours = phase_hours[order]
    sorted_flux = flux[order]

    # Bin the phase-folded data for a clearer view.
    bin_width_hours = 0.10
    bins = np.arange(-12.0, 12.0 + bin_width_hours, bin_width_hours)

    bin_centres = []
    bin_medians = []
    bin_counts = []

    for left, right in zip(bins[:-1], bins[1:]):
        selected = (
            (phase_hours >= left)
            & (phase_hours < right)
        )

        if np.count_nonzero(selected) < 3:
            continue

        bin_centres.append((left + right) / 2)
        bin_medians.append(np.median(sorted_flux[selected]))
        bin_counts.append(np.count_nonzero(selected))

    fig, ax = plt.subplots(figsize=(11, 6))

    ax.scatter(
        phase_hours,
        sorted_flux,
        s=3,
        alpha=0.12,
        label="Individual TESS cadences",
    )

    ax.plot(
        bin_centres,
        bin_medians,
        linewidth=2,
        label="Phase-bin median",
    )

    ax.axvline(
        -duration_hours / 2,
        linestyle="--",
        linewidth=1,
        label="Estimated transit boundaries",
    )

    ax.axvline(
        duration_hours / 2,
        linestyle="--",
        linewidth=1,
    )

    ax.axvline(0, linestyle=":", linewidth=1)

    ax.set_xlabel("Time from predicted transit centre (hours)")
    ax.set_ylabel("Relative flux")
    ax.set_title(
        f"Blind-search candidate: phase-folded TESS light curve\n"
        f"Period = {period:.8f} days"
    )

    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()

    output_path = OUTPUT_DIR / "candidate_01_phase_folded.png"
    fig.savefig(output_path, dpi=200)
    plt.close(fig)

    print(f"Saved plot: {output_path}")
    print(f"Period: {period:.9f} days")
    print(f"Transit duration: {duration_hours:.2f} hours")
    print(f"Phase bins plotted: {len(bin_centres)}")
    print(f"Total cadences: {len(time):,}")


if __name__ == "__main__":
    main()
