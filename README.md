# THE UNSEEN — research prototype

THE UNSEEN is an evidence-reasoning research prototype for astronomical signal searches. It separates observation quality from upstream detector results and limits interpretation to a declared search scope. It is not a validated astronomical discovery system.


## Current validation and release status (2026-12-20)

The merged-main regression suite passed on Python 3.10, 3.11 and 3.12. The paired TESS BLS/TLS experiment completed on nine observations (81 injections; 36 robustness variants), and the expanded archive audit verified 147 public SPOC 120-second products across 44 sectors for eight candidate targets. These are conditional engineering/validation results, not calibrated population completeness or false-alarm performance. No quiet-star controls are admitted and independent astronomical review remains outstanding. See [the updated technical report](docs/research_report_draft.md), [validation and release status](docs/scientific_validation_and_release.md), and the [machine-readable result summary](results/real_data/tess_paired_detector_comparison_2026-12-20_summary.json). Review requests are tracked in [issue #58](https://github.com/0ssy/THE_UNSEEN/issues/58).

The active research direction is now a focused empirical calibration study of long-period TESS event recovery against the Kepler-derived TIaRA detection-probability curve. The development protocol and explicit claim boundaries are in [the TESS TIaRA transfer calibration plan](docs/tess_tiara_transfer_calibration.md); the initial 11-target Cycle 1/Cycle 3 run is a feasibility pilot only, not a representative completeness result.

The repository preserves the legacy synthetic V3 benchmark and model, TESS pilot and injection/recovery work, UERE, standardized mission adapters, and the newer IB1 independent benchmark. See [`docs/architecture.md`](docs/architecture.md) for component boundaries, [`docs/closeout_status.md`](docs/closeout_status.md) for ordered phase status, and [`docs/nasa_tess_operational_readiness.md`](docs/nasa_tess_operational_readiness.md) for the evidence-backed NASA/TESS use case and next validation gates.

The [L 98-59 matched-candidate screen](docs/tess_matched_control_selection_protocol.md) documents a position-constrained TIC candidate frame; it is explicitly not a quiet-star label or final cohort.

## Install

Python 3.10 or later is required.

```bash
python -m venv .venv
# macOS/Linux:
. .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
```

The editable install registers the IB1 generator and evaluators plus the mission-adapter commands. `requirements-lock.txt` records a pinned dependency snapshot for Python 3.12 on Linux aarch64. `pyproject.toml` specifies lower-bound constraints, so a fresh install without the lock file may resolve newer compatible versions.

## Legacy synthetic V3 quickstart

Generate legacy public scenarios and separate hidden labels:

```bash
python -m unseen.generate_dataset --n 500 --seed 42
python -m unseen.evaluate
```

The generator writes `data/processed/scenarios.jsonl` and `data/processed/labels.jsonl`. Do not provide the label file to the reasoning system. The V3 simulator is not a validated TESS or other mission instrument model. Its outcomes use a legacy label vocabulary documented in [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md).

## Independent benchmark IB1.0

The frozen benchmark in `data/benchmark/independent_v1/` separates public evidence from hidden labels and truth. Its partitions hold out scenario families. Generation details, the oracle, leakage checks, held-out metrics, and limitations are in [`docs/benchmark.md`](docs/benchmark.md).

Generate a separate copy without overwriting the frozen build:

```bash
mkdir -p tmp
python -m unseen.generate_independent_benchmark \
  --per-family 250 --seed 20261205 \
  --output-dir ./tmp/ib1-reproduction
```

Run the UERE test evaluation and simple baselines:

```bash
python -m unseen.evaluate_independent_benchmark --split test
python -m unseen.evaluate_independent_baselines --seed 20261208
```

The current UERE accuracy is 0.934 on 500 held-out IB1 cases. The fixed rule and Random Forest score 0.794 and 0.870 accuracy. These are synthetic simulator results, not astronomical or mission-performance results. UERE emits categorical confidence rather than class probabilities.

Measure variation across five new random draws from the same seven IB1 scenario families:

```bash
python -m unseen.evaluate_ib1_seed_sensitivity
```

This is within-simulator seed sensitivity, not validation on new scenario families or real astronomical observations.

The current five-seed and stratified analysis snapshot is recorded in [`ib1_analysis_summary.json`](results/independent_benchmark/ib1_analysis_summary.json). UERE mean accuracy across the five draws was 0.9124 (population SD 0.0148); these samples use the same seven scenario families and do not establish new-family or astronomical generalisation.

A separately versioned OOD1.1 stress set preserves the four observation-shift regimes while adding a profile-compatible anchor stratum, so scoped-absence recall can be measured under the frozen profile. OOD1.0 remains frozen as the deliberately unattainable profile-transfer case. See [the OOD stress evaluation design](docs/ib1_ood_stress.md).

Inspect performance across observation conditions and review individual errors without tuning the frozen profile:

```bash
python -m unseen.analyze_ib1_stratification
```

The output is a post-hoc descriptive analysis of the same held-out test cases, not an additional independent test.

Evaluate the existing next-observation heuristic on the same held-out families:

```bash
python -m unseen.evaluate_follow_up_ib1 --split test --seed 20261208
```

Its result and limits are recorded in [`docs/follow_up_evaluation.md`](docs/follow_up_evaluation.md). IB1 does not model follow-up measurements, detector outcomes, or information gain.

## Mission adapters and real archive products

TESS, Kepler, and Gaia adapters emit the common UERE evidence schema. Adapter contracts are in [`docs/mission_adapters.md`](docs/mission_adapters.md). One public Kepler Q1 product and one public TESS Sector 14 product for the catalog-crossmatched Kepler-10 target were adapted and assessed by UERE. This is a descriptive archive coverage/cadence comparison, not a paired transit search or mission-performance comparison.

The previous Gaia TAP attempt returned a maintenance page and did not establish epoch-photometry availability. A new `unseen.fetch_gaia_epoch_photometry` command now targets the correct ESA Gaia DR3 DataLink/Massive Data service, preserves the raw ZIP and CSV hashes, and feeds the Gaia evidence adapter with its retrieval manifest. A live integration workflow is being run on the Gaia DR3 source cross-matched to Kepler-10 (`2132155017099178624`); until it passes and its artifact is inspected, no real Gaia product is claimed. Gaia photometry is not treated as interchangeable with Kepler or TESS light curves. See [the Gaia DataLink retrieval protocol](docs/gaia_dr3_epoch_photometry.md). The legacy mission-labelled experiment is simulated data.

The real-data source log records query parameters, product IDs, URIs, hashes, and processing choices in [`docs/real_data_source_log.md`](docs/real_data_source_log.md). Raw products are excluded from version control. Restore them and reproduce the standardized evidence workflow using [`docs/reproducibility.md`](docs/reproducibility.md).

## Multi-target blind TESS injection-recovery cohort

The earlier TESS injection pilot used one target, one deterministic epoch per configuration, and a local period search around the injected period. A separate cohort workflow now supports user-selected public MAST downloads, manifest-driven preprocessing, multiple targets/observations, random injection epochs, and a blind BLS period search over a fixed range. The evaluator reports exact-period matches separately from incremental recovery; an incremental recovery requires no exact baseline match and a positive BLS-power change:

```bash
python -m unseen.fetch_tess_cohort \
  --target-manifest data/manifests/tess_cohort_targets_pilot.example.json \
  --output-dir data/raw/tess_cohort/pilot \
  --sector-ids 1 2 3 4 5

python -m unseen.preprocess_tess_cohort \
  --manifest data/raw/tess_cohort/pilot/raw_cohort_manifest.json \
  --output-dir data/processed/tess_cohort/pilot

python -m unseen.evaluate_tess_injection_cohort \
  --manifest data/processed/tess_cohort/pilot/processed_cohort_manifest.json \
  --output data/processed/tess_cohort/pilot/injection_recovery_results.json \
  --periods-days 2 4 7 --depths 0.001 0.003 0.005 \
  --epochs-per-configuration 5 --seed 20261220
```

The example manifest contains only the existing TIC 25155310 five-sector pilot and is a pipeline smoke test, not a multi-target result. Add independently selected targets and record each selection rationale before making cohort-level claims. The blind BLS power is not a calibrated false-alarm probability, and these injections do not establish universal mission completeness. See [the cohort workflow and scientific limits](docs/tess_injection_cohort.md).

The source-scoped [TESS catalogue membership audit](docs/tess_catalogue_membership_audit.md) compares an independently prepared TIC sampling frame with frozen ExoFOP TOI/CTOI snapshots. A missing row is explicitly limited to those snapshots and is never treated as an astrophysical negative or a completed quiet-star control. The [MAST TIC sampling-frame builder](docs/mast_tic_sampling_frame.md) adds count-first, paged TIC retrieval with query and response hashes; its filters remain researcher-defined. The [NASA Exoplanet Archive membership audit](docs/nea_tic_membership_audit.md) cross-checks TIC IDs against the non-controversial PSCompPars snapshot without treating non-matches as astrophysical negatives.

A separate five-target reference-diversity pilot manifest is now available at [tess_cohort_reference_diversity_pilot.example.json](data/manifests/tess_cohort_reference_diversity_pilot.example.json). It includes confirmed planet hosts, a literature-confirmed off-target false-positive case, a TCE-only record, and the existing project pilot. It is a purposive smoke-test sample, not a representative cohort or calibrated completeness benchmark. The [real-data pilot workflow](.github/workflows/tess-multitarget-real-pilot.yml) preserves unavailable targets as archive-availability states and uploads processed light curves and aggregate results only. The live MAST run completed on 2026-12-13 with five targets, nine public 120-second SPOC products, and 90 blind injection trials; all products used the verified PDCSAP_FLUX FITS column. The pilot yielded 38 exact-period recoveries, 14 harmonic aliases, and 38 non-recoveries. These are descriptive results for this purposive sample, not TESS-wide performance. See the [checked-in result and product-hash summary](results/real_data/tess_reference_diversity_pilot_2026-12-13.json) and [detailed interpretation](docs/tess_injection_cohort.md). The live workflow is manually dispatched to avoid repeated archive downloads.

### Expanded 11-target real-light-curve pilot

A follow-on manifest adds six independent literature-documented TIC targets and selected 120-second SPOC sectors to the original five-target set. The workflow retrieves up to two products per target, verifies PDCSAP_FLUX, and repeats the same blind injection-recovery protocol. It requires at least seven targets overall and at least four of the six additions. Reference labels remain provenance only; the added planet-host targets do not constitute signal-free negative controls. This remains a purposive injection-recovery stress pilot, not a representative sample or natural-population completeness estimate. See [the expanded pilot protocol](docs/tess_expanded_11_target_injection_pilot.md), [the manifest](data/manifests/tess_expanded_11_target_injection_pilot.example.json), and [the dedicated workflow](.github/workflows/tess-expanded-11-target-injection-pilot.yml). The first live run retrieved all 11 targets and 21 public 120-second SPOC products, verified PDCSAP_FLUX for every product, and evaluated 198 eligible injections: 75 exact recoveries, 32 harmonic aliases, and 91 non-recoveries. Per-target variation is large, and each configuration used only two random epochs. The full breakdown and product hashes are recorded in [the first-run summary](results/real_data/tess_expanded_11_target_injection_pilot_2026-12-13_summary.json). A ten-epoch random-phase replication on the exact same 21 FITS/processed products completed 990 additional trials: 400 exact recoveries (40.4%), 160 aliases (16.2%), and 430 misses (43.4%). The per-target breakdown and cross-run hash comparison are in [the replication summary](results/real_data/tess_expanded_11_target_injection_phase_replication_2026-12-13_summary.json) and [replication protocol](docs/tess_expanded_11_target_injection_replicate.md).

## NASA/TESS operational-readiness work

MAST retains prior and replacement versions of some TESS TCE statistics files. THE UNSEEN now includes an experimental TESS SPOC DV XML adapter that builds a candidate-level evidence card for one selected TCE, and a version-locked TCE CSV row adapter for one exact current 123-column schema. The sampled 29-column legacy schema is recognized but remains unsupported pending a version-matched field crosswalk. Both adapters preserve upstream candidate status and leave observation coverage, sensitivity, noise, cadence, gaps, and event-window coverage unknown when their source products do not provide them. A TCE is not a planet confirmation. No TCE non-detection catalogue or outcome benchmark exists. The proposed first use remains an evidence-completeness and provenance record for human review, alongside—not in place of—existing TCE triage and candidate-vetting tools. The roadmap defines the temporal-data, label, holdout, baseline, human-time, and independent-review gates.

Inventory the MAST TCE archive without saving candidate rows:

```bash
python -m unseen.tess_tce_archive_inventory
```

The command stores only directory, HTTP, preamble, and column-schema metadata under ignored `data/raw/`. Product creation and server-modification timestamps alone do not establish when an analyst first had access.

Build a schema registry and conservative point-in-time availability audit from that metadata-only inventory:

```bash
python -m unseen.tess_tce_provenance_audit --inventory data/raw/tess_tce_archive_inventory/archive_inventory.json --decision-time 2021-05-13T00:00:00Z
```

The audit groups exact header layouts and flags same-filename schema changes. It treats first public availability as unknown unless an explicit evidence ledger supports the timestamp; `Created Date` and HTTP `Last-Modified` remain diagnostic only. See [TCE schema and provenance audit](docs/tess_tce_provenance_audit.md).

## TESS cross-product evidence bundle

Once separate CSV and DV XML cards have been generated, they can be packaged at target level:

```bash
unseen-build-tess-cross-product-bundle \\
  --csv-card data/processed/uere/tess_tce_csv_evidence_card.json \\
  --xml-card data/processed/uere/tess_dvr_evidence_card.json \\
  --output data/processed/uere/tess_cross_product_evidence_bundle.json
```

The bundle requires exact matching TIC identifiers and preserves both full evidence cards, investigation IDs, product hashes, and assessments. It deliberately reports candidate correspondence as `not_established`: a shared target does not prove that two product records refer to the same TCE. It does not merge measurements, overwrite provenance, infer first-public availability, or fill missing observation metrics. See [the cross-product bundle contract](docs/tess_cross_product_bundle.md).

## TESS Exo.MAST archive cross-reference

The target-level bundle deliberately does not claim that the CSV row and DV XML record are the same TCE. THE UNSEEN now has a live audit that checks the exact target/sector/TCE context against Exo.MAST, resolves the linked DVR XML through the MAST product manifest, and compares the CSV, XML, and Exo.MAST fit measurements:

```bash
unseen-audit-tess-exomast-reference \\
  --tic-id 24265684 \\
  --tce-number 1 \\
  --sector s0001-s0001 \\
  --output data/processed/uere/tess_exomast_cross_reference.json
```

The audit first checks the exact entry in the current Exo.MAST TCE listing, then retrieves TCE metadata only when listed. It records response hashes and target identity; service unavailability is not interpreted as absence. Even a successful listing is an archive-context cross-reference, not proof of same-candidate identity across pipeline runs. See [the Exo.MAST audit contract](docs/tess_exomast_cross_reference.md).

## Exact MAST TESS DV XML product resolution

Exo.MAST returns a `RESFILE` filename for a listed target/sector/TCE. Resolve that exact filename through the MAST product manifest before downloading:

```bash
unseen-resolve-tess-dvr-product \\
  --tic-id 24265684 \\
  --expected-filename "EXACT_RESFILE_FROM_EXOMAST" \\
  --output data/processed/uere/tess_mast_dvr_product_resolution.json
```

The resolver first tries the exact Exo.MAST `RESFILE`, then can use the exact DVT observation ID to locate the corresponding `_dvr.xml` product in the MAST manifest if the `RESFILE` string differs. It still requires one unique manifest row and dataURI; it never constructs a URI or chooses a similar product. The live cross-reference workflow records the filename mismatch and, when the exact observation-linked XML is available, parses it and builds the matching CSV/XML evidence bundle. See [the MAST product resolver contract](docs/tess_mast_dvr_product_resolver.md).

## Multi-target Exo.MAST archive reference audit

The same archive cross-reference is now exercised across the five targets and selected sectors from the existing TESS reference-diversity pilot:

```bash
unseen-audit-tess-exomast-cohort \\
  --manifest data/manifests/tess_exomast_reference_cohort.example.json \\
  --timeout 20 \\
  --max-tce-entries-per-target 25 \\
  --output data/processed/uere/tess_exomast_reference_cohort_audit.json
```

This metadata-only audit checks Exo.MAST TCE listings, target identity, DVT observation IDs, and MAST DVR XML product availability. It parses the DVT filename's embedded TIC, search identifier, and sector range and compares them with the requested TCE context; the filename does not encode the TCE planet number, so even an exact file-context match is not candidate identity. In the corrected five-target audit, 73 returned DVT observation IDs resolved to five unique XML files, but only five records matched the requested TIC/search/sector context and 68 pointed to a different search and/or sector. The catalogue-level TCE statistics CSV endpoint was checked separately with HTTP HEAD: all 73 records returned HTTP 200 across 16 unique CSV URLs, without downloading CSV rows. These are current availability and file-context checks, not first-public-availability evidence or same-candidate validation. The audit distinguishes TCE-record counts from unique products and never infers physical absence from missing archive records. The manifest excludes the reference-status labels used by the separate injection-recovery pilot. See [the cohort audit contract](docs/tess_exomast_reference_cohort.md).

The expanded 11-target archive audit is now complete. It retrieved 137 target-verified TCE metadata records and resolved them to 11 unique DVR XML dataURIs; only 13 records matched the requested TIC/search/sector filename context, while 124 referred to a different search and/or sector context. Catalogue-level CSV HEAD requests returned available for 135/137 records across 34 URLs, with two requests unverified. All 137 Exo.MAST RESFILE strings differed from the current MAST manifest filenames, so the audit preserves that discrepancy while resolving by DVT observation ID. Two target lists were capped at 25 entries. These are metadata-only archive results, not candidate validation or non-detection labels. See the [expanded cohort results and per-target breakdown](results/real_data/tess_exomast_expanded_reference_cohort_2026-12-13_summary.json) and [expanded cohort protocol](docs/tess_exomast_expanded_reference_cohort.md).

An expanded, independently versioned 11-target cohort is now being audited separately. It preserves the original five-target baseline and adds six literature-documented TOI hosts (TOI-451, TOI-206, TOI-203, TOI-269, TOI-1452, and TOI-1242) with their published TESS sector coverage. The new manifest supplies no TOI dispositions or planet labels to the audit; it only broadens archive metadata coverage across independent targets. See the [expanded cohort protocol](docs/tess_exomast_expanded_reference_cohort.md) and [expanded manifest](data/manifests/tess_exomast_expanded_reference_cohort.example.json).

## TESS same-search candidate product linkage audit

For a real TESS example, THE UNSEEN now checks the CSV card, DV XML card, Exo.MAST TCE metadata, and exact MAST product/download provenance together:

```bash
unseen-audit-tess-tce-candidate-linkage \
  --csv-card data/processed/uere/tess_24265684_csv_card.json \
  --xml-card data/processed/uere/tess_24265684_dvr_card.json \
  --exomast-audit data/processed/uere/tess_exomast_cross_reference.json \
  --mast-resolution data/processed/uere/tess_mast_dvr_product_resolution.json \
  --mast-download-manifest data/processed/uere/tess_24265684_dvr_manifest.json \
  --output data/processed/uere/tess_candidate_linkage_audit.json
```

The GitHub Actions workflow is parameterized for manual runs: supply the exact TIC, sector range, TCE number, and TCE CSV URL. The adapter can select the row by exact `tceid` or by the paired TIC plus TCE number; ambiguous matches are rejected. It validates the archive URL and retains the strict current-schema gate; see the [reusable workflow instructions](docs/tess_tce_candidate_linkage.md#reusable-live-workflow). The audit requires agreement on TIC, sector range, TCE number, search identifier, exact MAST product URI, downloaded XML hash, converged all-transits fit, and mapped fit measurements. It keeps CSV max-single-event sigma distinct from Exo.MAST MAXSES (which matches XML maxSesInMes in the sampled product), and its numeric tolerances are provisional for each tested product pair. It keeps the TPS candidate ephemeris distinct from the later DV all-transits-fit ephemeris. A passing result supports a same-search TCE product link for that archive example; it is not a planet confirmation or independent validation. The first live TIC 24265684 / Sector 1 / TCE 1 result passed all 8 identity checks, 5 fit comparisons, 3 candidate-statistic comparisons, and 7 Exo.MAST header comparisons; see the [checked-in summary](results/real_data/tess_tce_candidate_linkage_tic24265684_sector1_summary.json) and [linkage audit contract](docs/tess_tce_candidate_linkage.md). A second pull-request integration now exercises TIC 346418409 / TCE 1 / sectors 14–86 with exact multi-sector filename matching and TIC/TCE row selection. Its corrected run passed all eight identity checks and all three candidate-statistic checks, but only two of five fit comparisons and four of seven Exo.MAST measurement comparisons met the current strict tolerances; the result remains a measurement conflict, not a supported candidate link. The three strict fit differences also round to the same values at the CSV values' shortest decimal representations, and all are within three times the corresponding XML fit uncertainties (the period difference is about 1.13 reported uncertainties). These diagnostics are descriptive only; they do not change tolerances or status. A follow-on multi-TCE workflow has now audited TCE 2–4 from the same TIC/search/sector product: all three passed 8/8 identity checks, 5/5 fit comparisons, 7/7 Exo.MAST comparisons, and 3/3 candidate-statistic comparisons. Together with TCE 1, the within-product cohort has three supported same-search candidate links and one strict-comparison conflict. This tests multiple planet numbers within one product, not independent multi-target validation. See the [multi-TCE cohort contract](docs/tess_multi_tce_product_cohort.md) and [durable derived summary](results/real_data/tess_multi_tce_product_cohort_tic346418409_sector14_86_summary.json).

## TESS SPOC TCE CSV evidence card

The schema-locked CSV adapter reads one selected row from a local MAST TCE statistics CSV:

```bash
python -m unseen.tess_tce_csv_adapter \\
  --csv data/raw/tess_tce_stats.csv \\
  --tce-id "EXACT_TCE_ID_FROM_THE_FILE" \\
  --source-url "https://archive.stsci.edu/missions/tess/catalogs/tce/EXACT_FILE.csv" \\
  --output data/processed/uere/tess_tce_evidence_card.json
```

Only the exact current 123-column header fingerprint is supported. The sampled 29-column legacy header is recognized but rejected until its field mapping is separately reviewed. The adapter maps documented DV all-transits-fit fields only when the fit is converged, keeps MES distinct from model-fit SNR, and leaves observation completeness, sensitivity, noise, cadence, gaps, and event coverage unknown. A TCE is an upstream detection, not a planet confirmation or a non-detection record. See [the adapter contract](docs/tess_tce_csv_adapter.md) and [the real-row smoke-test summary](results/real_data/tess_tce_csv_adapter_tic24265684_sector1_summary.json).

## TESS SPOC DV XML evidence card

A separate experimental adapter reads a local TESS SPOC Data Validation Results XML product and builds a UERE evidence card for one selected TCE:

```bash
python -m unseen.tess_dvr_xml_adapter \\
  --xml path/to/tess_target_dvr.xml.gz \\
  --planet-number 1 \\
  --output data/processed/uere/tess_dvr_case.json
```

For a public archive product, retrieve by its exact MAST dataURI and build the card with the reproducible downloader:

```bash
python -m unseen.download_tess_dvr_product \\
  --data-uri "mast:TESS/product/tess2019141104532-s0012-s0012-0000000307210830-00219_dvr.xml" \\
  --xml-output data/raw/tess_dv/l98_59_sector12_dvr.xml \\
  --planet-number 1 \\
  --card-output data/processed/uere/l98_59_sector12_evidence.json \\
  --manifest-output data/processed/uere/l98_59_sector12_download_manifest.json
```

The parser passed a real MAST integration for one public product (TIC 307210830, Sector 12, TCE 1). It extracts available target/TCE fields and DV diagnostics, records product hashes, and leaves observation completeness, sensitivity, noise, cadence, and gaps unknown when absent. The matching XSD validation remains pending, and one product does not establish compatibility across all archive revisions. A TCE is not a confirmed planet; this is not a non-detection catalogue or benchmark. See [the adapter contract](docs/tess_dvr_xml_adapter.md) and [the recorded integration result](results/real_data/tess_dvr_l98_59_sector12_integration.json).

## UERE and data formats

UERE accepts standardized evidence, rejects unexpected input fields, and keeps missing measurements distinct from measured poor quality. It only supports scoped absence when an explicit complete profile permits that conclusion. The five outcomes and profile rules are documented in [`docs/uere_reasoning.md`](docs/uere_reasoning.md). The field-level data reference is in [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md).

### Bayesian follow-up information-gain experiment

A separate synthetic follow-up experiment now models new scalar measurements and posterior updates for IB1 primary non-detections:

```bash
python -m unseen.generate_independent_benchmark --per-family 250 --seed 20261205
python -m unseen.evaluate_bayesian_follow_up_ib1 --split test --seed 20261214 --budget 3 --draws 64
```

Its expected information gain uses a particle posterior over signal depth and event count under an explicit simplified IB1 likelihood and prior; it is not a real-mission observing optimizer. The first run is summarized in [the single-run results](results/independent_benchmark/ib1_bayesian_follow_up_summary.json). A five-dataset-seed sensitivity run found a lower mean Brier score for EIG than random in all five seeds (0.0319 vs 0.0600), but the comparison is descriptive, uses more of the shared synthetic budget on average, and remains within the same seven simulator families. See [the saved sensitivity results](results/independent_benchmark/ib1_bayesian_follow_up_seed_sensitivity_summary.json) and [the experiment assumptions](docs/bayesian_follow_up_information_gain.md).

The EIG evaluator also supports optional posterior-confidence and minimum-information-gain-per-cost stopping rules. These are uncalibrated sensitivity parameters, and confidence stopping is explicitly stress-tested under model mismatch; see [the Bayesian follow-up protocol](docs/bayesian_follow_up_information_gain.md).

A separate model-misspecification stress test keeps the policy's Gaussian likelihood fixed while changing the simulated follow-up outcome noise and signal strength. It compares matched, higher-noise and combined-mismatch scenarios over paired dataset seeds; see [the model-misspecification protocol](docs/bayesian_follow_up_model_misspecification.md).

## Tests and current status

Run the regression suite and compile check from the project root:

```bash
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

The latest GitHub Actions verification passed editable installation, compilation, all regression tests, and the IB1 stratification command on Python 3.10, 3.11, and 3.12. The five-seed IB1 analysis and the 1,000-case IB1-OOD1 synthetic stress evaluation also passed on Python 3.12. Passing tests do not establish scientific validity. New-family and alternative physical/instrument-model robustness, further real-data evaluation, mission-calibrated follow-up likelihoods and stopping thresholds, remaining legacy reproduction work, release packaging and authorship, public archival release, and independent scientific review remain open. Expert invitations have been sent, but neither reviewer has accepted. The TCE archive inventory remains metadata-only; the XML and CSV adapters now produce preliminary candidate-evidence cards from one product each, but no TCE non-detection catalogue, outcome benchmark, or mission-calibrated evaluation has been completed. No release DOI exists, and no agency endorsement is claimed.

Development history is in [`CHANGELOG.md`](CHANGELOG.md). Contribution and data-handling guidance is in [`CONTRIBUTING.md`](CONTRIBUTING.md). License scope is documented in [`docs/licensing.md`](docs/licensing.md): MIT for original project software and CC BY 4.0 for four generated IB1.0 files. The notices exclude archive products, legacy model files, and private data.

### Separate synthetic observation-shift stress test (IB1-OOD1)

Generate a new test-only stress set from a different observation-condition and detector-noise process, then evaluate it with the frozen IB1 profile:

```bash
python -m unseen.generate_ib1_ood_stress --per-family 250 --seed 20261213
python -m unseen.evaluate_independent_benchmark --dataset-dir data/benchmark/ood_stress_v1 --split test --profile configs/independent_benchmark_uere_profile.json --output results/independent_benchmark/ib1_ood_stress_evaluation.json
```

This is a synthetic out-of-generator stress test, not real-astronomy generalisation. In the 1,000-case run, accuracy was 0.996 but balanced accuracy was 0.7993 and macro F1 0.7983; UERE made zero false-absence predictions but also recovered neither of the two scoped-absence labels (recall 0/2). The label oracle and frozen UERE profile use different quality thresholds, which is documented alongside the full confusion matrix in [IB1-OOD1](docs/ib1_ood_stress.md) and [the saved results](results/independent_benchmark/ib1_ood_stress_summary.json). Do not tune the frozen profile on this test set.


## Predeclared TIC sampling and independent planet-catalogue cross-check

For a researcher-authored TIC query plan, use `unseen-build-tess-tic-query-plan-frame`. It performs a count-first MAST TIC query, enforces the declared result cap, verifies count/row agreement and unique TIC identifiers, and writes a hashed frame plus provenance manifest. This is a catalogue sampling frame, not a quiet-star cohort; see [the builder protocol](docs/tess_tic_sampling_frame_builder.md).

Cross-check the frozen frame against the NASA Exoplanet Archive PSCompPars confirmed-planet composite table with `unseen-audit-tess-exoplanet-archive-membership`. The audit retains exact TAP queries, raw CSV responses and hashes, and labels unmatched TIC IDs only as unmatched in that specific table snapshot. It does not establish planet-free or quiet targets; see [the audit protocol](docs/tess_exoplanet_archive_membership.md).


The two TICs retained by the L 98-59 matched-parameter screen have a separate [public SPOC product and Exo.MAST TCE availability audit](docs/tess_candidate_spoc_product_availability.md). It records exact public 120-second SPOC product URIs, sector metadata, FITS/CSV hashes, and source-scoped TCE listing states without interpreting missing products as astrophysical non-detections.


A broader [10-degree L 98-59 matched-parameter candidate pool](docs/tess_l98_59_expanded_control_frame.md) preserves the original stellar filters while increasing the candidate pool before detector outputs are examined. It includes source-scoped ExoFOP, PSCompPars and TESS-EBs v1.0 checks; it remains a candidate pool, not a quiet-star cohort.
