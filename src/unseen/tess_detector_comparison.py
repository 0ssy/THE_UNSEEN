"""Paired Astropy BLS and Transit Least Squares comparison on TESS light curves.

The two searches receive identical observations and blind inputs. Detector
outputs are compared only after each search has completed; injection truth is
never passed into either detector.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
from pathlib import Path

import numpy as np
import astropy

from unseen.evaluate_tess_injection_cohort import (
    classify_period_recovery,
    inject_box_transit,
    load_processed_observation,
    run_blind_bls,
)

COMPARATOR_VERSION = "tess-independent-detectors-0.1.0"


def run_tls(time, relative_flux, *, min_period_days, max_period_days):
    """Run the independent physical-template Transit Least Squares search."""
    # Validate caller inputs before importing the optional TLS dependency.
    # This keeps deterministic input-contract tests independent of optional
    # scientific packages and gives invalid inputs the correct error first.
    time = np.asarray(time, dtype=float)
    relative_flux = np.asarray(relative_flux, dtype=float)
    valid = np.isfinite(time) & np.isfinite(relative_flux)
    time, relative_flux = time[valid], relative_flux[valid]
    if time.size < 100:
        raise ValueError("TLS requires at least 100 finite usable cadences.")
    if not 0 < float(min_period_days) < float(max_period_days):
        raise ValueError("Invalid TLS period range.")

    try:
        from transitleastsquares import transitleastsquares
    except ImportError as exc:
        raise RuntimeError(
            "Install the optional detector-comparison extra: "
            "pip install -e '.[detector-comparison]'"
        ) from exc

    model = transitleastsquares(time, 1.0 + relative_flux, verbose=False)
    result = model.power(
        period_min=float(min_period_days),
        period_max=float(max_period_days),
        n_transits_min=2,
        transit_template="default",
        oversampling_factor=2,
        use_threads=1,
        show_progress_bar=False,
        verbose=False,
    )
    period = float(result.period)
    if not np.isfinite(period) or period <= 0:
        raise ValueError("TLS returned an invalid best period.")
    return {
        "period_days": period,
        "duration_hours": float(result.duration) * 24.0,
        "depth": float(result.depth),
        "transit_time": float(result.T0),
        "sde": float(result.SDE),
        "sde_raw": float(result.SDE_raw),
        "searched_period_min_days": float(np.min(result.periods)),
        "searched_period_max_days": float(np.max(result.periods)),
        "algorithm": "Transit Least Squares; physical transit template",
    }


def _run_bls(time, flux, *, min_period_days, max_period_days,
             duration_grid_hours, period_grid_size):
    result = run_blind_bls(
        time,
        flux,
        min_period_days=min_period_days,
        max_period_days=max_period_days,
        duration_grid_hours=duration_grid_hours,
        period_grid_size=period_grid_size,
    )
    result["algorithm"] = "Astropy Box Least Squares; box-shaped template"
    return result


def _paired_search(time, flux, *, min_period_days, max_period_days,
                   duration_grid_hours, period_grid_size):
    return {
        "astropy_bls": _run_bls(
            time, flux, min_period_days=min_period_days,
            max_period_days=max_period_days,
            duration_grid_hours=duration_grid_hours,
            period_grid_size=period_grid_size,
        ),
        "transit_least_squares": run_tls(
            time, flux, min_period_days=min_period_days,
            max_period_days=max_period_days,
        ),
    }


def _stable_seed(seed: int, key: str) -> int:
    digest = hashlib.sha256(f"{int(seed)}|{key}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=False)


def _robustness_variants(time, flux, *, seed, key):
    """Create deterministic, explicitly synthetic perturbations of real data."""
    time = np.asarray(time, dtype=float)
    flux = np.asarray(flux, dtype=float)
    rng = np.random.default_rng(_stable_seed(seed, key))
    variants = []

    keep = rng.random(time.size) >= 0.20
    variants.append(("random_20_percent_cadence_loss", time[keep], flux[keep]))

    cadence = float(np.median(np.diff(time))) if time.size > 1 else 0.0
    gap_width = max(0.5, 3.0 * cadence)
    midpoint = float((time.min() + time.max()) / 2.0)
    keep = np.abs(time - midpoint) > gap_width / 2.0
    variants.append(("central_observation_gap", time[keep], flux[keep]))

    cutoff = float(np.median(time))
    keep = time <= cutoff
    variants.append(("first_half_baseline", time[keep], flux[keep]))

    centered = flux - np.median(flux)
    robust_sigma = float(1.4826 * np.median(np.abs(centered - np.median(centered))))
    if not np.isfinite(robust_sigma) or robust_sigma <= 0:
        robust_sigma = float(np.std(centered))
    if np.isfinite(robust_sigma) and robust_sigma > 0:
        noisy = flux + rng.normal(0.0, robust_sigma, size=flux.size)
        variants.append(("added_white_noise_one_sigma", time.copy(), noisy))

    return [
        {
            "name": name,
            "time": variant_time,
            "flux": variant_flux,
            "usable_cadences": int(variant_time.size),
            "largest_gap_days": (
                float(np.max(np.diff(variant_time)))
                if variant_time.size > 1 else None
            ),
        }
        for name, variant_time, variant_flux in variants
    ]


def compare_processed_cohort(
    manifest_path: str | Path,
    *,
    periods_days=(2.0, 4.0, 7.0),
    depths=(0.001, 0.003, 0.005),
    duration_hours=2.0,
    epochs_per_configuration=2,
    min_period_days=1.0,
    max_period_days=10.0,
    duration_grid_hours=(1.0, 2.0, 3.0, 4.0),
    period_grid_size=1500,
    tolerance=0.01,
    seed=20261219,
):
    manifest_path = Path(manifest_path).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != "1.0":
        raise ValueError("Processed cohort manifest schema_version must be '1.0'.")
    observations = manifest.get("observations")
    if not isinstance(observations, list) or not observations:
        raise ValueError("Processed cohort manifest has no observations.")
    if int(epochs_per_configuration) < 1:
        raise ValueError("epochs_per_configuration must be positive.")

    records = []
    for observation in observations:
        loaded = load_processed_observation(manifest_path, observation)
        mask = loaded["usable"]
        time = loaded["time"][mask]
        flux = loaded["relative_flux"][mask]
        if time.size < 100:
            records.append({
                "target_id": loaded["target_id"],
                "observation_id": loaded["observation_id"],
                "status": "insufficient_usable_cadences",
                "usable_cadences": int(time.size),
            })
            continue

        baseline = _paired_search(
            time, flux, min_period_days=min_period_days,
            max_period_days=max_period_days,
            duration_grid_hours=duration_grid_hours,
            period_grid_size=period_grid_size,
        )
        centered_flux = flux - float(np.median(flux))
        robust_scatter = float(
            1.4826 * np.median(np.abs(centered_flux - np.median(centered_flux)))
        )
        rms_scatter = float(np.sqrt(np.mean(centered_flux ** 2)))
        outlier_fraction = (
            float(np.mean(np.abs(centered_flux) > 5.0 * robust_scatter))
            if robust_scatter > 0 else 0.0
        )
        variability_summary = {
            "robust_scatter_ppm": robust_scatter * 1e6,
            "rms_scatter_ppm": rms_scatter * 1e6,
            "five_robust_sigma_outlier_fraction": outlier_fraction,
            "interpretation": "Descriptive light-curve variability only; not a quiet-star label or calibrated noise estimate.",
        }

        reference_period_checks = []
        for reference in (loaded["target_selection_metadata"] or {}).get(
            "reference_periods_days", []
        ):
            reference_period = float(reference["period_days"])
            for detector_name in ("astropy_bls", "transit_least_squares"):
                recovered_period = float(baseline[detector_name]["period_days"])
                relative_error = (recovered_period - reference_period) / reference_period
                reference_period_checks.append({
                    "planet": reference["planet"],
                    "reference_period_days": reference_period,
                    "detector": detector_name,
                    "best_period_days": recovered_period,
                    "relative_period_error": float(relative_error),
                    "best_peak_within_tolerance": bool(abs(relative_error) <= tolerance),
                    "reference_source": reference["source"],
                })

        records.append({
            "target_id": loaded["target_id"],
            "observation_id": loaded["observation_id"],
            "status": "baseline_compared",
            "variability_summary": variability_summary,
            "known_positive_reference_period_checks": reference_period_checks,
            "usable_cadences": int(time.size),
            "sector_or_quarter_ids": loaded["sector_or_quarter_ids"],
            "selection_rationale": loaded["selection_rationale"],
            "target_selection_metadata": loaded["target_selection_metadata"],
            "source_products": loaded["source_products"],
            "processed_files": loaded["files"],
            "observation_summary": loaded["summary"],
            "baseline_days": loaded["summary"]["baseline_days"],
            "largest_gap_days": loaded["summary"]["largest_gap_days"],
            "baseline": baseline,
            "baseline_period_agreement": bool(
                abs(baseline["astropy_bls"]["period_days"] -
                    baseline["transit_least_squares"]["period_days"])
                / baseline["astropy_bls"]["period_days"] <= tolerance
            ),
            "injection_trials": [],
        })

        record = records[-1]
        record["robustness_stress"] = []
        for stress in _robustness_variants(
            time, flux, seed=seed, key=f"{loaded['target_id']}|robustness"
        ):
            stress_result = {
                "name": stress["name"],
                "usable_cadences": stress["usable_cadences"],
                "largest_gap_days": stress["largest_gap_days"],
            }
            if stress["usable_cadences"] < 100:
                stress_result["status"] = "insufficient_usable_cadences"
            else:
                try:
                    stress_result["paired_search"] = _paired_search(
                        stress["time"], stress["flux"],
                        min_period_days=min_period_days,
                        max_period_days=max_period_days,
                        duration_grid_hours=duration_grid_hours,
                        period_grid_size=period_grid_size,
                    )
                    stress_result["status"] = "compared"
                except Exception as exc:
                    stress_result["status"] = "search_error"
                    stress_result["error"] = f"{type(exc).__name__}: {exc}"
            record["robustness_stress"].append(stress_result)

        for period in periods_days:
            for depth in depths:
                for epoch_index in range(int(epochs_per_configuration)):
                    key = (
                        f"{loaded['target_id']}|{period}|{depth}|"
                        f"{duration_hours}|{epoch_index}"
                    )
                    rng = np.random.default_rng(_stable_seed(seed, key))
                    epoch = float(rng.uniform(time.min(), time.min() + float(period)))
                    injected = inject_box_transit(
                        time, flux, np.ones(time.shape, dtype=bool),
                        period_days=period, depth=depth,
                        duration_hours=duration_hours, epoch=epoch,
                    )
                    paired = _paired_search(
                        time, injected["injected_relative_flux"],
                        min_period_days=min_period_days,
                        max_period_days=max_period_days,
                        duration_grid_hours=duration_grid_hours,
                        period_grid_size=period_grid_size,
                    )
                    bls_status, bls_error, bls_alias = classify_period_recovery(
                        period, paired["astropy_bls"]["period_days"], tolerance
                    )
                    tls_status, tls_error, tls_alias = classify_period_recovery(
                        period, paired["transit_least_squares"]["period_days"], tolerance
                    )
                    record["injection_trials"].append({
                        "period_days_injected": float(period),
                        "depth_fraction_injected": float(depth),
                        "duration_hours_injected": float(duration_hours),
                        "epoch_index": epoch_index,
                        "observed_transit_fraction": injected["observed_transit_fraction"],
                        "astropy_bls": paired["astropy_bls"],
                        "transit_least_squares": paired["transit_least_squares"],
                        "bls_recovery": bls_status,
                        "tls_recovery": tls_status,
                        "bls_relative_period_error": float(bls_error),
                        "tls_relative_period_error": float(tls_error),
                        "bls_alias_type": bls_alias,
                        "tls_alias_type": tls_alias,
                        "detectors_agree_on_exact_recovery": (
                            bls_status == tls_status == "exact_period_recovery"
                        ),
                    })

    trial_rows = [
        trial for record in records
        for trial in record.get("injection_trials", [])
    ]
    def counts(method):
        return {
            label: sum(row[f"{method}_recovery"] == label for row in trial_rows)
            for label in (
                "exact_period_recovery", "harmonic_alias", "not_recovered"
            )
        }

    try:
        tls_version = importlib.metadata.version("transitleastsquares")
    except importlib.metadata.PackageNotFoundError:
        tls_version = "unknown"
    return {
        "schema_version": "1.0",
        "comparator": COMPARATOR_VERSION,
        "cohort_id": manifest.get("cohort_id"),
        "processed_manifest_sha256": hashlib.sha256(
            manifest_path.read_bytes()
        ).hexdigest(),
        "retrieval_provenance": {
            "source_manifest_filename": manifest.get("source_manifest_filename"),
            "source_manifest_sha256": manifest.get("source_manifest_sha256"),
            "target_manifest_filename": manifest.get("target_manifest_filename"),
            "target_manifest_sha256": manifest.get("target_manifest_sha256"),
            "retrieved_at_utc": manifest.get("retrieved_at_utc"),
            "unavailable_targets": manifest.get("unavailable_targets", []),
            "download_errors": manifest.get("download_errors", []),
        },
        "software": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "astropy": astropy.__version__,
            "transitleastsquares": tls_version,
        },
        "protocol": {
            "detectors": [
                "Astropy BoxLeastSquares",
                "Transit Least Squares",
            ],
            "same_observations_and_period_bounds": True,
            "periods_days": [float(value) for value in periods_days],
            "depths_fractional": [float(value) for value in depths],
            "duration_hours": float(duration_hours),
            "epochs_per_configuration": int(epochs_per_configuration),
            "seed": int(seed),
            "period_tolerance_fraction": float(tolerance),
            "truth_hidden_from_detectors": True,
        },
        "summary": {
            "observation_count": len(records),
            "baseline_compared_count": sum(
                row["status"] == "baseline_compared" for row in records
            ),
            "baseline_period_agreement_count": sum(
                row.get("baseline_period_agreement") is True for row in records
            ),
            "injection_trial_count": len(trial_rows),
            "robustness_variant_count": sum(
                len(row.get("robustness_stress", [])) for row in records
            ),
            "robustness_variant_comparison_count": sum(
                stress.get("status") == "compared"
                for row in records
                for stress in row.get("robustness_stress", [])
            ),
            "astropy_bls": counts("bls"),
            "transit_least_squares": counts("tls"),
            "exact_recovery_agreement_count": sum(
                row["detectors_agree_on_exact_recovery"] for row in trial_rows
            ),
        },
        "observations": records,
        "interpretation_limits": [
            "This is a paired algorithm comparison, not a calibrated false-alarm or planet-validation study.",
            "Astropy BLS and TLS use different transit templates; disagreement is retained, not resolved by choosing a preferred detector.",
            "TLS performs best at approximately constant cadence; gaps and irregular sampling can affect its results.",
            "Injected signals are conditional tests on the selected real light-curve backgrounds.",
            "No detector non-detection establishes physical absence or a quiet-star label.",
            "Reported photometric scatter is descriptive and is not used to assign quiet-star labels.",
            "No universal sensitivity threshold or population-completeness estimate is inferred.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--epochs-per-configuration", type=int, default=2)
    parser.add_argument("--seed", type=int, default=20261219)
    parser.add_argument("--min-period-days", type=float, default=1.0)
    parser.add_argument("--max-period-days", type=float, default=10.0)
    parser.add_argument("--period-grid-size", type=int, default=1500)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing result: {output}")
    result = compare_processed_cohort(
        args.manifest,
        epochs_per_configuration=args.epochs_per_configuration,
        seed=args.seed,
        min_period_days=args.min_period_days,
        max_period_days=args.max_period_days,
        period_grid_size=args.period_grid_size,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
