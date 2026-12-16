"""Convert one schema-verified TESS SPOC TCE CSV row into a UERE evidence card.

Only exact reviewed schema fingerprints are accepted. Any explicitly listed
unmapped columns are retained as raw values and are never semantically guessed.
Known legacy schemas and unknown headers are rejected.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from unseen.evidence_engine import EvidenceReasoningEngine
from unseen.evidence_models import EvidenceCase, ObservationMetrics, SignalEvidence


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REGISTRY = PROJECT_ROOT / "configs" / "tess_tce_csv_schema_registry.json"
MISSING_TOKENS = {"", "nan", "na", "null", "none"}


class UnsupportedTceCsvSchemaError(ValueError):
    """Raised when a TCE CSV header has no reviewed semantic mapping."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parse_preamble_and_header(handle):
    preamble: dict[str, str] = {}
    header_line = None
    for line in handle:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            match = re.match(
                r"^#\s*(Mission|Search|Sectors|Created Date)\s*=\s*(.*?)\s*$",
                stripped,
                re.I,
            )
            if match:
                preamble[match.group(1).casefold().replace(" ", "_")] = match.group(2)
            continue
        header_line = stripped
        break
    if header_line is None:
        raise ValueError("TCE CSV has no header after its comment preamble.")
    columns = next(csv.reader([header_line]))
    if not columns or len(columns) != len(set(columns)):
        raise ValueError("TCE CSV header is empty or contains duplicate columns.")
    return preamble, header_line, columns


def _resolve_schema(columns, header_line, registry_path):
    registry = json.loads(Path(registry_path).read_text(encoding="utf-8"))
    header_sha256 = hashlib.sha256(header_line.encode("utf-8")).hexdigest()
    schemas = registry.get("schemas", [])
    for schema in schemas:
        if schema.get("header_sha256") != header_sha256:
            continue
        if schema.get("status") != "supported":
            raise UnsupportedTceCsvSchemaError(
                "TCE CSV schema {!r} is recognized but not supported: {}".format(
                    schema.get("schema_id"),
                    schema.get("reason", "no reviewed field mapping is registered"),
                )
            )
        if len(columns) != schema.get("column_count"):
            raise UnsupportedTceCsvSchemaError("TCE CSV header column count does not match its registry entry.")
        missing = sorted(set(schema.get("required_columns", [])) - set(columns))
        unmapped_columns = set(schema.get("unmapped_columns", []))
        mapped_columns = {item.get("column") for item in schema.get("field_mapping", {}).values()}
        overlap = sorted(unmapped_columns & mapped_columns)
        if overlap:
            raise UnsupportedTceCsvSchemaError(
                f"Columns cannot be both semantically mapped and marked unmapped: {overlap}"
            )
        missing_unmapped = sorted(unmapped_columns - set(columns))
        if missing_unmapped:
            raise UnsupportedTceCsvSchemaError(
                f"Registered unmapped columns are missing from the header: {missing_unmapped}"
            )
        if missing:
            raise UnsupportedTceCsvSchemaError(
                f"Supported TCE CSV schema is missing required columns: {missing}"
            )
        return registry, schema, header_sha256
    raise UnsupportedTceCsvSchemaError(
        "Unrecognized TCE CSV header fingerprint {} ({} columns); no semantic mapping is registered.".format(
            header_sha256, len(columns)
        )
    )


def _raw_value(row: dict[str, Any], mapping: dict, key: str) -> str | None:
    column = mapping[key]["column"]
    value = row.get(column)
    if value is None:
        return None
    text = str(value).strip()
    return None if text.casefold() in MISSING_TOKENS else text


def _optional_float(row: dict[str, Any], mapping: dict, key: str) -> float | None:
    raw = _raw_value(row, mapping, key)
    if raw is None:
        return None
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"Mapped numeric field {key!r} is not numeric: {raw!r}") from exc
    if not math.isfinite(value):
        raise ValueError(f"Mapped numeric field {key!r} is not finite.")
    return value


def _optional_bool(row: dict[str, Any], mapping: dict, key: str) -> bool | None:
    raw = _raw_value(row, mapping, key)
    if raw is None:
        return None
    token = raw.casefold()
    if token in {"true", "t", "1", "yes"}:
        return True
    if token in {"false", "f", "0", "no"}:
        return False
    raise ValueError(f"Mapped boolean field {key!r} has unsupported value {raw!r}.")


def _optional_nonnegative_int(row: dict[str, Any], mapping: dict, key: str) -> int | None:
    value = _optional_float(row, mapping, key)
    if value is None:
        return None
    if value < 0 or not value.is_integer():
        raise ValueError(f"Mapped integer field {key!r} must be a non-negative integer.")
    return int(value)


def _validate_source_url(source_url: str | None) -> str | None:
    if source_url is None:
        return None
    parsed = urlparse(source_url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "archive.stsci.edu"
        or not parsed.path.startswith("/missions/tess/catalogs/tce/")
        or not parsed.path.lower().endswith(".csv")
    ):
        raise ValueError("source_url must be an exact HTTPS MAST TESS TCE CSV archive URL.")
    return source_url


def _select_row(handle, columns, *, tce_id: str | None, row_index: int | None, tic_id: str | None, tce_number: int | None, tce_id_column: str, target_id_column: str, tce_number_column: str):
    reader = csv.DictReader(handle, fieldnames=columns)
    selected = None
    selected_index = None
    matches = 0
    for index, row in enumerate(reader):
        if None in row:
            raise ValueError(f"TCE CSV row {index} has more values than the registered header.")
        if all(value is None for value in row.values()):
            continue
        if row_index is not None:
            if index == row_index:
                selected, selected_index = row, index
                break
        elif tce_id is not None:
            if str(row.get(tce_id_column, "")).strip() == tce_id:
                matches += 1
                if matches > 1:
                    raise ValueError(f"TCE identifier {tce_id!r} occurs more than once in this CSV.")
                selected, selected_index = row, index
        else:
            row_tic = str(row.get(target_id_column, "")).strip()
            row_number = str(row.get(tce_number_column, "")).strip()
            if row_tic.isdigit() and row_number.isdigit():
                if str(int(row_tic)) == str(int(tic_id)) and int(row_number) == tce_number:
                    matches += 1
                    if matches > 1:
                        raise ValueError(
                            f"TIC {tic_id} and TCE number {tce_number} identify more than one row in this CSV."
                        )
                    selected, selected_index = row, index
    if selected is None:
        if row_index is not None:
            selector = f"row index {row_index}"
        elif tce_id is not None:
            selector = f"TCE identifier {tce_id!r}"
        else:
            selector = f"TIC {tic_id} and TCE number {tce_number}"
        raise LookupError(f"No TCE CSV record matched {selector}.")
    return selected, selected_index


def build_tce_csv_evidence(
    csv_path: str | Path,
    *,
    tce_id: str | None = None,
    row_index: int | None = None,
    tic_id: str | None = None,
    tce_number: int | str | None = None,
    source_url: str | None = None,
    registry_path: str | Path = DEFAULT_REGISTRY,
):
    """Build a UERE evidence case from one selected row in a reviewed TCE CSV schema."""
    has_tic_selector = tic_id is not None or tce_number is not None
    if has_tic_selector and (tic_id is None or tce_number is None):
        raise ValueError("Provide both tic_id and tce_number for TIC/TCE selection.")
    selector_count = int(tce_id is not None) + int(row_index is not None) + int(has_tic_selector)
    if selector_count != 1:
        raise ValueError("Provide exactly one selector: tce_id, row_index, or tic_id plus tce_number.")
    if row_index is not None and (
        isinstance(row_index, bool) or not isinstance(row_index, int) or row_index < 0
    ):
        raise ValueError("row_index must be a non-negative integer.")
    if tce_id is not None and (not isinstance(tce_id, str) or not tce_id.strip()):
        raise ValueError("tce_id must be a non-empty string.")
    if has_tic_selector:
        if not isinstance(tic_id, str) or not tic_id.strip() or not tic_id.isdigit():
            raise ValueError("tic_id must be a non-empty numeric string.")
        if isinstance(tce_number, bool) or not str(tce_number).isdigit() or int(tce_number) < 1:
            raise ValueError("tce_number must be a positive integer.")
        tce_number = int(tce_number)
    selector_tic_id = tic_id
    selector_tce_number = tce_number
    source_url = _validate_source_url(source_url)

    csv_path = Path(csv_path)
    if not csv_path.is_file():
        raise FileNotFoundError(csv_path)
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        preamble, header_line, columns = _parse_preamble_and_header(handle)
        registry, schema, header_sha256 = _resolve_schema(columns, header_line, registry_path)
        mapping = schema.get("field_mapping", {})
        tce_id_column = mapping.get("tce_id", {}).get("column")
        if not isinstance(tce_id_column, str) or tce_id_column not in columns:
            raise UnsupportedTceCsvSchemaError(
                "Supported TCE CSV schema has no valid registered TCE identifier column."
            )
        target_id_column = mapping.get("target_id", {}).get("column")
        tce_number_column = mapping.get("tce_number", {}).get("column")
        if not isinstance(target_id_column, str) or target_id_column not in columns:
            raise UnsupportedTceCsvSchemaError("Supported TCE CSV schema has no valid target ID column.")
        if not isinstance(tce_number_column, str) or tce_number_column not in columns:
            raise UnsupportedTceCsvSchemaError("Supported TCE CSV schema has no valid TCE number column.")
        row, selected_index = _select_row(
            handle,
            columns,
            tce_id=tce_id,
            row_index=row_index,
            tic_id=tic_id,
            tce_number=tce_number,
            tce_id_column=tce_id_column,
            target_id_column=target_id_column,
            tce_number_column=tce_number_column,
        )
    source_tce_id = _raw_value(row, mapping, "tce_id")
    ticid = _raw_value(row, mapping, "target_id")
    tce_number = _raw_value(row, mapping, "tce_number")
    if not source_tce_id or not ticid or not tce_number:
        raise ValueError("Selected TCE row must contain its TCE ID, TIC ID, and TCE planet number.")
    if not ticid.isdigit() or not tce_number.isdigit():
        raise ValueError("Selected TCE row must contain numeric TIC ID and TCE planet number fields.")

    fit_converged = _optional_bool(row, mapping, "fit_converged")
    period = _optional_float(row, mapping, "period_days")
    epoch = _optional_float(row, mapping, "epoch_btjd")
    duration = _optional_float(row, mapping, "duration_hours")
    depth_ppm = _optional_float(row, mapping, "depth_ppm")
    depth_uncertainty_ppm = _optional_float(row, mapping, "depth_uncertainty_ppm")
    mes = _optional_float(row, mapping, "maximum_mes")
    fit_snr = _optional_float(row, mapping, "fit_snr")
    max_ses = _optional_float(row, mapping, "maximum_ses")
    observed_transits = _optional_nonnegative_int(row, mapping, "observed_transit_count")

    notes = [
        "This CSV row represents an upstream TESS SPOC TCE detection, not a confirmed planet.",
        "Observation completeness, calibrated sensitivity, normalized noise, cadence, largest gap, and event-window coverage are not supplied by this row and remain unknown.",
        "The observed transit count is a count, not a coverage fraction or completeness estimate.",
        "The standardized period, epoch, duration, and depth are DV all-transits-fit values, not a separately recovered TPS search ephemeris.",
    ]
    unmapped_columns = list(schema.get("unmapped_columns", []))
    if unmapped_columns:
        notes.append(
            "This reviewed header includes additional columns that are not defined in the official field-description document; they are preserved as raw values only and are not interpreted: "
            + ", ".join(unmapped_columns)
        )
    if fit_converged is not True:
        notes.append(
            "The all-transits fit is not reported as converged; fitted period, epoch, duration, and depth are retained as source values but not promoted to standardized signal fields."
        )
    if fit_converged is True and (
        depth_ppm is None or depth_ppm < 0
        or depth_uncertainty_ppm is None or depth_uncertainty_ppm <= 0
    ):
        notes.append(
            "Fitted depth was not promoted because a finite non-negative depth and finite positive depth uncertainty were not both available."
        )

    standardized_period = period if fit_converged is True and period is not None and period > 0 else None
    standardized_epoch = epoch if fit_converged is True else None
    standardized_duration = duration if fit_converged is True and duration is not None and duration > 0 else None
    standardized_depth = (
        depth_ppm / 1_000_000.0
        if fit_converged is True
        and depth_ppm is not None
        and depth_ppm >= 0
        and depth_uncertainty_ppm is not None
        and depth_uncertainty_ppm > 0
        else None
    )

    selected_source_columns = [
        "tce_id", "target_id", "tce_number", "period_days", "epoch_btjd",
        "duration_hours", "depth_ppm", "depth_uncertainty_ppm", "fit_converged",
        "fit_snr", "maximum_mes", "maximum_ses", "observed_transit_count",
        "observed_sectors", "delivery_sectors", "bootstrap_significance",
        "robust_statistic", "centroid_ra_offset_arcsec", "centroid_dec_offset_arcsec",
        "centroid_sky_offset_arcsec", "tic_centroid_ra_offset_arcsec",
        "tic_centroid_dec_offset_arcsec", "tic_centroid_sky_offset_arcsec",
    ]
    raw_source_fields = {
        mapping[key]["column"]: _raw_value(row, mapping, key)
        for key in selected_source_columns
        if key in mapping
    }
    unmapped_source_fields = {
        column: (
            None
            if row.get(column) is None or str(row.get(column)).strip().casefold() in MISSING_TOKENS
            else str(row.get(column)).strip()
        )
        for column in schema.get("unmapped_columns", [])
    }
    target_id = f"TIC {ticid}"
    investigation_id = f"TESS-TCECSV-{source_tce_id}"
    observation = ObservationMetrics(
        measurement_notes=notes + [
            "No observation-quality metrics were inferred from candidate-fit statistics."
        ]
    )
    signal = SignalEvidence(
        candidate_present=True,
        period_days=standardized_period,
        depth_fraction=standardized_depth,
        duration_hours=standardized_duration,
        detection_method="TESS SPOC TCE statistics CSV (upstream candidate record)",
        detection_statistic=mes,
        detection_statistic_name="maximum_multiple_event_statistic",
        independent_validation=False,
        notes=[
            "The CSV row is an upstream TESS SPOC TCE detection; it does not establish planet confirmation.",
            "The maximum multiple-event statistic (MES) is distinct from the all-transits model-fit SNR.",
            "No independent candidate validation or non-detection evidence is supplied by this product.",
        ],
    )
    provenance = {
        "dataset_type": "real_tess_tce_csv_candidate_record",
        "source_file_name": csv_path.name,
        "source_file_sha256": _sha256(csv_path),
        "source_url": source_url,
        "archive_product_preamble": preamble,
        "product_created_date_interpretation": "product metadata only; not first public availability",
        "schema_registry_version": registry["registry_version"],
        "schema_id": schema["schema_id"],
        "schema_header_sha256": header_sha256,
        "schema_description_url": registry["source_description"]["url"],
        "schema_description_sha256": registry["source_description"]["sha256"],
        "selected_row_index_zero_based": selected_index,
        "selector": {"tce_id": tce_id, "row_index": row_index, "tic_id": selector_tic_id, "tce_number": selector_tce_number},
        "source_fields": raw_source_fields,
        "source_semantics": schema["field_mapping"],
        "unmapped_source_columns": list(schema.get("unmapped_columns", [])),
        "unmapped_source_fields": unmapped_source_fields,
        "full_raw_csv_row_saved": False,
        "independent_validation": False,
        "observation_metrics_interpretation": {
            "observed_fraction": "unknown_not_in_tce_csv_row",
            "relative_sensitivity": "unknown_not_calibrated",
            "noise_level": "unknown_not_measured",
            "event_coverage": "unknown_not_measured",
            "cadence_days": "unknown_not_in_tce_csv_row",
            "largest_gap_days": "unknown_not_in_tce_csv_row",
        },
        "selected_fit_values": {
            "fit_converged": fit_converged,
            "period_days": period,
            "epoch_btjd": epoch,
            "duration_hours": duration,
            "depth_ppm": depth_ppm,
            "depth_uncertainty_ppm": depth_uncertainty_ppm,
            "fit_snr": fit_snr,
            "maximum_mes": mes,
            "maximum_ses": max_ses,
            "observed_transit_count": observed_transits,
        },
        "scope_definition_id": "tess-spoc-tce-csv-row-v1",
        "source_limitations": [
            "TCE archive products contain upstream detections and are not a non-detection catalogue.",
            "The row does not establish observation completeness, sensitivity, cadence, gaps, or event-window coverage.",
            "A TCE identifier or planet number is not assumed to be stable across different DV pipeline runs.",
        ],
    }
    case = EvidenceCase(
        investigation_id=investigation_id,
        target_id=target_id,
        mission="TESS",
        instrument="TESS SPOC",
        observation=observation,
        signal=signal,
        search_scope=(
            "One TESS SPOC TCE statistics CSV record. The record represents an upstream pipeline detection; "
            "observation-window completeness and non-detection scope are not assessed by this adapter."
        ),
        provenance=provenance,
        method_version="uere-tess-tce-csv-adapter-v0.2.0",
    )
    case.validate()
    assessment = EvidenceReasoningEngine().assess(case)
    return {
        "evidence_case": asdict(case),
        "assessment": assessment.to_dict(),
        "adapter": {
            "adapter_version": "uere-tess-tce-csv-adapter-v0.2.0",
            "schema_id": schema["schema_id"],
            "schema_header_sha256": header_sha256,
            "unmapped_source_columns": list(schema.get("unmapped_columns", [])),
            "selected_row_index_zero_based": selected_index,
            "full_raw_csv_row_saved": False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, type=Path, help="Local MAST TCE statistics CSV.")
    selector = parser.add_mutually_exclusive_group(required=False)
    selector.add_argument("--tce-id", help="Exact tceid value to select.")
    selector.add_argument("--row-index", type=int, help="Zero-based data-row index; intended for reproducible small-sample workflows.")
    parser.add_argument("--tic-id", help="Numeric TIC identifier; requires --tce-number.")
    parser.add_argument("--tce-number", type=int, help="TCE planet number within this exact CSV search; requires --tic-id.")
    parser.add_argument("--source-url", help="Exact MAST archive URL for this CSV, if known.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.row_index is not None and args.row_index < 0:
        parser.error("--row-index must be non-negative.")
    result = build_tce_csv_evidence(
        args.csv,
        tce_id=args.tce_id,
        row_index=args.row_index,
        tic_id=args.tic_id,
        tce_number=args.tce_number,
        source_url=args.source_url,
        registry_path=args.registry,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "investigation_id": result["evidence_case"]["investigation_id"],
        "target_id": result["evidence_case"]["target_id"],
        "signal_status": result["assessment"]["signal_status"],
        "observation_quality": result["assessment"]["observation_quality"],
        "schema_id": result["adapter"]["schema_id"],
        "full_raw_csv_row_saved": result["adapter"]["full_raw_csv_row_saved"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
