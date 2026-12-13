
"""THE UNSEEN Evidence Reasoning Engine.

Mission-independent evidence assessment and scientific validation planning.

Synthetic benchmark thresholds are applied only to synthetic cases.
Real mission measurements are not judged using synthetic thresholds.
"""

from dataclasses import dataclass, field
import math
from typing import Dict, Optional

from unseen.evidence_models import EvidenceAssessment, EvidenceCase


@dataclass
class ReasoningConfig:
    """Thresholds for controlled synthetic cases and explicit mission profiles.

    The default thresholds apply only to synthetic cases. Real-mission
    thresholds must be supplied explicitly in ``mission_profiles`` using a
    mission key (for example ``TESS``) or ``MISSION:INSTRUMENT`` key.
    """

    min_observed_fraction: float = 0.65
    min_relative_sensitivity: float = 0.55
    max_noise_level: float = 0.25
    min_event_coverage: float = 0.55
    min_usable_observations: int = 1
    mission_profiles: Dict[str, dict] = field(default_factory=dict)


class EvidenceReasoningEngine:

    def __init__(self, config: Optional[ReasoningConfig] = None):
        self.config = config or ReasoningConfig()

    def assess(self, case: EvidenceCase) -> EvidenceAssessment:
        case.validate()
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
            ("largest_gap_days", observation.largest_gap_days),
            ("cadence_days", observation.cadence_days),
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
            evidence_items.append({
                "item": "independent_reference_candidate_present",
                "value": signal.independent_reference_candidate_present,
                "type": (
                    "independent_reference_pipeline_result"
                    if signal.independent_reference_candidate_present is not None
                    else "unknown"
                ),
                "method": signal.independent_reference_method,
                "statistic_value": signal.independent_reference_statistic,
            })
            evidence_items.append({
                "item": "independent_reference_validated",
                "value": signal.independent_reference_validated,
                "type": "independent_validation_result" if signal.independent_reference_validated is not None else "unknown",
            })

            for note in signal.notes:
                evidence_items.append({
                    "item": "signal_note",
                    "value": note,
                    "type": "note",
                })

        quality, quality_factors, profile = self._assess_quality(case)
        limiting_factors.extend(quality_factors)

        # A reported candidate and zero usable observations conflict. Preserve
        # both facts and abstain instead of allowing either to silently win.
        no_usable_data = observation.usable_observations == 0
        if no_usable_data and signal is not None and signal.candidate_present is True:
            signal_status = "inconclusive"
            observation_quality = "unusable"
            absence_conclusion = "not_supported"
            confidence = "conflicting_evidence"
            limiting_factors.append("candidate_reported_without_usable_observations")
            recommended = {
                "priority": "resolve_evidence_conflict",
                "reason": "The upstream detector reports a candidate, but the supplied record reports no usable observations. Verify the source records and processing history.",
            }
            limitations.append("Conflicting input evidence prevents a reliable status assessment.")

        # CASE 1: No usable observations. This is distinct from poor-quality
        # usable observations and never supports absence.
        elif no_usable_data:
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
            observation_quality = quality
            confidence = "candidate_reported_upstream"
            if is_real_mission:
                limiting_factors.extend(self._unknown_real_mission_metrics(observation))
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
                confidence = "candidate_reported_by_synthetic_detector"

                recommended = {
                    "priority": "independent_candidate_validation",
                    "reason": (
                        "Check the candidate using an independent detector "
                        "or independently generated test case."
                    ),
                }

        # CASE 3: A detector explicitly reports a non-detection.
        else:
            observation_quality = quality
            absence_conclusion = "not_established"
            confidence = "insufficient_evidence"

            if is_real_mission:
                limiting_factors.extend(self._unknown_real_mission_metrics(observation))
                alternatives = self._real_mission_alternatives(case)
                validation_plan = self._build_validation_plan(alternatives)

            if signal is None or signal.candidate_present is None:
                signal_status = "inconclusive"
                recommended = {
                    "priority": "characterise_detection_result",
                    "reason": "No explicit positive or negative detector result was supplied; retain uncertainty and verify the search output.",
                }
            elif (signal is not None
                    and signal.candidate_present is False
                    and signal.independent_reference_candidate_present is True
                    and signal.independent_reference_validated is True
                    and quality == "inadequate_under_configured_profile"):
                signal_status = "missed_due_to_observation"
                absence_conclusion = "not_supported"
                confidence = "insufficient_evidence"
                limiting_factors.append("independent_reference_detected_signal_not_found_in_current_search")
                recommended = {
                    "priority": "improve_observation_conditions",
                    "reason": (
                        "An independently validated reference reports a candidate while the current search does not, and one or more criteria in the configured observation profile failed. This supports a missed-due-to-observation interpretation for the current search, subject to independent-reference provenance and profile validity."
                    ),
                }
            elif (signal is not None
                    and signal.candidate_present is False
                    and signal.independent_reference_candidate_present is True):
                signal_status = "inconclusive"
                absence_conclusion = "not_established"
                confidence = "conflicting_evidence"
                limiting_factors.append("independent_reference_conflicts_with_current_search")
                recommended = {
                    "priority": "reconcile_detection_configurations",
                    "reason": "An independent reference reports a candidate but the current detector does not; the supplied profile does not establish that observation inadequacy explains the disagreement.",
                }
            elif quality == "inadequate_under_configured_profile":
                signal_status = "inconclusive"
                absence_conclusion = "not_supported"
                confidence = "insufficient_evidence"
                limiting_factors.append("non_detection_with_inadequate_observation")
                recommended = {
                    "priority": "improve_observation_conditions",
                    "reason": (
                        "The search reported no candidate and one or more criteria in the configured observation profile failed. A signal may have escaped detection, but no independent positive reference was supplied, so UERE does not assert that a signal was actually missed."
                    ),
                }
            elif (quality == "adequate_under_configured_profile"
                    and profile.get("absence_supported_within_scope", False)
                    and all(profile.get(key) is not None for key in (
                        "min_observed_fraction",
                        "min_relative_sensitivity",
                        "max_noise_level",
                        "min_event_coverage",
                    ))
                    and bool(profile.get("profile_id"))
                    and bool(case.search_scope.strip())):
                signal_status = "absence_supported_within_scope"
                absence_conclusion = "supported_within_scope"
                confidence = "conditional_on_configured_profile"
                recommended = {
                    "priority": "document_scope_and_profile",
                    "reason": "The non-detection is supported only within the explicit search scope and the configured, validated observation profile.",
                }
            else:
                signal_status = "inconclusive"
                if quality == "partially_assessed" or quality == "not_assessed":
                    confidence = "insufficient_evidence"
                recommended = {
                    "priority": "characterise_observation_completeness",
                    "reason": (
                        "A non-detection does not establish absence unless the relevant mission-specific sensitivity, coverage, noise and search scope are supported by an explicitly configured profile."
                    ),
                }
                limitations.append("A non-detection is not equivalent to physical absence.")

            if is_real_mission:
                limitations.extend([
                    "Mission-specific detection significance has not been established by the baseline engine.",
                    "The assessment is limited to the supplied search scope.",
                ])

        if signal is not None and signal.independent_validation is False:
            limitations.append(
                "The candidate has not been marked as independently validated."
            )

        limiting_factors = list(dict.fromkeys(limiting_factors))

        limitations.append(
            "Assessment is conditional on the supplied search scope and provenance."
        )

        provenance = {
            "mission": case.mission,
            "instrument": case.instrument,
            "source_provenance": case.provenance,
            "assessment_profile": profile.get("profile_id", "synthetic-default" if not is_real_mission else None),
        }

        assessment = EvidenceAssessment(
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
        assessment.validate()
        return assessment

    def _assess_quality(self, case):
        """Evaluate quality only against an explicitly applicable profile.

        Missing measurements are reported as unknown. They are not treated as
        measured failures. The bundled synthetic defaults are a controlled
        benchmark convention, not universal astronomical thresholds.
        """
        mission = case.mission.strip().upper()
        instrument = case.instrument.strip().upper()
        profiles = self.config.mission_profiles or {}
        if not isinstance(profiles, dict):
            raise ValueError("mission_profiles must be a dictionary keyed by mission or mission:instrument.")

        if mission in {"SYNTHETIC", "SYNTHETIC_BENCHMARK", "TEST"}:
            profile = {
                "profile_id": "synthetic-default-v1",
                "min_observed_fraction": self.config.min_observed_fraction,
                "min_relative_sensitivity": self.config.min_relative_sensitivity,
                "max_noise_level": self.config.max_noise_level,
                "min_event_coverage": self.config.min_event_coverage,
                "min_usable_observations": self.config.min_usable_observations,
                "absence_supported_within_scope": False,
            }
            override = profiles.get(f"{mission}:{instrument}", profiles.get(mission, {}))
            if not isinstance(override, dict):
                raise ValueError(f"Quality profile override for {mission}:{instrument} must be a dictionary.")
            profile.update(override)
        else:
            profile = profiles.get(f"{mission}:{instrument}", profiles.get(mission))
            if profile is None:
                return (
                    self._real_mission_quality(case.observation),
                    self._unknown_real_mission_metrics(case.observation),
                    {},
                )
            if not isinstance(profile, dict):
                raise ValueError(f"Quality profile for {mission}:{instrument} must be a dictionary.")

        bounded_thresholds = (
            "min_observed_fraction",
            "min_relative_sensitivity",
            "min_event_coverage",
        )
        for name in bounded_thresholds:
            value = profile.get(name)
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0.0 <= value <= 1.0
            ):
                raise ValueError(f"Profile threshold {name} must be finite and between 0 and 1.")
        value = profile.get("max_noise_level")
        if value is not None and (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0.0
        ):
            raise ValueError("Profile threshold max_noise_level must be finite and non-negative.")
        value = profile.get("min_usable_observations")
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
            raise ValueError("Profile threshold min_usable_observations must be a non-negative integer.")
        if "absence_supported_within_scope" in profile and not isinstance(profile["absence_supported_within_scope"], bool):
            raise ValueError("absence_supported_within_scope must be a boolean.")
        if "profile_id" in profile and not isinstance(profile["profile_id"], str):
            raise ValueError("profile_id must be a string.")

        observation = case.observation
        checks = [
            ("observed_fraction", observation.observed_fraction, profile.get("min_observed_fraction"), "min", "incomplete_observation_coverage"),
            ("relative_sensitivity", observation.relative_sensitivity, profile.get("min_relative_sensitivity"), "min", "insufficient_sensitivity"),
            ("noise_level", observation.noise_level, profile.get("max_noise_level"), "max", "high_observation_noise"),
            ("event_coverage", observation.event_coverage, profile.get("min_event_coverage"), "min", "insufficient_event_coverage"),
            ("usable_observations", observation.usable_observations, profile.get("min_usable_observations"), "min", "insufficient_usable_observations"),
        ]
        failures = []
        unknown = []
        for name, value, threshold, direction, failure in checks:
            if threshold is None:
                if name != "usable_observations":
                    unknown.append("profile_threshold_undefined_" + name)
                continue
            if value is None:
                unknown.append("unknown_" + name)
                continue
            passed = value >= threshold if direction == "min" else value <= threshold
            if not passed:
                failures.append(failure)

        if failures:
            return "inadequate_under_configured_profile", failures + unknown, profile
        if unknown:
            return "partially_assessed", unknown, profile
        return "adequate_under_configured_profile", [], profile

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
