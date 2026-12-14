# TESS reference and negative-control cohort protocol

**Status:** preregistration protocol; no new control targets have been selected or scored by this document.  
**Purpose:** define a defensible extension of the existing 11-target injection pilot before retrieving additional light curves or inspecting detector outputs.

## 1. The question this cohort can answer

The existing 11-target injection experiment measures recovery of artificial signals inserted into selected real SPOC light curves. It does not measure the prevalence of astrophysical signals, establish population completeness, or test how often a pipeline reports candidates in signal-free data.

The next cohort must add independently selected reference targets and controls. Its primary purpose is to test whether THE UNSEEN preserves the distinction between:

- a target with a documented astrophysical signal or candidate;
- a target with a documented non-planetary signal or known false-positive explanation;
- a target with no catalogued signal in a specified frozen catalogue snapshot; and
- a target whose astrophysical state is unresolved.

These are different evidence states. In particular, **absence from a catalogue is not evidence that a star is astrophysically signal-free**. A quiet-star/control target is a sampling category, not a ground-truth negative label.

## 2. Cohort units and independence

- The sampling unit is the TIC target, not a light-curve file, sector, injection, or detector run.
- All sectors, cadence products, pipeline versions, and repeated observations for one TIC remain in the same partition.
- A target already used in the existing 11-target pilot is not counted as an independent target in the extension.
- The cohort manifest is frozen before downloading light curves and before running any detector or UERE assessment.
- Target selection must not depend on THE UNSEEN scores, injection recovery, BLS power, or any other output produced by the system under evaluation.

## 3. Reference strata

Select targets into separate strata. Do not collapse the strata into a binary positive/negative label.

| Stratum | Inclusion evidence | Permitted interpretation |
|---|---|---|
| Documented planet host | A named planet with a cited, versioned source and stable target cross-match | Positive reference context; not every sector must contain a detectable transit |
| Documented TCE/TOI without confirmed planet status | A specific TCE/TOI record and frozen catalogue version | Candidate reference; not a confirmed planet |
| Documented false-positive / non-planetary case | An explicit, sourced disposition and its stated scope | Known catalogue disposition; not proof that all other variability is absent |
| Catalogue-quiet comparison target | No matching entry in the specified frozen TOI/TCE/known-planet snapshots after exact identifier cross-match | No known catalogue entry in those snapshots only; **not an astrophysical negative** |
| Unresolved / ambiguous target | Conflicting, incomplete, or insufficient catalogue evidence | Unknown; retain as unresolved and do not force into another stratum |

Known eclipsing binaries, pulsators, rotating variables, and instrumental artifacts should be recorded as their own confounder annotations where reliable evidence exists. They must not be silently relabelled as signal-free controls.

## 4. Selection and matching

Before retrieval, publish a machine-readable target manifest with one row per TIC and these fields:

- TIC identifier, stratum, selection rationale, selector, selection timestamp, and protocol version;
- catalogue names, release/snapshot dates, query parameters, exact matched identifiers, disposition text, and source URLs;
- cross-match method and ambiguity status for TIC/TOI/TCE/other catalogue identifiers;
- known variability/confounder annotations and their sources;
- intended TESS sectors, cadence/product constraints, and the reason those sectors were selected;
- planned matching variables and matching-set identifier; and
- an explicit label scope that limits each label to the cited catalogue snapshot.

Select catalogue-quiet comparison targets independently of detector output. Where feasible, match them to reference targets on predeclared observable/archive variables: TESS magnitude, camera/CCD or sector, cadence/exposure time, number of sectors, time baseline, crowding/contamination, usable-cadence fraction, and broad noise/quality summaries. Do not match on a detector score, measured transit depth, BLS power, or a post-retrieval outcome.

Matching variables that require downloading or processing light curves must be computed by a frozen, outcome-blind eligibility pipeline. Record every exclusion and retain the original sampling frame so exclusions cannot be hidden.

A target should not be called “quiet” solely because it has low variability in a selected light curve. Such a rule would condition selection on the observation being evaluated and could exclude difficult cases.

## 5. Archive vintage and provenance

For every selected target and product, preserve:

- MAST query and retrieval timestamps, query parameters, product URI, product filename, observation ID, sector, cadence, exposure time, pipeline/data-release version, and product type;
- FITS SHA-256, selected flux-column name and units, time system, quality-bit policy, and all preprocessing parameters;
- catalogue snapshot files or stable source references, release dates, query timestamps, and hashes where redistribution rights permit;
- cross-match evidence and any ambiguity; and
- retrieval failures, unavailable products, and excluded products as explicit states.

Do not infer first public availability from a filename timestamp, file modification time, or a current archive response. If the historical availability date cannot be established, mark it unknown and avoid time-prioritized claims.

Keep raw mission products and candidate-level catalogue extracts under the repository's existing ignored/local-data policy unless a separate rights review permits distribution. Publish only permissible aggregate summaries, manifests, hashes, and reproduction instructions.

## 6. Blinding and leakage controls

1. Freeze the cohort manifest and sampling rationale before detector runs.
2. Keep target identifiers as join keys; do not allow catalogue disposition, later follow-up, or known labels to enter UERE evidence features.
3. Separate the evidence packet from reference annotations and adjudicated outcomes.
4. Do not use the same TIC in training, validation, and test partitions, even through different sectors or products.
5. If multiple targets share a system, catalogue record, or related observation context, record the relationship and group them where leakage is plausible.
6. Preserve a timestamped hash of the public evidence packet before reference labels are joined for scoring.
7. Report any target whose disposition changed after the frozen snapshot as a later update, not as part of the original label.

## 7. Evaluation plan

The first evaluation is descriptive and evidence-centred. It asks whether the system correctly reports what was observed, what was not observed, what is unknown, and which source supports each statement.

Report at minimum:

- target counts by reference stratum and product-availability state;
- number of TICs, sectors, products, and unique product hashes;
- observation-window, usable-cadence, gap, quality, and flux-column summaries by stratum;
- missingness and exclusion reasons;
- provenance and cross-match completeness;
- detector outcomes separately from catalogue/reference context;
- false candidate reports on comparison targets, without calling every such report a confirmed false positive;
- abstention and unresolved rates; and
- per-target results, not only pooled averages.

If artificial signals are injected, report those experiments separately from natural-signal/reference-target evaluation. Freeze injection distributions, random seeds, and detector settings before execution. Report exact-period recovery, harmonic aliases, non-recovery, baseline detector behaviour, and target-level heterogeneity. Do not use injected outcomes as astrophysical labels.

Do not claim calibrated false-alarm rates, population completeness, or a physically signal-free negative-control set unless a separate, sufficiently powered and independently adjudicated design supports those claims.

## 8. Acceptance gates before performance claims

- [ ] A versioned manifest contains independently selected new TICs and source-backed rationales.
- [ ] Catalogue-quiet controls are labelled only as “no matching catalogue entry in frozen snapshots.”
- [ ] At least one independent reviewer checks the target strata, cross-matches, and disposition semantics before labels are unblinded.
- [ ] Product retrieval and FITS-column/time/quality validation pass for every included observation.
- [ ] Product hashes, archive metadata, exclusions, and failed retrievals are recorded.
- [ ] TIC-level partitioning and leakage checks pass.
- [ ] Evidence and reference labels are stored separately and hashed before joining.
- [ ] Detector and UERE outputs are frozen before reference labels are opened.
- [ ] Results include per-target and per-stratum uncertainty and preserve unresolved cases.
- [ ] Any claim of astrophysical absence or false-alarm performance has an independent, explicit adjudication basis.

## 9. Current status

This protocol does not itself add observations, targets, labels, or benchmark results. The existing 11-target injection pilot and its ten-epoch random-phase replication remain unchanged. The six added targets in that pilot are known TOI/planet-host targets and do not constitute signal-free negative controls. The next implementation step is to build and independently review a source-backed target manifest, then retrieve products and run the frozen eligibility/provenance checks before any detector evaluation.
