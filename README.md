# THE UNSEEN — starter research prototype

This starter kit creates a **synthetic pilot dataset**, runs a transparent baseline agent,
and provides an optional TESS light-curve retrieval script.

It is a research prototype, not a validated scientific benchmark. Synthetic scenarios are
controlled teaching/evaluation cases; they do not yet reproduce the full TESS instrument
and pipeline response.

## 1. Setup

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 2. Generate the first dataset

```bash
python -m unseen.generate_dataset --n 500 --seed 42
```

This creates:
- `data/processed/scenarios.jsonl` — agent-visible scenario records
- `data/processed/labels.jsonl` — hidden ground-truth labels for evaluation

**Do not give `labels.jsonl` to the agent.** Keep it separate from model inputs.

## 3. Run the baseline agent and score it

```bash
python -m unseen.evaluate
```

The baseline is intentionally transparent and heuristic-based. It is a reference point,
not an advanced AI model. Improve it only after preserving the baseline results.

## 4. Retrieve a real TESS light curve (optional)

Use a target identifier or name that you have verified in MAST:

```bash
python -m unseen.fetch_tess --target "TIC 25155310"
```

The example target is illustrative. Check the target and available products before using
any downloaded curve in the research dataset. The script saves the first available
downloaded light curve as CSV under `data/raw/`.

The TESS archive provides programmatic access through MAST and Astroquery:
https://archive.stsci.edu/missions-and-data/tess
https://outerspace.stsci.edu/pages/viewpage.action?pageId=30278358

## 5. Dataset design

Each scenario contains observation-process features:
- fraction of the planned observation window actually observed
- relative instrument sensitivity
- noise level
- event coverage
- signal-to-noise estimate

The hidden label records whether a signal/object was injected and whether the observation
conditions were sufficient to detect it under this simplified simulator.

The four classes are:
- `signal_detected`
- `missed_due_to_observation`
- `absence_supported_within_assumptions`
- `inconclusive`

The wording "absence supported" is deliberately qualified: a finite observation cannot
prove universal absence. It only supports absence within the simulated search scope and
sensitivity assumptions.

## 6. Important scientific limitations

1. The synthetic generator is not a validated TESS instrument simulator.
2. Real TESS light curves do not automatically provide ground truth for every non-detection.
3. A real-data evaluation set needs carefully documented labels, injection/recovery tests,
   and domain-expert review.
4. Do not report synthetic performance as real astronomical discovery performance.
5. Do not publish or redistribute archive products until the applicable source terms and
   attribution requirements have been checked.

## 7. Proposed next milestone

After this pilot runs:
1. inspect generated scenarios and label balance;
2. test the baseline and save metrics;
3. select a small set of TESS targets;
4. implement transit injection/recovery into real light curves;
5. have an astronomy reviewer validate the assumptions;
6. only then build the Kaggle Benchmark task.

## 8. Citation and provenance

Record the MAST product URI, target identifier, sector, author/pipeline, download date,
processing steps, and any applicable data-use/attribution conditions for every real file.
