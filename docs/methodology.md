# THE UNSEEN methodology

## Research question

THE UNSEEN asks whether an evidence-reasoning system can distinguish a reported signal from a scoped non-detection, an observation-limited miss, insufficient evidence, and no usable observation. The focus is the relationship between an upstream search result and the conditions under which the search was made.

The project does not claim that UERE discovers planets or confirms candidate objects. A detection outcome represents an upstream pipeline report. An absence outcome is permitted only within a named search scope and under an explicitly configured profile. A missing measurement is not evidence that its criterion passed.

## Evidence reasoning

Mission-specific processing is performed before UERE. Adapters provide target and instrument identity, observation measurements, optional detector outputs, a search-scope description, method version, and provenance. The evidence interface validates field names and numeric ranges. Unexpected fields are rejected so hidden benchmark truth cannot be silently passed as ordinary evidence.

Observation quality and signal evidence remain separate. Quality describes measured coverage, sensitivity, noise, event sampling, cadence, gaps, and usable counts. Signal evidence describes an upstream candidate or an independent reference result. UERE can report `missed_due_to_observation` only when a primary search reports no candidate, a separately documented reference candidate is validated, and a known criterion fails under the configured profile. A weak observation without such a reference result remains inconclusive.

Real-mission thresholds are not inferred from synthetic defaults. A profile must identify the mission or mission/instrument, provide the needed criteria, and state whether it authorizes an absence conclusion. The current project has no scientifically calibrated real-mission profile.

## Cross-mission comparisons

A comparison group is diagnostic metadata, not proof of comparability. The comparator requires a shared declared search scope and explicit common target identity. Metric values are differenced only when the measurements are known and their declared semantics match. A TESS or Kepler transit-search result cannot be assumed equivalent to a Gaia sparse epoch-photometry record.

The current Kepler-10 comparison uses one selected Kepler Q1 product and one TESS Sector 14 product. It describes usable-cadence coverage, cadence, and gaps under a declared descriptive archive scope. It does not encode a detector result, compare transit sensitivity, or measure mission performance. The Gaia archive availability query returned a maintenance page; Gaia epoch-photometry availability remains unresolved for this target.

## IB1 synthetic evaluation

IB1.0 uses a separate event/noise generator and a label oracle that does not call UERE. Public evidence and hidden labels are stored separately. Scenario families are assigned to train, validation, and test before sample generation. The final two families are held out from model fitting. A manifest stores the seed, generator and runtime versions, family split, label counts, quality rule, and file hashes.

UERE is assessed on the frozen test evidence before labels are joined. Baseline predictions follow the same split. The Random Forest fits only the training records; validation is not used to choose its fixed hyperparameters. Test labels are joined after predictions are generated. The majority baseline uses the most common training label. The rule baseline uses fixed synthetic quality thresholds and primary candidate output; it does not inspect reference-detector evidence.

IB1 deliberately simplifies astronomy. Its signal statistic is scalar, the noise process is not validated for real light curves, false-alarm behavior is a design choice, and the independent reference process is simplified. `signal_detected` is defined by the primary simulated candidate output. Results therefore describe this controlled simulator and do not establish real-mission accuracy.

## Follow-up evaluation

The legacy next-observation heuristic was scored on public evidence in the two held-out IB1 families. A primary recommendation was counted as matching when that dimension failed the fixed IB1 quality rule. This tests agreement between two sets of quality thresholds; it does not test physical detection recovery.

The budget sweep raises a selected quality metric to a fixed value and assumes at least one usable sample. It does not generate a follow-up light curve, rerun a detector, or update a signal posterior. Its action units are not observing hours or financial cost. Information gain and stopping decisions for cases unresolved by further observation cannot be estimated from IB1.

## Real-data processing

The real-data adapter experiments retain archive product identifiers, target cross-matches, product URIs, query filters, source hashes, processing versions, and quality-filter rules. Kepler and TESS records use finite timestamps, finite positive flux, and a zero quality flag. Their noise and sensitivity definitions differ and remain non-comparable where semantics or calibration are absent.

The existing five-sector TESS pilot uses PDCSAP-derived relative flux and strict `QUALITY == 0` filtering. It includes a blind periodic search and injection/recovery experiments, but known-candidate diagnostics are not independent validation. The current Kepler-10 archive pair is a separate descriptive exercise. Neither is a multi-target estimate of astronomical detector performance.

## Results and interpretation

Metrics, per-class errors, probability estimates, calibration bins, and abstention summaries are saved beside their dataset version and input hashes. UERE's current output is categorical, so its probability calibration metrics are undefined. Random Forest probability metrics are computed only for the IB1 synthetic test split. Every result must retain its simulator or archive scope and must not be described as agency endorsement or a new astronomical discovery.

The closeout tracker lists the parts still open, including observation-condition robustness analysis, scientifically validated real-data evaluation, full clean-release preparation, manuscript, and independent review.