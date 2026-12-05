
"""THE UNSEEN Evidence Reasoning Engine.

Mission-independent evidence assessment and scientific validation planning.

Synthetic benchmark thresholds are applied only to synthetic cases.
Real mission measurements are not judged using synthetic thresholds.
"""

from dataclasses import dataclass
from typing import Optional

from unseen.evidence_models import EvidenceAssessment, EvidenceCase


@dataclass
class ReasoningConfig:
    """Thresholds for controlled synthetic benchmark cases."""

    min_observed_fraction: float = 0.65
    min_relative_sensitivity: float = 0.55
    max_noise_level: float = 0.25
    min_event_coverage: float = 0.55
    min_usable_observations: int = 1


class EvidenceReasoningEngine:

    def __init__(self, config: Optional[ReasoningConfig] = None):
        self.config = config or ReasoningConfig()

    def assess(self, case: EvidenceCase) -> EvidenceAssessment:
        observation = case.observation
        signal = case.signal

        evidence_items = []
        limiting_factors = []
        limitations = []
        alternatives = []
        validation_plan = []

        mission = (case.mission or "").strip().upper()

        is_real_mission = mission not in {
            "SYNTHETIC",
            "SYNTHETIC_BENCHMARK",
            "TEST",
        }

        measurements = [
            ("usable_observations", observation.usable_observations),
            ("total_observations", observation.total_observations),
            ("observed_fraction", observation.observed_fraction),
            ("relative_sensitivity", observation.relative_sensitivity),
            ("noise_level", observation.noise_level),
            ("event_coverage", observation.event_coverage),
        ]

        for name, value in measurements:
            evidence_items.append({
                "item": name,
                "value": value,
                "type": "measured" if value is not None else "unknown",
            })

        for note in observation.measurement_notes:
            evidence_items.append({
                "item": "measurement_note",
                "value": note,
                "type": "note",
            })

        if signal is not None:
            evidence_items.append({
                "item": "candidate_present",
                "value": signal.candidate_present,
                "type": (
                    "upstream_pipeline_result"
                    if signal.candidate_present is not None
                    else "unknown"
                ),
                "method": signal.detection_method,
                "statistic_name": signal.detection_statistic_name,
                "statistic_value": signal.detection_statistic,
            })

            for note in signal.notes:
                evidence_items.append({
                    "item": "signal_note",
                    "value": note,
                    "type": "note",
                })

        # CASE 1: No usable observations.
        if (
            observation.usable_observations is not None
            and observation.usable_observations == 0
        ):
            signal_status = "not_observed"
            observation_quality = "unusable"
            absence_conclusion = "not_supported"
            confidence = "insufficient_evidence"

            limiting_factors.append("no_usable_observations")

            recommended = {
                "priority": "obtain_usable_observations",
                "reason": (
                    "No usable observations are available. Obtain or recover "
                    "usable data before assessing presence or absence."
                ),
            }

        # CASE 2: An upstream detector reports a candidate.
        elif signal is not None and signal.candidate_present is True:
            signal_status = "signal_detected"
            absence_conclusion = (
                "not_applicable_signal_candidate_present"
            )

            if is_real_mission:
                observation_quality = self._real_mission_quality(
                    observation
                )
                confidence = "candidate_reported_upstream"

                limiting_factors.extend(
                    self._unknown_real_mission_metrics(observation)
                )

                alternatives = self._real_mission_alternatives(case)
                validation_plan = self._build_validation_plan(alternatives)

                recommended = {
                    "priority": "independent_candidate_validation",
                    "reason": (
                        "The upstream pipeline reports a candidate. "
                        "Investigate competing explanations using the "
                        "specific tests in the validation plan."
                    ),
                    "validation_plan": validation_plan,
                }

                limitations.extend([
                    "A pipeline-reported candidate is not proof of an astronomical object.",
                    "Mission-specific detection significance has not been established by this baseline engine.",
                    "Unknown observation metrics must not be interpreted as successful quality checks.",
                    "The proposed validation tests have not necessarily been performed.",
                ])

            else:
                observation_quality, synthetic_factors = (
                    self._synthetic_quality(observation)
                )

                limiting_factors.extend(synthetic_factors)
                confidence = "candidate_reported_by_synthetic_detector"

                recommended = {
                    "priority": "independent_candidate_validation",
                    "reason": (
                        "Check the candidate using an independent detector "
                        "or independently generated test case."
                    ),
                }

        # CASE 3: Real mission, but no candidate reported.
        elif is_real_mission:
            signal_status = "inconclusive"
            observation_quality = self._real_mission_quality(observation)
            absence_conclusion = "not_established"
            confidence = "insufficient_evidence"

            limiting_factors.extend(
                self._unknown_real_mission_metrics(observation)
            )

            alternatives = self._real_mission_alternatives(case)
            validation_plan = self._build_validation_plan(alternatives)

            recommended = {
                "priority": "characterise_observation_completeness",
                "reason": (
                    "A non-detection cannot establish absence until "
                    "sensitivity, observation completeness and relevant "
                    "detection limits have been characterised."
                ),
                "validation_plan": validation_plan,
            }

            limitations.extend([
                "A non-detection is not equivalent to physical absence.",
                "Sensitivity to the signal of interest has not been established.",
                "The assessment is limited to the supplied search scope.",
            ])

        # CASE 4: Synthetic benchmark, no candidate reported.
        else:
            observation_quality, synthetic_factors = (
                self._synthetic_quality(observation)
            )

            limiting_factors.extend(synthetic_factors)

            if synthetic_factors:
                signal_status = "missed_due_to_observation"
                absence_conclusion = "not_supported"
                confidence = "insufficient_evidence"

                recommended = {
                    "priority": "improve_observation_conditions",
                    "reason": (
                        "One or more configured synthetic observation "
                        "quality criteria are not satisfied."
                    ),
                }

            else:
                signal_status = "inconclusive"
                absence_conclusion = "not_established"
                confidence = "limited_evidence"

                recommended = {
                    "priority": "independent_review_or_additional_evidence",
                    "reason": (
                        "The observations satisfy configured synthetic "
                        "quality criteria, but physical absence has not "
                        "been independently established."
                    ),
                }

        if signal is not None and signal.independent_validation is False:
            limitations.append(
                "The candidate has not been marked as independently validated."
            )

        limitations.append(
            "Assessment is conditional on the supplied search scope and provenance."
        )

        provenance = {
            "mission": case.mission,
            "instrument": case.instrument,
            **case.provenance,
        }

        return EvidenceAssessment(
            investigation_id=case.investigation_id,
            target_id=case.target_id,
            signal_status=signal_status,
            observation_quality=observation_quality,
            absence_conclusion=absence_conclusion,
            confidence=confidence,
            limiting_factors=limiting_factors,
            evidence_items=evidence_items,
            alternative_explanations=alternatives,
            recommended_next_observation=recommended,
            limitations=limitations,
            search_scope=case.search_scope,
            provenance=provenance,
            method_version=case.method_version,
        )

    def _synthetic_quality(self, observation):
        """Apply configured thresholds only to synthetic cases."""

        checks = [
            (
                observation.observed_fraction,
                self.config.min_observed_fraction,
                "min",
                "incomplete_observation_coverage",
                "observed_fraction",
            ),
            (
                observation.relative_sensitivity,
                self.config.min_relative_sensitivity,
                "min",
                "insufficient_sensitivity",
                "relative_sensitivity",
            ),
            (
                observation.noise_level,
                self.config.max_noise_level,
                "max",
                "high_observation_noise",
                "noise_level",
            ),
            (
                observation.event_coverage,
                self.config.min_event_coverage,
                "min",
                "insufficient_event_coverage",
                "event_coverage",
            ),
        ]

        failures = []

        for value, threshold, direction, failure, name in checks:
            if value is None:
                failures.append("unknown_" + name)
                continue

            passed = (
                value >= threshold
                if direction == "min"
                else value <= threshold
            )

            if not passed:
                failures.append(failure)

        if failures:
            return "inadequate", failures

        return "adequate_under_configured_thresholds", []

    def _real_mission_quality(self, observation):
        """Describe available measurements without synthetic thresholds."""

        values = [
            observation.observed_fraction,
            observation.relative_sensitivity,
            observation.noise_level,
            observation.event_coverage,
        ]

        known = sum(value is not None for value in values)

        if known == 0:
            return "not_assessed"

        if known < len(values):
            return "partially_assessed"

        return "measured_not_yet_calibrated"

    def _unknown_real_mission_metrics(self, observation):
        factors = []

        if observation.observed_fraction is None:
            factors.append("overall_observation_completeness_unknown")

        if observation.relative_sensitivity is None:
            factors.append("instrument_or_signal_sensitivity_unknown")

        if observation.noise_level is None:
            factors.append("noise_characterisation_missing")

        if observation.event_coverage is None:
            factors.append("event_coverage_unknown")

        return factors

    def _real_mission_alternatives(self, case):
        """Record possible explanations, not established causes."""

        scope = (case.search_scope or "").lower()
        method = ""

        if case.signal is not None:
            method = (case.signal.detection_method or "").lower()

        is_transit_search = (
            "transit" in scope
            or "bls" in method
            or "transit" in method
        )

        if is_transit_search:
            return [
                {
                    "hypothesis": "eclipsing_binary",
                    "status": "not_ruled_out",
                    "reason": (
                        "An eclipsing stellar system can produce periodic "
                        "dimming that resembles a planetary transit."
                    ),
                    "proposed_tests": [
                        "Compare odd and even transit depths with an appropriate uncertainty model.",
                        "Inspect secondary eclipse and phase-curve evidence.",
                        "Obtain or examine radial-velocity measurements for stellar-mass companions.",
                    ],
                },
                {
                    "hypothesis": "stellar_variability",
                    "status": "not_ruled_out",
                    "reason": (
                        "Intrinsic stellar variability may contribute "
                        "to periodic or transit-like brightness changes."
                    ),
                    "proposed_tests": [
                        "Analyse out-of-transit light curves for periodic stellar variability.",
                        "Compare candidate stability under alternative detrending methods.",
                        "Examine available stellar activity indicators.",
                    ],
                },
                {
                    "hypothesis": "instrumental_systematics",
                    "status": "not_ruled_out",
                    "reason": (
                        "Instrumental effects and data-processing systematics "
                        "may produce or distort apparent signals."
                    ),
                    "proposed_tests": [
                        "Inspect TESS quality flags and data-quality intervals around candidate events.",
                        "Compare the signal across individual sectors and processing products.",
                        "Repeat the search using independently justified detrending and extraction choices.",
                    ],
                },
                {
                    "hypothesis": "background_source_or_blending",
                    "status": "not_ruled_out",
                    "reason": (
                        "A nearby or blended source may contribute to "
                        "the measured brightness variation."
                    ),
                    "proposed_tests": [
                        "Inspect target pixel files and difference-image centroids.",
                        "Check nearby catalogue sources and their angular separation.",
                        "Use higher-resolution imaging where source contamination remains plausible.",
                    ],
                },
            ]

        return [
            {
                "hypothesis": "instrumental_or_processing_effect",
                "status": "not_ruled_out",
                "reason": (
                    "Instrumental and processing effects have not been "
                    "independently excluded."
                ),
                "proposed_tests": [
                    "Inspect instrument quality indicators.",
                    "Compare independent processing methods.",
                    "Check whether the signal repeats across independent observations.",
                ],
            },
            {
                "hypothesis": "astrophysical_variability",
                "status": "not_ruled_out",
                "reason": (
                    "Alternative astrophysical variability has not been "
                    "independently excluded."
                ),
                "proposed_tests": [
                    "Examine the surrounding time series for variability.",
                    "Compare the signal across independent observing intervals.",
                    "Evaluate alternative astrophysical models.",
                ],
            },
        ]

    def _build_validation_plan(self, alternatives):
        """Turn competing explanations into an auditable test plan."""

        plan = []

        for alternative in alternatives:
            tests = []

            for index, description in enumerate(
                alternative["proposed_tests"],
                start=1,
            ):
                tests.append({
                    "test_id": "{}_TEST_{:02d}".format(
                        alternative["hypothesis"].upper(),
                        index,
                    ),
                    "description": description,
                    "status": "proposed_not_yet_assessed",
                })

            plan.append({
                "hypothesis": alternative["hypothesis"],
                "hypothesis_status": alternative["status"],
                "tests": tests,
            })

        return plan
