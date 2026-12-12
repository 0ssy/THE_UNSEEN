# THE UNSEEN data dictionary

This document describes the data formats currently implemented in the project. Null means that a measurement is unknown or not supplied. It does not mean zero, poor quality, or evidence of absence.

## Shared UERE evidence record

Adapters serialize one JSON object per investigation. The accepted top-level keys are listed below. Required values are non-empty strings unless another type is shown.

| Field | Required | Meaning |
|---|---:|---|
| `investigation_id` | Yes | Unique identifier for this assessment case. |
| `target_id` | Yes | Mission-native or canonical target identifier. Cross-mission identity needs an explicit cross-match in provenance. |
| `mission` | Yes | Registered mission name: `TESS`, `KEPLER`, `GAIA`, or `SYNTHETIC`. |
| `instrument` | Yes | Instrument, archive product family, or simulator configuration. |
| `observation` | Yes | Object of observation measurements below. |
| `signal` | No | Null or object of upstream detector and reference-detector evidence below. |
| `search_scope` | Yes | Human-readable definition of the search or descriptive observation scope. |
| `provenance` | No | Object containing source, processing, product, calibration, and metric-definition metadata. The engine preserves this object; nested keys vary by adapter. |
| `method_version` | No | Non-empty adapter or analysis method version. |
| `comparison_group_id` | No | Identifier that groups cases for diagnostic comparison. It does not establish scientific compatibility. |

Unrecognized top-level fields are rejected. In particular, truth, outcome labels, benchmark family, and partition membership do not belong in evidence records.

### Observation fields

`observation` accepts the following keys. Numeric bounds are validated by the common evidence model.

| Field | Type and range | Meaning |
|---|---|---|
| `observed_fraction` | Number in `[0,1]` or null | Fraction of a declared planned time window observed. It is not the usable-cadence fraction unless the adapter's declared method makes those identical. |
| `relative_sensitivity` | Number in `[0,1]` or null | Calibrated relative sensitivity for the stated target, measurement, and scope. Mission sensitivity is unknown unless calibrated. |
| `noise_level` | Non-negative number or null | Adapter-defined noise or variability measure. Units and semantics must be described in provenance; equal field names do not make unlike measures comparable. |
| `event_coverage` | Number in `[0,1]` or null | Fraction of predicted signal-event windows sampled for a specified ephemeris and search. |
| `largest_gap_days` | Non-negative number or null | Largest interval between retained samples, in days. |
| `cadence_days` | Positive number or null | Declared cadence or median sample spacing, in days. |
| `usable_observations` | Non-negative integer or null | Count of samples retained by the stated processing/quality filter. |
| `total_observations` | Non-negative integer or null | Count of samples considered before the stated filter. |
| `measurement_notes` | List of strings | Details about calculations, missing inputs, caveats, or filtering. |

Usable count cannot exceed total count. Fraction values are constrained to `[0,1]`. Missing measurements remain null and are not silently treated as passing an adequacy rule.

### Signal fields

`signal` accepts the following keys. It describes detector outputs, not hidden physical truth.

| Field | Type | Meaning |
|---|---|---|
| `candidate_present` | Boolean or null | Whether the declared primary search pipeline reported a candidate. A positive candidate is not an astrophysical confirmation. |
| `independent_reference_candidate_present` | Boolean or null | Whether a separately documented reference pipeline reported a candidate. |
| `independent_reference_validated` | Boolean or null | Whether that reference candidate passed its own stated validation. |
| `independent_reference_method` | String or null | Method used by the reference pipeline. |
| `independent_reference_statistic` | Finite number or null | Reference statistic in the method's stated units. |
| `period_days` | Positive number or null | Candidate period in days, when measured and in scope. |
| `depth_fraction` | Non-negative number or null | Candidate fractional depth; method and normalization belong in provenance. |
| `duration_hours` | Positive number or null | Candidate duration in hours. |
| `detection_method` | String or null | Upstream detector or search method. |
| `detection_statistic` | Finite number or null | Primary detector statistic; units and interpretation should be stated. |
| `detection_statistic_name` | String or null | Name of the statistic. |
| `independent_validation` | Boolean | Adapter-supplied independent-validation flag. It defaults to false and must not be inferred from candidate status. |
| `notes` | List of strings | Detector-specific qualifications. |

### Assessment output

A UERE assessment includes these top-level fields from `EvidenceAssessment`:

| Field | Meaning |
|---|---|
| `investigation_id`, `target_id` | Identifiers copied from the evidence record. |
| `signal_status` | One of the five outcomes listed below. |
| `observation_quality` | Quality status derived from the supplied measurements and configured profile. |
| `absence_conclusion` | Whether the evidence supports a scope-limited absence conclusion. |
| `confidence` | Categorical assessment confidence; this is not a calibrated probability. |
| `limiting_factors` | List of factors that restrict interpretation. |
| `evidence_items` | List of measured, unknown, or note records that support the assessment. |
| `alternative_explanations` | List of unresolved explanations and possible tests. |
| `recommended_next_observation` | Heuristic next-step description. It is not a validated observing schedule. |
| `limitations` | List of limits on the result. |
| `search_scope` | Scope copied from the evidence input. |
| `provenance` | Source provenance and processing information retained with the assessment. |
| `method_version` | Assessment method version. |

The `confidence` field is categorical. The current UERE result schema does not emit numerical per-class probabilities, so Brier score, ROC-AUC, probability calibration curves, and probability-threshold abstention curves are not defined for UERE outputs.

Every engine assessment is validated before it is returned or serialized. Validation checks the controlled outcome vocabulary, categorical quality/confidence values, required explanation structure, JSON-safe provenance, and cross-field consistency. For example, `missed_due_to_observation` requires a primary non-detection, a validated independent reference candidate, and inadequate quality under a configured profile. `absence_supported_within_scope` requires a complete, explicitly identified profile and adequate quality. A provenance object containing non-finite numbers, paths, sets, or other non-JSON values is rejected rather than failing later during serialization.

## Canonical UERE outcomes

| Outcome | Definition |
|---|---|
| `signal_detected` | The supplied primary detection pipeline reported a candidate within its stated scope. This does not confirm an astronomical object. |
| `absence_supported_within_scope` | A non-detection passes a complete, explicitly configured, mission/task-appropriate quality profile that permits scoped absence support. It is bounded by the search scope and profile. |
| `missed_due_to_observation` | The primary pipeline reported no candidate, a separate reference pipeline reported and validated a candidate, and one or more known observation criteria failed under the configured profile. |
| `inconclusive` | Available evidence, measurements, validation, or calibration does not justify a stronger result. |
| `not_observed` | No usable observations were supplied. This is distinct from an observation with usable but inadequate data. |

IB1's label oracle provides exact synthetic definitions and may differ from real scientific interpretation; see [`docs/benchmark.md`](docs/benchmark.md).

## Legacy synthetic V3 files

The legacy generator writes `data/processed/scenarios.jsonl` and `data/processed/labels.jsonl`. These use a separate schema from UERE evidence and from IB1.

| Public `scenarios.jsonl` field | Meaning |
|---|---|
| `scenario_id` | Synthetic case identifier, formatted `UNSEEN-######`. |
| `domain` | Generator's domain string. |
| `observed_fraction` | Simulated planned-window fraction observed. |
| `relative_sensitivity` | Simulated relative sensitivity. |
| `noise_level` | Simulated noise magnitude. |
| `event_coverage` | Simulated fraction of event window covered. |
| `snr_proxy` | Simplified simulated detector statistic; not a physical instrument SNR. |
| `observation_note` | Generator note. |

| Hidden `labels.jsonl` field | Meaning |
|---|---|
| `scenario_id` | Join key to the public case. |
| `object_present` | Simulated physical-presence state. |
| `signal_strength` | Simulated signal strength. |
| `adequate_observation` | Generator's simplified observation-quality result. |
| `label` | Generator outcome: `signal_detected`, `missed_due_to_observation`, `absence_supported_within_assumptions`, or `inconclusive`. |

The legacy V3 outcome `absence_supported_within_assumptions` is not the canonical UERE outcome identifier. Keep its truth file separate from agent inputs.

## Independent benchmark IB1.0

The frozen IB1 build is in `data/benchmark/independent_v1/`. Its manifest records generation seed, family splits, label counts, quality rule, generator/runtime metadata, and SHA-256 hashes.

### Public `observations.json`

The file contains dataset metadata (`dataset`, `dataset_version`) and an `observations` list. Each row follows the shared UERE evidence record schema. The mission is `SYNTHETIC`, and provenance identifies the IB1 version, simulator model, processing history, and metric semantics. Public rows contain detector outcomes as simulated measurement evidence, but exclude hidden physical state, outcome labels, family, quality-mode assignment, and partition.

### Hidden `labels.json`

`labels` maps each `investigation_id` to one of the five outcome identifiers. `truth` maps the same identifier to an audit record.

| Hidden truth field | Meaning |
|---|---|
| `investigation_id` | Join key to public evidence. |
| `split` | `train`, `validation`, or `test`; assigned by scenario family. |
| `scenario_family` | Hidden generator family used for group-held-out partitions. |
| `physical_signal_present` | Hidden simulated underlying signal state. |
| `physical_signal_depth_fraction`, `physical_period_days` | Hidden simulated signal parameters. |
| `observation_quality_adequate_under_ib1_rule` | Whether the case meets the separate IB1 observation-quality rule. |
| `detector_candidate_reported` | Primary detector result, retained for audit. |
| `measured_statistic_proxy` | Primary simulated detector statistic, retained for audit. |
| `independent_reference_candidate_reported` | Separate reference detector candidate result. |
| `independent_reference_validated` | Separate reference validation outcome. |
| `independent_reference_validation_statistic`, `independent_reference_statistic` | Hidden reference-detector statistics. |
| `label` | Synthetic outcome assigned by the generator's oracle. |
| `label_basis` | Generator's reason for the label. |
| `quality_mode_for_audit` | Hidden quality regime used by the generator. |
| `generation_seed` | Benchmark generation seed. |

The label key is the investigation ID; the five label values mean:

| IB1 label | Exact oracle meaning |
|---|---|
| `signal_detected` | The primary detector reported a candidate. |
| `absence_supported_within_scope` | The simulated signal is absent, the primary detector reported no candidate, the independent reference detector reported no candidate, and the primary observation meets the IB1 quality rule. |
| `missed_due_to_observation` | The primary detector reported no candidate; an independent reference candidate was validated; the simulated signal is present; and the primary observation fails the IB1 quality rule. |
| `not_observed` | The case has zero usable primary observations. |
| `inconclusive` | All other cases, including unsupported reference disagreements and non-detections without adequate absence evidence. |

The IB1 quality rule is observed fraction at least 0.60, relative sensitivity at least 0.50, normalized noise at most 0.30, event coverage at least 0.50, and at least one usable observation. These are simulator oracle constants, not mission thresholds.

### `partitions.json` and `manifest.json`

`partitions.json` contains `dataset_version` and a `partitions` mapping from split name to investigation-ID lists. It does not expose the family of each individual case. The `manifest.json` records file names and hashes, generation settings, scenario families by partition, label counts, leakage assertions, and simulator limitations. Treat the manifest as a build record; regenerate all files together rather than editing them manually.

The exact IB1 construction, oracle, hashes, and held-out metrics are described in [`docs/benchmark.md`](docs/benchmark.md).