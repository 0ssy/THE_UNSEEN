# THE UNSEEN closeout status

**Document type:** Project closeout tracker  
**Status date:** 2026-12-16

This tracker follows the supplied master closeout plan. An implementation milestone is not treated as scientific validation or release acceptance.


## Merged engineering work snapshot (2026-12-13)

All implementation pull requests through #32, including PR #30, are merged into `main`. PR #14, #16, #27, and #30 reconciled project documentation; PR #15 added the target-level TESS cross-product evidence bundle; PR #20–#25 expanded the Exo.MAST/MAST archive cohort, same-search linkage workflow, multi-TCE product audit, and metadata-only reference audit from five to 11 targets. PR #26 added the expanded live-light-curve injection pilot; PR #28 completed its ten-epoch random-phase replication; PR #29 and #32 recorded both result sets. PR #31 is merged and adds a Gaia DR3 DataLink fetcher and evidence adapter. Its software checks pass. The live integration workflow completed with ESA explicitly reporting archive maintenance; no Gaia product was retrieved or validated, and the service state is not a source-level non-detection. Merge commits preserved branch ancestry; no force-pushes or destructive conflict resolutions were used. A green workflow verifies only the tested software path and does not independently validate scientific assumptions.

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
| [#15](https://github.com/0ssy/THE_UNSEEN/pull/15) | Target-level TESS CSV/DV XML evidence bundle | Requires exact TIC agreement; preserves separate cards and explicitly does not assert same-TCE correspondence. |
| [#14](https://github.com/0ssy/THE_UNSEEN/pull/14) | Reconciled closeout status after TESS adapter work | Documentation only; preserved outstanding scientific gates. |
| [#16](https://github.com/0ssy/THE_UNSEEN/pull/16) | Reconciled NASA/TESS readiness and closeout documentation | Documentation only; same-candidate matching and operational readiness remain open. |
| [#20](https://github.com/0ssy/THE_UNSEEN/pull/20) | Five-target Exo.MAST/MAST archive reference audit | 73 TCE metadata records resolved to five unique DVR XML dataURIs, but only five DVT filenames matched the requested TIC/search/sector context; 68 were different-context references. Two target lists were capped at 25 entries. CSV availability was not established by the target-specific product manifest. |
| [#21](https://github.com/0ssy/THE_UNSEEN/pull/21) | Parameterized TESS Exo.MAST candidate-linkage workflow | Allows exact target/sector/TCE and CSV product/row inputs; first same-search example passed; second multi-sector example merged in PR #23 with strict measurement conflict reported. |
| [#22](https://github.com/0ssy/THE_UNSEEN/pull/22) | Correct catalogue-level CSV availability and unique product accounting | Merged; 73/73 CSV HEAD responses available across 16 URLs and only five exact DVT file-context matches among 73 records; all 73 XML product resolutions and five unique products retained separately. |
| [#23](https://github.com/0ssy/THE_UNSEEN/pull/23) | Second real multi-sector TESS candidate-linkage audit | Merged; TIC 346418409 / TCE 1 / sectors 14–86; 8/8 identity checks and 3/3 candidate statistics pass, but strict fit and Exo.MAST measurement comparisons remain in conflict. |
| [#24](https://github.com/0ssy/THE_UNSEEN/pull/24) | Within-target multi-TCE product cohort audit | Merged; TCE 2–4 all pass 8/8 identity, 5/5 fit, 7/7 Exo.MAST, and 3/3 candidate-statistic checks. Together with TCE 1: three supported same-search links, one strict-comparison conflict. |
| [#25](https://github.com/0ssy/THE_UNSEEN/pull/25) | Expanded independent-target Exo.MAST/MAST archive cohort | Merged; 137 target-verified TCE records across 11 targets, 11 unique DVR XML dataURIs, 13 exact DVT filename-context matches, 124 different-context records, 135/137 CSV HEAD responses available; two target lists capped at 25. Metadata only. |
| [#26](https://github.com/0ssy/THE_UNSEEN/pull/26) | Expanded 11-target real-light-curve injection-recovery pilot | Merged; 11 targets, 21 public 120-second SPOC products, all PDCSAP_FLUX verified; 198 eligible trials: 75 exact recoveries, 32 aliases, 91 misses. Purposive pilot, not natural completeness or negative controls. |
| [#27](https://github.com/0ssy/THE_UNSEEN/pull/27) | Record expanded 11-target TESS archive audit results | Merged; durable per-target archive summary and updated closeout/readiness documentation. |
| [#28](https://github.com/0ssy/THE_UNSEEN/pull/28) | Ten-epoch random-phase injection replication | Merged; 990 trials on the same 11 targets and 21 identical FITS/processed products: 400 exact (40.4%), 160 aliases (16.2%), 430 misses (43.4%). Random-phase replication only. |
| [#29](https://github.com/0ssy/THE_UNSEEN/pull/29) | Record first 11-target TESS injection-recovery results | Merged; commits aggregate/per-target/per-configuration metrics, 21 FITS and processed-product hashes, and run provenance. |
| [#30](https://github.com/0ssy/THE_UNSEEN/pull/30) | Document expanded TESS injection results | Merged; documents the 198-trial pilot, 990-trial random-phase replication, per-target variation, product hashes, and scientific limits. |
| [#31](https://github.com/0ssy/THE_UNSEEN/pull/31) | Gaia DR3 DataLink fetcher and evidence adapter | Merged; unit tests and software checks pass. Live integration recorded ESA archive maintenance; no Gaia product retrieved or validated. This is an archive-availability result, not a source non-detection. |
| [#32](https://github.com/0ssy/THE_UNSEEN/pull/32) | Record ten-epoch TESS phase replication results | Merged; 990-trial aggregate/per-target/per-configuration results and cross-run FITS/processed-product hash identity. |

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
- PR #15's target-level cross-product bundler passed the full regression suite on Python 3.10, 3.11, and 3.12, plus the TCE CSV schema-probe, TCE CSV integration, and Bayesian experiment workflows. The tests reject target mismatches and unsupported/invalid card states; same-candidate correspondence remains deliberately unresolved.
- PR #20's live metadata-only cohort workflow (run 49088903516) retrieved and target-verified 73 Exo.MAST TCE metadata records across five targets and resolved 73 API-returned DVT observation IDs to five unique DVR XML dataURIs. Offline filename-context analysis of that artifact shows only five exact TIC/search/sector file-context matches; 68 records refer to a different search and/or sector context (65 search-identifier mismatches, 68 sector-range mismatches, zero TIC mismatches). All 73 Exo.MAST RESFILE strings differed from the current MAST manifest filenames but were resolved by DVT observation ID. Two target lists were capped at 25 entries. The run did not establish CSV availability: its CSV lookup incorrectly searched target-specific observation manifests. PR #22 adds explicit DVT context classification and a catalogue-level CSV HEAD check.
- PR #22's final corrected cohort audit (run 49096226098; artifact 16668821364) passed. It verified 73/73 TCE TIC identities, resolved 73 returned DVT observation IDs to five unique DVR XML dataURIs, and found only five exact TIC/search/sector file-context matches; 68 were different-context references (65 search mismatches, 68 sector mismatches, zero TIC mismatches). The catalogue-level CSV HEAD check returned HTTP 200 for all 73 records across 16 unique URLs. No CSV rows were downloaded. Two target lists were truncated at 25 entries.
- PR #23's second live multi-sector linkage audit (run 49098049730; artifact 16668778796) completed for TIC 346418409 / TCE 1 / sectors 14–86. All eight identity checks and all three candidate-statistic comparisons passed. Only two of five CSV-vs-XML fit comparisons and four of seven CSV-vs-Exo.MAST measurement comparisons passed strict tolerances. The status remains `same_search_context_with_measurement_conflict`. A diagnostic-only decimal-rounding check finds the three fit differences round to the same value at the CSV values' shortest decimal representation; the reported XML fit uncertainties place all three differences within 3σ (period about 1.13σ). Neither diagnostic relaxes tolerances or upgrades the result.
- PR #24's first live multi-TCE cohort workflow (run 49098662484) completed for TCE 2–4 from TIC 346418409 / search `tess2019199201929` / sectors `s0014-s0086`. TCE 2, 3, and 4 each passed all 8 identity checks, 5 fit comparisons, 7 Exo.MAST comparisons, and 3 candidate-statistic comparisons. Together with TCE 1 from PR #23, this yields three supported same-search product-record links and one strict-comparison conflict within one target/product. Durable derived summary: `results/real_data/tess_multi_tce_product_cohort_tic346418409_sector14_86_summary.json`.
- PR #25's expanded live metadata-only audit completed in run 49099766508 (artifact 16669769968). It queried 11 targets, retrieved 137 target-verified TCE metadata records, and resolved 137 records to 11 unique DVR XML dataURIs. Only 13/137 DVT filenames matched the requested TIC/search/sector context; 124 were different-context references (82 search mismatches, 124 sector mismatches, zero TIC mismatches). Catalogue-level CSV HEAD requests were available for 135/137 records across 34 URLs; two remained unverified due to HTTP errors. All 137 Exo.MAST RESFILE strings differed from current manifest filenames but were resolved by DVT observation ID. Two target lists were capped at 25. No CSV rows or XML bodies were downloaded. Durable summary: `results/real_data/tess_exomast_expanded_reference_cohort_2026-12-13_summary.json`.
- PR #26's expanded real-light-curve injection pilot completed in run 49100194917 (artifact 16669539677). All 11 targets were retrieved, producing 21 public 120-second SPOC products; all 21 used directly verified PDCSAP_FLUX. The 198 eligible trials yielded 75 exact-period recoveries (37.9%), 32 harmonic aliases (16.2%; 27 half-period and 5 double-period), and 91 non-recoveries (46.0%). Per-target exact recovery ranged from 0/18 to 18/18. Each target/configuration had only two random epochs, so these are pilot rates with substantial phase and target heterogeneity. The four low-coverage targets selected two sectors separated by long gaps, illustrating why elapsed baseline is not continuous coverage. Durable result and product hashes: `results/real_data/tess_expanded_11_target_injection_pilot_2026-12-13_summary.json`.
- PR #25 adds an 11-target expanded archive cohort. Six new TICs are selected using published sector-coverage references; external TOI/planet dispositions are not passed as labels. The live Exo.MAST/MAST metadata audit is pending.
- PR #21's parameterized linkage workflow and full regression suite passed on Python 3.10, 3.11, and 3.12. It preserves the one real same-search candidate-linkage example; it does not add a second live candidate link.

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

3. **Mission adapters and comparisons — partial.** TESS, Kepler, and Gaia adapters are implemented. Kepler and TESS have been run on one retrieved real archive product each for the same crossmatched target, Kepler-10; GeneralisedUERE assessed the descriptive records without labels and both were `inconclusive`. This is a product-level coverage/cadence comparison, not a paired transit-search outcome. The merged TESS DV XML adapter parses one public product, and the merged TCE CSV schema probe plus version-locked row adapter cover one exact current schema and one real row. PR #15 adds a target-level bundle that preserves both cards when TIC identifiers agree. The five-target Exo.MAST/MAST audit verified 73 TCE metadata records and 73 current CSV endpoint responses, but only five returned DVT filenames matched the requested TIC/search/sector context; 68 were different-context references. The first same-search candidate-linkage example passes its product and measurement checks. In the second multi-sector product, TCE 2–4 each pass all identity and strict measurement comparisons, while TCE 1 remains in strict-comparison conflict (2/5 fit and 4/7 Exo.MAST comparisons pass). Its three differences round to the same CSV decimal values and lie within 3σ of reported XML fit uncertainties, but these diagnostics do not establish CSV precision semantics or justify changing strict tolerances. All four TCEs belong to one target and one product context, so independent-target validation remains open. The 29-column legacy header remains unsupported. No Gaia product was retrieved, and a common detector search and compatible detection/non-detection evaluation remain outstanding.

4. **Real astronomical data evaluation — partial.** The existing five-sector TESS pilot and Kepler-10 descriptive archive pair remain documented. A single-row TESS SPOC TCE CSV smoke test adapted TIC 24265684, TCE 00024265684-01, from a public Sector 1 archive product. A separate five-target reference-diversity pilot retrieved nine public 120-second SPOC products, verified direct PDCSAP_FLUX extraction, and ran 90 blind injection trials. A separate metadata-only Exo.MAST/MAST audit queried five purposively selected targets and retrieved 73 target-verified TCE metadata records; 73 API-returned DVT observation IDs mapped to five unique DVR XML files, but only five filenames matched the requested TIC/search/sector context and 68 were different-context references. The catalogue-level CSV HEAD check returned HTTP 200 for all 73 records across 16 unique URLs. Two target lists were truncated at the configured 25-entry cap. This does not verify TCE planet numbers or establish first public availability. The injection pilot: 38 exact-period recoveries, 14 harmonic aliases, and 38 non-recoveries. The observed-transit fraction varied sharply by target, including 0.039 for TIC 346418409 across sectors 16 and 56 with a 1061.93-day gap, and 0.892 for TIC 25155310 despite zero exact recoveries because its baseline BLS signal repeatedly dominated the blind search. These results demonstrate why observation conditions and competing signals must be reported; they do not estimate TESS-wide completeness. The cohort is purposive and has no signal-free negative control. Gaia epoch-photometry availability for Kepler-10 remains unresolved because the service returned a maintenance page.

5. **Scientific performance evaluation — partial.** The frozen IB1 held-out test now has majority, fixed primary-evidence rule, Random Forest, and UERE comparisons, with per-class metrics and confusion matrices. UERE accuracy is 0.934; the Random Forest is 0.870 and the rule is 0.794. Random Forest Brier score, ROC AUC, log loss, 10-bin calibration error, and fixed confidence-threshold coverage are recorded. UERE's `inconclusive` outcome is evaluated as abstention, but UERE has no numerical class probabilities for calibration or confidence-threshold analysis. Results are simulator-only. A new reproducible post-hoc tool stratifies the frozen test cases by observed fraction, relative sensitivity, normalized noise, event coverage, largest gap, and cadence; it reports per-slice confusion/per-class metrics, 2,000-resample percentile intervals for overall accuracy and macro F1, and the 33 misclassified cases. It passed the CI execution check on Python 3.10, 3.11, and 3.12. The analysis is descriptive of the same frozen test set and does not tune the profile. A separate five-seed experiment now evaluates UERE and three baselines across new draws within the same seven scenario families; UERE mean accuracy was 0.9124 (population SD 0.0148), compared with 0.8568 for Random Forest, 0.7908 for the fixed rule, and 0.3920 for the majority baseline. This does not test new families or alternative physical models. Expert-reviewed failure analysis remains outstanding; see `docs/benchmark.md` and `results/independent_benchmark/ib1_analysis_summary.json`.
6. **Uncertainty and follow-up evaluation — partial.** The legacy recommender and four-action deterministic budget sweep remain documented. The merged #5 Bayesian expected-information-gain experiment includes seed sensitivity; #9 stress-tests the policy under synthetic noise/signal misspecification; and #11 adds optional posterior-confidence and marginal-information-gain-per-cost stopping rules with CI sensitivity coverage. These remain simulator experiments: thresholds are not calibrated, cost units are not telescope time or money, and no real instrument follow-up likelihood has been validated.
7. **System integration and software verification — partial.** GitHub Actions runs clean editable installs, compilation, regression tests, and frozen IB1 analysis paths across Python 3.10–3.12. The merged PR #13 real MAST row integration passed. PR #15 added the cross-product bundle and its full regression suite passed on Python 3.10, 3.11, and 3.12, with the existing TESS CSV and Bayesian workflows passing on the same head. PR #7's live five-target MAST pilot completed with all nine products using directly extracted PDCSAP_FLUX; its workflow is now manually dispatched to avoid repeated archive downloads. The new injection summary reports event-window sampling fractions and harmonic-alias types. The PR #7 full regression suite passed on Python 3.10, 3.11, and 3.12 (workflow runs 49082761045 and 49082755903). These checks establish software-path behavior, not scientific validation. Legacy module-level CLI coverage and a complete clean-room workflow for every retained experiment remain outstanding.

8. **Documentation — partial.** README, architecture, methodology, reproducibility, UERE, benchmark, follow-up, mission-adapter, source-log, data-dictionary, contribution, changelog, and license-scope documentation cover the implemented workflow and evidence limits. The owner-approved MIT software license and CC BY 4.0 notice for the four generated IB1.0 core files are applied locally. Some legacy scripts and stored artifacts still lack a single consolidated reproducibility protocol.
9. **Research paper — manuscript drafted.** `paper/THE_UNSEEN_research_paper.md` contains the requested paper sections, source-checked related work, saved synthetic benchmark and follow-up results, the scoped real-data demonstrations, error analysis, limitations, and reproduction instructions. It explicitly distinguishes simulator results from astronomical performance and the descriptive Kepler/TESS archive pair from a detection comparison. Scientific authorship and affiliations remain for the project owner to assign; the manuscript has not received independent review.

10. **Public research release — preparation in progress; formal release blocked.** `docs/release_readiness.md` records the release audit, locally applied license scope, and packaging boundaries. The owner-approved MIT notice covers original software; CC BY 4.0 covers only the four generated IB1.0 core files. A GitHub source synchronization is separate from a tagged or archived research release. Manuscript authorship, formal release packaging, and independent review remain open.
11. **Independent scientific review — invitations sent; review not started.** Requests were sent to Dr Andreas Hadjigeorgiou and Steven Giacalone without attachments. Neither has accepted. No candidate data, benchmark results, scores, review packet, or reproduction materials have been shared, and no expert review or independent reproduction has occurred. The authorized reply monitors remain enabled through 2026-12-19 09:14:57 UTC; no matching reply event was recorded as of 2026-12-12. No follow-up or material sharing has been authorized.

## Latest verification

The initial 11-target real-light-curve injection pilot completed in workflow run 49100194917 (artifact 16669539677): 11/11 targets, 21 public 120-second SPOC products, all PDCSAP_FLUX verified, 198 eligible trials, 75 exact-period recoveries, 32 harmonic aliases, and 91 non-recoveries.

The ten-epoch random-phase replication completed in workflow run 49100838273 (artifact 16670514610): 11/11 targets, the same 21 FITS products and the same 21 processed CSV hashes, 990 eligible trials, 400 exact-period recoveries, 160 harmonic aliases, and 430 non-recoveries. The aggregate exact-recovery rate changed from 37.9% to 40.4%, and the alias rate remained 16.2%. Durable summaries are `results/real_data/tess_expanded_11_target_injection_pilot_2026-12-13_summary.json` and `results/real_data/tess_expanded_11_target_injection_phase_replication_2026-12-13_summary.json`.

The initial and replicated results are conditional on the same purposive 11-target sample, selected sectors, 120-second SPOC products, quality filter, and box-injection/BLS settings. The replication is random-phase robustness, not independent target generalization. The six added targets are known TOI/planet hosts and do not supply signal-free negative controls.

The Gaia DataLink fetcher and adapter unit tests passed in merged PR #31. Its latest live integration run recorded ESA's explicit archive-maintenance response and retrieved no source product. This is an archive-availability limitation, not a Gaia non-detection or a source-specific absence conclusion.

## Next work in checklist order

1. Extend the TCE CSV adapter only after reviewing an authoritative legacy 29-column field crosswalk. Do not infer that similarly named legacy and current fields have identical semantics.
2. Resolve the second multi-sector strict-comparison conflict without widening tolerances. The three differences are within 3σ of reported XML fit uncertainties and round to the same CSV decimal values, but verify the authoritative CSV serialization and uncertainty semantics before changing comparison policy; retain the strict status until that is documented. The TCE 2–4 within-product cohort is complete. Next investigate the TCE 1 strict-comparison conflict using authoritative CSV serialization/uncertainty semantics, then expand the same-search linkage audit to independent targets, sectors, and pipeline versions. Then extend exact same-search candidate-linkage checks to additional target/sector/TCE tuples, verifying the DVT file context, XML planet number, and version-aware measurement semantics. Preserve multiple candidates and pipeline reruns; do not treat a resolved MAST dataURI as candidate identity.
3. Expand the TESS reference-diversity cohort with independently defined negative controls, more targets/sectors, and alternative detector comparisons. The 11-target pilot and ten-epoch random-phase replication are complete (198 and 990 trials, respectively), with near-consistent aggregate exact recovery (37.9% vs 40.4%) and persistent target heterogeneity. The six added TOI/planet hosts are not signal-free negative controls. A preregistration protocol is now recorded in docs/tess_negative_control_cohort_protocol.md. It distinguishes documented planet hosts, candidate-only cases, explicit false-positive dispositions, catalogue-quiet comparison targets, and unresolved cases; it prohibits treating catalogue absence as astrophysical absence and specifies target-level partitioning, blinding, archive-vintage provenance, and acceptance gates. No new control targets have yet been selected or scored. Next build and independently review a source-backed target manifest, retrieve the selected products, and run frozen eligibility/provenance checks before detector comparisons. Do not present blind injections as a natural-population completeness estimate.
4. Retrieve and assess a Gaia epoch-photometry product, then implement a comparable detector-level evaluation only where time sampling and instrument semantics permit it.
5. Test the frozen UERE and follow-up methods on genuinely new scenario families and alternative physical/instrument models; report per-class metrics, calibration, and abstention, not accuracy alone.
6. Obtain independent domain-expert review and a reproducible external rerun before making research-performance or operational claims.
7. Complete clean-room reproduction, legacy CLI coverage, manuscript authorship, packaging, licensing review, DOI/archive preparation, and explicit owner release authorization.

Phase 3 remains partial: the TESS XML and current-schema CSV adapters each have only a single real-product integration; PR #15 adds a target-level bundle, and one real same-search candidate product-link example exists, but multi-target candidate identity is not validated. The five-target archive audit found only five exact DVT filename-context matches among 73 returned records; 68 were different search/sector contexts. The legacy CSV schema remains unsupported, Gaia remains unresolved, and common detector comparison remains open. Phase 4 remains partial: the 11-target TESS injection pilot is purposive (21 public 120-second products, 198 trials, 37.9% exact recovery) and its ten-epoch random-phase replication adds 990 trials (40.4% exact, 16.2% aliases). The six additional planet-host targets are not signal-free negative controls, and this is not natural-population completeness. Independent quiet-star controls and alternative detector comparisons remain open. Phase 5 remains partial: new-family and alternative physical/instrument-model validation plus expert-reviewed failure analysis remain open. Phase 6 has synthetic information-gain, model-misspecification, and stopping-rule experiments; mission-calibrated likelihoods and realistic observing costs remain open. Phase 7 has passing tests across Python 3.10–3.12 on PR #32 and on the Gaia fetcher/adapter unit-test job; legacy CLI coverage and full clean-room reproduction remain open. The Gaia live DataLink source integration is blocked by archive-side errors and is not counted as a real-data validation. Phase 8 documentation is updated but legacy reproduction instructions need consolidation. Phase 9 has a complete draft manuscript. Phase 10 remains blocked on authorship, packaging, archival release, and authorization. Phase 11 invitations are pending; expert review and independent reproduction have not begun.

## 2026-12-14 update — frozen TESS cohort manifest gate

PR #34 was merged to main as `02901db3b3a1a25521e15b1964cc8d2d6be8155b`.
The new `unseen-validate-tess-cohort` CLI and unit tests enforce the
preregistered target-level manifest fields, catalogue snapshot provenance,
source references, and label-scope restrictions. In particular, a
catalogue-quiet comparison target cannot be labelled as an astrophysical
absence, and an explicit false-positive/nonplanetary case must include a
catalogue identifier and disposition source.

The final PR head passed the Python 3.10, 3.11, and 3.12 regression suites,
archive audits, real-data injection pilot, Bayesian follow-up, cross-reference,
multi-TCE linkage, and second-candidate linkage workflows. Sourcery review was
skipped because its review limit had been reached; no Sourcery review is
claimed. This is a structural/provenance validation tool only. It does not
select targets, verify remote source truth, retrieve archive products, or
supply astrophysical labels.

The next TESS cohort milestone remains source-backed target selection and
independent review, followed by archive-product retrieval and frozen
eligibility checks. No new comparison targets are claimed as selected or
scored by this merge.

## 2026-12-14 update — ExoFOP reference pool and FP/EB archive audit

PR #35 was merged to main as `83031c238a9ec8ad0df893164724211735708ce4`.
It adds reproducible ExoFOP-TESS TOI/CTOI source-snapshot tooling, a TIC-level
reference-pool inventory, and a frozen provisional four-target FP/EB
confounder manifest matched to existing TESS references by TESS magnitude and
shared sectors. The source snapshot preserves retrieval time, response
metadata, SHA-256, source row details, and distinct host/candidate TIC
identifiers. The four targets were selected without detector, BLS,
injection-recovery, or UERE outcomes.

The manifest structural validator passed with four targets and zero
structural errors. The metadata-only archive audit retrieved Exo.MAST listings
for all four targets and verified target identity for 26/26 returned TCE
metadata records. It resolved four unique DVR XML products by MAST observation
ID and found all 26 catalogue CSV endpoints available to metadata-only HEAD
requests. These results do not validate selected-sector light curves or
candidate identity.

The audit found a material archive-linkage limitation: only 2/26 DVT
filename contexts matched the requested TIC/search/sector context; 24/26
belonged to different search/sector contexts. A later review corrected the
initial RESFILE comparison: 25 RESFILE values name DVR XML files and one names
a DVT FITS file, so the latter is not comparable to a DVR XML filename. None
of the 25 DVR XML RESFILE strings literally matched the current MAST-resolved
DVR XML filename, but for the two exact DVT-context matches MAST resolved the
DVR XML by the exact DVT observation ID. This is an explicit resolution
method, not a silent substitution. The two records still require XML-level
`planetResults/@planetNumber` verification; the other 24 remain
different-context records. Full corrected findings are in
`docs/tess_fp_eb_reference_cohort_archive_audit.md`.

Consequently the four-target cohort remains provisional and must not enter
detector evaluation. Next work is exact selected-sector MAST light-curve
product retrieval and validation, investigation of RESFILE/product-manifest
mismatches, XML-level TCE identity checks where justified, independent
review of the source dispositions, and frozen evidence-packet provenance.
The archive audit is metadata-only; no CSV rows, XML products, or light curves
were downloaded by that workflow. It makes no claim about astrophysical
absence, natural-population completeness, or detector performance.

PR #31 (Gaia DR3 DataLink) is merged as software, but its live source
integration remains unvalidated because ESA reported archive maintenance;
no real Gaia product is counted as retrieved. Independent domain review, external reproduction,
mission-calibrated likelihoods, alternative detector comparisons, clean-room
reproduction, manuscript finalization, packaging/licensing, and archival
release remain outstanding.

## 2026-12-14 update — TESS FP/EB cohort v1.1 and matched-sector correction

The first target-side SPOC retrieval gate exposed a selection error in the v1.0
draft: three of the four proposed target/sector pairs had no public 120-second
SPOC products in the proposed sectors. The retrieval did not interpret these
archive states as non-detections. The MAST inventory recorded the actual
target-side available sectors, and the cohort was re-frozen as v1.1 with
product-aware shared-sector choices:

- TIC 349786918: sectors 4 and 5; matched to TIC 25155310 (TOI 114.01,
  KP/KP; Tmag difference 0.6427).
- TIC 233681149: sector 14; matched to TIC 198212955 (TOI 1242.01,
  PC/PC; Tmag difference 0.7943).
- TIC 237101326: sector 56; matched to TIC 235683377 (TOI 1442.01,
  CP/CP; Tmag difference 0.5339).
- TIC 233503636: sector 40; matched to TIC 198212955 (TOI 1242.01,
  PC/PC; Tmag difference 0.0074).

The v1.1 cohort manifest is
`data/manifests/tess_fp_eb_reference_cohort_v1_1.json`; matched reference
products are defined in
`data/manifests/tess_fp_eb_matched_reference_targets_v1_1.json`.
The prior v1.0 draft remains in the repository as an audit trail. The frozen
ExoFOP snapshot and target-side MAST inventory artifact hashes and run IDs are
preserved in the v1.1 manifest.

The matched-pair workflow passed for the v1.1 manifest in run
`49340944364`, artifact `16785640248` (ZIP SHA-256
`0bec2b1b67057d446c603044f7eed504cadbd5ec7b92e6d9657604754f2fd725`).
It retrieved and verified all four FP/EB targets, all three matched reference
targets, and ten public SPOC 120-second products. Each product passed FITS
TICID/SECTOR header checks, public-rights and SPOC-author checks, exposure
checks, PDCSAP flux-semantics checks, and FITS/CSV hash verification. The
MAST search-table `targetid` field was null for all ten products; FITS
headers independently verified exact target identity. Full product URIs and
hashes are preserved in
`data/manifests/tess_fp_eb_matched_pair_products_v1_1.json`.

The ten-product gate was revalidated after the v1.1 archive-audit provenance
fields were frozen (run `49345953889`, artifact `16786073652`; ZIP SHA-256
`d1caa1a6e6abb368aea81f2c67363602b44f2461def694ae6ee1df2e99c34dc8`). The
revalidation used the current v1.1 target/reference manifest hashes and is
recorded in the product provenance manifest.
The product gate is complete, but this does not resolve Exo.MAST TCE-to-DV
candidate identity or adjudicate source dispositions. A separate v1.1
metadata-only Exo.MAST audit passed in run `49344080659`, artifact
`16788520390` (ZIP SHA-256
`07d575caa1d548a28b243df27893747438eef42f2867b8d26f4d19a520337b3d`):
23 selected TCE metadata records had verified target identity; two DVT
filename contexts matched the requested TIC/search/sector context and 21
were different-context records. One RESFILE was DVT FITS (not comparable to
a DVR XML filename); the other 22 were DVR XML filenames, none a literal
match to the resolved XML filename. The two exact-context records are
eligible for the separate CSV/XML/planet-number linkage audit, not yet for
detector evaluation. PR #38 adds that follow-on audit. Do not begin
detector/UERE evaluation until exact TCE/XML identity checks and independent
source review are complete.

The reference roles do not supply labels to the detector. In particular,
TOI 1242.01 is PC/PC in the frozen ExoFOP source snapshot; that source status
must remain visible and must not be silently upgraded to a confirmed-planet
label. The four FP/EB targets remain purposive astrophysical confounders, not
signal-free negative controls or a representative TESS sample.

## 2026-12-14 update: exact-context TCE CSV / DV XML linkage

The follow-on archive-linkage audit passed its identity-context gate for two
records (run `49346657805`, artifact `16789187658`, ZIP SHA-256
`606ef379b88d2926147872bf97a3b014e6a05ff7ccf0c7f0ee951e4683d99a71`).
TIC 349786918 TCE 1 and TIC 233503636 TCE 1 each matched across target TIC,
TCE number / XML `planetNumber`, search identifier, sector range, MAST data
URI, and downloaded XML hash; both all-transits fits converged.

Both retain the strict `same_search_context_with_measurement_conflict`
status because the duration difference exceeds the predeclared
`1e-6 hour` tolerance. The differences are 3.718e-6 and 3.298e-6 hours;
both pairs round identically at the CSV's five-decimal precision and are
within three reported reference uncertainties. The tolerance and strict
audit status were not relaxed. The diagnostic classifies both as
precision-limited only, with zero material or unresolved measurement
conflicts.

Twenty-one different-context records were skipped: 14 for TIC 233681149 and
7 for TIC 237101326. These are unresolved archive links, not astrophysical
non-detections. The durable evidence is in
`data/manifests/tess_fp_eb_exact_context_tce_linkage_v1_1.json` and
`docs/tess_fp_eb_exact_context_tce_linkage.md`.

This is partial archive-record correspondence, not planet confirmation,
false-positive adjudication, or detector validation. Independent scientific
review remains outstanding, and detector/UERE evaluation is not authorized.


## 2026-12-16 update — source-scoped catalogue membership and matched-candidate frame

PR #39 is merged. It adds a source-scoped ExoFOP TOI/CTOI membership audit
with snapshot hashes, source row references, duplicate-TIC checks, and an
explicit `no_matching_entry_in_these_two_exofop_snapshots` status. A missing
entry is not labelled an astrophysical negative or a quiet star.

PR #42 is merged as `5a860f0f0abf92cc757ed5ad07c2e80857dabf50`. It adds a
count-first, paged MAST TIC sampling-frame builder, safety limits, raw query
response retention, request/query provenance, SHA-256 hashes, and regression
tests. The Python 3.10, 3.11, and 3.12 regression suites passed. It does not
choose default stellar cuts or create quiet-star labels.

PR #44 is merged as `fc99ed45376943a6f863cd19def7fd7ba2e1bce1`. It adds a
count-first NASA Exoplanet Archive PSCompPars TAP snapshot and TIC membership
audit, retaining exact ADQL and response hashes. The audit records
non-controversial PSCompPars row membership only. A non-match is not evidence
of no planet, no signal, or a quiet star. The Python 3.10, 3.11, and 3.12
regression suites passed.

The next implementation branch adds position-constrained TIC sampling through
the standard MAST filtered TIC count and data-only services. It applies a
conservative RA/Dec bounding box and then an exact spherical cone filter
locally. The separate MAST position-filtered endpoint returned a generic
request error during a documented-example smoke test, while the standard
all-sky filtered TIC service passed its smoke test (count response parsed as
946). The L 98-59 (TIC 307210830) matched-candidate screen uses a 5-degree cone
and broad stellar-parameter intervals (Teff 3200–3700 K, logg 4.6–5.3,
Tmag 8.4–10.4); it excludes the anchor TIC from the written candidate frame
while preserving raw query responses. The anchor metadata and TESS Sectors
2/5 are documented by the NASA TESS Science Support Center TPF tutorial.
The final candidate-frame query has not yet completed successfully. This is
only a candidate-frame protocol; a nearby TIC is not guaranteed to share a
camera, CCD, sector, cadence, or usable product.

**Current scientific state:** no new quiet-star comparison targets have been
selected, verified, or scored by these catalogue tools. The next gates remain
TOI/CTOI and confirmed-planet membership review, TCE/DV and false-positive/
eclipsing-binary checks, exact public SPOC product verification, target-level
injection-recovery, and independent selection review. Even after those gates,
a catalogue non-match or a pipeline non-detection is scoped evidence, not
proof of physical absence. Detector comparisons must wait until the target
manifest and products are frozen.
