
"""Core evidence data models for THE UNSEEN.

These models separate:
1. Observation measurements
2. Results from upstream signal-detection pipelines
3. Scientific assessments produced by UERE

They do not assume that a non-detection proves physical absence.
"""

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class EvidenceStatus(str, Enum):
    SIGNAL_DETECTED = "signal_detected"
    ABSENCE_SUPPORTED = "absence_supported_within_scope"
    MISSED_DUE_TO_OBSERVATION = "missed_due_to_observation"
    INCONCLUSIVE = "inconclusive"
    NOT_OBSERVED = "not_observed"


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
        fractions = {
            "observed_fraction": self.observed_fraction,
            "relative_sensitivity": self.relative_sensitivity,
            "event_coverage": self.event_coverage,
        }

        for name, value in fractions.items():
            if value is not None and not 0.0 <= value <= 1.0:
                raise ValueError(
                    "{} must be between 0 and 1.".format(name)
                )

        if self.noise_level is not None and self.noise_level < 0:
            raise ValueError("noise_level cannot be negative.")

        if self.largest_gap_days is not None and self.largest_gap_days < 0:
            raise ValueError("largest_gap_days cannot be negative.")

        if self.cadence_days is not None and self.cadence_days <= 0:
            raise ValueError("cadence_days must be positive.")

        if self.usable_observations is not None:
            if self.usable_observations < 0:
                raise ValueError("usable_observations cannot be negative.")

        if self.total_observations is not None:
            if self.total_observations < 0:
                raise ValueError("total_observations cannot be negative.")

        if (
            self.usable_observations is not None
            and self.total_observations is not None
            and self.usable_observations > self.total_observations
        ):
            raise ValueError(
                "Usable observations cannot exceed total observations."
            )


@dataclass
class SignalEvidence:
    """Evidence supplied by an upstream detection pipeline."""

    candidate_present: Optional[bool] = None

    period_days: Optional[float] = None
    depth_fraction: Optional[float] = None
    duration_hours: Optional[float] = None

    detection_method: Optional[str] = None
    detection_statistic: Optional[float] = None
    detection_statistic_name: Optional[str] = None

    independent_validation: bool = False

    notes: List[str] = field(default_factory=list)

    def validate(self):
        if self.period_days is not None and self.period_days <= 0:
            raise ValueError("period_days must be positive.")

        if self.depth_fraction is not None and self.depth_fraction < 0:
            raise ValueError("depth_fraction cannot be negative.")

        if self.duration_hours is not None and self.duration_hours <= 0:
            raise ValueError("duration_hours must be positive.")


@dataclass
class EvidenceCase:
    """Common input contract for mission-specific data adapters."""

    investigation_id: str
    target_id: str

    mission: str
    instrument: str

    observation: ObservationMetrics
    signal: SignalEvidence

    search_scope: str

    provenance: Dict[str, Any] = field(default_factory=dict)

    method_version: str = "uere-baseline-0.1.0"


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

    alternative_explanations: List[str]

    recommended_next_observation: Dict[str, str]

    limitations: List[str]

    search_scope: str
    provenance: Dict[str, Any]

    method_version: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert the assessment into a JSON-compatible dictionary."""
        return asdict(self)
