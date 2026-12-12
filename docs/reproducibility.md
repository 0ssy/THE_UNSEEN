# Reproducing THE UNSEEN experiments

These instructions use the project root as the working directory. They reproduce the frozen IB1 test results and the descriptive Kepler-10 archive-pair assessment. They do not reproduce a mission-performance measurement because the archive pair has no common detector search.

## Install the project

The package requires Python 3.10 or later. Create an isolated environment and install the declared project dependencies:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
```

The `requirements-lock.txt` file records a pinned snapshot for Python 3.12 on Linux aarch64. `pyproject.toml` defines lower-bound dependency constraints, so an editable install without the lock file resolves newer compatible package versions over time. Record Python and package versions when publishing a reproduction. The closeout verification used a new Python 3.12 environment and `pip install -e .`.

Run the software tests and compile check:

```bash
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

The latest GitHub Actions run passed all 44 tests and compiled all source and test modules on Python 3.10, 3.11, and 3.12 after clean editable installs. It also ran the frozen-test stratification analysis on all three versions and the five-seed analysis on Python 3.12. The earlier closeout smoke-tested the eight then-registered package commands. The pilot TESS adapter command runs its bundled analysis directly and does not expose a conventional `--help` option.

## Rebuild IB1 without overwriting the frozen build

IB1.0 is frozen under `data/benchmark/independent_v1/`. Regenerate a separate copy with its recorded seed:

```bash
mkdir -p tmp
python -m unseen.generate_independent_benchmark \
  --per-family 250 \
  --seed 20261205 \
  --output-dir ./tmp/ib1-reproduction
```

The generator records Python and NumPy versions in the manifest. Exact JSON byte hashes depend on the runtime and generation code; compare the resulting manifest and hashes rather than editing the frozen files.

Score the frozen test partition with UERE, baseline methods, and the follow-up heuristic:

```bash
mkdir -p tmp
python -m unseen.evaluate_independent_benchmark \
  --dataset-dir data/benchmark/independent_v1 \
  --split test \
  --profile configs/independent_benchmark_uere_profile.json \
  --output ./tmp/ib1_test_evaluation.json

python -m unseen.evaluate_independent_baselines \
  --dataset-dir data/benchmark/independent_v1 \
  --profile configs/independent_benchmark_uere_profile.json \
  --seed 20261208 \
  --output ./tmp/ib1_baseline_evaluation.json

python -m unseen.evaluate_follow_up_ib1 \
  --dataset-dir data/benchmark/independent_v1 \
  --split test \
  --seed 20261208 \
  --output ./tmp/ib1_follow_up_evaluation.json
```

The frozen test includes 500 cases from two held-out scenario families. Expected UERE accuracy is 0.9340. Expected majority, transparent-rule, and Random Forest accuracy is 0.3760, 0.7940, and 0.8700. The Random Forest uses training labels as supervised targets, not as features; test labels are joined for scoring after predictions are generated. All scores describe IB1's simulator.

Run the post-hoc observation-condition and case-level error analysis without tuning the frozen profile:

```bash
python -m unseen.analyze_ib1_stratification
```

The output is saved to `results/independent_benchmark/ib1_stratified_analysis.json`. It re-assesses the test evidence before opening labels and reports descriptive rank-quartile slices for six observation metrics. These slices are exploratory diagnostics of the same frozen test set, not new independent validation.

Measure seed sensitivity across five independently generated IB1 samples, keeping the family split fixed:

```bash
python -m unseen.evaluate_ib1_seed_sensitivity
```

This writes `results/independent_benchmark/ib1_seed_sensitivity.json` and does not overwrite the frozen IB1.0 build.

The two additional analysis commands also write detailed JSON outputs under `results/independent_benchmark/`: `ib1_stratified_analysis.json` and `ib1_seed_sensitivity.json`. Their checked aggregate snapshot is `ib1_analysis_summary.json`. The five-seed analysis was executed in CI on Python 3.12; the stratification command and regression suite were executed on Python 3.10, 3.11, and 3.12.

The follow-up output reports recommendation agreement with the IB1 quality rule and a deterministic quality-change budget experiment. It marks information gain as not estimable because no new measurements or detector outcomes are simulated. See [`benchmark.md`](benchmark.md) and [`follow_up_evaluation.md`](follow_up_evaluation.md) for metrics and interpretation.

## Restore the recorded Kepler and TESS FITS products

Raw archive products are excluded from version control. The source log contains the original query parameters, MAST product metadata, public-rights fields, product IDs, and hashes. Retrieve the same selected products into the paths expected by the following commands:

```bash
mkdir -p data/raw/kepler10_products/Kepler_Q1/mastDownload/Kepler/kplr011904151_lc_Q111111110111011101
a=$(pwd)/data/raw/kepler10_products/Kepler_Q1/mastDownload/Kepler/kplr011904151_lc_Q111111110111011101/kplr011904151-2009166043257_llc.fits
curl --fail --location 'https://archive.stsci.edu/missions/kepler/lightcurves/0119/011904151/kplr011904151-2009166043257_llc.fits' -o "$a"

mkdir -p data/raw/kepler10_products/TESS_S14/mastDownload/TESS/tess2019198215352-s0014-0000000377780790-0150-s
b=$(pwd)/data/raw/kepler10_products/TESS_S14/mastDownload/TESS/tess2019198215352-s0014-0000000377780790-0150-s/tess2019198215352-s0014-0000000377780790-0150-s_lc.fits
curl --fail --location 'https://mast.stsci.edu/api/v0.1/Download/file?uri=mast:TESS/product/tess2019198215352-s0014-0000000377780790-0150-s_lc.fits' -o "$b"
sha256sum "$a" "$b"
```

Expected SHA-256 values are `a47542bd31fa92111f280a29885f6fbe860f0956012b442f780ca6d2cc3a19c6` for Kepler Q1 and `cb3c03f56e27d7adbef81ac6f71dbb3159587af422a0b1f1d9325d710067f7b6` for TESS Sector 14. The products are selected archive observations for Kepler-10, identified through KIC 11904151, TIC 377780790, and Gaia DR3 source 2132155017099178624. Gaia is not a substitute for either light curve.

## Convert the archive products and assess them with UERE

The mission adapters and scope restrictions are documented in [`mission_adapters.md`](mission_adapters.md). The replay below uses the same descriptive archive scope and cross-match metadata for both products. It does not run a periodic signal search or supply a candidate result.

```bash
mkdir -p tmp
SCOPE='Descriptive coverage scope: one selected public Kepler Q1 long-cadence or TESS Sector 14 120-second SPOC light-curve product for catalog-crossmatched Kepler-10; archive coverage and cadence only; no periodic-signal search result is encoded.'
XRM='ExoFOP-TESS target record cross-match: KIC 11904151, TIC 377780790, Gaia DR3 source 2132155017099178624.'

python -m unseen.kepler_evidence_adapter \
  --light-curve "$a" --target-id 'KIC 11904151' \
  --mast-search-record data/provenance/kepler10_mast_search_20261208.json \
  --search-scope "$SCOPE" \
  --comparison-group-id KEPLER10-DESCRIPTIVE-PAIR-20261208 \
  --scope-definition-id archive-product-description-v1 \
  --comparison-target-id GaiaDR3Source:2132155017099178624 \
  --comparison-crossmatch-method "$XRM" \
  --output ./tmp/kepler_evidence.json

python -m unseen.tess_archive_adapter \
  --light-curve "$b" --target-id 'TIC 377780790' \
  --mast-search-record data/provenance/kepler10_mast_search_20261208.json \
  --search-scope "$SCOPE" \
  --comparison-group-id KEPLER10-DESCRIPTIVE-PAIR-20261208 \
  --scope-definition-id archive-product-description-v1 \
  --comparison-target-id GaiaDR3Source:2132155017099178624 \
  --comparison-crossmatch-method "$XRM" \
  --output ./tmp/tess_evidence.json

python - <<'PY'
import json
records = []
for path in ("./tmp/kepler_evidence.json", "./tmp/tess_evidence.json"):
    document = json.load(open(path, encoding="utf-8"))
    records.extend(document.get("observations", [document]))
pair = {
    "dataset_id": "KEPLER10-DESCRIPTIVE-PAIR-20261208",
    "comparison_context": "Descriptive archive coverage and cadence only; no shared transit detection search.",
    "observations": records,
}
with open("./tmp/kepler10_pair.json", "w", encoding="utf-8") as stream:
    json.dump(pair, stream, indent=2)
PY

python -m unseen.generalise_evidence \
  --evidence ./tmp/kepler10_pair.json \
  --output ./tmp/kepler10_uere_comparison.json
```

Expected output: two assessments, both `inconclusive` with `partially_assessed` observation quality, and `ground_truth_used_during_assessment: false`. The output is descriptive archive coverage and cadence only. It is not a detector-performance comparison.

## Relevant project records

- [`benchmark.md`](benchmark.md): IB1 generation, label oracle, held-out scores, baselines, and limits.
- [`follow_up_evaluation.md`](follow_up_evaluation.md): follow-up recommendation and budget evaluation.
- [`mission_adapters.md`](mission_adapters.md): adapter contracts and selected Kepler-10 product comparison.
- [`real_data_source_log.md`](real_data_source_log.md): archive query provenance, product identifiers, rights fields, and hashes.
- [`closeout_status.md`](closeout_status.md): ordered phase completion and outstanding work.

The working project includes an MIT notice for original software and a CC BY 4.0 notice for the four generated IB1.0 core files; exact scope and exclusions are in [`licensing.md`](licensing.md). There is no public release tag. The clean install and local outputs do not imply that changes have been pushed or archived.


## Bayesian follow-up information gain

```bash
python -m unseen.evaluate_bayesian_follow_up_ib1 \
  --dataset-dir data/benchmark/independent_v1 \
  --split test \
  --seed 20261214 \
  --budget 3 \
  --draws 64 \
  --output results/independent_benchmark/ib1_bayesian_follow_up.json
```

The initial likelihood is conditioned on a primary non-detection. The expected information gain and follow-up outcome simulator use the documented simplified IB1 likelihood; see `docs/bayesian_follow_up_information_gain.md` before interpreting the output.
