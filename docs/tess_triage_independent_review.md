# Independent review and reproduction plan for the TESS triage benchmark

**Prepared by:** Manus AI

**Status:** Local score and review materials prepared. Invitation requests were sent to Dr Andreas Hadjigeorgiou and Steven Giacalone without attachments. As of 2026-12-12, neither has accepted; no candidate data, benchmark results, scores, review packet, or reproduction materials have been shared. No expert review, independent reproduction, or analyst timing study has occurred.

Two authorized Gmail thread monitors remain enabled through 2026-12-19 09:14:57 UTC. Their execution history has not recorded a matching reply event as of 2026-12-12. No follow-up or material-sharing action has been authorized.

## Scope of the review

The benchmark tests whether THE UNSEEN can rank already-released TESS Objects of Interest (TOIs) by the risk of a later nonplanetary catalog disposition. The label is the frozen March 14, 2026 MAST/TEV catalog disposition. This is a retrospective TOI-cohort study. It does not test all TESS threshold-crossing events, establish physical planet truth, or measure analyst time saved. TOIs are a selected, previously triaged subset of TESS signals. [1] [2] [3]

The primary analyst budget is 10% of the vintage-complete 2021 test queue. Review-time claims require a separate timed study and must not be inferred from retrospective ranking metrics.

The locked test score found 13 nonplanet catalog dispositions in the model's 169-case queue, compared with 8 for the validation-selected baseline. The paired 95% interval crossed zero, and pre-score power for the proposed effect was 19.1%. This result is underpowered and does not pass the confirmatory gate.

## Blinded domain-expert assessment

Recruit at least two independent reviewers with documented TESS/photometric-vetting experience. Reviewers should not have helped build the feature set, model, labels, or test split. They should sign a short conflict and blinding statement before receiving cases.

A randomized local packet is staged at `data/raw/tess_triage_benchmark/review_packet_blinded.csv`. It contains the model's 169 test-queue cases in seeded random order, with case IDs, TIC/TOI identifiers, alert dates, source-vintage metadata, and release-time features. It omits the model identity, score, rank, final disposition, and binary label. The packet builder reads no test labels and writes a separate hash manifest. The packet remains under the ignored raw-data directory and has not been sent to reviewers.

For an actual review, the coordinator should provide case IDs, identifiers needed to retrieve the source data, release-time values, and the corresponding alert-era TESS source. Reviewers must not query current disposition pages until they submit their first-pass assessment. After a separate rights review and explicit authorization for the exact payload, share only the reviewer-facing CSV, blank form, and reviewer instructions. Do not share this coordinator plan, the benchmark protocol, the packet manifest, or aggregate performance results with reviewers before their first-pass forms are locked.

Each reviewer should independently record a structured judgment before discussing cases: likely transit-like, likely nonplanetary/artifact, ambiguous, or insufficient evidence; confidence from 1 to 5; the evidence used; the leading alternative explanation; follow-up information required; and active review time in seconds. The coordinator should preserve the original independent forms, then allow a second consensus pass that is clearly separated from first-pass judgments.

After the forms are locked, unblind the predictions and catalog dispositions. Report agreement between reviewers, agreement with the catalog endpoint, performance by prediction method for the cases reviewed, and time distributions. Keep disagreements and cases with insufficient data visible. Expert judgments do not replace physical confirmation or the frozen catalog endpoint.

The reviewer form at `docs/tess_triage_reviewer_form.csv` is blank and contains no candidate records or labels. Reviewer-facing instructions are in `docs/tess_triage_reviewer_instructions.md`. Keep the coordinator's packet manifest separate from reviewer materials because it records packet selection and provenance details.

## Independent reproduction

The reproduction should start from a clean checkout of the exact local benchmark code and a fresh environment built from `requirements-lock.txt`. The independent team should retrieve the frozen MAST label snapshot and historical archive files directly from the cited MAST URLs. The harvest script verifies the frozen label snapshot SHA-256 and writes all raw and derived catalog files under the ignored local `data/raw/tess_triage_benchmark/` directory.

Run the vintage audit first. Inspect the generated archive inventory, file hashes, complete per-case vintage/exclusion log, and feature/label separation. Confirm the feature schema contains only the declared allowlist and that the first historical row used for each case has an `Alerted` timestamp matching the frozen cohort and an `Updated` or legacy `Edited` timestamp no later than alert time.

Run `prepare` only after inspecting the cohort audit. It fits on the 129 vintage-complete 2019 training cases; no 2018 cases pass the vintage rule. It selects the ranker and comparator using 2020 validation labels, fits probability calibration on validation only, predicts the 2021 test features without reading test labels, and writes a freeze manifest. Check the manifest and prediction-file hashes before running `score-test`. The scoring command refuses to proceed unless a pre-score freeze manifest exists.

Commands from the project root:

```bash
PYTHONPATH=src .venv/bin/python -m unseen.tess_toi_vintage_audit \
  --label-file /path/to/tess20260314_toi-catalog.csv

PYTHONPATH=src .venv/bin/python -m unseen.tess_triage_ranker prepare

# Inspect and preserve model_freeze.json and test_predictions_frozen.csv first.
PYTHONPATH=src .venv/bin/python -m unseen.tess_triage_ranker score-test

# Create a randomized reviewer queue from frozen outputs; this builder does not read test labels.
PYTHONPATH=src .venv/bin/python -m unseen.tess_triage_review_packet
```

The scorer verifies frozen feature, prediction, model, and audit-summary hashes before opening test labels. Compare the independently produced archive inventory and hashes, cohort and exclusion counts, feature file hashes, model freeze, rankings, fixed-budget metrics, disposition counts, calibration metrics, and paired-bootstrap interval with the local run. Record the operating system, Python version, dependency versions, retrieval date, and any source changes. Differences must be investigated before results are described as reproduced.

## Data handling and current completion status

MAST describes the historical TOI files as dated downloads of the TEV list. These source catalogs and derived candidate-level files are kept local under the raw-data ignore rule. THE UNSEEN's software license does not automatically apply to mission catalog data. Reviewers should retrieve source files under their own applicable terms and should not redistribute catalog snapshots or derived candidate-level tables without a separate rights review. [1] [2]

The two invitations have not produced an acceptance. No expert has reviewed the outputs, no review times have been recorded, and no independent team has attempted this reproduction. The local candidate packet, review plan, and blank form are preparation materials, not completed validation. No TESS benchmark changes have been pushed or publicly released.

## References

[1]: https://archive.stsci.edu/missions/tess/catalogs/toi/readme "MAST TOI catalog archive README"
[2]: https://tess.mit.edu/toi-releases/tess-exoplanet-vetter-tev-website/ "TESS Exoplanet Vetter catalog definitions and guidance"
[3]: https://archive.stsci.edu/tess/bulk_downloads/bulk_downloads_tce.html "MAST TESS TCE catalog bulk downloads"
