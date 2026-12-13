"""Bundle separate TESS SPOC CSV and DV XML evidence cards at target level.

The bundle deliberately does not claim that two products describe the same TCE.
TCE numbering and product provenance are retained independently; candidate-level
correspondence requires a separately reviewed cross-product matching procedure.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


BUNDLE_VERSION = "tess-cross-product-evidence-bundle-0.1.0"


def _load_json(path: str | Path) -> dict[str, Any]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read valid JSON evidence card at {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Evidence card at {path} must contain a JSON object.")
    return value


def _validate_card(card: dict[str, Any], label: str) -> dict[str, Any]:
    case = card.get("evidence_case")
    assessment = card.get("assessment")
    if not isinstance(case, dict):
        raise ValueError(f"{label} card is missing an evidence_case object.")
    if not isinstance(assessment, dict):
        raise ValueError(f"{label} card is missing an assessment object.")
    if case.get("mission") != "TESS":
        raise ValueError(f"{label} card mission must be TESS.")
    if case.get("instrument") not in {"SPOC", "TESS SPOC"}:
        raise ValueError(f"{label} card instrument must identify TESS SPOC.")
    target_id = case.get("target_id")
    if not isinstance(target_id, str) or not target_id.startswith("TIC "):
        raise ValueError(f"{label} card must contain a canonical 'TIC <digits>' target_id.")
    digits = target_id[4:]
    if not digits.isdigit():
        raise ValueError(f"{label} card target_id must contain only TIC digits after 'TIC '.")
    if not isinstance(case.get("provenance"), dict):
        raise ValueError(f"{label} card must preserve a provenance object.")
    if not isinstance(case.get("signal"), dict):
        raise ValueError(f"{label} card must preserve a signal object.")
    if not isinstance(case.get("observation"), dict):
        raise ValueError(f"{label} card must preserve an observation object.")
    if not isinstance(case.get("investigation_id"), str) or not case["investigation_id"]:
        raise ValueError(f"{label} card must contain an investigation_id.")
    if assessment.get("signal_status") != "signal_detected":
        raise ValueError(f"{label} card must describe an upstream TCE detection.")
    if case["signal"].get("candidate_present") is not True:
        raise ValueError(f"{label} card must preserve candidate_present=true.")
    if case["signal"].get("independent_validation") is not False:
        raise ValueError(f"{label} card must explicitly preserve independent_validation=false.")
    return case


def build_tess_cross_product_bundle(
    csv_card: dict[str, Any], xml_card: dict[str, Any]
) -> dict[str, Any]:
    """Build a target-level bundle without asserting same-TCE correspondence."""
    csv_case = _validate_card(csv_card, "CSV")
    xml_case = _validate_card(xml_card, "DV XML")
    if csv_case["target_id"] != xml_case["target_id"]:
        raise ValueError(
            "CSV and DV XML target identifiers differ; refusing to bundle unrelated targets."
        )

    target_id = csv_case["target_id"]
    bundle = {
        "bundle_version": BUNDLE_VERSION,
        "bundle_scope": "same_target_separate_candidate_products",
        "target": {
            "mission": "TESS",
            "instrument_family": "SPOC",
            "target_id": target_id,
        },
        "product_cards": {
            "tce_statistics_csv": csv_card,
            "data_validation_xml": xml_card,
        },
        "product_identity": {
            "csv_investigation_id": csv_case["investigation_id"],
            "xml_investigation_id": xml_case["investigation_id"],
            "target_identity_agrees": True,
            "candidate_correspondence": "not_established",
            "candidate_correspondence_reason": (
                "Matching TIC identifiers establish a shared target only. "
                "TCE numbers are scoped to their product/pipeline context and are not "
                "treated as stable cross-product or cross-run candidate identifiers. "
                "No ephemeris-based or authoritative archive crosswalk has been applied."
            ),
        },
        "interpretation_limits": [
            "This is a target-level evidence bundle, not a unified same-candidate record.",
            "The CSV and XML cards retain separate investigation identifiers, source hashes, "
            "schema/product provenance, measurements, and assessments.",
            "A TCE reported in either product is an upstream pipeline detection, not a "
            "confirmed planet or independent validation.",
            "Missing diagnostics in one product mean missing from that product only.",
            "Observation completeness, calibrated sensitivity, noise, cadence, gaps, and "
            "event-window coverage remain unknown unless supported by separate observations.",
            "The bundle does not establish first public availability of either product.",
        ],
    }
    # Fail closed if a future card field makes the bundle non-JSON serializable.
    try:
        json.dumps(bundle, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Evidence bundle is not strict JSON: {exc}") from exc
    return bundle


def build_tess_cross_product_bundle_from_files(
    csv_card_path: str | Path, xml_card_path: str | Path
) -> dict[str, Any]:
    return build_tess_cross_product_bundle(
        _load_json(csv_card_path), _load_json(xml_card_path)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv-card", required=True, type=Path)
    parser.add_argument("--xml-card", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    bundle = build_tess_cross_product_bundle_from_files(args.csv_card, args.xml_card)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(bundle, indent=2, sort_keys=True, allow_nan=False) + chr(10),
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "target_id": bundle["target"]["target_id"],
        "bundle_scope": bundle["bundle_scope"],
        "candidate_correspondence": bundle["product_identity"]["candidate_correspondence"],
        "product_cards": list(bundle["product_cards"]),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
