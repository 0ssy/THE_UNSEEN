
"""TESS adapter for THE UNSEEN Evidence Reasoning Engine.

Reads the existing master-validation JSON and event-measurements CSV.
It does not rerun the blind search or recalculate transit depths.

The adapter translates TESS-specific diagnostics into the common
mission-independent EvidenceCase format.
"""

import csv
import json
from pathlib import Path

from unseen.evidence_models import (
    EvidenceCase,
    ObservationMetrics,
    SignalEvidence,
)
from unseen.evidence_engine import EvidenceReasoningEngine


PROJECT_ROOT = Path.cwd()

VALIDATION_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "tess_master_validation"
)

SUMMARY_FILE = VALIDATION_DIR / "master_validation_summary.json"

EVENT_FILE = (
    VALIDATION_DIR
    / "master_transit_event_measurements.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "uere"
)


def load_master_summary():
    if not SUMMARY_FILE.exists():
        raise FileNotFoundError(
            "TESS master summary not found: {}".format(SUMMARY_FILE)
        )

    with open(SUMMARY_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def inspect_event_measurements(expected_count):
    """Check the existing event CSV against the master summary."""

    if not EVENT_FILE.exists():
        raise FileNotFoundError(
            "TESS event measurements not found: {}".format(EVENT_FILE)
        )

    total_rows = 0
    measurable_rows = 0

    with open(
        EVENT_FILE,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        reader = csv.DictReader(file)

        required_columns = {
            "sector",
            "event_number",
            "transit_centre_btjd",
            "estimated_coverage_fraction",
            "event_depth_percent",
            "event_depth_measurable",
        }

        missing = required_columns.difference(
            reader.fieldnames or []
        )

        if missing:
            raise ValueError(
                "Event CSV is missing columns: {}".format(
                    sorted(missing)
                )
            )

        for row in reader:
            total_rows += 1

            if row["event_depth_measurable"].strip().lower() == "true":
                measurable_rows += 1

    if measurable_rows != expected_count:
        raise ValueError(
            "CSV measurable-event count ({}) does not match "
            "master summary ({})".format(
                measurable_rows,
                expected_count,
            )
        )

    return {
        "event_csv_rows": total_rows,
        "measurable_event_rows": measurable_rows,
        "count_matches_master_summary": True,
    }


def build_evidence_case(summary, csv_check):
    candidate = summary["candidate"]
    data = summary["data"]
    coverage = summary["event_coverage"]
    consistency = summary["event_depth_consistency"]
    variability = summary["out_of_transit_variability"]

    predicted = coverage[
        "predicted_events_across_sector_time_ranges"
    ]

    fully_covered = coverage["fully_covered_events"]

    if predicted <= 0:
        raise ValueError("Predicted event count must be positive.")

    # This is specifically the fraction of predicted events that were
    # fully covered. It is NOT the fraction of all possible TESS cadences.
    fully_covered_event_fraction = fully_covered / predicted

    # The robust scatter is in relative-flux units, not percentage points.
    out_of_transit_scatter = variability["robust_scatter"]

    if out_of_transit_scatter < 0:
        raise ValueError("Out-of-transit scatter cannot be negative.")

    # Convert the reported depth from percent to a dimensionless fraction.
    depth_fraction = (
        candidate.get("period_days") is not None
        and summary["blind_search_depth_uncertainty_unit_audit"][
            "original_transit_depth_percent"
        ] / 100.0
    )

    measurement_notes = [
        (
            "event_coverage is the fully covered predicted-event fraction "
            "({}/{}) and is not overall cadence completeness."
        ).format(fully_covered, predicted),

        (
            "out_of_transit robust scatter is {:.8f} in relative-flux units."
        ).format(out_of_transit_scatter),

        (
            "Relative sensitivity and overall observed-cadence fraction "
            "were not supplied by the master summary."
        ),

        (
            "The event CSV contains {} rows, of which {} are measurable."
        ).format(
            csv_check["event_csv_rows"],
            csv_check["measurable_event_rows"],
        ),
    ]

    observation = ObservationMetrics(
        event_coverage=fully_covered_event_fraction,
        noise_level=out_of_transit_scatter,
        usable_observations=data["usable_cadences"],
        measurement_notes=measurement_notes,
    )

    signal = SignalEvidence(
        candidate_present=True,
        period_days=candidate["period_days"],
        depth_fraction=depth_fraction,
        duration_hours=candidate["duration_hours"],
        detection_method="TESS blind BLS search and master candidate diagnostics",
        detection_statistic=None,
        detection_statistic_name=None,
        independent_validation=False,
        notes=[
            "Candidate parameters originated from the blind search.",
            "Master diagnostics are not independent of candidate selection.",
            "No formal false-alarm probability was calculated.",
            "No independent planet confirmation is claimed.",
        ],
    )

    provenance = {
        "source_summary": str(SUMMARY_FILE),
        "source_event_measurements": str(EVENT_FILE),
        "target_id": "TIC 25155310",
        "sector_count": data["sector_count"],
        "time_baseline_days": data["time_baseline_days"],
        "measurable_event_depths": coverage[
            "measurable_event_depths"
        ],
        "median_event_depth_percent": consistency[
            "median_event_depth_percent"
        ],
        "robust_event_depth_scatter_percentage_points": consistency[
            "robust_event_depth_scatter_percentage_points"
        ],
        "odd_even_depth_difference_percentage_points": summary[
            "odd_even_comparison"
        ]["absolute_depth_difference_percentage_points"],
        "secondary_depth_percent": summary[
            "secondary_eclipse_diagnostic"
        ]["secondary_depth_percent"],
        "source_limitations": summary.get("limitations", []),
        "csv_integrity_check": csv_check,
    }

    return EvidenceCase(
        investigation_id="TESS-TIC25155310-CANDIDATE01",
        target_id="TIC 25155310",
        mission="TESS",
        instrument="TESS SPOC",
        observation=observation,
        signal=signal,
        search_scope=(
            "Blind periodic transit-like signal search, "
            "0.5 to 13 days, using the five available TESS sectors."
        ),
        provenance=provenance,
        method_version="uere-baseline-0.1.0",
    )


def main():
    print("\n==============================================")
    print("THE UNSEEN — TESS EVIDENCE ADAPTER")
    print("==============================================")

    summary = load_master_summary()

    expected_count = summary["event_coverage"][
        "measurable_event_depths"
    ]

    csv_check = inspect_event_measurements(expected_count)

    case = build_evidence_case(summary, csv_check)

    engine = EvidenceReasoningEngine()
    assessment = engine.assess(case)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / "tess_candidate_evidence_assessment.json"

    with open(
        output_file,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            assessment.to_dict(),
            file,
            indent=4,
        )

    print("\nSOURCE DATA")
    print("----------------------------------------------")
    print("Mission:", case.mission)
    print("Target:", case.target_id)
    print("Candidate:", case.signal.detection_method)
    print("Usable cadences:", case.observation.usable_observations)
    print("Event coverage:", case.observation.event_coverage)
    print("Out-of-transit scatter:", case.observation.noise_level)

    print("\nUERE ASSESSMENT")
    print("----------------------------------------------")
    print("Signal status:", assessment.signal_status)
    print("Observation quality:", assessment.observation_quality)
    print("Absence conclusion:", assessment.absence_conclusion)
    print("Confidence:", assessment.confidence)

    print("\nLIMITING FACTORS")
    print("----------------------------------------------")
    if assessment.limiting_factors:
        for factor in assessment.limiting_factors:
            print("-", factor)
    else:
        print("No configured threshold failures were identified.")

    print("\nRECOMMENDED NEXT ACTION")
    print("----------------------------------------------")
    print(
        assessment.recommended_next_observation["priority"]
    )
    print(
        assessment.recommended_next_observation["reason"]
    )

    print("\nIMPORTANT SOURCE LIMITATIONS")
    print("----------------------------------------------")
    for limitation in summary.get("limitations", []):
        print("-", limitation)

    print("\nAssessment saved to:")
    print(output_file)

    print("\nThis is an evidence assessment of a pipeline candidate,")
    print("not independent confirmation of a planet.")


if __name__ == "__main__":
    main()
