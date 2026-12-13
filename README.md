# THE UNSEEN — research prototype

THE UNSEEN is an evidence-reasoning research prototype for astronomical signal searches. It separates observation quality from upstream detector results and limits interpretation to a declared search scope. It is not a validated astronomical discovery system.

The repository preserves the legacy synthetic V3 benchmark and model, TESS pilot and injection/recovery work, UERE, standardized mission adapters, and the newer IB1 independent benchmark. See [`docs/architecture.md`](docs/architecture.md) for component boundaries, [`docs/closeout_status.md`](docs/closeout_status.md) for ordered phase status, and [`docs/nasa_tess_operational_readiness.md`](docs/nasa_tess_operational_readiness.md) for the evidence-backed NASA/TESS use case and next validation gates.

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

No Gaia epoch-photometry product was retrieved. The source service returned a maintenance page, so availability for this target remains unresolved. Gaia photometry is not treated as interchangeable with Kepler or TESS light curves. The legacy mission-labelled experiment is simulated data.

The real-data source log records query parameters, product IDs, URIs, hashes, and processing choices in [`docs/real_data_source_log.md`](docs/real_data_source_log.md). Raw products are excluded from version control. Restore them and reproduce the standardized evidence workflow using [`docs/reproducibility.md`](docs/reproducibility.md).

## NASA/TESS operational-readiness work

MAST retains prior and replacement versions of some TESS TCE statistics files. THE UNSEEN now has an experimental candidate-level evidence adapter for SPOC DV XML, but no semantically validated CSV candidate-row adapter or validated TCE benchmark. The proposed first use remains an evidence-completeness and provenance record for human review, alongside—not in place of—existing TCE triage and candidate-vetting tools. The roadmap defines the temporal-data, label, holdout, baseline, human-time, and independent-review gates.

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

## UERE and data formats

UERE accepts standardized evidence, rejects unexpected input fields, and keeps missing measurements distinct from measured poor quality. It only supports scoped absence when an explicit complete profile permits that conclusion. The five outcomes and profile rules are documented in [`docs/uere_reasoning.md`](docs/uere_reasoning.md). The field-level data reference is in [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md).

### TESS SPOC DV XML evidence card

A separate adapter reads a local TESS SPOC Data Validation Results XML product and creates a UERE evidence card for one selected TCE:

```bash
python -m unseen.tess_dvr_xml_adapter --xml path/to/tess_target_dvr.xml.gz --planet-number 1 --output data/processed/uere/tess_dvr_case.json
```

It extracts the TPS period, trial pulse duration, multiple-event statistic, converged fitted depth (when valid), and available DV diagnostic inventory. It does **not** infer observation completeness, sensitivity, cadence, or gaps from the DV XML; those remain unknown. A TCE is an upstream pipeline detection, not a planet confirmation. See [the adapter contract and limits](docs/tess_dvr_xml_adapter.md). This is a candidate-evidence adapter, not a non-detection catalogue or a real-data benchmark.

For a public archive product, download by its exact MAST dataURI and build the card in one reproducible step (the example URI is from the STScI L98-59 tutorial):

```bash
python -m unseen.download_tess_dvr_product \
  --data-uri "mast:TESS/product/tess2019141104532-s0012-s0012-0000000307210830-00219_dvr.xml" \
  --xml-output data/raw/tess_dv/l98_59_sector12_dvr.xml \
  --planet-number 1 \
  --card-output data/processed/uere/l98_59_sector12_evidence.json \
  --manifest-output data/processed/uere/l98_59_sector12_download_manifest.json
```

The downloader requires MAST network access, validates the XML before replacing the destination, and records the exact URI, retrieval timestamp, and file hash. Retrieval time is not first-public-availability evidence. A manual [real-MAST integration workflow](.github/workflows/tess-mast-integration.yml) downloads this example and checks the evidence boundaries; it is not considered passed until someone runs it successfully on the branch. The checked-in unit fixture is not a substitute.

## Tests and current status

Run the regression suite and compile check from the project root:

```bash
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

The latest GitHub Actions verification passed editable installation, compilation, the full regression suite, and the IB1 stratification command on Python 3.10, 3.11, and 3.12. The five-seed IB1 robustness analysis also passed on Python 3.12. The experimental TESS DV XML evidence adapter has passed one real MAST DVR XML parse for TIC 307210830 (Sector 12, TCE 1); the exact product hash and evidence boundaries are recorded in [the integration result](results/real_data/tess_dvr_l98_59_sector12_integration.json). Matching XSD conformance remains pending because the exact schema asset for this product has not yet been retrieved. The TCE CSV inventory remains metadata-only; there is no CSV candidate-row adapter or TCE outcome benchmark. Passing tests do not establish scientific validity. Realistic alternative-physics/instrument-model robustness, broader real-data evaluation, mission-calibrated follow-up, remaining legacy reproduction work, release packaging and authorship, public archival release, and independent scientific review remain open. Expert invitations have been sent, but neither reviewer has accepted. No release DOI exists, and no agency endorsement is claimed.

Development history is in [`CHANGELOG.md`](CHANGELOG.md). Contribution and data-handling guidance is in [`CONTRIBUTING.md`](CONTRIBUTING.md). License scope is documented in [`docs/licensing.md`](docs/licensing.md): MIT for original project software and CC BY 4.0 for four generated IB1.0 files. The notices exclude archive products, legacy model files, and private data.


### Separate synthetic observation-shift stress test (IB1-OOD1)

Generate a new test-only stress set from a different observation-condition and detector-noise process, then evaluate it with the frozen IB1 profile:

```bash
python -m unseen.generate_ib1_ood_stress --per-family 250 --seed 20261213
python -m unseen.evaluate_independent_benchmark --dataset-dir data/benchmark/ood_stress_v1 --split test --profile configs/independent_benchmark_uere_profile.json --output results/independent_benchmark/ib1_ood_stress_evaluation.json
```

This is a synthetic out-of-generator stress test, not real-astronomy generalisation. In the 1,000-case run, accuracy was 0.996 but balanced accuracy was 0.7993 and macro F1 0.7983; UERE made zero false-absence predictions but also recovered neither of the two scoped-absence labels (recall 0/2). The label oracle and frozen UERE profile use different quality thresholds, which is documented alongside the full confusion matrix in [IB1-OOD1](docs/ib1_ood_stress.md) and [the saved results](results/independent_benchmark/ib1_ood_stress_summary.json). Do not tune the frozen profile on this test set.
