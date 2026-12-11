# Contributing to THE UNSEEN

THE UNSEEN is a research prototype. Changes should preserve existing components unless a replacement is needed and documented. Separate implementation behavior from scientific validation in code, tests, and documentation.

## Set up and test

Create an environment and install the project from the repository root:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

Add regression tests for behavior changes. For evaluation code, also test reproducibility and any relevant train/test leakage boundary.

## Handle data and labels

Keep hidden physical truth, expected labels, benchmark family membership, and partition membership out of evidence passed to UERE. Load test labels only after assessments or predictions are fixed. Preserve dataset versions, generator parameters, seeds, file hashes, product identifiers, query filters, processing history, and metric semantics.

Do not commit raw archive products, private metadata, credentials, or user-specific local paths. Raw products are ignored by `.gitignore`; record the public data URI and expected provenance in a separate source log. Check the applicable archive use and attribution terms before redistributing data.

## Report results

Name the dataset, partition, method, seed, and output artifact for every score. State whether a result is synthetic or based on real observations. Mission-labelled simulations are not mission measurements. A pipeline candidate is not a confirmed object. Absence conclusions must remain limited to a documented search scope. Do not imply agency endorsement.

## Licensing and review

Original project software is covered by the root MIT license. CC BY 4.0 applies only to the generated IB1.0 files named in `data/benchmark/independent_v1/LICENSE`; see [`docs/licensing.md`](docs/licensing.md) for the full scope. These notices do not grant rights to third-party archive products, legacy model files, or private data. Follow the source archive's terms and acknowledgement rules for external data. Scientific interpretation, new mission profiles, and public-release claims require review by the project owner and, where appropriate, domain experts.
