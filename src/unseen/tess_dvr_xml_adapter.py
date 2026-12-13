"""Extract evidence and diagnostic availability from a TESS SPOC DV XML product.

This adapter does not search light curves or validate a planet. A DV XML file is
created for a target with at least one TPS threshold-crossing event (TCE). The
adapter preserves candidate-level pipeline evidence and diagnostics while
leaving observation completeness metrics unknown unless supplied elsewhere.
"""

import argparse
import gzip
import hashlib
import json
import math
from dataclasses import asdict
from pathlib import Path
import xml.etree.ElementTree as ET

from unseen.evidence_engine import EvidenceReasoningEngine
from unseen.evidence_models import EvidenceCase, ObservationMetrics, SignalEvidence


ADAPTER_VERSION = "tess-dvr-xml-adapter-0.1.0"
SUPPORTED_NAMESPACES = {"http://www.nasa.gov/2018/TESS/DV"}
MAX_XML_BYTES = 20 * 1024 * 1024
MAX_XML_DEPTH = 128
MAX_XML_ELEMENTS = 500_000


def _local_name(tag):
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _namespace(tag):
    if tag.startswith("{") and "}" in tag:
        return tag[1:].split("}", 1)[0]
    return None


def _children(parent, name):
    return [child for child in list(parent) if _local_name(child.tag) == name]


def _child(parent, name):
    matches = _children(parent, name)
    if len(matches) > 1:
        raise ValueError(f"Expected at most one {name} element; found {len(matches)}.")
    return matches[0] if matches else None


def _validate_xml_tree(root, namespace):
    """Reject mixed-namespace and pathological XML trees before recursive extraction."""
    stack = [(root, 1)]
    element_count = 0
    while stack:
        element, depth = stack.pop()
        element_count += 1
        if element_count > MAX_XML_ELEMENTS:
            raise ValueError(
                f"XML contains more than {MAX_XML_ELEMENTS} elements."
            )
        if depth > MAX_XML_DEPTH:
            raise ValueError(
                f"XML nesting depth exceeds the supported limit of {MAX_XML_DEPTH}."
            )
        if _namespace(element.tag) != namespace:
            raise ValueError(
                "Every XML element must use the same TESS DV namespace as the root."
            )
        stack.extend((child, depth + 1) for child in list(element))


def _element_summary(element):
    """Preserve a bounded, JSON-compatible summary of a DV XML subtree."""
    result = {"attributes": dict(element.attrib)}
    text = (element.text or "").strip()
    if text:
        result["text"] = text[:5000]
    for child in list(element):
        name = _local_name(child.tag)
        result.setdefault(name, []).append(_element_summary(child))
    return result


def _float_value(value, field_name):
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be numeric; received {value!r}.") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field_name} must be finite.")
    return number


def _int_value(value, field_name):
    number = _float_value(value, field_name)
    if number is None:
        return None
    if not number.is_integer():
        raise ValueError(f"{field_name} must be an integer.")
    return int(number)


def _bool_value(value, field_name):
    if value is None or value == "":
        return None
    normalized = value.strip().lower()
    if normalized in {"true", "1"}:
        return True
    if normalized in {"false", "0"}:
        return False
    raise ValueError(f"{field_name} must be a boolean; received {value!r}.")


def _read_xml(path):
    path = Path(path)
    if path.stat().st_size > MAX_XML_BYTES:
        raise ValueError(f"Compressed or plain XML file exceeds {MAX_XML_BYTES} bytes.")
    if path.suffix.lower() == ".gz":
        with gzip.open(path, "rb") as handle:
            payload = handle.read(MAX_XML_BYTES + 1)
    else:
        payload = path.read_bytes()
    if len(payload) > MAX_XML_BYTES:
        raise ValueError(f"Uncompressed XML exceeds {MAX_XML_BYTES} bytes.")
    upper = payload.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise ValueError("DOCTYPE and ENTITY declarations are not accepted.")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid TESS DV XML: {exc}") from exc
    namespace = _namespace(root.tag)
    if namespace not in SUPPORTED_NAMESPACES:
        raise ValueError(
            "Unsupported TESS DV XML namespace {!r}; supported namespaces: {}.".format(
                namespace, sorted(SUPPORTED_NAMESPACES)
            )
        )
    if _local_name(root.tag) != "dvTargetResults":
        raise ValueError("Expected dvTargetResults as the XML root element.")
    _validate_xml_tree(root, namespace)
    return root, payload, namespace


def _model_parameters(all_transits_fit):
    if all_transits_fit is None:
        return {}
    model_parameters = _child(all_transits_fit, "modelParameters")
    if model_parameters is None:
        return {}
    result = {}
    for element in _children(model_parameters, "modelParameter"):
        name = element.attrib.get("name")
        if not name:
            continue
        if name in result:
            raise ValueError(f"Duplicate modelParameter name: {name}")
        result[name] = {
            "value": element.attrib.get("value"),
            "uncertainty": element.attrib.get("uncertainty"),
            "fitted": element.attrib.get("fitted"),
        }
    return result


def _diagnostic_inventory(planet_results):
    names = (
        "planetCandidate",
        "weakSecondary",
        "allTransitsFit",
        "oddTransitsFit",
        "evenTransitsFit",
        "trapezoidalFit",
        "binaryDiscriminationResults",
        "bootstrapResults",
        "centroidResults",
        "differenceImageResults",
        "ghostDiagnosticResults",
        "secondaryEventResults",
        "reducedParameterFits",
    )
    inventory = {}
    for name in names:
        if name == "planetCandidate":
            present = _child(planet_results, name) is not None
        elif name == "weakSecondary":
            candidate = _child(planet_results, "planetCandidate")
            present = candidate is not None and _child(candidate, name) is not None
        elif name == "differenceImageResults":
            present = bool(_children(planet_results, name))
        else:
            present = _child(planet_results, name) is not None
        inventory[name] = "present" if present else "missing_from_product"
    return inventory


def _extract_diagnostics(planet_results):
    bootstrap = _child(planet_results, "bootstrapResults")
    bootstrap_raw = dict(bootstrap.attrib) if bootstrap is not None else None
    bootstrap_significance = None
    if bootstrap is not None:
        raw_significance = _float_value(
            bootstrap.attrib.get("significance"), "bootstrapResults.significance"
        )
        if raw_significance is not None and 0.0 <= raw_significance <= 1.0:
            bootstrap_significance = raw_significance

    binary = _child(planet_results, "binaryDiscriminationResults")
    binary_raw = {}
    if binary is not None:
        for child in list(binary):
            binary_raw[_local_name(child.tag)] = dict(child.attrib)

    centroid = _child(planet_results, "centroidResults")
    centroid_raw = {}
    centroid_values = []
    if centroid is not None:
        for element in centroid.iter():
            name = _local_name(element.tag)
            if name in {
                "msTicCentroidOffsets",
                "msControlCentroidOffsets",
                "summaryQualityMetric",
                "summaryOverlapMetric",
                "meanRaOffset",
                "meanDecOffset",
                "meanSkyOffset",
            }:
                centroid_raw.setdefault(name, []).append(dict(element.attrib))
                if name == "meanSkyOffset":
                    value = _float_value(element.attrib.get("value"), f"{name}.value")
                    uncertainty = _float_value(
                        element.attrib.get("uncertainty"), f"{name}.uncertainty"
                    )
                    if value is not None and uncertainty is not None and uncertainty >= 0:
                        centroid_values.append({
                            "value_arcsec": value,
                            "uncertainty_arcsec": uncertainty,
                        })

    difference_images = []
    for element in _children(planet_results, "differenceImageResults"):
        difference_images.append({
            "attributes": dict(element.attrib),
            "child_element_names": [_local_name(child.tag) for child in list(element)],
            "ccd": [dict(child.attrib) for child in _children(element, "ccd")],
            "quality_metrics": [
                dict(child.attrib) for child in _children(element, "qualityMetric")
            ],
            "tic_centroid_offsets": [
                _element_summary(child)
                for child in _children(element, "ticCentroidOffsets")
            ],
            "control_centroid_offsets": [
                _element_summary(child)
                for child in _children(element, "controlCentroidOffsets")
            ],
        })

    ghost = _child(planet_results, "ghostDiagnosticResults")
    secondary = _child(planet_results, "secondaryEventResults")
    all_transits_fit = _child(planet_results, "allTransitsFit")

    return {
        "diagnostic_inventory": _diagnostic_inventory(planet_results),
        "bootstrap": {
            "raw_attributes": bootstrap_raw,
            "raw_element": _element_summary(bootstrap) if bootstrap is not None else None,
            "false_alarm_probability": bootstrap_significance,
            "transit_count": (
                _int_value(bootstrap.attrib.get("transitCount"), "bootstrapResults.transitCount")
                if bootstrap is not None else None
            ),
        },
        "binary_discrimination": binary_raw,
        "centroid": {
            "raw_fields": centroid_raw,
            "mean_sky_offsets": centroid_values,
        },
        "difference_images": difference_images,
        "ghost_diagnostic": _element_summary(ghost) if ghost is not None else None,
        "secondary_event": _element_summary(secondary) if secondary is not None else None,
        "all_transits_fit": {
            "attributes": dict(all_transits_fit.attrib),
            "model_parameters": _model_parameters(all_transits_fit),
        } if all_transits_fit is not None else None,
    }


def _select_planet_results(root, planet_number):
    matches = []
    for result in _children(root, "planetResults"):
        candidate = _child(result, "planetCandidate")
        if candidate is None:
            continue
        parent_number = _int_value(
            result.attrib.get("planetNumber"), "planetResults.planetNumber"
        )
        candidate_number = _int_value(
            candidate.attrib.get("planetNumber"), "planetCandidate.planetNumber"
        )
        if (
            parent_number is not None and candidate_number is not None
            and parent_number != candidate_number
        ):
            raise ValueError(
                "planetResults and planetCandidate planetNumber attributes disagree."
            )
        number = parent_number if parent_number is not None else candidate_number
        matches.append((number, result, candidate))
    if not matches:
        raise ValueError("No planetResults/planetCandidate elements were found.")
    if planet_number is None:
        if len(matches) != 1:
            raise ValueError(
                "This DV XML contains multiple TCEs; supply --planet-number to select one."
            )
        return matches[0]
    selected = [item for item in matches if item[0] == int(planet_number)]
    if len(selected) != 1:
        raise ValueError(
            f"Expected exactly one TCE with planetNumber={planet_number}; found {len(selected)}."
        )
    return selected[0]


def parse_tess_dvr_xml(xml_path, *, planet_number=None, source_url=None):
    """Return a UERE evidence case and diagnostic inventory for one TCE."""
    path = Path(xml_path)
    root, payload, namespace = _read_xml(path)
    tic_id = root.attrib.get("ticId")
    if not tic_id or not tic_id.isdigit():
        raise ValueError("dvTargetResults must contain a numeric ticId attribute.")

    selected_number, planet_results, candidate = _select_planet_results(
        root, planet_number
    )
    if selected_number is None:
        raise ValueError("Selected planetResults element has no planetNumber.")

    candidate_fields = dict(candidate.attrib)
    period_days = _float_value(
        candidate_fields.get("orbitalPeriodInDays"),
        "planetCandidate.orbitalPeriodInDays",
    )
    if period_days is None or period_days <= 0:
        raise ValueError("planetCandidate must contain a positive orbitalPeriodInDays.")

    duration_hours = _float_value(
        candidate_fields.get("trialTransitPulseDurationInHours"),
        "planetCandidate.trialTransitPulseDurationInHours",
    )
    if duration_hours is not None and duration_hours <= 0:
        raise ValueError("trialTransitPulseDurationInHours must be positive.")

    detection_statistic = _float_value(
        candidate_fields.get("maxMultipleEventSigma"),
        "planetCandidate.maxMultipleEventSigma",
    )

    all_transits_fit = _child(planet_results, "allTransitsFit")
    fit_converged = (
        all_transits_fit is not None
        and all_transits_fit.attrib.get("fullConvergence", "").strip().lower() == "true"
    )
    parameters = _model_parameters(all_transits_fit)
    depth_fraction = None
    depth_parameter = parameters.get("transitDepthPpm")
    if fit_converged and depth_parameter is not None:
        depth_ppm = _float_value(
            depth_parameter.get("value"), "modelParameter.transitDepthPpm.value"
        )
        depth_uncertainty = _float_value(
            depth_parameter.get("uncertainty"),
            "modelParameter.transitDepthPpm.uncertainty",
        )
        if (
            depth_ppm is not None and depth_ppm >= 0
            and depth_uncertainty is not None and depth_uncertainty >= 0
        ):
            depth_fraction = depth_ppm / 1_000_000.0

    diagnostics = _extract_diagnostics(planet_results)
    root_context = {}
    for element in list(root):
        if _local_name(element.tag) == "planetResults":
            continue
        name = _local_name(element.tag)
        root_context.setdefault(name, []).append(_element_summary(element))

    parsed_planet_count = len(_children(root, "planetResults"))
    declared_planet_count = _int_value(
        root.attrib.get("planetCandidateCount"), "dvTargetResults.planetCandidateCount"
    )
    if declared_planet_count is not None and declared_planet_count != parsed_planet_count:
        raise ValueError(
            "planetCandidateCount ({}) does not match planetResults count ({}).".format(
                declared_planet_count, parsed_planet_count
            )
        )
    root_metadata = {
        "tic_id": tic_id,
        "pipeline_task_id": root.attrib.get("pipelineTaskId"),
        "sectors_observed": root.attrib.get("sectorsObserved") or root.attrib.get("sectorObserved"),
        "start_cadence": _int_value(root.attrib.get("startCadence"), "dvTargetResults.startCadence"),
        "end_cadence": _int_value(root.attrib.get("endCadence"), "dvTargetResults.endCadence"),
        "planet_candidate_count": _int_value(
            root.attrib.get("planetCandidateCount"), "dvTargetResults.planetCandidateCount"
        ),
    }
    threshold_for_desired_pfa = _float_value(
        candidate_fields.get("thresholdForDesiredPfa"),
        "planetCandidate.thresholdForDesiredPfa",
    )
    if threshold_for_desired_pfa == -1:
        threshold_for_desired_pfa = None

    candidate_metrics = {
        "max_multiple_event_sigma": detection_statistic,
        "max_single_event_sigma": _float_value(
            candidate_fields.get("maxSingleEventSigma"),
            "planetCandidate.maxSingleEventSigma",
        ),
        "max_ses_in_mes": _float_value(
            candidate_fields.get("maxSesInMes"),
            "planetCandidate.maxSesInMes",
        ),
        "robust_statistic": _float_value(
            candidate_fields.get("robustStatistic"),
            "planetCandidate.robustStatistic",
        ),
        "expected_transit_count": _int_value(
            candidate_fields.get("expectedTransitCount"),
            "planetCandidate.expectedTransitCount",
        ),
        "observed_transit_count": _int_value(
            candidate_fields.get("observedTransitCount"),
            "planetCandidate.observedTransitCount",
        ),
        "suspected_eclipsing_binary": _bool_value(
            candidate_fields.get("suspectedEclipsingBinary"),
            "planetCandidate.suspectedEclipsingBinary",
        ),
        "threshold_for_desired_pfa": threshold_for_desired_pfa,
    }
    raw_candidate = {
        "planet_number": selected_number,
        "candidate_fields": candidate_fields,
        "tce_ephemeris": {
            "period_days": period_days,
            "epoch_tjd": _float_value(
                candidate_fields.get("epochTjd"), "planetCandidate.epochTjd"
            ),
            "trial_pulse_duration_hours": duration_hours,
        },
        "candidate_metrics": candidate_metrics,
        "all_transits_fit_full_convergence": fit_converged,
        "model_parameters": parameters,
        "candidate_element": _element_summary(candidate),
    }

    filename = path.name
    digest = hashlib.sha256(payload).hexdigest()
    product_file_digest = hashlib.sha256(path.read_bytes()).hexdigest()
    search_scope = (
        "TESS SPOC TPS TCE; TIC={}; sector_observed_bitmap={}; pipelineTaskId={}".format(
            tic_id,
            root_metadata["sectors_observed"] or "unknown",
            root_metadata["pipeline_task_id"] or "unknown",
        )
    )
    observation = ObservationMetrics(
        measurement_notes=[
            "This DV XML is a candidate-level product and does not provide the complete observation time series.",
            "Observed fraction, calibrated sensitivity, noise, event-window coverage, cadence, and largest time gap remain unknown from this XML alone.",
            "A missing diagnostic is recorded as missing_from_product; it is not interpreted as a failed test or as not_applicable.",
        ]
    )
    signal = SignalEvidence(
        candidate_present=True,
        period_days=period_days,
        depth_fraction=depth_fraction,
        duration_hours=duration_hours,
        detection_method="TESS SPOC Transiting Planet Search (TPS)",
        detection_statistic=detection_statistic,
        detection_statistic_name="maxMultipleEventSigma",
        independent_validation=False,
        notes=[
            "A TCE is an upstream TPS detection, not confirmation of a transiting planet.",
            "duration_hours is the TPS trial transit-pulse duration, not necessarily a fitted physical transit duration.",
            "depth_fraction is populated only from a converged allTransitsFit model parameter; otherwise it remains unknown.",
            "This adapter does not claim an independent reference detection or validation.",
        ],
    )
    case = EvidenceCase(
        investigation_id="TESS-DVR-{}-PN{}-TASK{}".format(
            tic_id, selected_number, root_metadata["pipeline_task_id"] or "UNKNOWN"
        ),
        target_id=f"TIC {tic_id}",
        mission="TESS",
        instrument="SPOC",
        observation=observation,
        signal=signal,
        search_scope=search_scope,
        provenance={
            "adapter": ADAPTER_VERSION,
            "source_product_type": "TESS SPOC Data Validation Results XML",
            "product_filename": filename,
            "product_sha256": digest,
            "product_file_sha256": product_file_digest,
            "source_url": source_url,
            "schema_namespace": namespace,
            "root_metadata": root_metadata,
            "root_context": root_context,
            "selected_tce": raw_candidate,
            "diagnostics": diagnostics,
            "diagnostic_inventory": diagnostics["diagnostic_inventory"],
            "archive_first_public_availability": "not_established_by_local_file",
            "interpretation_limits": [
                "A DV XML is generated for a target with one or more upstream TCEs; it is not a non-detection catalogue.",
                "The XML alone does not establish observation completeness or detection sensitivity.",
                "DV diagnostics are pipeline outputs and are not independent confirmation.",
                "The XML filename or local retrieval time is not evidence of first public availability.",
            ],
        },
        method_version=ADAPTER_VERSION,
    )
    case.validate()
    return case, diagnostics


def build_tess_dvr_evidence_card(xml_path, *, planet_number=None, source_url=None):
    case, diagnostics = parse_tess_dvr_xml(
        xml_path, planet_number=planet_number, source_url=source_url
    )
    assessment = EvidenceReasoningEngine().assess(case)
    return {
        "evidence_case": asdict(case),
        "assessment": assessment.to_dict(),
        "diagnostic_inventory": diagnostics["diagnostic_inventory"],
        "diagnostics": diagnostics,
        "adapter_version": ADAPTER_VERSION,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Build a UERE evidence card from a local TESS SPOC DV XML product."
    )
    parser.add_argument("--xml", required=True, help="Path to a MAST _dvr.xml or _dvr.xml.gz product.")
    parser.add_argument("--planet-number", type=int, help="TCE planetNumber in the DV XML.")
    parser.add_argument("--source-url", help="Exact product URL, if known; never inferred.")
    parser.add_argument("--output", required=True, help="Output JSON evidence-card path.")
    args = parser.parse_args()

    card = build_tess_dvr_evidence_card(
        args.xml,
        planet_number=args.planet_number,
        source_url=args.source_url,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(card, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(output),
        "investigation_id": card["evidence_case"]["investigation_id"],
        "target_id": card["evidence_case"]["target_id"],
        "signal_status": card["assessment"]["signal_status"],
        "diagnostic_inventory": card["diagnostic_inventory"],
        "product_sha256": card["evidence_case"]["provenance"]["product_sha256"],
        "product_file_sha256": card["evidence_case"]["provenance"]["product_file_sha256"],
    }, indent=2))


if __name__ == "__main__":
    main()
