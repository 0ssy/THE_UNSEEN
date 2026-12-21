"""Validated contract for target-specific TESS injection-recovery calibration evidence.

This module validates a *calibration summary* that may be supplied to both
study arms. It deliberately does not accept confirmatory truth or labels.
It is a Stage 1 interface specification; it does not yet wire this payload
into the UERE assessment engine.
"""
from __future__ import annotations

from datetime import datetime
import math
import re
from typing import Any, Mapping


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_Z95 = 1.959963984540054


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _reject_unknown_fields(value: Mapping[str, Any], allowed: set[str], path: str) -> None:
    extra = set(value) - allowed
    _require(not extra, f"unexpected fields in {path} are forbidden: {sorted(extra)}")


def _wilson_interval(successes: int, trials: int) -> tuple[float, float]:
    """Return the two-sided 95% Wilson score interval."""
    p = successes / trials
    z2 = _Z95 * _Z95
    denominator = 1.0 + z2 / trials
    centre = (p + z2 / (2.0 * trials)) / denominator
    half = (_Z95 * math.sqrt((p * (1.0 - p) / trials) + z2 / (4.0 * trials * trials))) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


def validate_tess_recovery_summary(
    summary: Mapping[str, Any],
    *,
    expected_target_id: str,
    expected_search_scope: str,
) -> dict:
    """Validate a provenance-complete calibration summary for one TESS target.

    The summary is an aggregate over calibration injections only. Confirmatory
    trial truth, labels, and outcomes must remain in the evaluator's separate
    truth store and must never be included here.
    """
    _require(isinstance(summary, Mapping), "summary must be a JSON object")
    allowed = {
        "schema_version", "target_id", "search_scope", "detector",
        "calibration", "provenance",
    }
    extra = set(summary) - allowed
    _require(not extra, f"unexpected fields are forbidden: {sorted(extra)}")
    _require(summary.get("schema_version") == "1.0", "schema_version must be '1.0'")
    _require(isinstance(expected_target_id, str) and bool(expected_target_id.strip()),
             "expected_target_id must be a non-empty string")
    _require(isinstance(expected_search_scope, str) and bool(expected_search_scope.strip()),
             "expected_search_scope must be a non-empty string")
    _require(summary.get("target_id") == expected_target_id,
             "target_id does not match the expected target")
    _require(summary.get("search_scope") == expected_search_scope,
             "search_scope does not match the frozen search scope")

    detector = summary.get("detector")
    _require(isinstance(detector, Mapping), "detector must be an object")
    _reject_unknown_fields(detector, {"name", "version", "config_sha256"}, "detector")
    _require(isinstance(detector.get("name"), str) and bool(detector["name"].strip())
             and isinstance(detector.get("version"), str) and bool(detector["version"].strip()),
             "detector name and version must be non-empty strings")
    _require(isinstance(detector.get("config_sha256"), str)
             and bool(_SHA256.fullmatch(detector["config_sha256"])),
             "detector.config_sha256 must be a lowercase SHA-256 digest")

    calibration = summary.get("calibration")
    _require(isinstance(calibration, Mapping), "calibration must be an object")
    _reject_unknown_fields(
        calibration,
        {"set_id", "trial_ids", "n_trials", "n_recovered", "recovery_fraction", "confidence_interval"},
        "calibration",
    )
    _require(isinstance(calibration.get("set_id"), str) and bool(calibration["set_id"].strip()),
             "calibration set_id must be a non-empty string")
    trial_ids = calibration.get("trial_ids")
    _require(isinstance(trial_ids, list) and trial_ids,
             "calibration trial_ids must be a non-empty list")
    _require(all(isinstance(item, str) and item for item in trial_ids),
             "calibration trial_ids must contain non-empty strings")
    _require(len(trial_ids) == len(set(trial_ids)),
             "calibration trial_ids must be unique")
    n_trials = calibration.get("n_trials")
    n_recovered = calibration.get("n_recovered")
    _require(type(n_trials) is int and n_trials > 0,
             "n_trials must be a positive integer")
    _require(type(n_recovered) is int and 0 <= n_recovered <= n_trials,
             "n_recovered must be an integer between zero and n_trials")
    _require(n_trials == len(trial_ids),
             "n_trials must equal the number of calibration trial_ids")
    fraction = calibration.get("recovery_fraction")
    _require(type(fraction) in (int, float) and math.isfinite(fraction),
             "recovery_fraction must be finite")
    _require(math.isclose(float(fraction), n_recovered / n_trials, rel_tol=0, abs_tol=1e-12),
             "recovery_fraction does not equal n_recovered / n_trials")

    interval = calibration.get("confidence_interval")
    _require(isinstance(interval, Mapping), "confidence_interval must be an object")
    _reject_unknown_fields(interval, {"method", "lower", "upper"}, "calibration.confidence_interval")
    _require(interval.get("method") == "wilson_95",
             "confidence_interval method must be wilson_95")
    lower, upper = interval.get("lower"), interval.get("upper")
    _require(type(lower) in (int, float) and type(upper) in (int, float),
             "confidence interval bounds must be numeric")
    _require(math.isfinite(lower) and math.isfinite(upper)
             and 0 <= lower <= fraction <= upper <= 1,
             "confidence interval bounds must contain recovery_fraction within [0, 1]")
    expected_lower, expected_upper = _wilson_interval(n_recovered, n_trials)
    _require(math.isclose(lower, expected_lower, abs_tol=1e-9)
             and math.isclose(upper, expected_upper, abs_tol=1e-9),
             "confidence interval does not match the declared Wilson 95% method")

    provenance = summary.get("provenance")
    _require(isinstance(provenance, Mapping), "provenance must be an object")
    _reject_unknown_fields(
        provenance,
        {"product_sha256", "pipeline_version", "retrieved_at"},
        "provenance",
    )
    product_hashes = provenance.get("product_sha256")
    _require(isinstance(product_hashes, Mapping) and product_hashes,
             "provenance.product_sha256 must contain source-product hashes")
    _require(all(isinstance(key, str) and key
                 and isinstance(value, str) and bool(_SHA256.fullmatch(value))
                 for key, value in product_hashes.items()),
             "every source product must have a lowercase SHA-256 digest")
    _require(isinstance(provenance.get("pipeline_version"), str)
             and bool(provenance["pipeline_version"].strip()),
             "provenance.pipeline_version must be a non-empty string")
    retrieved_at = provenance.get("retrieved_at")
    _require(isinstance(retrieved_at, str), "provenance.retrieved_at is required")
    try:
        parsed_retrieved_at = datetime.fromisoformat(retrieved_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("provenance.retrieved_at must be ISO-8601") from exc
    _require(
        parsed_retrieved_at.tzinfo is not None and parsed_retrieved_at.utcoffset() is not None,
        "provenance.retrieved_at must include an explicit timezone",
    )

    return {
        "target_id": expected_target_id,
        "search_scope": expected_search_scope,
        "calibration_set_id": calibration["set_id"],
        "n_trials": n_trials,
        "n_recovered": n_recovered,
        "recovery_fraction": float(fraction),
        "confidence_interval": {"method": "wilson_95", "lower": float(lower), "upper": float(upper)},
        "calibration_trial_ids": list(trial_ids),
        "detector": dict(detector),
        "provenance": dict(provenance),
    }
