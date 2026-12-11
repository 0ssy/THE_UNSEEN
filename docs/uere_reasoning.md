# UERE evidence interpretation and cross-mission comparison

**Prepared by:** THE UNSEEN project team, with implementation notes from the project closeout assistant (draft for scientific-owner review)

## Purpose and boundary

The Universal Evidence Reasoning Engine (UERE) converts a standardized evidence record into an auditable assessment. It reasons about a stated search scope and the supplied observation and pipeline evidence. It does not infer that a candidate is a confirmed astronomical object, and a non-detection is not automatically a physical absence.

The assessment API does not accept ground-truth labels. Ground truth remains a separate evaluation input, loaded only after all evidence records have been assessed. Evidence records containing unexpected top-level fields (including labels) are rejected rather than silently ignored. An independently validated reference detection is a separately supplied observation result, not the hidden benchmark truth, and must retain its own provenance.

## Five outcome values

| Outcome | Operational meaning |
|---|---|
| `signal_detected` | The supplied upstream detection pipeline reported a candidate. This is not independent astrophysical confirmation. |
| `absence_supported_within_scope` | A non-detection is supported only within a named search scope and by a complete, explicitly configured profile that has been reviewed for that mission/instrument and task. This is not proof of universal absence. |
| `missed_due_to_observation` | The current detector reported no candidate, an independent reference pipeline reported and validated a candidate, and one or more known criteria in the current observation profile failed. The interpretation is limited to the current search; provenance and the quality profile must be valid. |
| `inconclusive` | Available evidence, detection output, or calibrated measurement definitions do not support a stronger conclusion. |
| `not_observed` | No usable observations were supplied. This is distinct from poor-quality but usable observations. |

A positive current candidate paired with zero usable observations is internally conflicting evidence; UERE returns `inconclusive`, records the conflict, and recommends checking the source and processing history. A poor-quality non-detection without an independently validated reference remains `inconclusive`; it is not enough to know that a signal might have been missed. An unvalidated reference candidate also remains inconclusive.

## Input contract and validation

An evidence record contains non-empty investigation, target, mission, instrument, and search-scope identifiers; an `observation` object; an optional `signal` object; and optional provenance, method-version, and comparison-group fields. Extra record fields are rejected. This prevents accidental label leakage into assessment inputs.

Numeric values must be finite and scientifically valid for their field: fractions lie in `[0, 1]`, noise and gaps are non-negative, cadence and signal period/duration are positive, counts are non-negative integers, and usable counts cannot exceed total counts. Measurement notes must be strings. Invalid or contradictory count fields are rejected.

`observed_fraction` denotes a fraction of the planned time window actually observed. It is not assumed to equal `usable_observations / total_observations`: cadence-level quality filtering and window coverage are distinct measurements and must not be conflated.

Missing metrics remain explicitly unknown. If a measured metric fails a configured criterion, it is reported as a quality limitation; the missing values are separately marked unknown. Unknown measurements are never converted into successful quality checks.

## Calibration profiles and thresholds

The bundled default thresholds apply to controlled synthetic benchmark cases only. They are not universal astronomical cutoffs. For real data, no quality threshold is applied unless an experiment explicitly supplies a mission-specific or mission-and-instrument-specific profile through `ReasoningConfig.mission_profiles`.

Example (illustrative configuration only; the numerical criteria require scientific validation before use):

```python
from unseen.evidence_engine import ReasoningConfig
from unseen.generalise_evidence import GeneralisedUERE

config = ReasoningConfig(mission_profiles={
    "TESS:SPOC": {
        "profile_id": "replace-with-reviewed-profile-id",
        "min_observed_fraction": 0.80,
        "min_relative_sensitivity": 0.50,
        "max_noise_level": 0.30,
        "min_event_coverage": 0.70,
        "absence_supported_within_scope": False,
    }
})
system = GeneralisedUERE(reasoning_config=config)
```

The values above demonstrate the configuration shape only; they are not validated TESS criteria. A profile that supports absence must set `absence_supported_within_scope` to `true`, define a non-empty `profile_id`, provide all four core thresholds (coverage, sensitivity, noise, and event coverage), and be applied to a non-empty search scope. Profile validation and scientific review are responsibilities of the experiment owner. Profiles are selected by an upper-case mission name (for example `TESS`) or `MISSION:INSTRUMENT` key (for example `TESS:SPOC`).

## Provenance

The assessment preserves the canonical mission and instrument values and nests the original provenance under `provenance.source_provenance`, preventing source metadata from overwriting the canonical identifiers. The assessment also records which profile was used. Each measurement is emitted as a `measured` or `unknown` evidence item, including cadence and largest-gap values. Processing history, product identifiers, units, and adapter information should be retained in the source provenance supplied by the adapter.

## Cross-mission comparison

Records are grouped by `comparison_group_id`. The comparator reports each mission/instrument's outcome, observation quality, limiting factors, search scope, and observation metrics. It surfaces observed coverage, relative sensitivity, noise, event coverage, cadence, and largest gaps so disagreements can be investigated in context.

Raw values are shown for diagnosis, but numeric ranges are computed only when all values are present and adapters explicitly declare a matching, non-empty `metric_semantics` identifier for that metric. The comparator marks search scopes compatible only when the scope labels match and all records declare the same non-empty `scope_definition_id`. Even under compatible scopes, instruments are not assumed interchangeable and agreement does not establish physical truth.

Adapters should use the same semantic identifier only when the measurement definitions genuinely match, including units, normalization, and calculation method. Mission-specific values such as sensitivity or noise must not be differenced merely because they have the same JSON field name.

## Known limitations and next validation work

The current metric set is a common evidence container, not proof that every field is meaningful for every mission. Real mission profiles have not been scientifically established in this phase. The profile thresholds do not estimate signal-detection completeness or false-alarm probability by themselves. Candidate validation remains upstream and mission-specific. Gaia, Kepler, and TESS need mission adapters whose measurements and search scopes match the task before any scientific head-to-head evaluation is attempted.

Phase-one regression tests cover all five outcomes, profile opt-in, missing-versus-poor quality, malformed inputs, contradictory evidence, ground-truth rejection, provenance preservation, and cross-mission metric comparability. They do not constitute independent scientific validation.
