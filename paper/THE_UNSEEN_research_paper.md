# THE UNSEEN: Evidence-aware interpretation of astronomical search outcomes under observation constraints

**Manuscript status:** Working draft  
**Scientific author(s) and affiliation(s):** To be supplied and approved by the project owner before submission

## Abstract

Astronomical search pipelines report candidate signals and non-detections from observations with finite coverage, sensitivity, noise, cadence, and gaps. A non-detection alone does not establish that a signal is absent, because the observing conditions may not have allowed the search to reveal it. We present THE UNSEEN, a research software prototype centered on the Unified Evidence Reasoning Engine (UERE), which maps standardized observation and detector evidence to one of five categorical outcomes: `signal_detected`, `absence_supported_within_scope`, `missed_due_to_observation`, `inconclusive`, or `not_observed`. UERE keeps observation-quality measurements separate from upstream detector outputs and requires an explicit, scoped profile before supporting absence.

We evaluate UERE on IB1.0, a controlled synthetic benchmark containing 1,750 cases in seven scenario families. The 500-case test partition holds out two complete families. UERE achieved 0.934 accuracy, 0.925 balanced accuracy, and 0.930 macro F1 on that simulator-defined test set. Majority-class, fixed primary-evidence rule, and training-only Random Forest baselines achieved accuracies of 0.376, 0.794, and 0.870, respectively. UERE returned `inconclusive` for 201 cases, giving 0.598 coverage and 0.967 selective accuracy among covered cases. These are measurements of agreement with IB1’s synthetic label oracle, not estimates of performance on astronomical observations. A separate 1,000-case IB1-OOD1 stress experiment changed the observation-condition and detector-noise generation process. It achieved 0.996 accuracy but 0.799 balanced accuracy and 0.798 macro F1; the frozen profile made no false-absence predictions but identified neither of the two scoped-absence cases. The small absence support and stricter frozen profile relative to the label oracle make the aggregate accuracy misleading. A separate follow-up evaluation measured agreement with the benchmark’s quality rule; it did not model new observations or information gain.

The real-data work comprises an existing five-sector TESS pilot and a descriptive, same-target comparison of one Kepler Q1 and one TESS Sector 14 archive product for Kepler-10. The pair was assessed as `inconclusive` by UERE and contains no common transit search. THE UNSEEN therefore demonstrates a software architecture and a controlled simulator evaluation, while mission-level detection performance, calibrated real-mission profiles, and independent scientific validation remain open.

## Introduction

Transit surveys search photometric time series for periodic flux decreases. Their pipelines identify transit-like signals and pass detections through further validation and disposition steps. A threshold crossing is evidence of a signal in a time series; by itself it does not identify the physical cause. Kepler’s final transit-search analysis states that its detection threshold cannot distinguish among competing explanations, and the mission’s validation products use additional diagnostic tests for that purpose [1] [2]. TESS similarly separates pipeline detection from subsequent Science Office review and target-of-interest disposition [3] [4].

A non-detection also depends on the observation. A signal can be difficult to detect when the observing window misses relevant events, the noise is high, the sensitivity is insufficient, or the observations are sparse. Kepler injection-and-recovery studies measure pipeline detection efficiency under specified conditions and show that window functions and correlated noise affect recovery [5]. TESS completeness work likewise defines a particular target sample and a particular recovery or detection-probability method [6] [7]. These studies motivate explicit attention to observation conditions, but they do not supply universal thresholds for interpreting every target or mission.

THE UNSEEN addresses the interpretation layer between a search result and a scientific statement about what the search supports. Its software interface combines an observation record with optional detector evidence and a declared search scope. UERE then returns a categorical assessment while retaining unknown measurements as unknown. It is not a transit detector, a planet-confirmation system, or a mission-calibrated completeness estimator. This paper describes the current implementation, its synthetic benchmark, the limited archive demonstrations, and the results and gaps supported by the saved project records.

## Research problem

The research problem is whether a standardized reasoning layer can distinguish what an upstream search reported from what its observations were capable of supporting. The intended unit is an evidence record for a target, a mission or instrument, a stated search scope, and a documented method. Such a record may contain coverage, sensitivity, noise, event sampling, cadence, gaps, usable observations, candidate outputs, and provenance.

The system uses five outcomes. `signal_detected` means the supplied upstream search reported a candidate. `absence_supported_within_scope` means the configured profile permits a scoped absence conclusion and the supplied evidence meets its requirements. `missed_due_to_observation` requires a non-detection, an independently validated reference signal, and a failed observation-quality condition under the configured profile. `inconclusive` means the evidence does not support a more specific outcome. `not_observed` means there are no usable observations for the case. An absence outcome is limited to the search scope recorded in the evidence; it is not a claim of universal physical absence.

A blank or unavailable quality field remains unknown. It does not count as evidence that the associated quality criterion passed. Mission-specific thresholds must be explicitly configured. Synthetic benchmark thresholds are not used as real-mission calibration.

## Related work

Kepler and TESS transit-search pipelines identify thresholded transit-like events for later examination. Kepler’s DR25 transit-search pipeline used a multiple-event statistic threshold and consistency vetoes; its data-validation stage supplied diagnostics such as odd/even depth comparisons, centroid tests, difference imaging, and bootstrap assessment [1] [2]. TESS SPOC likewise passes threshold-crossing events to later validation and review [3] [4]. These pipeline stages distinguish signal detection from the subsequent evaluation of false alarms and astrophysical false positives. THE UNSEEN takes detector outputs as evidence inputs and does not replace those detection or validation procedures.

Transit completeness research estimates recovery under a stated observing configuration and analysis method. Kepler DR25 injection studies measured pipeline detection efficiency and reported dependencies on stellar properties, correlated noise, and observing windows [5]. TESS studies use sample-specific methods: one study injected signals into detrended light curves for an early-type M-dwarf survey, while TIaRA estimated detection probabilities using target timestamps and noise in selected SPOC light curves [6] [7]. These results illustrate why a completeness estimate must be tied to its sample, signal domain, and method. THE UNSEEN’s current IB1 generator is not such an astronomical completeness model.

Mission data products also differ in flux processing, passband, cadence, and sampling. Kepler and TESS provide aperture-photometry products with distinct raw and corrected series, while Gaia DR3 time series follow a sky-position-dependent scanning law and are available for selected source groups [8] [9] [10] [11]. These differences make mission identity and measurement semantics relevant to comparison. A common field name does not establish that measurements or search outcomes are equivalent.

Selective prediction provides a related way to describe a system that withholds a prediction. In that literature, coverage measures the fraction of inputs accepted for prediction, while selective risk measures error among accepted cases [12] [13]. THE UNSEEN reports `inconclusive` as a categorical evidence outcome. For the benchmark’s selective-accuracy calculation, that outcome is counted as abstention. This is an evaluation convention, not a claim that UERE produces calibrated probabilities or implements a learned selective classifier.

Reproducible computational work depends on recording inputs, procedures, software versions, and parameters [14]. FAIR principles also address algorithms, tools, and workflows, not only data [15]. The IVOA Provenance Data Model provides an astronomy-specific structure for describing provenance [16]. These sources motivate traceable records, but the presence of project documentation does not establish formal FAIR compliance or implementation of an IVOA standard [17].

## Research questions

This study addresses three bounded questions:

1. On the controlled IB1 simulator, how closely does UERE’s categorical assessment agree with a separately stored outcome label on scenario families excluded from the training partition?
2. How do UERE’s scores compare with a training-partition majority predictor, a fixed primary-evidence rule, and a Random Forest trained on the same synthetic training cases?
3. What do the current follow-up evaluator and real-archive adapters establish, and what scientific quantities remain unmeasured?

These questions do not test performance across the astronomical population, mission-specific detection sensitivity, or the validity of any candidate as a confirmed physical object.

## Methodology

### Evidence and reasoning model

Mission-specific processing occurs before UERE. An adapter converts product- or pipeline-specific inputs into a shared evidence record containing target identity, mission and instrument labels, observation metrics, optional signal evidence, search scope, method version, and provenance. The core models define separate structures for observation metrics and signal evidence. The interface validates fields and numeric ranges and rejects unexpected evidence fields. UERE applies the record under an explicit profile and retains unknown measurements as unknown [project architecture](../docs/architecture.md) [methodology](../docs/methodology.md).

Observation quality and detector output are interpreted separately. A weak observation without a validated reference signal remains inconclusive. A missed-signal outcome requires both reference evidence and an observation-quality deficiency. An absence conclusion requires an explicit profile that authorizes it. No scientifically calibrated real-mission profile is currently included [methodology](../docs/methodology.md).

The cross-mission comparator requires a shared declared scope and a common target identity before a group is comparison-eligible. It computes metric ranges only where the values and their declared semantics are compatible. These software gates do not independently prove that two scientific searches are comparable; the shared scope remains a researcher declaration that requires domain justification [mission adapter documentation](../docs/mission_adapters.md).

### Benchmark construction

IB1.0 is generated independently of the legacy V3 simulator. The frozen build uses seed `20261205`, 250 cases in each of seven scenario families, and 1,750 cases in total. It stores public evidence, hidden labels and simulator truth, partition indices, and a SHA-256 manifest in separate files. Scenario families are assigned to partitions before case generation. Training contains 750 cases from three families; validation contains 500 cases from two families; the held-out test contains 500 cases from two other families. Family names and hidden truth are excluded from the public evidence [benchmark documentation](../docs/benchmark.md).

The simulator varies observation coverage, relative sensitivity, normalized noise, event coverage, gaps, cadence, sample counts, period, duration, and signal depth. A primary detector generates a candidate output with measurement noise and a false-alarm component. A separately simulated reference detector can produce a candidate, and another statistic determines whether that result is independently validated. These detector and observation fields are public simulator evidence. The physical signal state, scenario family, quality-mode assignment, and oracle outcome are stored in the hidden label file.

The IB1 outcome oracle is separate from UERE. It defines `signal_detected` directly from the primary detector’s candidate flag. `not_observed` requires zero usable observations. `missed_due_to_observation` requires a non-detection, a validated reference signal, a present simulated signal, and failure of the benchmark quality rule. `absence_supported_within_scope` requires a physically absent signal, no candidate from either detector, and adequate primary observations. Remaining cases are `inconclusive`. The benchmark quality rule requires observed fraction at least 0.60, relative sensitivity at least 0.50, normalized noise no greater than 0.30, event coverage at least 0.50, and one or more usable observations. These are simulator rules, not mission thresholds [benchmark documentation](../docs/benchmark.md).

The evaluator validates public records and their hashes, assesses UERE before loading hidden labels, then joins the labels for scoring. The saved test report records that ground truth was not passed to the engine, that hidden fields were absent, that evidence schema and fingerprints were validated, and that the test families were disjoint from training and validation [held-out UERE results](../results/independent_benchmark/ib1_test_evaluation.json).

### Baselines and follow-up evaluation

Three baselines were scored on the same 500 held-out cases. The majority predictor selects the most common training label. The transparent rule uses the primary candidate, usable-observation status, and fixed synthetic quality thresholds; it does not inspect reference-detector evidence and therefore cannot predict `missed_due_to_observation`. The Random Forest uses public observation and detector fields, median imputation with missingness indicators, and fixed hyperparameters. It is trained only on the 750 training records; training labels are targets, not model inputs. The validation partition is not used to select its hyperparameters, and test labels are joined after predictions are generated [baseline results](../results/independent_benchmark/ib1_baseline_evaluation.json).

The follow-up evaluator applies an existing recommendation heuristic to public test evidence before opening labels. A primary recommendation is counted as a hit when the recommended dimension fails the fixed IB1 quality rule. A deterministic budget sweep raises selected quality metrics to specified values and assumes at least one usable sample remains. It does not simulate new photometry, detector outputs, posterior updates, or information gain [follow-up evaluation](../docs/follow_up_evaluation.md).

### Real-data adapters

The real-data work has two distinct components. The existing TESS pilot processes five sectors for TIC 25155310 and includes a blind periodic transit-like search, candidate diagnostics, and injection/recovery experiments. The adapter emits a standardized evidence record; UERE labels the supplied upstream pipeline candidate as `signal_detected` and the observation quality as partially assessed. The candidate diagnostics are not independent validation, and the record does not establish the physical nature of the candidate [mission adapter documentation](../docs/mission_adapters.md).

A second exercise retrieves one Kepler Q1 long-cadence product and one TESS Sector 14 120-second SPOC product for the catalog-crossmatched Kepler-10 target. The products were downloaded from recorded MAST URIs and their SHA-256 values were checked. Adapters selected 1,432 of 1,639 Kepler cadences and 17,722 of 19,337 TESS cadences under finite-time, finite-positive-flux, and quality-zero filters. The paired records contain no detector result and describe archive-product coverage and cadence only. UERE assessed both as `inconclusive` with partially assessed observation quality. Product coverage estimates were 0.8742 for Kepler Q1 and 0.9167 for TESS Sector 14; these values are descriptive estimates for the selected products, not detector sensitivity or mission performance [mission adapter documentation](../docs/mission_adapters.md) [source and retrieval log](../docs/real_data_source_log.md).

The Gaia DR3 adapter has fixture tests for epoch-photometry CSV files, but no real Gaia epoch-photometry product was retrieved for this comparison. Gaia’s sparse, scan-dependent sampling is not treated as interchangeable with the Kepler or TESS transit light curves [10] [11].

## THE UNSEEN architecture

The processing path is: mission- or benchmark-specific input, adapter, standardized `EvidenceCase`, schema and mission validation, UERE assessment under an explicit profile, and optional compatible-scope comparison. The evidence model carries observation measurements separately from signal evidence. Provenance fields record source identifiers and processing details. The comparator gates cross-mission comparisons on declared scope, target identity, and metric semantics [architecture documentation](../docs/architecture.md).

The implementation includes adapters for the existing TESS pilot, TESS SPOC FITS light curves, Kepler FITS products, and Gaia DR3 epoch-photometry exports. Their inputs and limitations differ. The presence of adapters means the records can be standardized for the software interface; it does not mean the underlying measurement methods or search results are scientifically equivalent [mission adapter documentation](../docs/mission_adapters.md).

## Experimental design and evaluation metrics

The primary quantitative experiment is the frozen IB1.0 test partition. It contains 500 cases from `instrument_state_shift` and `multi_window_alias`, families absent from training and validation. UERE, all baselines, and the follow-up evaluator use this same held-out split. The benchmark generator, test evidence, hidden labels, and partition files are hashed and recorded with the outputs [benchmark documentation](../docs/benchmark.md).

Classification is summarized with accuracy, balanced accuracy, macro F1, per-class precision/recall/F1, and confusion counts. The Random Forest also emits class probabilities, so its evaluation includes multiclass Brier score, macro one-vs-rest ROC AUC, log loss, top-label calibration error, and coverage and selective accuracy at probability thresholds. UERE returns categorical outcomes rather than numerical class probabilities; its Brier score, ROC AUC, and probability calibration are therefore undefined. For abstention analysis, `inconclusive` is counted as abstention, with coverage defined as the fraction assigned one of the other outcomes and selective accuracy as exact-label accuracy among those covered cases.

The follow-up experiment reports recommendation agreement with the IB1 quality rule and the fraction of initially inadequate cases whose deficiencies are removed under the deterministic response assumption. It does not measure information gain, observing cost, or detector recovery. The current outputs do not include a performance breakdown across quality strata or a statistical uncertainty interval; the benchmark and closeout documentation identify condition-stratified analysis and broader failure analysis as open work [closeout status](../docs/closeout_status.md).

## Results

### Held-out synthetic benchmark

On the 500-case IB1 test set, UERE achieved accuracy 0.934, balanced accuracy 0.9246, and macro F1 0.9304. The majority predictor achieved accuracy 0.376, the fixed rule 0.794, and the Random Forest 0.870. Their balanced accuracies were 0.200, 0.7214, and 0.8465, respectively. These scores measure agreement with the IB1 oracle on its two held-out simulated families [UERE test results](../results/independent_benchmark/ib1_test_evaluation.json) [baseline results](../results/independent_benchmark/ib1_baseline_evaluation.json).

UERE’s per-class F1 scores were 1.000 for `signal_detected`, 0.793 for `absence_supported_within_scope`, 0.944 for `missed_due_to_observation`, 0.915 for `inconclusive`, and 1.000 for `not_observed`. The test supports were 155, 71, 67, 188, and 19 cases in the same order. The `signal_detected` score follows directly from the simulator’s definition of that label as the primary detector candidate flag, so it is not an independent test of astrophysical detection.

The UERE confusion counts show that 48 of 71 oracle absence cases were labeled as scoped absence, while 23 were labeled inconclusive. Of the 188 oracle inconclusive cases, 178 remained inconclusive, 8 were labeled `missed_due_to_observation`, and 2 were labeled `absence_supported_within_scope`. All 67 oracle missed-signal cases, all 155 signal-detected cases, and all 19 not-observed cases received their corresponding UERE labels. The two false-absence cases are predictions of scoped absence where the oracle label was different.

UERE returned `inconclusive` on 201 cases and assigned one of the other four outcomes to 299. This gives 0.402 abstention rate, 0.598 coverage, and 0.9666 selective accuracy among covered cases. The fixed rule abstained on 265 cases and had 0.9447 selective accuracy at 0.470 coverage. The Random Forest’s `inconclusive` class was counted as abstention for this comparison; it abstained on 219 cases and had 0.9395 selective accuracy at 0.562 coverage. These figures are categorical class abstention summaries, not calibrated confidence curves.

The Random Forest’s multiclass Brier score was 0.1793, macro one-vs-rest ROC AUC was 0.9876, and log loss was 0.2779. Its top-label expected calibration error was 0.0595 using ten equal-width bins. At maximum predicted probability thresholds of 0.8 and 0.9, coverage was 0.772 and 0.522, with selective accuracy 0.9637 and 0.9962, respectively. These probability measurements apply only to the single IB1 test split and do not establish calibrated confidence for real astronomical observations.

### Observation-condition and multi-seed analysis

For the frozen 500-case test split, a paired case bootstrap with 2,000 resamples gave 95% percentile intervals of 0.910–0.954 for accuracy and 0.9061–0.9518 for macro F1. These intervals describe resampling variation within this test set only.

Post-hoc rank-quartile analysis across six observation metrics found accuracy decreasing from 0.984 to 0.872 across increasing normalized-noise quartiles. The other observation dimensions showed non-monotonic patterns. The quartiles each contained 125 cases and are slices of the same test partition; they do not establish causal effects. The 33 errors comprised 23 oracle-absence cases predicted as inconclusive, eight oracle-inconclusive cases predicted as missed, and two oracle-inconclusive cases predicted as scoped absence.

A five-seed sensitivity experiment generated five new IB1 datasets within the same seven scenario families, with 500 test cases per seed. Mean accuracy was 0.9124 (population SD 0.0148) for UERE, 0.8568 (0.0143) for Random Forest, 0.7908 (0.0215) for the fixed rule, and 0.3920 (0.0147) for the majority baseline. UERE also had the highest mean balanced accuracy (0.9153) and macro F1 (0.9164). These new samples vary random cases within the existing family definitions; they do not constitute validation on new scenario families, new physical models, or astronomical data [aggregate analysis](../results/independent_benchmark/ib1_analysis_summary.json).

### Out-of-generator observation-shift stress test

A separately versioned IB1-OOD1 dataset contained 1,000 cases across four altered synthetic regimes: clustered event-window sampling, noise-dependent detector scatter, sensitivity rolloff, and extended-gap aliasing. The frozen UERE profile achieved 0.996 accuracy, 0.7993 balanced accuracy, and 0.7983 macro F1. Its abstention rate was 0.538, coverage 0.462, and selective accuracy 0.9957. It made no false-absence predictions, but it also returned no `absence_supported_within_scope` predictions and therefore had 0/2 recall for that class.

The OOD label oracle used thresholds of 0.60 observed fraction, 0.50 relative sensitivity, 0.30 maximum noise, and 0.50 event coverage. The frozen UERE profile used stricter limits of 0.65, 0.55, 0.25, and 0.55. This mismatch is a deliberate profile-transfer stress and contributes to the absence-label disagreement. Only two cases carried that label, so its recall is highly unstable. Overall accuracy is dominated by the label distribution and must not be interpreted alone. The full confusion matrix and class supports are saved in the [OOD1 result summary](../results/independent_benchmark/ib1_ood_stress_summary.json).

The experiment changes synthetic observation and noise distributions but still uses a scalar event statistic and simulated independent reference. It is not real-astronomy or mission generalisation [OOD1 protocol and limitations](../docs/ib1_ood_stress.md).

### Follow-up quality-rule evaluation

Of the 500 held-out cases, 347 failed at least one IB1 quality condition and 153 met all conditions. The recommender’s primary dimension matched a deficient dimension in 347 of 347 initially inadequate cases. It also proposed a quality action for 51 of the 153 cases that already met the IB1 rule. This evaluation measures agreement between a recommendation heuristic and a fixed quality rule, not whether follow-up improves a physical detection [follow-up results](../results/independent_benchmark/ib1_follow_up_evaluation.json).

At budgets of one, two, and three actions, the deterministic response model resolved 328 of 347, 340 of 347, and 347 of 347 initially inadequate cases. The recommender, random deficient-dimension, and largest-quality-gap strategies had identical results under that response model. Resolving all 347 cases used 373 simulated action units. The action units have no mapping to telescope time, money, or a real observing schedule. Information gain was not estimable.

### Real-data adapter demonstrations

The Kepler-10 archive pair produced two descriptive evidence records and two `inconclusive` UERE assessments. It included no common detector search, candidate output, or ground-truth label. This demonstration establishes that the selected products can be restored, hashed, adapted, and passed through the comparison and assessment interfaces. It does not compare transit detection or mission sensitivity [source and retrieval log](../docs/real_data_source_log.md).

The TESS pilot produces a pipeline-candidate assessment with partially assessed observation quality. Its existing blind search and injection/recovery work are part of a single-target pilot rather than an independent, multi-target evaluation. The archive pair and pilot are separate experiments and are not pooled with IB1 scores [mission adapter documentation](../docs/mission_adapters.md).

## Error analysis

The largest UERE error group in the held-out simulator consists of oracle absence cases returned as inconclusive: 23 of 71 such cases. This pattern is consistent with an assessment that abstains rather than asserts absence when its configured evidence conditions do not support the oracle’s more specific label. The saved confusion data also contain two false-absence predictions among oracle inconclusive cases and eight inconclusive-to-missed predictions. These are the specific observed categorical disagreements; the current report does not attribute them to a causal software defect without a separate case-level audit.

The baselines have different structural limits. The fixed rule cannot use the independent-reference evidence and therefore labels all 67 `missed_due_to_observation` cases as inconclusive. The Random Forest has 47 of 71 oracle absence cases classified as inconclusive, giving absence recall 0.338. Its perfect `signal_detected` precision and recall also reflect the simulator’s direct definition of that label from the primary candidate flag. The majority baseline predicts `inconclusive` for every test case and has zero coverage when that class is treated as abstention [baseline results](../results/independent_benchmark/ib1_baseline_evaluation.json).

The follow-up strategies tie because the simulated action deterministically raises a chosen metric to its target value. The experiment has no detector or observation response uncertainty with which to distinguish those policies. The tie is a property of the evaluator’s assumptions, not evidence that the strategies have equal scientific value.

## Discussion

In this controlled simulator, UERE agreed with the IB1 outcome oracle more often than the three included baselines on the family-held-out test split. The difference is descriptive of this benchmark and its rules. The oracle and UERE are implemented separately, and the evaluation keeps hidden truth out of UERE inputs, but they operate on evidence generated by the same controlled benchmark design. The result does not establish that UERE is more accurate on real astronomical data or that the benchmark’s quality criteria are physically realistic.

The project’s main demonstrated software contribution is an evidence representation and categorical reasoning path that retains observation quality, detector evidence, scope, and provenance as distinct fields. The benchmark illustrates how such an interface can be tested with hidden labels and held-out scenario families. The current results do not isolate the value of each UERE component, establish superiority beyond IB1, or provide a mission-calibrated threshold set.

The real-data demonstrations show data restoration and adapter-to-engine integration. The Kepler-10 pair also tests a conservative comparison boundary: matched target identity and a declared descriptive scope allow product-level comparison, while missing common-search outputs prevent a detection-performance comparison. Gaia is handled as a different sampling and measurement context, and the attempted source-level data retrieval did not produce a Gaia product. These demonstrations are useful for software and provenance review but not a scientific validation of cross-mission detection reasoning.

The follow-up experiment shows that the existing heuristic’s primary recommendation aligns with at least one benchmark-defined quality deficiency in the held-out cases. Because its response model deterministically modifies quality fields, the budget results do not estimate the information gained from new observations. A decision-quality study would require a validated observation and detector response model or real follow-up outcomes, along with explicit resource costs.

## Scientific limitations

IB1 is a simplified scalar simulator, not a validated model of Kepler, TESS, Gaia, or astronomical photometry generally. Its noise process, signal statistic, false-alarm behavior, reference-validation mechanism, and observation distributions are design choices. It does not model raw time-series effects such as correlated stellar variability, instrumental systematics, eclipsing binaries, or blended sources. Its label counts are simulator frequencies, not astronomical prevalence. The direct relationship between the primary detector flag and the `signal_detected` label also makes that class less independent as a measure of detection reasoning [benchmark documentation](../docs/benchmark.md).

The IB1 benchmark still has only two held-out test families. The project reports post-hoc stratification across six observation metrics, bootstrap intervals on the frozen test split, and five additional random draws within the same seven families. IB1-OOD1 adds four separately generated synthetic stress regimes, but retains the outcome taxonomy, scalar statistic, and simulated reference structure; it does not establish robustness to realistic alternative physical/detector models or new astronomical domains. The 33-case disagreement list is available for case-level review, but no independent expert has yet adjudicated those errors. UERE produces categorical outputs without numerical class probabilities, so probability calibration and confidence-threshold analysis do not apply to its current output format. The Random Forest probability results are from one synthetic partition and are not transferable to observations without external validation.

The follow-up evaluator does not simulate actual new measurements, detector outcomes, posterior updates, information gain, or real observation cost. Its action units are bookkeeping units. It cannot determine when additional astronomical observation is unlikely to resolve uncertainty.

The TESS pilot is a single-target, five-sector exercise, and its candidate diagnostics are not independent validation. The Kepler/TESS archive pair comprises one selected product per mission for one known catalog target; it has no common search pipeline and no detector output. It therefore supports only descriptive coverage and cadence reporting. A real Gaia epoch-photometry product was not obtained. No real-data result in this study estimates mission-level sensitivity, false-positive rate, or population-level performance. No external scientific review has been completed, and no agency endorsement or adoption is claimed [closeout status](../docs/closeout_status.md).

## Conclusion

THE UNSEEN provides a software framework for assessing supplied astronomical search evidence in relation to observation conditions, declared scope, and provenance. On the synthetic IB1.0 test split, UERE achieved 0.934 accuracy and 0.930 macro F1, compared with accuracies of 0.376 for the majority baseline, 0.794 for the fixed rule, and 0.870 for the Random Forest. Those results describe agreement with a controlled simulator oracle and do not measure astronomical performance.

The real-data work demonstrates adapters and descriptive archive processing, not cross-mission transit sensitivity or candidate confirmation. The present release is therefore a reproducible software and simulator study with limited real-archive integration. The OOD1 stress test reveals strong abstention and zero false-absence predictions under one synthetic shift, alongside failure to recover its two scoped-absence labels; this is not a validated safety guarantee. Mission-calibrated evaluation, realistic alternative-model robustness, information-gain follow-up modeling, public release, and independent review remain future closeout work.

## Reproducibility statement

The project records the IB1 generator version, seed, family partitions, label rules, runtime versions, file hashes, and frozen result JSON files. UERE assessment is performed before hidden labels are opened. Baseline training uses only the training partition, and the test labels are joined after predictions are generated. The follow-up recommendations are likewise generated before hidden labels are opened. The saved reports record these leakage-control checks [benchmark documentation](../docs/benchmark.md) [reproducibility instructions](../docs/reproducibility.md).

From the repository root, install the declared dependencies and run the unit tests with `python -m pip install -e .` followed by `python -m unittest discover -s tests -v`. Reproduce the frozen UERE test, baselines, and follow-up results with the commands in `docs/reproducibility.md`. The latest GitHub Actions run passed 44 tests, editable installation, and source/test compilation on Python 3.10, 3.11, and 3.12. It also ran the frozen-test stratification analysis on all three versions and the five-seed robustness analysis on Python 3.12. The Kepler Q1 and TESS Sector 14 products are not versioned with the project. Their recorded public MAST URIs and SHA-256 hashes are in `docs/real_data_source_log.md`; retrieve them before replaying the adapters. The project has an MIT notice for original software and a CC BY 4.0 notice limited to the four generated IB1.0 core files; [`docs/licensing.md`](../docs/licensing.md) defines their scope. No public release tag, archive DOI, or preprint exists.

## References

[1]: https://iopscience.iop.org/article/10.3847/0004-6256/152/6/158 "Detection of Potential Transit Signals in 17 Quarters of Kepler Data: Results of the Final Kepler Mission Transiting Planet Search DR25"
[2]: https://doi.org/10.1088/1538-3873/aab694 "Kepler Data Validation I—Architecture, Diagnostic Tests, and Data Products for Vetting Transiting Planet Candidates"
[3]: https://doi.org/10.1117/12.2233418 "The TESS Science Processing Operations Center"
[4]: https://heasarc.gsfc.nasa.gov/docs/tess/data-handling.html "TESS Data Pipeline SPOC"
[5]: https://arxiv.org/abs/2010.04796 "Measuring Transit Signal Recovery in the Kepler Pipeline IV: Completeness of the DR25 Planet Candidate Catalog"
[6]: https://academic.oup.com/mnras/article/529/1/715/7610918 "TIaRA TESS 1: estimating exoplanet yields from Years 1 and 3 SPOC light curves"
[7]: https://iopscience.iop.org/article/10.3847/1538-3881/ac9b12 "Occurrence Rate of Hot Jupiters Around Early-type M Dwarfs Based on TESS Data"
[8]: https://exoplanetarchive.ipac.caltech.edu/docs/Kepler_Data_Products_Overview.html "Kepler Data Products Overview"
[9]: https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf "TESS Science Data Products Description Document Revision F"
[10]: https://www.aanda.org/articles/aa/full_html/2023/06/aa44242-22/aa44242-22.html "Gaia Data Release 3: Summary of the variability processing and analysis"
[11]: https://www.aanda.org/articles/aa/full_html/2023/06/aa44204-22/aa44204-22.html "Gaia Data Release 3: The Gaia Andromeda Photometric Survey"
[12]: https://proceedings.neurips.cc/paper_files/paper/7073-selective-classification-for-deep-neural-networks.pdf "Selective Classification for Deep Neural Networks"
[13]: https://proceedings.mlr.press/v97/geifman19a.html "SelectiveNet: A Deep Neural Network with an Integrated Reject Option"
[14]: https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1003285 "Ten Simple Rules for Reproducible Computational Research"
[15]: https://www.nature.com/articles/sdata201618 "The FAIR Guiding Principles for scientific data management and stewardship"
[16]: https://www.ivoa.net/documents/ProvenanceDM/20200411/index.html "IVOA Provenance Data Model Version 1.0"
[17]: https://arxiv.org/html/2203.10710 "FAIR standards for astronomical data"
