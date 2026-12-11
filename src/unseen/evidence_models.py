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

    def to_dict(self) -> Dict[str, Any]:
        """Convert the assessment into a JSON-compatible dictionary."""
        return asdict(self)
