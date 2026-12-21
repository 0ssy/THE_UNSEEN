"""Validated, signal-cell-specific TESS injection-recovery calibration evidence.

This validates calibration-only summaries for one target. It intentionally
contains no confirmatory outcomes or injection truth. The contract is an
interface specification and is not yet wired into the UERE assessment engine.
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


def _validate_cell(cell: Mapping[str, Any], index: int) -> dict:
    path = f"calibration.cells[{index}]"
    _require(isinstance(cell, Mapping), f"{path} must be an object")
    _reject_unknown_fields(
        cell,
        {
            "cell_id", "period_days", "transit_depth_fraction", "duration_hours",
            "trial_ids", "n_trials", "n_recovered", "recovery_fraction",
            "confidence_interval",
        },
        path,
    )
    _require(isinstance(cell.get("cell_id"), str) and bool(cell["cell_id"].strip()),
             f"{path}.cell_id must be a non-empty string")
    for key in ("period_days", "transit_depth_fraction", "duration_hours"):
        value = cell.get(key)
        _require(type(value) in (int, float) and math.isfinite(value) and value > 0,
                 f"{path}.{key} must be a finite positive number")

    trial_ids = cell.get("trial_ids")
    _require(isinstance(trial_ids, list) and trial_ids,
             f"{path}.trial_ids must be a non-empty list")
    _require(all(isinstance(item, str) and item.strip() for item in trial_ids),
             f"{path}.trial_ids must contain non-empty strings")
    _require(len(trial_ids) == len(set(trial_ids)),
             f"{path}.trial_ids must be unique within the cell")

    n_trials = cell.get("n_trials")
    n_recovered = cell.get("n_recovered")
    _require(type(n_trials) is int and n_trials > 0,
             f"{path}.n_trials must be a positive integer")
    _require(type(n_recovered) is int and 0 <= n_recovered <= n_trials,
             f"{path}.n_recovered must be an integer between zero and n_trials")
    _require(n_trials == len(trial_ids),
             f"{path}.n_trials must equal the number of trial_ids")

    fraction = cell.get("recovery_fraction")
    _require(type(fraction) in (int, float) and math.isfinite(fraction),
             f"{path}.recovery_fraction must be finite")
    expected_fraction = n_recovered / n_trials
    _require(math.isclose(float(fraction), expected_fraction, rel_tol=0, abs_tol=1e-12),
             f"{path}.recovery_fraction does not equal n_recovered / n_trials")

    interval = cell.get("confidence_interval")
    _require(isinstance(interval, Mapping), f"{path}.confidence_interval must be an object")
    _reject_unknown_fields(interval, {"method", "lower", "upper"}, f"{path}.confidence_interval")
    _require(interval.get("method") == "wilson_95",
             f"{path}.confidence_interval method must be wilson_95")
    lower, upper = interval.get("lower"), interval.get("upper")
    _require(type(lower) in (int, float) and type(upper) in (int, float),
             f"{path}.confidence_interval bounds must be numeric")
    _require(math.isfinite(lower) and math.isfinite(upper)
             and 0 <= lower <= fraction <= upper <= 1,
             f"{path}.confidence_interval bounds must contain recovery_fraction within [0, 1]")
    expected_lower, expected_upper = _wilson_interval(n_recovered, n_trials)
    _require(math.isclose(lower, expected_lower, abs_tol=1e-9)
             and math.isclose(upper, expected_upper, abs_tol=1e-9),
             f"{path}.confidence_interval does not match the declared Wilson 95% method")

    return {
        "cell_id": cell["cell_id"],
        "period_days": float(cell["period_days"]),
        "transit_depth_fraction": float(cell["transit_depth_fraction"]),
        "duration_hours": float(cell["duration_hours"]),
        "trial_ids": list(trial_ids),
        "n_trials": n_trials,
        "n_recovered": n_recovered,
        "recovery_fraction": float(fraction),
        "confidence_interval": {
            "method": "wilson_95", "lower": float(lower), "upper": float(upper)
        },
    }


def validate_tess_recovery_summary(
    summary: Mapping[str, Any],
    *,
    expected_target_id: str,
    expected_search_scope: str,
) -> dict:
    """Validate per-signal-cell calibration evidence for one TESS target.

    Each cell is a separate period/depth/duration configuration. Trial IDs
    must be unique across the entire calibration set. Confirmatory truth and
    outcomes remain in the evaluator's separate truth store.
    """
    _require(isinstance(summary, Mapping), "summary must be a JSON object")
    _reject_unknown_fields(
        summary,
        {"schema_version", "target_id", "search_scope", "detector", "calibration", "provenance"},
        "summary",
    )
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
        {"set_id", "random_seed", "injection_config_sha256", "cells"},
        "calibration",
    )
    _require(isinstance(calibration.get("set_id"), str) and bool(calibration["set_id"].strip()),
             "calibration set_id must be a non-empty string")
    _require(type(calibration.get("random_seed")) is int and calibration["random_seed"] >= 0,
             "calibration.random_seed must be a non-negative integer")
    _require(isinstance(calibration.get("injection_config_sha256"), str)
             and bool(_SHA256.fullmatch(calibration["injection_config_sha256"])),
             "calibration.injection_config_sha256 must be a lowercase SHA-256 digest")

    raw_cells = calibration.get("cells")
    _require(isinstance(raw_cells, list) and raw_cells,
             "calibration.cells must be a non-empty list")
    cells = [_validate_cell(cell, index) for index, cell in enumerate(raw_cells)]
    cell_ids = [cell["cell_id"] for cell in cells]
    _require(len(cell_ids) == len(set(cell_ids)), "calibration cell_id values must be unique")
    signal_cells = [
        (cell["period_days"], cell["transit_depth_fraction"], cell["duration_hours"])
        for cell in cells
    ]
    _require(len(signal_cells) == len(set(signal_cells)),
             "calibration signal cells must be unique")
    all_trial_ids = [trial_id for cell in cells for trial_id in cell["trial_ids"]]
    _require(len(all_trial_ids) == len(set(all_trial_ids)),
             "calibration trial_ids must be unique across all signal cells")

    provenance = summary.get("provenance")
    _require(isinstance(provenance, Mapping), "provenance must be an object")
    _reject_unknown_fields(
        provenance, {"product_sha256", "pipeline_version", "retrieved_at"}, "provenance"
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
    _require(parsed_retrieved_at.tzinfo is not None and parsed_retrieved_at.utcoffset() is not None,
             "provenance.retrieved_at must include an explicit timezone")

    return {
        "target_id": expected_target_id,
        "search_scope": expected_search_scope,
        "calibration_set_id": calibration["set_id"],
        "random_seed": calibration["random_seed"],
        "injection_config_sha256": calibration["injection_config_sha256"],
        "cells": cells,
        "detector": dict(detector),
        "provenance": dict(provenance),
    }
