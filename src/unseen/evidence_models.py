"""Core evidence data models for THE UNSEEN.

These models separate observation measurements, upstream detection outputs,
and scientific assessments. A non-detection is not, by itself, evidence of
physical absence. Validation is intentionally strict about malformed values
while leaving mission-specific scientific interpretation to UERE profiles.
"""

from dataclasses import asdict, dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional


class EvidenceStatus(str, Enum):
    """Canonical UERE outcomes, kept as strings for JSON compatibility."""

    SIGNAL_DETECTED = "signal_detected"
    ABSENCE_SUPPORTED = "absence_supported_within_scope"
    MISSED_DUE_TO_OBSERVATION = "missed_due_to_observation"
    INCONCLUSIVE = "inconclusive"
    NOT_OBSERVED = "not_observed"


OUTCOME_STATUSES = {
    EvidenceStatus.SIGNAL_DETECTED,
    EvidenceStatus.ABSENCE_SUPPORTED,
    EvidenceStatus.MISSED_DUE_TO_OBSERVATION,
    EvidenceStatus.INCONCLUSIVE,
    EvidenceStatus.NOT_OBSERVED,
}


def _validate_json_value(name: str, value: Any):
    """Reject non-JSON values and non-finite numbers in preserved provenance."""
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{name} contains a non-finite number.")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _validate_json_value(f"{name}[{index}]", item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"{name} object keys must be strings.")
            _validate_json_value(f"{name}.{key}", item)
        return
    raise ValueError(f"{name} contains a non-JSON value of type {type(value).__name__}.")


def _finite_number(name: str, value: Any, *, minimum=None, maximum=None, strict_minimum=False):
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number or null.")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite.")
    if minimum is not None and (value <= minimum if strict_minimum else value < minimum):
        relation = "greater than" if strict_minimum else "at least"
        raise ValueError(f"{name} must be {relation} {minimum}.")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be at most {maximum}.")


@dataclass
class ObservationMetrics:
    """Measured or adapter-derived properties of an observation dataset."""

    observed_fraction: Optional[float] = None
    relative_sensitivity: Optional[float] = None
    noise_level: Optional[float] = None
    event_coverage: Optional[float] = None
    largest_gap_days: Optional[float] = None
    cadence_days: Optional[float] = None
    usable_observations: Optional[int] = None
    total_observations: Optional[int] = None
    measurement_notes: List[str] = field(default_factory=list)

    def validate(self):
        for name in ("observed_fraction", "relative_sensitivity", "event_coverage"):
            _finite_number(name, getattr(self, name), minimum=0.0, maximum=1.0)

        _finite_number("noise_level", self.noise_level, minimum=0.0)
        _finite_number("largest_gap_days", self.largest_gap_days, minimum=0.0)
        _finite_number("cadence_days", self.cadence_days, minimum=0.0, strict_minimum=True)

        for name in ("usable_observations", "total_observations"):
            value = getattr(self, name)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                raise ValueError(f"{name} must be a non-negative integer or null.")

        if (self.usable_observations is not None and self.total_observations is not None
                and self.usable_observations > self.total_observations):
            raise ValueError("Usable observations cannot exceed total observations.")

        if not isinstance(self.measurement_notes, list) or any(not isinstance(note, str) for note in self.measurement_notes):
            raise ValueError("measurement_notes must be a list of strings.")

@dataclass
class SignalEvidence:
    """Evidence supplied by an upstream signal-detection pipeline."""

    candidate_present: Optional[bool] = None
    independent_reference_candidate_present: Optional[bool] = None
    independent_reference_validated: Optional[bool] = None
    independent_reference_method: Optional[str] = None
    independent_reference_statistic: Optional[float] = None
    period_days: Optional[float] = None
    depth_fraction: Optional[float] = None
    duration_hours: Optional[float] = None
    detection_method: Optional[str] = None
    detection_statistic: Optional[float] = None
    detection_statistic_name: Optional[str] = None
    independent_validation: bool = False
    notes: List[str] = field(default_factory=list)

    def validate(self):
        if self.candidate_present is not None and not isinstance(self.candidate_present, bool):
            raise ValueError("candidate_present must be true, false, or null.")
        if (self.independent_reference_candidate_present is not None
                and not isinstance(self.independent_reference_candidate_present, bool)):
            raise ValueError("independent_reference_candidate_present must be true, false, or null.")
        if (self.independent_reference_validated is not None
                and not isinstance(self.independent_reference_validated, bool)):
            raise ValueError("independent_reference_validated must be true, false, or null.")
        _finite_number("period_days", self.period_days, minimum=0.0, strict_minimum=True)
        _finite_number("depth_fraction", self.depth_fraction, minimum=0.0)
        _finite_number("duration_hours", self.duration_hours, minimum=0.0, strict_minimum=True)
        _finite_number("detection_statistic", self.detection_statistic)
        _finite_number("independent_reference_statistic", self.independent_reference_statistic)
        if not isinstance(self.independent_validation, bool):
            raise ValueError("independent_validation must be a boolean.")
        for name in (
            "detection_method", "detection_statistic_name",
            "independent_reference_method",
        ):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{name} must be a string or null.")
        if not isinstance(self.notes, list) or any(not isinstance(note, str) for note in self.notes):
            raise ValueError("signal notes must be a list of strings.")


@dataclass
class EvidenceCase:
    """Common input contract for mission-specific data adapters."""

    investigation_id: str
    target_id: str
    mission: str
    instrument: str
    observation: ObservationMetrics
    signal: Optional[SignalEvidence]
    search_scope: str
    provenance: Dict[str, Any] = field(default_factory=dict)
    method_version: str = "uere-baseline-0.1.0"

    def validate(self):
        for name in ("investigation_id", "target_id", "mission", "instrument", "search_scope", "method_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
        if not isinstance(self.observation, ObservationMetrics):
            raise ValueError("observation must be an ObservationMetrics instance.")
        self.observation.validate()
        if self.signal is not None:
            if not isinstance(self.signal, SignalEvidence):
                raise ValueError("signal must be SignalEvidence or null.")
            self.signal.validate()
        if not isinstance(self.provenance, dict):
            raise ValueError("provenance must be a JSON object.")
        _validate_json_value("provenance", self.provenance)


@dataclass
class EvidenceAssessment:
    """Structured, auditable output from the reasoning engine."""

    investigation_id: str
    target_id: str
    signal_status: str
    observation_quality: str
    absence_conclusion: str
    confidence: str
    limiting_factors: List[str]
    evidence_items: List[Dict[str, Any]]
    alternative_explanations: List[Dict[str, Any]]
    recommended_next_observation: Dict[str, Any]
    limitations: List[str]
    search_scope: str
    provenance: Dict[str, Any]
    method_version: str

    def validate(self):
        """Validate output vocabulary, JSON safety, and cross-field consistency."""
        text_fields = (
            "investigation_id", "target_id", "signal_status",
            "observation_quality", "absence_conclusion", "confidence",
            "search_scope", "method_version",
        )
        for name in text_fields:
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")

        allowed_quality = {
            "unusable", "not_assessed", "partially_assessed",
            "measured_not_yet_calibrated", "inadequate_under_configured_profile",
            "adequate_under_configured_profile",
        }
        allowed_absence = {
            "not_supported", "not_established", "supported_within_scope",
            "not_applicable_signal_candidate_present",
        }
        allowed_confidence = {
            "conflicting_evidence", "insufficient_evidence",
            "candidate_reported_upstream", "candidate_reported_by_synthetic_detector",
            "conditional_on_configured_profile",
        }
        if self.signal_status not in {status.value for status in OUTCOME_STATUSES}:
            raise ValueError(f"Unsupported signal_status: {self.signal_status}")
        if self.observation_quality not in allowed_quality:
            raise ValueError(f"Unsupported observation_quality: {self.observation_quality}")
        if self.absence_conclusion not in allowed_absence:
            raise ValueError(f"Unsupported absence_conclusion: {self.absence_conclusion}")
        if self.confidence not in allowed_confidence:
            raise ValueError(f"Unsupported categorical confidence: {self.confidence}")

        for name in ("limiting_factors", "limitations"):
            values = getattr(self, name)
            if not isinstance(values, list) or any(not isinstance(item, str) for item in values):
                raise ValueError(f"{name} must be a list of strings.")
        for name in ("evidence_items", "alternative_explanations"):
            values = getattr(self, name)
            if not isinstance(values, list) or any(not isinstance(item, dict) for item in values):
                raise ValueError(f"{name} must be a list of JSON objects.")
            _validate_json_value(name, values)
        if not isinstance(self.recommended_next_observation, dict):
            raise ValueError("recommended_next_observation must be a JSON object.")
        if not isinstance(self.provenance, dict):
            raise ValueError("provenance must be a JSON object.")
        _validate_json_value("recommended_next_observation", self.recommended_next_observation)
        _validate_json_value("provenance", self.provenance)

        priority = self.recommended_next_observation.get("priority")
        reason = self.recommended_next_observation.get("reason")
        if not isinstance(priority, str) or not priority.strip():
            raise ValueError("recommended_next_observation.priority must be a non-empty string.")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("recommended_next_observation.reason must be a non-empty string.")

        def evidence_value(item_name):
            for item in self.evidence_items:
                if item.get("item") == item_name:
                    return item.get("value")
            return None

        candidate = evidence_value("candidate_present")
        reference = evidence_value("independent_reference_candidate_present")
        reference_validated = evidence_value("independent_reference_validated")
        usable = evidence_value("usable_observations")

        if self.signal_status == EvidenceStatus.SIGNAL_DETECTED.value and candidate is not True:
            raise ValueError("signal_detected requires candidate_present=true in evidence_items.")
        if self.signal_status == EvidenceStatus.NOT_OBSERVED.value:
            if usable != 0 or self.observation_quality != "unusable":
                raise ValueError("not_observed requires zero usable observations and unusable quality.")
        if self.signal_status == EvidenceStatus.MISSED_DUE_TO_OBSERVATION.value:
            if not (
                candidate is False
                and reference is True
                and reference_validated is True
                and self.observation_quality == "inadequate_under_configured_profile"
            ):
                raise ValueError(
                    "missed_due_to_observation requires a primary non-detection, "
                    "validated independent reference candidate, and inadequate configured quality."
                )
        if self.signal_status == EvidenceStatus.ABSENCE_SUPPORTED.value:
            profile = self.provenance.get("assessment_profile")
            if not (
                candidate is False
                and self.absence_conclusion == "supported_within_scope"
                and self.observation_quality == "adequate_under_configured_profile"
                and self.confidence == "conditional_on_configured_profile"
                and isinstance(profile, str)
                and profile.strip()
                and self.search_scope.strip()
            ):
                raise ValueError("absence_supported_within_scope requires a complete scoped profile assessment.")
        elif self.absence_conclusion == "supported_within_scope":
            raise ValueError("Only absence_supported_within_scope may claim supported_within_scope.")

    def to_dict(self) -> Dict[str, Any]:
        """Validate and convert the assessment into a JSON-compatible dictionary."""
        self.validate()
        result = asdict(self)
        _validate_json_value("assessment", result)
        return result
