
"""Controlled demonstration of THE UNSEEN Evidence Reasoning Engine.

Synthetic ground truth is kept separate from the engine input.
These cases test software behaviour, not astronomical performance.
"""

import json

from unseen.evidence_models import (
    EvidenceCase,
    ObservationMetrics,
    SignalEvidence,
)
from unseen.evidence_engine import EvidenceReasoningEngine


def create_cases():

    cases = [
        EvidenceCase(
            investigation_id="SYN-001",
            target_id="SYNTHETIC-A",
            mission="SYNTHETIC",
            instrument="CONTROLLED_FIXTURE",
            observation=ObservationMetrics(
                observed_fraction=0.92,
                relative_sensitivity=0.90,
                noise_level=0.08,
                event_coverage=0.88,
                usable_observations=900,
                total_observations=1000,
            ),
            signal=SignalEvidence(
                candidate_present=True,
                period_days=3.2,
                depth_fraction=0.006,
                duration_hours=2.5,
                detection_method="fixture_detector",
            ),
            search_scope="Synthetic periodic signal search, 0.5 to 10 days.",
            provenance={"dataset": "uere_controlled_cases"},
        ),

        EvidenceCase(
            investigation_id="SYN-002",
            target_id="SYNTHETIC-B",
            mission="SYNTHETIC",
            instrument="CONTROLLED_FIXTURE",
            observation=ObservationMetrics(
                observed_fraction=0.25,
                relative_sensitivity=0.30,
                noise_level=0.48,
                event_coverage=0.20,
                usable_observations=250,
                total_observations=1000,
            ),
            signal=SignalEvidence(
                candidate_present=False,
                detection_method="fixture_detector",
            ),
            search_scope="Synthetic periodic signal search, 0.5 to 10 days.",
            provenance={"dataset": "uere_controlled_cases"},
        ),

        EvidenceCase(
            investigation_id="SYN-003",
            target_id="SYNTHETIC-C",
            mission="SYNTHETIC",
            instrument="CONTROLLED_FIXTURE",
            observation=ObservationMetrics(
                observed_fraction=0.95,
                relative_sensitivity=0.95,
                noise_level=0.06,
                event_coverage=0.90,
                usable_observations=950,
                total_observations=1000,
            ),
            signal=SignalEvidence(
                candidate_present=False,
                detection_method="fixture_detector",
            ),
            search_scope="Synthetic periodic signal search, 0.5 to 10 days.",
            provenance={"dataset": "uere_controlled_cases"},
        ),

        EvidenceCase(
            investigation_id="SYN-004",
            target_id="SYNTHETIC-D",
            mission="SYNTHETIC",
            instrument="CONTROLLED_FIXTURE",
            observation=ObservationMetrics(
                usable_observations=0,
                total_observations=1000,
                measurement_notes=[
                    "All observations were rejected by the quality filter."
                ],
            ),
            signal=SignalEvidence(
                candidate_present=None,
            ),
            search_scope="Synthetic periodic signal search, 0.5 to 10 days.",
            provenance={"dataset": "uere_controlled_cases"},
        ),
    ]

    # Evaluation labels are deliberately separate from EvidenceCase.
    # They are never supplied to the reasoning engine.
    evaluation_labels = {
        "SYN-001": "signal_present",
        "SYN-002": "signal_present_but_observations_inadequate",
        "SYN-003": "no_signal_in_controlled_fixture",
        "SYN-004": "not_observed",
    }

    return cases, evaluation_labels


def main():

    engine = EvidenceReasoningEngine()

    cases, evaluation_labels = create_cases()

    assessments = []

    print("\n========================================")
    print("THE UNSEEN EVIDENCE REASONING ENGINE")
    print("Controlled synthetic demonstration")
    print("========================================\n")

    for case in cases:

        assessment = engine.assess(case)

        assessments.append(assessment.to_dict())

        print("Investigation:", assessment.investigation_id)
        print("Target:", assessment.target_id)
        print("Signal status:", assessment.signal_status)
        print("Observation quality:", assessment.observation_quality)
        print("Absence conclusion:", assessment.absence_conclusion)
        print("Confidence:", assessment.confidence)

        print("Limiting factors:", assessment.limiting_factors)

        print(
            "Recommended next observation:",
            assessment.recommended_next_observation["priority"],
        )

        print("----------------------------------------")

    # Save the assessments and evaluation labels separately.
    output_directory = "data/processed/uere"

    import os
    os.makedirs(output_directory, exist_ok=True)

    with open(
        os.path.join(output_directory, "synthetic_assessments.json"),
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(assessments, file, indent=4)

    with open(
        os.path.join(output_directory, "synthetic_evaluation_labels.json"),
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(evaluation_labels, file, indent=4)

    print("\nAssessment results saved.")
    print("Evaluation labels saved separately.")
    print("\nImportant: these are controlled software tests,")
    print("not evidence of real astronomical performance.")


if __name__ == "__main__":
    main()
