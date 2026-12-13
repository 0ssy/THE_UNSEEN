# THE UNSEEN closeout status

**Document type:** Project closeout tracker  
**Status date:** 2026-12-13

This tracker follows the supplied master closeout plan. An implementation milestone is not treated as scientific validation or release acceptance.


## Merged engineering work snapshot (2026-12-13)

All implementation pull requests through #13 are merged into `main`. This tracker update is being delivered separately as documentation PR #14. Merge commits preserved branch ancestry; no force-pushes or destructive conflict resolutions were used. A green workflow verifies only the tested software path and does not independently validate scientific assumptions.

| Pull request | Merged work | Evidence boundary |
|---|---|---|
| [#1](https://github.com/0ssy/THE_UNSEEN/pull/1) | Cross-version CI verification | Software verification only. |
| [#2](https://github.com/0ssy/THE_UNSEEN/pull/2) | IB1 observation-condition and multi-seed robustness analysis | Same seven synthetic scenario families; not astronomical validation. |
| [#3](https://github.com/0ssy/THE_UNSEEN/pull/3) | Separately generated IB1 observation-shift stress evaluation | Synthetic OOD stress; scoped-absence recall was 0/2 and must not be hidden by raw accuracy. |
| [#4](https://github.com/0ssy/THE_UNSEEN/pull/4) | Metadata-only TESS TCE schema and availability audit | No candidate rows read; no first-public-availability claim from file timestamps alone. |
| [#5](https://github.com/0ssy/THE_UNSEEN/pull/5) | Bayesian follow-up information-gain experiment | Synthetic IB1 likelihood and cost units; not telescope time or money. |
| [#6](https://github.com/0ssy/THE_UNSEEN/pull/6) | Experimental TESS SPOC DV XML evidence-card adapter | One real MAST DVR XML product parsed; matching XSD validation and broad archive compatibility remain pending. |
| [#7](https://github.com/0ssy/THE_UNSEEN/pull/7) | TESS cohort retrieval and blind injection-recovery workflow | Five-target purposive pilot: nine public 120-second SPOC products and 90 injection trials; not a representative completeness estimate. |
| [#8](https://github.com/0ssy/THE_UNSEEN/pull/8) | Strict UERE evidence and assessment output contracts | Structural validation; not mission calibration. |
| [#9](https://github.com/0ssy/THE_UNSEEN/pull/9) | Bayesian follow-up model-misspecification stress test | Synthetic noise/signal perturbations within the same IB1 family scope. |
| [#10](https://github.com/0ssy/THE_UNSEEN/pull/10) | Earlier closeout tracker update | Documentation only. |
| [#11](https://github.com/0ssy/THE_UNSEEN/pull/11) | Uncertainty-aware Bayesian stopping rules | Optional confidence and marginal-EIG thresholds are uncalibrated sensitivity parameters. |
| [#12](https://github.com/0ssy/THE_UNSEEN/pull/12) | Official TESS TCE CSV schema probe | Compared one 29-column prior header and one 123-column current header; no candidate rows read. |
| [#13](https://github.com/0ssy/THE_UNSEEN/pull/13) | Version-locked TESS TCE CSV evidence adapter | Supports one exact current 123-column fingerprint; recognizes but rejects the 29-column legacy schema; one real row smoke test. |

### Verified integration checks

- PR #3's synthetic OOD stress workflow and regression checks passed.
- PR #4's TCE metadata/provenance audit tests passed.
- PR #5's Bayesian EIG experiment and regression checks passed.
- PR #6's manual MAST DVR XML integration passed for TIC 307210830, Sector 12, TCE 1. The product's 13 diagnostic groups were inventoried; observation completeness, sensitivity, noise, cadence, and gap metrics remained unknown.
- PR #7's live MAST reference-diversity pilot retrieved five targets and nine public 120-second SPOC products, verified direct PDCSAP_FLUX extraction, and ran 90 blind injection trials. It yielded 38 exact-period recoveries, 14 harmonic aliases, and 38 non-recoveries. This is a purposive pilot, not a TESS-wide performance estimate.
- PR #8's full regression suite passed.
- PR #9's Bayesian misspecification experiment and full regression suite passed.
- PR #11's full regression suite and Bayesian stopping sensitivity workflow passed.
- PR #12's live schema probe and full regression suite passed. It retrieved the official TCE CSV description document (SHA-256 `ea9cc7d78173b3e7fdd3d88441e23049efa2be0999b6c953d99b103ea23fd301`) and compared exact current/prior headers without reading candidate rows.
- PR #13's real MAST row integration passed for TIC 24265684, TCE ID `00024265684-01`, from the 123-column current schema. The derived evidence card was saved without committing the full raw CSV row. The final regression suite passed on Python 3.10, 3.11, and 3.12; the schema probe, adapter integration, and Bayesian experiment workflows also passed on the final branch head.

These checks establish software-path behavior and limited product ingestion, not mission calibration, archive-wide schema compatibility, new-family generalization, or astronomical performance.

### Remaining scientific and release gates

1. Expand the CSV adapter beyond its one exact current schema only after authoritative, version-specific definitions support each legacy field mapping. Keep the 29-column legacy schema unsupported until that crosswalk is reviewed and tested.
2. Expand TESS real-data evaluation beyond the five-target reference-diversity pilot. Prespecify a larger cohort, add independently defined signal-free controls, broaden sector/target coverage, and test alternative detectors. Blind injection recovery remains a conditional pipeline-recovery experiment, not a natural-population completeness estimate.
3. Evaluate observation-shift and follow-up methods under genuinely new scenario families and alternative physical/instrument models; do not tune frozen thresholds on the held-out stress sets.
4. Obtain domain-expert review of the scientific framing, measurement semantics, failure cases, and analysis protocol. Invitations are not reviews, and no endorsement is implied.
5. Calibrate mission-specific observation metrics, follow-up likelihoods, stopping thresholds, and realistic observing costs before interpreting UERE outcomes or information gain operationally.
6. Finish clean-room reproduction, legacy CLI coverage, consolidated protocol, manuscript authorship, packaging, and release authorization before any formal public research release.

## Ordered phase status

1. **UERE and cross-mission interpretation — implementation hardened.** Evidence validation, unknown-versus-poor-quality handling, opt-in real-mission profiles, scope-limited absence, reference-detection requirements for missed-signal outcomes, provenance preservation, metric semantics, and same-target comparison gates are implemented and regression-tested. Mission-specific scientific thresholds remain uncalibrated.

2. **Independent benchmark — built.** IB1 separates public observation evidence from hidden labels, uses fixed-seed generation and checksum manifests, holds out scenario families, checks leakage, and provides held-out evaluation. Majority, fixed-rule, and Random Forest baselines, Random Forest probability/calibration metrics, and UERE categorical abstention results are now saved and documented. A reproducible post-hoc analysis now reports rank-quartile performance across six observation metrics, deterministic 2,000-resample bootstrap intervals, and case-level records for the 33 observed test disagreements. Five-seed sensitivity across new random draws within the same seven families is now complete and summarized in `results/independent_benchmark/ib1_analysis_summary.json`. A separate IB1-OOD1 test-only stress set now changes four observation/noise regimes and evaluates the frozen profile without tuning. Its 1,000-case run had 0.996 accuracy but 0.7993 balanced accuracy and 0.7983 macro F1; the profile made zero false-absence predictions but recovered neither of the two scoped-absence labels. This is a limited synthetic observation-shift test, not realistic alternative-physics validation. Broader alternative-model robustness and expert-reviewed causal failure analysis remain outstanding. All reported benchmark results describe controlled simulators, not astronomical performance.

3. **Mission adapters and comparisons — partial.** TESS, Kepler, and Gaia adapters are implemented. Kepler and TESS have been run on one retrieved real archive product each for the same crossmatched target, Kepler-10; GeneralisedUERE assessed the descriptive records without labels and both were `inconclusive`. This is a product-level coverage/cadence comparison, not a paired transit-search outcome. The merged TESS DV XML adapter parses one public product, and the merged TCE CSV schema probe plus version-locked row adapter cover one exact current schema and one real row. The 29-column legacy header remains unsupported. No Gaia product was retrieved, and a common detector search and compatible detection/non-detection evaluation remain outstanding.

4. **Real astronomical data evaluation — partial.** The existing five-sector TESS pilot and Kepler-10 descriptive archive pair remain documented. A single-row TESS SPOC TCE CSV smoke test adapted TIC 24265684, TCE 00024265684-01, from a public Sector 1 archive product. A separate five-target reference-diversity pilot retrieved nine public 120-second SPOC products, verified direct PDCSAP_FLUX extraction, and ran 90 blind injection trials: 38 exact-period recoveries, 14 harmonic aliases, and 38 non-recoveries. The observed-transit fraction varied sharply by target, including 0.039 for TIC 346418409 across sectors 16 and 56 with a 1061.93-day gap, and 0.892 for TIC 25155310 despite zero exact recoveries because its baseline BLS signal repeatedly dominated the blind search. These results demonstrate why observation conditions and competing signals must be reported; they do not estimate TESS-wide completeness. The cohort is purposive and has no signal-free negative control. Gaia epoch-photometry availability for Kepler-10 remains unresolved because the service returned a maintenance page.

5. **Scientific performance evaluation — partial.** The frozen IB1 held-out test now has majority, fixed primary-evidence rule, Random Forest, and UERE comparisons, with per-class metrics and confusion matrices. UERE accuracy is 0.934; the Random Forest is 0.870 and the rule is 0.794. Random Forest Brier score, ROC AUC, log loss, 10-bin calibration error, and fixed confidence-threshold coverage are recorded. UERE's `inconclusive` outcome is evaluated as abstention, but UERE has no numerical class probabilities for calibration or confidence-threshold analysis. Results are simulator-only. A new reproducible post-hoc tool stratifies the frozen test cases by observed fraction, relative sensitivity, normalized noise, event coverage, largest gap, and cadence; it reports per-slice confusion/per-class metrics, 2,000-resample percentile intervals for overall accuracy and macro F1, and the 33 misclassified cases. It passed the CI execution check on Python 3.10, 3.11, and 3.12. The analysis is descriptive of the same frozen test set and does not tune the profile. A separate five-seed experiment now evaluates UERE and three baselines across new draws within the same seven scenario families; UERE mean accuracy was 0.9124 (population SD 0.0148), compared with 0.8568 for Random Forest, 0.7908 for the fixed rule, and 0.3920 for the majority baseline. This does not test new families or alternative physical models. Expert-reviewed failure analysis remains outstanding; see `docs/benchmark.md` and `results/independent_benchmark/ib1_analysis_summary.json`.
6. **Uncertainty and follow-up evaluation — partial.** The legacy recommender and four-action deterministic budget sweep remain documented. The merged #5 Bayesian expected-information-gain experiment includes seed sensitivity; #9 stress-tests the policy under synthetic noise/signal misspecification; and #11 adds optional posterior-confidence and marginal-information-gain-per-cost stopping rules with CI sensitivity coverage. These remain simulator experiments: thresholds are not calibrated, cost units are not telescope time or money, and no real instrument follow-up likelihood has been validated.
7. **System integration and software verification — partial.** GitHub Actions runs clean editable installs, compilation, regression tests, and frozen IB1 analysis paths across Python 3.10–3.12. The merged PR #13 real MAST row integration passed, and its final full regression suite passed on Python 3.10, 3.11, and 3.12. PR #7's live five-target MAST pilot completed with all nine products using directly extracted PDCSAP_FLUX; its workflow is now manually dispatched to avoid repeated archive downloads. The new injection summary reports event-window sampling fractions and harmonic-alias types. The PR #7 full regression suite passed on Python 3.10, 3.11, and 3.12 (workflow runs 49082761045 and 49082755903). These checks establish software-path behavior, not scientific validation. Legacy module-level CLI coverage and a complete clean-room workflow for every retained experiment remain outstanding.

8. **Documentation — partial.** README, architecture, methodology, reproducibility, UERE, benchmark, follow-up, mission-adapter, source-log, data-dictionary, contribution, changelog, and license-scope documentation cover the implemented workflow and evidence limits. The owner-approved MIT software license and CC BY 4.0 notice for the four generated IB1.0 core files are applied locally. Some legacy scripts and stored artifacts still lack a single consolidated reproducibility protocol.
9. **Research paper — manuscript drafted.** `paper/THE_UNSEEN_research_paper.md` contains the requested paper sections, source-checked related work, saved synthetic benchmark and follow-up results, the scoped real-data demonstrations, error analysis, limitations, and reproduction instructions. It explicitly distinguishes simulator results from astronomical performance and the descriptive Kepler/TESS archive pair from a detection comparison. Scientific authorship and affiliations remain for the project owner to assign; the manuscript has not received independent review.

10. **Public research release — preparation in progress; formal release blocked.** `docs/release_readiness.md` records the release audit, locally applied license scope, and packaging boundaries. The owner-approved MIT notice covers original software; CC BY 4.0 covers only the four generated IB1.0 core files. A GitHub source synchronization is separate from a tagged or archived research release. Manuscript authorship, formal release packaging, and independent review remain open.
11. **Independent scientific review — invitations sent; review not started.** Requests were sent to Dr Andreas Hadjigeorgiou and Steven Giacalone without attachments. Neither has accepted. No candidate data, benchmark results, scores, review packet, or reproduction materials have been shared, and no expert review or independent reproduction has occurred. The authorized reply monitors remain enabled through 2026-12-19 09:14:57 UTC; no matching reply event was recorded as of 2026-12-12. No follow-up or material sharing has been authorized.

## Latest verification

The final PR #13 head was `0b27b81ec7a044f55d3d0e5d775507c4ac86d8de`. The following GitHub Actions runs passed on that exact head:

- Full regression suite across Python 3.10, 3.11, and 3.12: workflow run 49084221806 (pull-request event) and 49084217745 (push event).
- TCE CSV adapter integration: workflow runs 49084221822 (pull-request event) and 49084217746 (push event).
- TCE CSV schema probe: workflow run 49084217734.
- Bayesian IB1 follow-up workflow: workflow run 49084217732.

The adapter integration parsed TCE `00024265684-01` for TIC 24265684 from `tess2018206190142-s0001-s0001_dvr-tcestats.csv`. The source-file SHA-256 is `0c8749091c304be6621ca863e2106e355a57ece507e4665dc94c8a8f7040e3f0`. The evidence card reports an upstream TCE candidate, keeps observation-quality metrics unknown, and does not claim independent validation. The full raw CSV row was not committed.

The schema probe retrieved the official TCE CSV description document (SHA-256 `ea9cc7d78173b3e7fdd3d88441e23049efa2be0999b6c953d99b103ea23fd301`) and compared a 29-column prior-version sample with a 123-column current-format sample. It read no candidate rows. The older schema remains unsupported.

The PR #6 manual MAST DVR XML integration passed for its separate one-product example. The PR #7 live five-target cohort pilot completed with nine public 120-second SPOC products and 90 blind injection trials. PR #5, #9, and #11 synthetic Bayesian experiment workflows passed. These are bounded engineering and simulator results, not operational or mission-performance validation.

The saved Kepler-10 archive pair remains `data/processed/uere/kepler10_descriptive_archive_pair.json` and `data/processed/uere/kepler10_descriptive_archive_comparison.json`. MAST query provenance is `data/provenance/kepler10_mast_search_20261208.json`. Raw FITS and CSV products remain in ignored `data/raw/` storage and must be retrieved from recorded source URLs for a fresh reproduction.

## Next work in checklist order

1. Extend the TCE CSV adapter only after reviewing an authoritative legacy 29-column field crosswalk. Do not infer that similarly named legacy and current fields have identical semantics.
2. Build a cross-product TCE evidence record that links CSV, DV XML, DV PDF/FITS, light-curve, and archive provenance while preserving product-specific version and availability uncertainty.
3. Expand the TESS reference-diversity cohort with independently defined negative controls, more targets/sectors, and alternative detector comparisons. Do not present blind injections as a natural-population completeness estimate.
4. Retrieve and assess a Gaia epoch-photometry product, then implement a comparable detector-level evaluation only where time sampling and instrument semantics permit it.
5. Test the frozen UERE and follow-up methods on genuinely new scenario families and alternative physical/instrument models; report per-class metrics, calibration, and abstention, not accuracy alone.
6. Obtain independent domain-expert review and a reproducible external rerun before making research-performance or operational claims.
7. Complete clean-room reproduction, legacy CLI coverage, manuscript authorship, packaging, licensing review, DOI/archive preparation, and explicit owner release authorization.

Phase 3 remains partial: the current TESS XML and CSV candidate adapters are implemented but each has only a single real-product integration; the legacy CSV schema remains unsupported, Gaia remains unresolved, and common detector comparison remains open. Phase 4 remains partial: the five-target TESS pilot is purposive and lacks signal-free negative controls. Phase 5 remains partial: new-family and alternative physical/instrument-model validation plus expert-reviewed failure analysis remain open. Phase 6 has synthetic information-gain, model-misspecification, and stopping-rule experiments; mission-calibrated likelihoods and realistic observing costs remain open. Phase 7 has passing tests on the final PR #13 head across Python 3.10–3.12, but legacy CLI coverage and full clean-room reproduction remain open. Phase 8 documentation is updated but legacy reproduction instructions need consolidation. Phase 9 has a complete draft manuscript. Phase 10 remains blocked on authorship, packaging, archival release, and authorization. Phase 11 invitations are pending; expert review and independent reproduction have not begun.
