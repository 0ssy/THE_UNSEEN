
"""
THE UNSEEN — Mission-General Evidence Interface

Capabilities:
1. Mission-independent evidence ingestion.
2. Cross-mission assessment comparison.
3. Benchmark evaluation against separately held ground truth.

Uses the existing:
    unseen.evidence_models
    unseen.evidence_engine

IMPORTANT:
Ground-truth labels are loaded separately from observation evidence.
They are accessed only after all assessments have been completed.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from unseen.evidence_models import (
    EvidenceCase,
    ObservationMetrics,
    SignalEvidence,
)

from unseen.evidence_engine import EvidenceReasoningEngine, ReasoningConfig


PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "generalised_uere"

SUPPORTED_MISSIONS = {
    "TESS",
    "KEPLER",
    "GAIA",
    "SYNTHETIC",
}

# These are benchmark outcomes, not assumptions about any mission.
BENCHMARK_CLASSES = [
    "absence_supported_within_scope",
    "missed_due_to_observation",
    "inconclusive",
    "not_observed",
    "signal_detected",
]


# ============================================================
# 1. STANDARDISED OBSERVATION-EVIDENCE INTERFACE
# ============================================================

class ObservationEvidenceInterface:
    """
    Converts mission-specific observation records into a common
    EvidenceCase structure understood by UERE.

    Mission adapters must provide measurements in the documented
    standard units and meanings.
    """

    REQUIRED_FIELDS = [
        "investigation_id",
        "target_id",
        "mission",
        "instrument",
        "observation",
        "search_scope",
    ]

    ALLOWED_FIELDS = set(REQUIRED_FIELDS) | {
        "signal", "provenance", "method_version", "comparison_group_id",
    }

    OBSERVATION_FIELDS = {
        "observed_fraction",
        "relative_sensitivity",
        "noise_level",
        "event_coverage",
        "largest_gap_days",
        "cadence_days",
        "usable_observations",
        "total_observations",
        "measurement_notes",
    }

    SIGNAL_FIELDS = {
        "candidate_present",
        "independent_reference_candidate_present",
        "independent_reference_validated",
        "independent_reference_method",
        "independent_reference_statistic",
        "period_days",
        "depth_fraction",
        "duration_hours",
        "detection_method",
        "detection_statistic",
        "detection_statistic_name",
        "independent_validation",
        "notes",
    }

    def validate_record(self, record):
        if not isinstance(record, dict):
            raise ValueError("Each evidence record must be a JSON object.")

        unexpected = set(record) - self.ALLOWED_FIELDS
        if unexpected:
            raise ValueError(
                "Unsupported evidence fields: "
                f"{sorted(unexpected)}. Ground truth and private labels must be kept outside evidence records."
            )

        missing = [
            field
            for field in self.REQUIRED_FIELDS
            if field not in record
        ]

        if missing:
            raise ValueError(
                f"Missing required evidence fields: {missing}"
            )

        mission = str(record["mission"]).strip().upper()

        if not mission:
            raise ValueError("Mission identifier cannot be empty.")

        if not isinstance(record["observation"], dict):
            raise ValueError("Observation must be a JSON object.")

        for name in ("investigation_id", "target_id", "instrument", "search_scope"):
            value = record[name]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")

        if "provenance" in record and not isinstance(record["provenance"], dict):
            raise ValueError("Provenance must be a JSON object.")

        unknown_observation_fields = (
            set(record["observation"]) - self.OBSERVATION_FIELDS
        )

        if unknown_observation_fields:
            raise ValueError(
                "Unsupported observation fields: "
                f"{sorted(unknown_observation_fields)}"
            )

        signal = record.get("signal")

        if signal is not None:
            if not isinstance(signal, dict):
                raise ValueError("Signal must be an object or null.")

            unknown_signal_fields = (
                set(signal) - self.SIGNAL_FIELDS
            )

            if unknown_signal_fields:
                raise ValueError(
                    "Unsupported signal fields: "
                    f"{sorted(unknown_signal_fields)}"
                )

        return mission

    def ingest(self, record):
        """
        Convert one standardised mission record into an EvidenceCase.
        """

        mission = self.validate_record(record)

        observation_data = dict(record["observation"])

        observation_data.setdefault("measurement_notes", [])

        observation = ObservationMetrics(**observation_data)
        observation.validate()

        signal_data = record.get("signal")

        signal = None

        if signal_data is not None:
            signal_data = dict(signal_data)
            signal_data.setdefault("notes", [])

            signal = SignalEvidence(**signal_data)
            signal.validate()

        return EvidenceCase(
            investigation_id=str(record["investigation_id"]),
            target_id=str(record["target_id"]),
            mission=mission,
            instrument=str(record["instrument"]),
            observation=observation,
            signal=signal,
            search_scope=record.get("search_scope", ""),
            provenance=record.get("provenance", {}),
            method_version=record.get("method_version", "1.0"),
        )


# ============================================================
# 2. MISSION ADAPTER REGISTRY
# ============================================================

class MissionAdapterRegistry:
    """
    Registers supported mission identifiers.

    Adapters use the same evidence schema. Mission-specific
    preprocessing must happen before records reach this interface.
    """

    def __init__(self):
        self.supported_missions = set(SUPPORTED_MISSIONS)

    def validate_mission(self, mission):
        mission = str(mission).strip().upper()

        if mission not in self.supported_missions:
            raise ValueError(
                f"Mission '{mission}' is not registered. "
                "Register its adapter before ingestion."
            )

        return mission

    def register(self, mission):
        mission = str(mission).strip().upper()

        if not mission:
            raise ValueError("Mission name cannot be empty.")

        self.supported_missions.add(mission)

    def list_missions(self):
        return sorted(self.supported_missions)


# ============================================================
# 3. CROSS-MISSION REASONING COMPARISON
# ============================================================

class CrossMissionComparator:
    """
    Compares assessments belonging to the same comparison group.

    It does not assume different missions have identical sensitivity,
    cadence, noise, or observing windows.

    A difference in outcome is a diagnostic requiring investigation,
    not automatic proof that one mission is incorrect.
    """

    METRICS = (
        "observed_fraction",
        "relative_sensitivity",
        "noise_level",
        "event_coverage",
        "largest_gap_days",
        "cadence_days",
        "usable_observations",
        "total_observations",
    )

    def compare(self, results):
        groups = defaultdict(list)

        for result in results:
            group_id = result["comparison_group_id"]

            if group_id:
                groups[group_id].append(result)

        comparisons = []

        for group_id, group in groups.items():
            missions = sorted({
                item["mission"]
                for item in group
            })

            if len(missions) < 2:
                continue

            statuses = Counter(
                item["assessment"]["signal_status"]
                for item in group
            )

            qualities = Counter(
                item["assessment"]["observation_quality"]
                for item in group
            )

            details = []
            for item in group:
                assessment = item["assessment"]
                source_provenance = assessment.get("provenance", {}).get("source_provenance", {})
                evidence_values = {
                    evidence.get("item"): evidence.get("value")
                    for evidence in assessment.get("evidence_items", [])
                }
                details.append({
                    "investigation_id": item["investigation_id"],
                    "target_id": item["target_id"],
                    "comparison_target_id": source_provenance.get("comparison_target_id") or item["target_id"],
                    "mission": item["mission"],
                    "instrument": item["instrument"],
                    "signal_status": assessment["signal_status"],
                    "observation_quality": assessment["observation_quality"],
                    "limiting_factors": assessment["limiting_factors"],
                    "search_scope": assessment["search_scope"],
                    "observation_metrics": {
                        metric: evidence_values.get(metric)
                        for metric in self.METRICS
                    },
                    "source_provenance": source_provenance,
                })

            scope_definitions = {
                item["source_provenance"].get("scope_definition_id")
                for item in details
            }
            scopes = {item["search_scope"] for item in details}
            scope_compatible = (
                len(scopes) == 1
                and bool(next(iter(scopes), ""))
                and len(scope_definitions) == 1
                and None not in scope_definitions
                and "" not in scope_definitions
            )
            target_identities = {item["comparison_target_id"] for item in details}
            target_identity_compatible = (
                len(target_identities) == 1
                and bool(next(iter(target_identities), ""))
            )
            comparison_eligible = scope_compatible and target_identity_compatible

            metric_comparison = {}
            for metric in self.METRICS:
                values = {
                    f"{item['mission']}:{item['instrument']}:{item['investigation_id']}": item["observation_metrics"].get(metric)
                    for item in details
                }
                semantics = {
                    f"{item['mission']}:{item['instrument']}:{item['investigation_id']}": item["source_provenance"].get("metric_semantics", {}).get(metric)
                    for item in details
                }
                all_known = all(value is not None for value in values.values())
                semantics_declared = all(
                    isinstance(value, str) and bool(value.strip())
                    for value in semantics.values()
                )
                comparable = (
                    all_known
                    and semantics_declared
                    and len(set(semantics.values())) == 1
                    and target_identity_compatible
                )
                numeric_values = [value for value in values.values() if isinstance(value, (int, float)) and not isinstance(value, bool)]
                metric_comparison[metric] = {
                    "values_by_case": values,
                    "semantics_by_case": semantics,
                    "comparable": comparable,
                    "range": (max(numeric_values) - min(numeric_values)) if comparable and len(numeric_values) == len(values) else None,
                    "interpretation": (
                        "Comparable measurements under matching declared semantics for the same declared target identity."
                        if comparable
                        else "Values are displayed for diagnosis but not differenced because a measurement, common semantics, or shared target identity is missing."
                    ),
                }

            comparisons.append({
                "comparison_group_id": group_id,
                "missions": missions,
                "assessment_count": len(group),
                "signal_status_distribution": dict(statuses),
                "observation_quality_distribution": dict(qualities),
                "outcome_consistent": len(statuses) == 1,
                "search_scope_compatible": scope_compatible,
                "target_identity_compatible": target_identity_compatible,
                "comparison_eligible": comparison_eligible,
                "metric_comparison": metric_comparison,
                "assessments": details,
                "interpretation": (
                    "Different outcomes require investigation of the stated mission-specific coverage, sensitivity, noise, cadence and gaps. Outcome disagreement is not scientifically interpretable as a head-to-head comparison unless search scopes and target identity are both compatible."
                    if len(statuses) > 1 and not comparison_eligible
                    else "Different outcomes occur for the same declared target under declared compatible scopes; inspect the mission-specific observation metrics and comparability declarations before explaining the disagreement."
                    if len(statuses) > 1
                    else
                    "The assessments report the same signal status. This does not independently establish physical truth or show that the instruments were equally capable."
                ),
            })

        return comparisons


# ============================================================
# 4. INDEPENDENT BENCHMARK EVALUATION
# ============================================================

class BenchmarkEvaluator:
    """
    Evaluates completed UERE assessments against separately supplied
    ground-truth labels.

    Ground truth is never passed to EvidenceReasoningEngine.assess().
    """

    def evaluate(self, results, ground_truth):
        predictions = []
        actual = []
        excluded = []

        for result in results:
            investigation_id = result["investigation_id"]

            if investigation_id not in ground_truth:
                excluded.append({
                    "investigation_id": investigation_id,
                    "reason": "missing_independent_ground_truth",
                })
                continue

            expected = ground_truth[investigation_id]

            predicted = result["assessment"]["signal_status"]

            if expected not in BENCHMARK_CLASSES:
                excluded.append({
                    "investigation_id": investigation_id,
                    "reason": "unsupported_ground_truth_label",
                    "label": expected,
                })
                continue

            if predicted not in BENCHMARK_CLASSES:
                excluded.append({
                    "investigation_id": investigation_id,
                    "reason": "unsupported_prediction_label",
                    "label": predicted,
                })
                continue

            actual.append(expected)
            predictions.append(predicted)

        if not actual:
            return {
                "evaluation_count": 0,
                "error": "No eligible benchmark examples.",
                "excluded": excluded,
            }

        confusion = {
            expected: {
                predicted: 0
                for predicted in BENCHMARK_CLASSES
            }
            for expected in BENCHMARK_CLASSES
        }

        for expected, predicted in zip(actual, predictions):
            confusion[expected][predicted] += 1

        accuracy = float(np.mean([
            expected == predicted
            for expected, predicted in zip(actual, predictions)
        ]))

        per_class = {}

        f1_scores = []

        for label in BENCHMARK_CLASSES:
            true_positive = confusion[label][label]

            false_positive = sum(
                confusion[other][label]
                for other in BENCHMARK_CLASSES
                if other != label
            )

            false_negative = sum(
                confusion[label][other]
                for other in BENCHMARK_CLASSES
                if other != label
            )

            precision_denominator = (
                true_positive + false_positive
            )

            recall_denominator = (
                true_positive + false_negative
            )

            precision = (
                true_positive / precision_denominator
                if precision_denominator else 0.0
            )

            recall = (
                true_positive / recall_denominator
                if recall_denominator else 0.0
            )

            f1 = (
                2 * precision * recall / (precision + recall)
                if precision + recall else 0.0
            )

            support = recall_denominator

            per_class[label] = {
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "support": support,
            }

            # Macro F1 includes all defined benchmark classes.
            f1_scores.append(f1)

        return {
            "evaluation_count": len(actual),
            "accuracy": accuracy,
            "macro_f1": float(np.mean(f1_scores)),
            "per_class_metrics": per_class,
            "confusion_matrix": confusion,
            "excluded": excluded,
            "ground_truth_source": "separate_external_label_file",
            "interpretation": (
                "Metrics describe agreement with the supplied "
                "independent labels. They do not establish scientific "
                "validity unless the labels and evaluation design "
                "are independently justified."
            ),
        }


# ============================================================
# 5. MAIN UERE GENERALISATION WORKFLOW
# ============================================================

class GeneralisedUERE:
    """
    Coordinates ingestion, assessment, comparison and evaluation.
    """

    def __init__(self, reasoning_config=None):
        self.interface = ObservationEvidenceInterface()
        self.registry = MissionAdapterRegistry()
        self.engine = EvidenceReasoningEngine(reasoning_config or ReasoningConfig())

        self.comparator = CrossMissionComparator()
        self.evaluator = BenchmarkEvaluator()

    def assess_records(self, records):
        results = []
        seen_ids = set()

        for record in records:
            mission = self.interface.validate_record(record)
            mission = self.registry.validate_mission(mission)

            investigation_id = str(record["investigation_id"])

            if investigation_id in seen_ids:
                raise ValueError(
                    f"Duplicate investigation ID: {investigation_id}"
                )

            seen_ids.add(investigation_id)

            case = self.interface.ingest(record)

            # Ground truth is deliberately not supplied here.
            assessment = self.engine.assess(case)

            results.append({
                "investigation_id": investigation_id,
                "target_id": str(record["target_id"]),
                "comparison_group_id": record.get(
                    "comparison_group_id"
                ),
                "mission": mission,
                "instrument": record["instrument"],
                "assessment": assessment.to_dict(),
            })

        return results

    def run(self, evidence_path, labels_path=None):
        with open(evidence_path, "r", encoding="utf-8") as file:
            evidence_document = json.load(file)

        if not isinstance(evidence_document, dict) or "observations" not in evidence_document:
            raise ValueError("Evidence document must be an object containing an 'observations' list.")

        records = evidence_document["observations"]

        if not isinstance(records, list):
            raise ValueError("'observations' must be a JSON list.")

        # Phase 1: Assess observations without ground truth.
        results = self.assess_records(records)

        # Phase 2: Compare assessments across missions.
        comparisons = self.comparator.compare(results)

        # Phase 3: Evaluate only after assessment is complete.
        benchmark = None

        if labels_path is not None:
            with open(labels_path, "r", encoding="utf-8") as file:
                label_document = json.load(file)

            if not isinstance(label_document, dict) or "labels" not in label_document:
                raise ValueError("Ground-truth document must be an object containing a 'labels' object.")

            ground_truth = label_document["labels"]

            if not isinstance(ground_truth, dict):
                raise ValueError("'labels' must be a JSON object.")

            benchmark = self.evaluator.evaluate(
                results,
                ground_truth,
            )

        return {
            "system": "THE UNSEEN",
            "component": "Generalised Evidence Reasoning Engine",
            "method_version": "1.0",
            "registered_missions": self.registry.list_missions(),
            "investigations_assessed": len(results),
            "mission_assessments": results,
            "cross_mission_comparisons": comparisons,
            "benchmark_evaluation": benchmark,
            "ground_truth_separation": {
                "enabled": labels_path is not None,
                "ground_truth_used_during_assessment": False,
            },
        }


# ============================================================
# 6. COMMAND-LINE ENTRY POINT
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Generalise THE UNSEEN Evidence Reasoning Engine "
            "across astronomical missions."
        )
    )

    parser.add_argument(
        "--evidence",
        required=True,
        help="JSON file containing standardised observation evidence.",
    )

    parser.add_argument(
        "--labels",
        default=None,
        help=(
            "Separate JSON file containing independent benchmark "
            "ground-truth labels."
        ),
    )

    parser.add_argument(
        "--output",
        default=None,
        help="Optional output JSON path.",
    )

    args = parser.parse_args()

    system = GeneralisedUERE()

    result = system.run(
        evidence_path=args.evidence,
        labels_path=args.labels,
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = (
        Path(args.output)
        if args.output
        else OUTPUT_DIR / "generalised_uere_results.json"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            result,
            file,
            indent=2,
            default=str,
        )

    print("=" * 65)
    print("THE UNSEEN — GENERALISED EVIDENCE REASONING ENGINE")
    print("=" * 65)

    print(f"Investigations assessed: {result['investigations_assessed']}")
    print(f"Registered missions: {result['registered_missions']}")
    print(
        "Cross-mission comparison groups: "
        f"{len(result['cross_mission_comparisons'])}"
    )

    if result["benchmark_evaluation"] is not None:
        benchmark = result["benchmark_evaluation"]

        print("\nBENCHMARK EVALUATION")
        print("-" * 40)

        if "accuracy" in benchmark:
            print(f"Accuracy: {benchmark['accuracy']:.4f}")
            print(f"Macro F1: {benchmark['macro_f1']:.4f}")
            print(f"Evaluated examples: {benchmark['evaluation_count']}")
        else:
            print(benchmark.get("error"))

    print("\nGround truth used during assessment: NO")
    print(f"Results saved to: {output_path}")


if __name__ == "__main__":
    main()
