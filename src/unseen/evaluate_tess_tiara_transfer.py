"""Empirical TESS event-recovery pilot against the TIaRA Kepler transfer curve.

This is a detector-specific exploratory calibration. It does not emulate SPOC TPS,
perform pixel-level injections, or validate astrophysical false-positive rejection.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter
from scipy.special import gammainc


TIARA_COEFFICIENTS = (
    {"min_transits": 1, "max_transits": 1, "alpha": 34.3932, "beta": 0.254262, "c": 0.560547, "source": "TIaRA linear extrapolation"},
    {"min_transits": 2, "max_transits": 2, "alpha": 33.8908, "beta": 0.259367, "c": 0.629820, "source": "TIaRA linear extrapolation"},
    {"min_transits": 3, "max_transits": 3, "alpha": 33.3884, "beta": 0.264472, "c": 0.699093, "source": "Hsu et al. 2019"},
    {"min_transits": 4, "max_transits": 4, "alpha": 32.8860, "beta": 0.269577, "c": 0.768366, "source": "Hsu et al. 2019"},
    {"min_transits": 5, "max_transits": 5, "alpha": 31.5196, "beta": 0.282741, "c": 0.833673, "source": "Hsu et al. 2019"},
    {"min_transits": 6, "max_transits": 6, "alpha": 30.9919, "beta": 0.286979, "c": 0.859865, "source": "Hsu et al. 2019"},
    {"min_transits": 7, "max_transits": 9, "alpha": 30.1906, "beta": 0.294688, "c": 0.875042, "source": "Hsu et al. 2019"},
    {"min_transits": 10, "max_transits": 18, "alpha": 31.6342, "beta": 0.279425, "c": 0.886144, "source": "Hsu et al. 2019"},
    {"min_transits": 19, "max_transits": 36, "alpha": 32.6448, "beta": 0.268898, "c": 0.889724, "source": "Hsu et al. 2019"},
    {"min_transits": 37, "max_transits": None, "alpha": 27.8185, "beta": 0.324320, "c": 0.945075, "source": "Hsu et al. 2019"},
)

PILOT_PERIODS_DAYS = (30.0, 60.0, 120.0, 240.0, 400.0)
PILOT_DEPTHS_PPM = (500.0, 1000.0, 3000.0)
PILOT_DURATIONS_HOURS = (2.0, 4.0, 8.0)
DETECTOR_CADENCE_HOURS = 0.5
GAP_SPLIT_HOURS = 2.4
FLATTEN_WINDOW_HOURS = 48.0
FLATTEN_ITERATIONS = 5
SIGMA_CLIP = 3.0
MIN_CONSECUTIVE_POINTS = 3


def _finite_positive(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite positive number.") from exc
    if not np.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a finite positive number.")
    return number


def tiara_coefficients(n_transits: int) -> dict:
    """Return the published TIaRA coefficient row for an observed-transit count."""
    if isinstance(n_transits, bool) or int(n_transits) != n_transits or int(n_transits) < 1:
        raise ValueError("n_transits must be a positive integer.")
    n_transits = int(n_transits)
    for row in TIARA_COEFFICIENTS:
        if n_transits >= row["min_transits"] and (
            row["max_transits"] is None or n_transits <= row["max_transits"]
        ):
            return dict(row)
    raise ValueError(f"No TIaRA coefficient row for {n_transits} observed transits.")


def tiara_gamma_probability(snr: float, n_transits: int) -> float:
    """Evaluate the regularized lower-incomplete-gamma detection curve from TIaRA."""
    try:
        snr = float(snr)
    except (TypeError, ValueError) as exc:
        raise ValueError("snr must be finite and non-negative.") from exc
    if not np.isfinite(snr) or snr < 0:
        raise ValueError("snr must be finite and non-negative.")
    row = tiara_coefficients(n_transits)
    probability = row["c"] * gammainc(row["alpha"], snr / row["beta"])
    return float(np.clip(probability, 0.0, row["c"]))


def tiara_snr(
    depth_fraction: float,
    effective_in_transit_points: float,
    cadence_hours: float,
    cdpp_2h_ppm: float,
    crowdsap_fraction: float,
) -> float:
    """Reproduce TIaRA Eq. 6 using SPOC CDPP2_0 and CROWDSAP metadata.

    CROWDSAP is the target-flux fraction, equal to 1/(1+C) in TIaRA's notation.
    CDPP2_0 is supplied in ppm and converted to relative flux. Cadence is in hours.
    """
    depth = float(depth_fraction)
    n_eff = float(effective_in_transit_points)
    cadence = _finite_positive(cadence_hours, "cadence_hours")
    cdpp_ppm = _finite_positive(cdpp_2h_ppm, "cdpp_2h_ppm")
    crowdsap = _finite_positive(crowdsap_fraction, "crowdsap_fraction")
    if not np.isfinite(depth) or depth < 0:
        raise ValueError("depth_fraction must be finite and non-negative.")
    if not np.isfinite(n_eff) or n_eff < 0:
        raise ValueError("effective_in_transit_points must be finite and non-negative.")
    if crowdsap > 2.0:
        raise ValueError("crowdsap_fraction is outside the supported physical range (0, 2].")
    if n_eff == 0 or depth == 0:
        return 0.0
    cdpp_relative = cdpp_ppm * 1e-6
    return float(depth * crowdsap * np.sqrt(n_eff * cadence) / cdpp_relative)


def effective_transit_weights(
    times: np.ndarray,
    transit_centres: np.ndarray,
    duration_hours: float,
    *,
    ingress_fraction: float = 0.1,
) -> np.ndarray:
    """TIaRA-style trapezoidal effective cadence weights for each transit."""
    times = np.asarray(times, dtype=float)
    centres = np.asarray(transit_centres, dtype=float)
    duration_hours = _finite_positive(duration_hours, "duration_hours")
    if not 0 < ingress_fraction < 0.5:
        raise ValueError("ingress_fraction must be between 0 and 0.5.")
    duration_days = duration_hours / 24.0
    ingress_days = duration_days * ingress_fraction
    full_half_width = max(duration_days / 2.0 - ingress_days, 0.0)
    weights = np.zeros((len(centres), len(times)), dtype=float)
    for index, centre in enumerate(centres):
        delta = np.abs(times - centre)
        in_transit = delta <= duration_days / 2.0
        full = delta <= full_half_width
        weights[index, full] = 1.0
        weights[index, in_transit & ~full] = 0.5
    return weights


def periodic_trapezoid_model(
    times: np.ndarray,
    *,
    period_days: float,
    epoch_btjd: float,
    depth_fraction: float,
    duration_hours: float,
    ingress_fraction: float = 0.1,
) -> tuple[np.ndarray, np.ndarray]:
    """Return multiplicative trapezoid model and all event centres spanning the data."""
    times = np.asarray(times, dtype=float)
    period = _finite_positive(period_days, "period_days")
    duration_hours = _finite_positive(duration_hours, "duration_hours")
    depth = float(depth_fraction)
    if not np.isfinite(depth) or not 0 < depth < 1:
        raise ValueError("depth_fraction must be finite and between 0 and 1.")
    if not np.isfinite(epoch_btjd):
        raise ValueError("epoch_btjd must be finite.")
    if not 0 < ingress_fraction < 0.5:
        raise ValueError("ingress_fraction must be between 0 and 0.5.")
    if times.size == 0:
        return np.ones(0, dtype=float), np.zeros(0, dtype=float)
    duration_days = duration_hours / 24.0
    k_min = int(np.floor((np.min(times) - epoch_btjd) / period)) - 1
    k_max = int(np.ceil((np.max(times) - epoch_btjd) / period)) + 1
    centres = epoch_btjd + np.arange(k_min, k_max + 1, dtype=float) * period
    half = duration_days / 2.0
    ingress = duration_days * ingress_fraction
    full_half = half - ingress
    shape = np.zeros(times.size, dtype=float)
    for centre in centres:
        delta = np.abs(times - centre)
        full = delta <= full_half
        shoulder = (delta > full_half) & (delta <= half)
        shape[full] = 1.0
        if ingress > 0:
            shape[shoulder] = np.maximum(
                shape[shoulder],
                (half - delta[shoulder]) / ingress,
            )
    model = 1.0 - depth * shape
    return model, centres


def _robust_sigma(values: np.ndarray) -> float:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return 0.0
    median = float(np.median(values))
    return float(1.4826 * np.median(np.abs(values - median)))


def _flatten_segment(times: np.ndarray, flux: np.ndarray) -> np.ndarray | None:
    """Apply the published monofind-style five-pass, 48-hour SG flattening."""
    times = np.asarray(times, dtype=float)
    flux = np.asarray(flux, dtype=float)
    finite = np.isfinite(times) & np.isfinite(flux)
    times, flux = times[finite], flux[finite]
    if len(times) < 97:
        return None
    order = np.argsort(times)
    times, flux = times[order], flux[order]
    segment_baseline = float(np.median(flux))
    if not np.isfinite(segment_baseline) or segment_baseline <= 0:
        return None
    normalized_flux = flux / segment_baseline
    window = 97  # 48 h at 30 min cadence, rounded to an odd window.
    clean = normalized_flux.copy()
    for _ in range(FLATTEN_ITERATIONS):
        trend = savgol_filter(clean, window_length=window, polyorder=2, mode="interp")
        detrended = normalized_flux / trend
        residual = detrended - np.median(detrended)
        sigma = _robust_sigma(residual)
        if sigma <= np.finfo(float).eps:
            break
        outliers = np.abs(residual) > SIGMA_CLIP * sigma
        if not np.any(outliers):
            break
        clean = normalized_flux.copy()
        clean[outliers] = trend[outliers]
    trend = savgol_filter(clean, window_length=window, polyorder=2, mode="interp")
    flattened = normalized_flux / trend
    return flattened


def detect_monofind_events(
    times: np.ndarray,
    flux: np.ndarray,
    *,
    gap_split_hours: float = GAP_SPLIT_HOURS,
) -> list[dict]:
    """Find 3-consecutive-cadence 3-MAD dips after 48-hour SG detrending.

    This is a transparent implementation of the published monofind-style event
    criterion. It is not the SPOC TPS or the TESS Single Transit Search pipeline.
    """
    times = np.asarray(times, dtype=float)
    flux = np.asarray(flux, dtype=float)
    if times.ndim != 1 or flux.ndim != 1 or times.size != flux.size:
        raise ValueError("times and flux must be one-dimensional arrays of equal length.")
    finite = np.isfinite(times) & np.isfinite(flux)
    times, flux = times[finite], flux[finite]
    if times.size < 97:
        return []
    order = np.argsort(times)
    times, flux = times[order], flux[order]
    split_at = np.where(np.diff(times) > float(gap_split_hours) / 24.0)[0] + 1
    segments = np.split(np.arange(times.size), split_at)
    events = []
    for segment in segments:
        if len(segment) < 97:
            continue
        segment_times = times[segment]
        flattened = _flatten_segment(segment_times, flux[segment])
        if flattened is None:
            continue
        baseline = float(np.median(flattened))
        mad = float(np.median(np.abs(flattened - baseline)))
        if mad <= np.finfo(float).eps:
            continue
        below = flattened < baseline - SIGMA_CLIP * mad
        indices = np.flatnonzero(below)
        if indices.size == 0:
            continue
        runs = np.split(indices, np.where(np.diff(indices) > 1)[0] + 1)
        for run in runs:
            if len(run) < MIN_CONSECUTIVE_POINTS:
                continue
            events.append({
                "start_btjd": float(segment_times[run[0]]),
                "end_btjd": float(segment_times[run[-1]]),
                "centre_btjd": float(np.median(segment_times[run])),
                "cadence_count": int(len(run)),
                "minimum_relative_flux": float(np.min(flattened[run])),
                "threshold_relative_flux": float(baseline - SIGMA_CLIP * mad),
            })
    return sorted(events, key=lambda event: event["centre_btjd"])


def match_event_centres(
    injected_centres: np.ndarray,
    detected_events: list[dict],
    duration_hours: float,
) -> list[dict]:
    """One-to-one temporal match of detected events to injected event centres."""
    centres = np.asarray(injected_centres, dtype=float)
    tolerance = max(float(duration_hours) / 48.0, DETECTOR_CADENCE_HOURS / 48.0)
    candidates = sorted(
        (float(event["centre_btjd"]), index)
        for index, event in enumerate(detected_events)
    )
    available = set(index for _, index in candidates)
    matches = []
    for centre in sorted(centres):
        options = [
            (abs(candidate_time - centre), index)
            for candidate_time, index in candidates
            if index in available and abs(candidate_time - centre) <= tolerance
        ]
        if not options:
            continue
        distance, selected = min(options)
        available.remove(selected)
        matches.append({
            "injected_centre_btjd": float(centre),
            "detected_event_index": int(selected),
            "absolute_offset_hours": float(distance * 24.0),
        })
    return matches


def _bin_to_30min(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["time"] = pd.to_numeric(frame["time"], errors="coerce")
    frame["relative_flux"] = pd.to_numeric(frame["relative_flux"], errors="coerce")
    frame = frame[np.isfinite(frame["time"]) & np.isfinite(frame["relative_flux"])]
    if frame.empty:
        return frame
    frame["flux"] = 1.0 + frame["relative_flux"]
    frame["_bin"] = np.floor(frame["time"] / (DETECTOR_CADENCE_HOURS / 24.0)).astype("int64")
    result = frame.groupby("_bin", sort=True).agg(
        time=("time", "mean"),
        flux=("flux", "mean"),
    ).reset_index(drop=True)
    return result


def _load_products(manifest_paths: list[str]) -> tuple[dict[str, list[dict]], list[dict], list[str]]:
    products_by_target: dict[str, list[dict]] = defaultdict(list)
    availability = []
    requested_target_ids = set()
    for manifest_name in manifest_paths:
        manifest_path = Path(manifest_name).resolve()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema_version") != "1.0":
            raise ValueError(f"Unsupported processed cohort manifest: {manifest_path}")
        for unavailable in manifest.get("unavailable_targets", []):
            if unavailable.get("target_id"):
                requested_target_ids.add(str(unavailable["target_id"]))
            availability.append({
                "manifest": str(manifest_path),
                "target_id": unavailable.get("target_id"),
                "status": "unavailable",
                "reason": unavailable.get("status", "archive_unavailable"),
            })
        for failed in manifest.get("download_errors", []):
            if failed.get("target_id"):
                requested_target_ids.add(str(failed["target_id"]))
            availability.append({
                "manifest": str(manifest_path),
                "target_id": failed.get("target_id"),
                "status": "download_error",
                "reason": failed.get("error_type", "download_error"),
            })
        for observation in manifest.get("observations", []):
            target_id = str(observation["target_id"])
            requested_target_ids.add(target_id)
            processed_files = observation.get("processed_files", [])
            source_products = observation.get("source_products", [])
            if len(processed_files) != len(source_products):
                raise ValueError(
                    f"{target_id}: processed_files/source_products length mismatch."
                )
            for processed_name, source in zip(processed_files, source_products):
                metadata = source.get("mast_product_metadata") or {}
                if (
                    metadata.get("flux_semantics_verified") is not True
                    or metadata.get("flux_field") != "PDCSAP_FLUX"
                ):
                    availability.append({
                        "manifest": str(manifest_path),
                        "target_id": target_id,
                        "status": "unverified_flux_semantics",
                        "reason": "Only verified SPOC PDCSAP_FLUX products are admitted to this calibration pilot",
                        "product": source.get("source_filename"),
                    })
                    continue
                cdpp = metadata.get("cdpp_2h_ppm")
                crowdsap = metadata.get("crowdsap_fraction")
                if cdpp is None or crowdsap is None:
                    availability.append({
                        "manifest": str(manifest_path),
                        "target_id": target_id,
                        "status": "missing_tiara_metadata",
                        "reason": "CDPP2_0 or CROWDSAP missing from FITS product header",
                        "product": source.get("source_filename"),
                    })
                    continue
                try:
                    cdpp = _finite_positive(cdpp, "cdpp_2h_ppm")
                    crowdsap = _finite_positive(crowdsap, "crowdsap_fraction")
                    if crowdsap > 2:
                        raise ValueError("CROWDSAP outside supported range")
                except ValueError as exc:
                    availability.append({
                        "manifest": str(manifest_path),
                        "target_id": target_id,
                        "status": "invalid_tiara_metadata",
                        "reason": str(exc),
                        "product": source.get("source_filename"),
                    })
                    continue
                csv_path = (manifest_path.parent / processed_name).resolve()
                if not csv_path.is_file():
                    raise FileNotFoundError(f"Processed TESS product missing: {csv_path}")
                frame = pd.read_csv(csv_path)
                if "usable_for_initial_analysis" in frame:
                    usable = frame["usable_for_initial_analysis"].astype(str).str.lower().isin(
                        {"true", "1"}
                    )
                    frame = frame.loc[usable]
                native_time = pd.to_numeric(frame["time"], errors="coerce").to_numpy(dtype=float)
                native_relative_flux = pd.to_numeric(frame["relative_flux"], errors="coerce").to_numpy(dtype=float)
                native_valid = np.isfinite(native_time) & np.isfinite(native_relative_flux)
                native_time = native_time[native_valid]
                native_flux = 1.0 + native_relative_flux[native_valid]
                native_cadence_days = source.get("median_cadence_days")
                if native_cadence_days is None or not np.isfinite(float(native_cadence_days)) or float(native_cadence_days) <= 0:
                    native_cadence_days = float(np.median(np.diff(np.sort(native_time)))) if native_time.size > 1 else None
                if native_cadence_days is None or not np.isfinite(float(native_cadence_days)) or float(native_cadence_days) <= 0:
                    availability.append({
                        "manifest": str(manifest_path),
                        "target_id": target_id,
                        "status": "invalid_native_cadence",
                        "reason": "Could not establish a positive native cadence from the processed product",
                        "product": source.get("source_filename"),
                    })
                    continue
                binned = _bin_to_30min(frame)
                if len(binned) < 97:
                    availability.append({
                        "manifest": str(manifest_path),
                        "target_id": target_id,
                        "status": "insufficient_segment_length",
                        "reason": "Fewer than 97 usable 30-minute bins",
                        "product": source.get("source_filename"),
                    })
                    continue
                products_by_target[target_id].append({
                    "time": binned["time"].to_numpy(dtype=float),
                    "flux": binned["flux"].to_numpy(dtype=float),
                    "native_time": native_time,
                    "native_flux": native_flux,
                    "native_cadence_hours": float(native_cadence_days) * 24.0,
                    "cdpp_2h_ppm": cdpp,
                    "crowdsap_fraction": crowdsap,
                    "flux_field": metadata.get("flux_field"),
                    "flux_semantics_verified": metadata.get("flux_semantics_verified"),
                    "sector_id": source.get("sector_id"),
                    "product_filename": source.get("source_filename"),
                    "source_sha256": source.get("source_sha256"),
                    "processed_sha256": source.get("processed_sha256"),
                    "cadence_hours": DETECTOR_CADENCE_HOURS,
                    "manifest": str(manifest_path),
                })
    return products_by_target, availability, sorted(requested_target_ids)


def _combine_target_products(products: list[dict]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows = []
    for product_index, product in enumerate(products):
        for time, flux in zip(product["time"], product["flux"]):
            rows.append((float(time), float(flux), product_index))
    rows.sort(key=lambda item: item[0])
    deduplicated = []
    seen = set()
    for row in rows:
        key = round(row[0], 8)
        if key in seen:
            continue
        seen.add(key)
        deduplicated.append(row)
    if not deduplicated:
        return np.array([]), np.array([]), np.array([], dtype=int)
    return (
        np.asarray([row[0] for row in deduplicated], dtype=float),
        np.asarray([row[1] for row in deduplicated], dtype=float),
        np.asarray([row[2] for row in deduplicated], dtype=int),
    )


def _cycle_name(sector_id) -> str:
    try:
        sector = int(sector_id)
    except (TypeError, ValueError):
        return "other"
    if 1 <= sector <= 13:
        return "cycle1"
    if 27 <= sector <= 38:
        return "cycle3"
    return "other"


def _count_events_by_cycle(
    products: list[dict],
    transit_centres: np.ndarray,
    duration_hours: float,
) -> dict:
    counts = {"cycle1": 0, "cycle3": 0}
    for centre in np.asarray(transit_centres, dtype=float):
        seen_cycles = set()
        for product in products:
            cycle = _cycle_name(product.get("sector_id"))
            if cycle not in counts:
                continue
            weights = effective_transit_weights(
                product["native_time"],
                np.asarray([centre]),
                duration_hours,
            )[0]
            if float(np.sum(weights)) > 0:
                seen_cycles.add(cycle)
        for cycle in seen_cycles:
            counts[cycle] += 1
    return counts


def _classify_event_pattern(n_transits: int, cycle_counts: dict) -> str:
    if n_transits == 0:
        return "NOT_OBSERVED"
    if n_transits == 1:
        return "MONO"
    if n_transits == 2:
        if cycle_counts.get("cycle1") == 1 and cycle_counts.get("cycle3") == 1:
            return "TRUE_DUO"
        return "DUO"
    if n_transits == 3:
        return "TRIO"
    return "MULTI"


def _summarize_by_event_pattern(
    rows: list[dict],
    *,
    bootstrap_iterations: int,
    seed: int,
) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[row["event_pattern"]].append(row)
    summaries = []
    for pattern, group in sorted(groups.items()):
        observed = np.asarray([float(row["signal_recovered"]) for row in group])
        predicted = np.asarray([float(row["tiara_probability"]) for row in group])
        clipped = np.clip(predicted, 1e-9, 1 - 1e-9)
        threshold_7_3 = np.asarray([float(row["snr_threshold_7_3_probability"]) for row in group])
        threshold_20 = np.asarray([float(row["snr_threshold_20_probability"]) for row in group])
        summaries.append({
            "event_pattern": pattern,
            "trial_count": len(group),
            "target_count": len({row["target_id"] for row in group}),
            "empirical_recovery_rate": float(np.mean(observed)),
            "mean_tiara_probability": float(np.mean(predicted)),
            "empirical_minus_tiara": float(np.mean(observed) - np.mean(predicted)),
            "tiara_brier_score": float(np.mean((predicted - observed) ** 2)),
            "tiara_log_loss": float(-np.mean(
                observed * np.log(clipped) + (1 - observed) * np.log(1 - clipped)
            )),
            "threshold_7_3_empirical_minus_prediction": float(np.mean(observed) - np.mean(threshold_7_3)),
            "threshold_7_3_brier_score": float(np.mean((threshold_7_3 - observed) ** 2)),
            "threshold_7_3_log_loss": float(-np.mean(
                observed * np.log(np.clip(threshold_7_3, 1e-9, 1 - 1e-9))
                + (1 - observed) * np.log(np.clip(1 - threshold_7_3, 1e-9, 1 - 1e-9))
            )),
            "threshold_20_empirical_minus_prediction": float(np.mean(observed) - np.mean(threshold_20)),
            "threshold_20_brier_score": float(np.mean((threshold_20 - observed) ** 2)),
            "threshold_20_log_loss": float(-np.mean(
                observed * np.log(np.clip(threshold_20, 1e-9, 1 - 1e-9))
                + (1 - observed) * np.log(np.clip(1 - threshold_20, 1e-9, 1 - 1e-9))
            )),
            "cluster_bootstrap_difference_95pct": _cluster_bootstrap_difference(
                group,
                iterations=bootstrap_iterations,
                seed=seed + len(summaries) + 100,
            ),
        })
    return summaries


def _trial_snr_and_events(
    products: list[dict],
    *,
    period_days: float,
    epoch_btjd: float,
    depth_fraction: float,
    duration_hours: float,
    ingress_fraction: float = 0.1,
) -> tuple[float, np.ndarray, float, dict]:
    all_times = np.concatenate([product["native_time"] for product in products])
    if all_times.size == 0:
        return 0.0, np.zeros(0, dtype=float), 0.0, {"cycle1": 0, "cycle3": 0}
    _, all_centres = periodic_trapezoid_model(
        all_times,
        period_days=period_days,
        epoch_btjd=epoch_btjd,
        depth_fraction=depth_fraction,
        duration_hours=duration_hours,
        ingress_fraction=ingress_fraction,
    )
    snr_squared = 0.0
    total_effective_points = 0.0
    observed_centres = []
    for centre in all_centres:
        total_for_event = 0.0
        for product in products:
            weights = effective_transit_weights(
                product["native_time"],
                np.asarray([centre]),
                duration_hours,
                ingress_fraction=ingress_fraction,
            )[0]
            total_for_event += float(np.sum(weights))
        if total_for_event > 0:
            observed_centres.append(float(centre))
    observed_centres = np.asarray(observed_centres, dtype=float)
    if observed_centres.size == 0:
        return 0.0, observed_centres, 0.0, {"cycle1": 0, "cycle3": 0}

    for product in products:
        weights = effective_transit_weights(
            product["native_time"],
            observed_centres,
            duration_hours,
            ingress_fraction=ingress_fraction,
        )
        n_eff = float(np.sum(weights))
        total_effective_points += n_eff
        if n_eff <= 0:
            continue
        product_snr = tiara_snr(
            depth_fraction,
            n_eff,
            product["native_cadence_hours"],
            product["cdpp_2h_ppm"],
            product["crowdsap_fraction"],
        )
        snr_squared += product_snr**2
    cycle_counts = _count_events_by_cycle(products, observed_centres, duration_hours)
    return float(np.sqrt(snr_squared)), observed_centres, total_effective_points, cycle_counts


def _inject_and_detect(
    products: list[dict],
    *,
    period_days: float,
    epoch_btjd: float,
    depth_fraction: float,
    duration_hours: float,
) -> tuple[int, int, int, list[dict]]:
    detected_events = []
    injected_centres = None
    for product in products:
        model, centres = periodic_trapezoid_model(
            product["time"],
            period_days=period_days,
            epoch_btjd=epoch_btjd,
            depth_fraction=depth_fraction,
            duration_hours=duration_hours,
        )
        injected_flux = product["flux"] * model
        events = detect_monofind_events(product["time"], injected_flux)
        detected_events.extend(events)
        injected_centres = centres
    if injected_centres is None:
        return 0, 0, 0, []
    # Keep only centres with at least one usable in-transit cadence across products.
    _, observed_centres, _, _ = _trial_snr_and_events(
        products,
        period_days=period_days,
        epoch_btjd=epoch_btjd,
        depth_fraction=depth_fraction,
        duration_hours=duration_hours,
    )
    matches = match_event_centres(observed_centres, detected_events, duration_hours)
    return (
        int(len(observed_centres)),
        int(len(matches)),
        int(len(detected_events)),
        matches,
    )


def _cluster_bootstrap_difference(
    rows: list[dict],
    *,
    iterations: int,
    seed: int,
) -> dict:
    target_ids = sorted({row["target_id"] for row in rows})
    if len(target_ids) < 2:
        return {"lower_95": None, "upper_95": None, "bootstrap_target_count": len(target_ids)}
    by_target = {
        target_id: [row for row in rows if row["target_id"] == target_id]
        for target_id in target_ids
    }
    rng = np.random.default_rng(seed)
    differences = []
    for _ in range(int(iterations)):
        sampled = rng.choice(target_ids, size=len(target_ids), replace=True)
        sample_rows = [
            row
            for target_id in sampled
            for row in by_target[str(target_id)]
        ]
        if not sample_rows:
            continue
        observed = np.mean([float(row["signal_recovered"]) for row in sample_rows])
        predicted = np.mean([float(row["tiara_probability"]) for row in sample_rows])
        differences.append(float(observed - predicted))
    if not differences:
        return {"lower_95": None, "upper_95": None, "bootstrap_target_count": len(target_ids)}
    return {
        "lower_95": float(np.quantile(differences, 0.025)),
        "upper_95": float(np.quantile(differences, 0.975)),
        "bootstrap_target_count": len(target_ids),
        "iterations": int(iterations),
    }


def _summarize_observation_probability(rows: list[dict]) -> list[dict]:
    """Report window-function observation probability separately from recovery."""
    groups = defaultdict(list)
    for row in rows:
        key = (
            float(row["period_days"]),
            float(row["depth_ppm"]),
            float(row["duration_hours"]),
        )
        groups[key].append(row)
    summaries = []
    for (period, depth, duration), group in sorted(groups.items()):
        observed_count = sum(row["status"] == "evaluated" for row in group)
        not_observed_count = sum(row["status"] == "not_observed" for row in group)
        total = observed_count + not_observed_count
        summaries.append({
            "period_days": period,
            "depth_ppm": depth,
            "duration_hours": duration,
            "randomized_epoch_count": total,
            "observed_epoch_count": observed_count,
            "not_observed_epoch_count": not_observed_count,
            "window_observation_probability": (
                float(observed_count / total) if total else None
            ),
            "target_count": len({row["target_id"] for row in group}),
        })
    return summaries


def _summarize(rows: list[dict], *, bootstrap_iterations: int, seed: int) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[int(row["n_transits_observed"])].append(row)
    summaries = []
    for n_transits, group in sorted(groups.items()):
        observed = np.asarray([float(row["signal_recovered"]) for row in group])
        predicted = np.asarray([float(row["tiara_probability"]) for row in group])
        clipped = np.clip(predicted, 1e-9, 1 - 1e-9)
        brier = float(np.mean((predicted - observed) ** 2))
        log_loss = float(-np.mean(observed * np.log(clipped) + (1 - observed) * np.log(1 - clipped)))
        threshold_7_3 = np.asarray([float(row["snr_threshold_7_3_probability"]) for row in group])
        threshold_20 = np.asarray([float(row["snr_threshold_20_probability"]) for row in group])
        threshold_7_3_clipped = np.clip(threshold_7_3, 1e-9, 1 - 1e-9)
        threshold_20_clipped = np.clip(threshold_20, 1e-9, 1 - 1e-9)
        threshold_7_3_brier = float(np.mean((threshold_7_3 - observed) ** 2))
        threshold_20_brier = float(np.mean((threshold_20 - observed) ** 2))
        threshold_7_3_log_loss = float(-np.mean(
            observed * np.log(threshold_7_3_clipped)
            + (1 - observed) * np.log(1 - threshold_7_3_clipped)
        ))
        threshold_20_log_loss = float(-np.mean(
            observed * np.log(threshold_20_clipped)
            + (1 - observed) * np.log(1 - threshold_20_clipped)
        ))
        bootstrap = _cluster_bootstrap_difference(
            group,
            iterations=bootstrap_iterations,
            seed=seed + n_transits,
        )
        coeff = tiara_coefficients(n_transits)
        summaries.append({
            "observed_transit_count": n_transits,
            "trial_count": len(group),
            "target_count": len({row["target_id"] for row in group}),
            "empirical_recovery_rate": float(np.mean(observed)),
            "mean_tiara_probability": float(np.mean(predicted)),
            "empirical_minus_tiara": float(np.mean(observed) - np.mean(predicted)),
            "brier_score": brier,
            "log_loss": log_loss,
            "threshold_7_3_empirical_minus_prediction": float(np.mean(observed) - np.mean(threshold_7_3)),
            "threshold_7_3_brier_score": threshold_7_3_brier,
            "threshold_7_3_log_loss": threshold_7_3_log_loss,
            "threshold_20_empirical_minus_prediction": float(np.mean(observed) - np.mean(threshold_20)),
            "threshold_20_brier_score": threshold_20_brier,
            "threshold_20_log_loss": threshold_20_log_loss,
            "tiara_coefficient_source": coeff["source"],
            "cluster_bootstrap_difference_95pct": bootstrap,
        })
    return summaries


def evaluate_tess_tiara_transfer(
    manifest_paths: list[str],
    *,
    output_path: str,
    trials_per_cell: int = 5,
    seed: int = 20261221,
    max_targets: int | None = None,
    periods_days: tuple[float, ...] = PILOT_PERIODS_DAYS,
    depths_ppm: tuple[float, ...] = PILOT_DEPTHS_PPM,
    durations_hours: tuple[float, ...] = PILOT_DURATIONS_HOURS,
    bootstrap_iterations: int = 1000,
) -> dict:
    if not manifest_paths:
        raise ValueError("At least one processed cohort manifest is required.")
    if trials_per_cell < 1:
        raise ValueError("trials_per_cell must be positive.")
    products_by_target, availability, requested_target_ids = _load_products(manifest_paths)
    target_ids = sorted(products_by_target)
    if max_targets is not None:
        target_ids = target_ids[: int(max_targets)]
    rng = np.random.default_rng(seed)
    trials = []
    skipped = []
    for target_id in target_ids:
        products = products_by_target[target_id]
        if not products:
            skipped.append({"target_id": target_id, "reason": "no_usable_products"})
            continue
        combined_times, _, _ = _combine_target_products(products)
        if combined_times.size < 97:
            skipped.append({"target_id": target_id, "reason": "insufficient_combined_baseline"})
            continue
        t_min = float(np.min(combined_times))
        t_max = float(np.max(combined_times))
        for period in periods_days:
            for depth_ppm in depths_ppm:
                for duration in durations_hours:
                    for replicate in range(int(trials_per_cell)):
                        epoch = float(rng.uniform(t_min, t_min + float(period)))
                        snr, observed_centres, n_eff, cycle_counts = _trial_snr_and_events(
                            products,
                            period_days=float(period),
                            epoch_btjd=epoch,
                            depth_fraction=float(depth_ppm) * 1e-6,
                            duration_hours=float(duration),
                        )
                        n_transits = int(len(observed_centres))
                        if n_transits == 0:
                            trials.append({
                                "target_id": target_id,
                                "period_days": float(period),
                                "depth_ppm": float(depth_ppm),
                                "duration_hours": float(duration),
                                "replicate": replicate,
                                "epoch_btjd": epoch,
                                "status": "not_observed",
                                "n_transits_observed": 0,
                                "n_transits_cycle1": 0,
                                "n_transits_cycle3": 0,
                                "event_pattern": "NOT_OBSERVED",
                                "effective_in_transit_points": 0.0,
                                "tiara_snr": 0.0,
                                "tiara_probability": None,
                                "snr_threshold_7_3_probability": None,
                                "snr_threshold_20_probability": None,
                                "detected_event_count": 0,
                                "signal_recovered": None,
                            })
                            continue
                        n_observed, n_matched, n_detected, matches = _inject_and_detect(
                            products,
                            period_days=float(period),
                            epoch_btjd=epoch,
                            depth_fraction=float(depth_ppm) * 1e-6,
                            duration_hours=float(duration),
                        )
                        # A monotransit is recovered by one matched event. For two or
                        # more observed events, require at least two matched events.
                        required_events = 1 if n_observed == 1 else 2
                        recovered = bool(n_matched >= required_events)
                        trials.append({
                            "target_id": target_id,
                            "period_days": float(period),
                            "depth_ppm": float(depth_ppm),
                            "duration_hours": float(duration),
                            "replicate": replicate,
                            "epoch_btjd": epoch,
                            "status": "evaluated",
                            "n_transits_observed": n_observed,
                            "n_transits_cycle1": int(cycle_counts["cycle1"]),
                            "n_transits_cycle3": int(cycle_counts["cycle3"]),
                            "event_pattern": _classify_event_pattern(n_observed, cycle_counts),
                            "effective_in_transit_points": float(n_eff),
                            "tiara_snr": float(snr),
                            "tiara_probability": tiara_gamma_probability(snr, n_observed),
                            "snr_threshold_7_3_probability": float(snr >= 7.3),
                            "snr_threshold_20_probability": float(snr >= 20.0),
                            "detected_event_count": int(n_detected),
                            "matched_event_count": int(n_matched),
                            "required_matched_events": int(required_events),
                            "signal_recovered": recovered,
                            "event_matches": matches,
                        })
    evaluated = [row for row in trials if row["status"] == "evaluated"]
    not_observed = [row for row in trials if row["status"] == "not_observed"]
    manifest_labels = [
        f"{Path(path).parent.parent.name}/{Path(path).name}"
        for path in manifest_paths
    ]
    manifest_hashes = {
        label: hashlib.sha256(Path(path).read_bytes()).hexdigest()
        for label, path in zip(manifest_labels, manifest_paths)
    }
    result = {
        "schema_version": "1.0",
        "study_id": "THE_UNSEEN_TESS_TIARA_TRANSFER_PILOT_V1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "input_manifests": manifest_labels,
        "input_manifest_sha256": manifest_hashes,
        "random_seed": int(seed),
        "bootstrap_iterations": int(bootstrap_iterations),
        "target_count_requested": len(requested_target_ids),
        "requested_target_ids": requested_target_ids,
        "target_count_with_usable_products": len(target_ids) - len(skipped),
        "target_product_inventory": {
            target_id: [
                {
                    "sector_id": product.get("sector_id"),
                    "product_filename": product.get("product_filename"),
                    "native_cadence_hours": product.get("native_cadence_hours"),
                    "cdpp_2h_ppm": product.get("cdpp_2h_ppm"),
                    "crowdsap_fraction": product.get("crowdsap_fraction"),
                    "flux_field": product.get("flux_field"),
                    "flux_semantics_verified": product.get("flux_semantics_verified"),
                    "source_sha256": product.get("source_sha256"),
                    "processed_sha256": product.get("processed_sha256"),
                }
                for product in products_by_target[target_id]
            ]
            for target_id in target_ids
        },
        "trials_per_signal_cell": int(trials_per_cell),
        "grid": {
            "periods_days": [float(value) for value in periods_days],
            "depths_ppm": [float(value) for value in depths_ppm],
            "durations_hours": [float(value) for value in durations_hours],
        },
        "injection_model": {
            "shape": "trapezoid",
            "ingress_fraction_per_side": 0.1,
            "limb_darkening": False,
            "finite_exposure_integration": False,
            "event_match_tolerance": "max(half the injected transit duration, half a 30-minute detector cadence)",
        },
        "detector": {
            "name": "monofind-style single-event threshold detector",
            "method": "quality flag = 0; normalize each continuous segment; split at gaps >2.4 h; five-pass 48 h Savitzky-Golay flattening; event requires three consecutive 30-minute points >3 raw median absolute deviations below median",
            "source": "Hawthorn et al. 2024, TESS duotransit search method",
            "not_equivalent_to": [
                "SPOC TPS",
                "QLP BLS",
                "TESS Single Transit Search (STS)",
                "TIaRA's probabilistic detection-and-vetting model",
            ],
        },
        "tiara_transfer_model": {
            "equation": "SNR = depth * CROWDSAP * sqrt(N_trans_eff * cadence_hours) / CDPP2_0_relative",
            "probability": "c_N * regularized_lower_incomplete_gamma(alpha_N, SNR / beta_N)",
            "coefficient_source": "Rodel et al. 2024 Table 1; N=1 and N=2 coefficients are linearly extrapolated in that work, N>=3 coefficients are from Hsu et al. 2019",
            "comparison_thresholds": [7.3, 20.0],
            "comparison_threshold_note": "TIaRA records fixed SNR thresholds of 7.3 and 20 as comparison baselines; these are evaluated as deterministic probability rules alongside the gamma transfer.",
            "limitations": [
                "This tests transfer to the declared monofind-style detector, not the full SPOC or QLP detection-and-vetting chain.",
                "The 11-target development sample is purposive and is not a representative TESS population sample.",
                "The experiment measures injected-signal recovery only; it does not estimate a false-positive rate or label any target as quiet.",
                "The trapezoidal injection model omits limb darkening and is a development approximation.",
            ],
        },
        "status_counts": {
            "evaluated": len(evaluated),
            "not_observed": len(not_observed),
            "skipped_targets": len(skipped),
            "archive_or_metadata_states": len(availability),
        },
        "window_observation_probability_by_signal_cell": _summarize_observation_probability(trials),
        "summary_by_observed_transit_count": _summarize(
            evaluated,
            bootstrap_iterations=bootstrap_iterations,
            seed=seed,
        ),
        "summary_by_event_pattern": _summarize_by_event_pattern(
            evaluated,
            bootstrap_iterations=bootstrap_iterations,
            seed=seed,
        ),
        "event_pattern_definitions": {
            "MONO": "one observed event",
            "DUO": "two observed events not split one-per-Cycle-1-and-Cycle-3",
            "TRUE_DUO": "exactly one observed event in Cycle 1 and one in Cycle 3",
            "TRIO": "three observed events",
            "MULTI": "four or more observed events",
        },
        "skipped_targets": skipped,
        "availability_states": availability,
        "trials": trials,
    }
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Run an exploratory TESS empirical recovery pilot against the TIaRA Kepler gamma transfer curve."
    )
    parser.add_argument("--manifest", nargs="+", required=True, help="One or more processed cohort manifests.")
    parser.add_argument("--output", required=True, help="Output JSON path.")
    parser.add_argument("--trials-per-cell", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20261221)
    parser.add_argument("--max-targets", type=int)
    parser.add_argument("--bootstrap-iterations", type=int, default=1000)
    args = parser.parse_args()
    result = evaluate_tess_tiara_transfer(
        args.manifest,
        output_path=args.output,
        trials_per_cell=args.trials_per_cell,
        seed=args.seed,
        max_targets=args.max_targets,
        bootstrap_iterations=args.bootstrap_iterations,
    )
    print(json.dumps({
        "output": str(Path(args.output).resolve()),
        "study_id": result["study_id"],
        "target_count_requested": result["target_count_requested"],
        "target_count_with_usable_products": result["target_count_with_usable_products"],
        "status_counts": result["status_counts"],
        "window_observation_probability_by_signal_cell": result["window_observation_probability_by_signal_cell"],
        "summary_by_observed_transit_count": result["summary_by_observed_transit_count"],
        "summary_by_event_pattern": result["summary_by_event_pattern"],
    }, indent=2))


if __name__ == "__main__":
    main()
