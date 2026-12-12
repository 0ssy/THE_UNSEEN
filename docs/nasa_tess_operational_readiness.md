# NASA/TESS operational-readiness roadmap

**Prepared by:** Manus AI

**Status date:** 2026-12-12

THE UNSEEN is not ready for agency operational use. The strongest next direction is a TESS TCE evidence-completeness and provenance layer for human investigations, not another transit detector or generic planet classifier. NASA’s SPOC pipeline already produces TCE and Data Validation products; TESS-ExoClass and NASA’s ExoMiner++ work address TCE triage and candidate classification. THE UNSEEN should test whether its evidence model can make the provenance, coverage, missing diagnostics, and limits of a TCE assessment easier to audit without replacing those tools or assigning unsupported astrophysical labels. [1] [2] [3] [4]

## What the prototype can do today

THE UNSEEN has an evidence schema, mission adapters, UERE assessments, synthetic benchmarks, one-target TESS and Kepler archive demonstrations, and a retrospective TOI-disposition risk benchmark. Its core distinction—separating evidence quality from a detector result—fits an audit and decision-support role. The current TESS SPOC FITS adapter summarizes archive coverage and cadence. A separate experimental DV XML adapter now creates a candidate-level UERE evidence card from a local SPOC DV product, but it does not run a detector, validate sensitivity, assess a full TCE queue, or populate observation completeness metrics. It has passed a real MAST DVR XML parsing integration for TIC 307210830, Sector 12, TCE 1 (361,869 bytes; SHA-256 recorded in the repository). The card preserved the available diagnostic inventory and left observation-completeness metrics unknown. Matching versioned XSD validation remains pending because the exact schema asset for this product has not yet been retrieved; this single product does not establish compatibility across all archive schema revisions. [5]

The TOI benchmark is a useful pilot, not evidence of operational readiness. It ranks an already selected set of TOIs by later catalog disposition. On the locked 2021 cohort, the model found 13 of 89 later nonplanet catalog dispositions in a 10% queue, compared with 8 for the validation-selected baseline. The paired 95% interval for the difference crossed zero, and estimated pre-score power was 19.1%. The test did not measure planet truth, all SPOC TCEs, or analyst time. [6]

## Why a generic TCE classifier is the wrong first product

MAST describes SPOC TCEs as the least-vetted stage in the TESS exoplanet result flow. The SPOC products include TCE-level DV reports and summaries. TESS-ExoClass already takes SPOC TCEs through triage, additional metric calculation, classification, ranking, and summary reporting. NASA reported in January 2026 that ExoMiner++ had run on TESS signals to identify candidate targets and that its developers were working toward detecting signals directly from raw data. [1] [2] [3] [4]

Those systems establish a real tool ecosystem that THE UNSEEN must complement. A new classifier would need to show an independent advantage on a correctly scoped, held-out TCE review task. THE UNSEEN has not done so. The first evidence-record prototype is now implemented for a local SPOC DV XML file: it reports selected TCE fields, the diagnostic elements present in that file, source hash, and explicit unknown observation metrics. It does not yet combine the separate TCE CSV, DV PDF, DVT FITS, light curve, target-pixel, and archive-provenance products into a complete investigator card. It does not declare a TCE planetary or false-positive by default.

## What the TCE archive establishes

On 2026-12-12, the MAST TCE directory listed 134 CSV files in its main directory, 25 under `prev_ver/`, and 2 under `new_versions/`. The `prev_ver/` listing preserves older products, and `new_versions/` contains replacement files. The same Sector 1 filename appears in both the current directory and `prev_ver/` with different file sizes and schema. [7] [8] [9]

A direct metadata check of `tess2018206190142-s0001-s0001_dvr-tcestats.csv` found an older archived version with HTTP `Last-Modified` on 2018-12-12 and a 351,373-byte file. The same filename in the main directory had a product header `Created Date` of 2021-05-12, HTTP `Last-Modified` on 2021-05-13, and a 2,458,724-byte file. This is direct evidence of retained historical and replacement products, not proof that either file was accessible to an investigator at every point between those dates. [10] [11]

The current TCE description documents useful fields such as period, duration, depth, number of observed transits, model signal-to-noise, bootstrap results, and centroid diagnostics. The archived older Sector 1 schema uses different column names and a smaller set of fields. A chronological analysis therefore needs version-specific parsing and explicit semantic mappings. Similar-looking names must not be assumed to mean the same measurement. [12]

Historical feature vintages exist, so a retrospective TCE study is feasible for a bounded set of records. The available directory, product `Created Date`, and HTTP `Last-Modified` values do not establish first public availability or reproduce the full evidence visible to analysts at a particular historical decision time. Each benchmark case must pass a separate point-in-time availability audit. If that audit cannot establish the decision-time input, exclude the case from the primary time-aware score or report it in a separate exploratory cohort.

The local command `unseen-inventory-tess-tce` records directory membership, HTTP metadata, the product preamble, and column names. It reads only a bounded CSV prefix and does not save candidate rows. Its output defaults under the ignored `data/raw/` directory. A separate `unseen.tess_dvr_xml_adapter` command extracts one selected TCE's documented fields from a local DV XML product. The XML parser has now been checked against one downloaded MAST DVR XML file; the separate matching-XSD check remains pending. Neither utility is a benchmark or an availability-date validator.

## Recommended operational task

Build a TESS TCE evidence-completeness card for an investigator reviewing a specific TCE. The initial XML card now retains the target and TCE identifiers, selected TPS fields, product filename/hash, pipeline and sector metadata, and a present/missing-from-this-product inventory of selected DV diagnostics. It does not yet consolidate all companion products or establish product availability at a historical decision time. It must not convert missing metrics into a negative label or infer sensitivity from cadence and noise alone.

The first evaluation question should be whether this representation helps an analyst locate the evidence needed for a review and identify cases where the evidence is incomplete. Ranking can be added only if the benchmark establishes an outcome that represents analyst utility and is consistently available. This lets THE UNSEEN test its core evidence-reasoning contribution while leaving signal detection and candidate classification to systems designed for those tasks.

## TCE benchmark protocol before performance claims

1. **Define the unit and decision time.** One case is a TCE at the first documented review decision, identified by a stable TCE key and TIC. Group all observations and repeated product versions for a TIC into one partition. Use only products demonstrably available by that decision time.
2. **Freeze an input allowlist.** Preserve raw field names, units, product version, provenance, and schema hash. Keep identifiers as join keys only where appropriate. Exclude later dispositions, comments, later DV summaries, follow-up results, current-catalog fields, and any fields whose availability postdates the review decision.
3. **Audit the chronology.** Distinguish the product header creation date, file-server modification time, archive observation date, and any official release or delivery timestamp. A filename timestamp or `Last-Modified` header alone is not proof of initial public release. Record exclusions and uncertainty for every candidate vintage.
4. **Define labels with domain reviewers.** Use only explicit, mature outcomes with a recorded source and adjudication rule. A later TOI link, an explicit false-positive disposition, an expert judgment, and physical confirmation are distinct labels. A TCE that never becomes a TOI, lacks follow-up, or remains unresolved is unknown, not a false alarm.
5. **Use a genuinely held-out split.** Select train, validation, and locked test periods before fitting. Keep each TIC and linked/repeated TCE family in one partition. Fit feature processing, model selection, calibration, and baseline choice on training/validation data only. Freeze code, inputs, model, predictions, and hashes before opening test labels.
6. **Compare against the real workflow.** At minimum, benchmark the existing analyst workflow and a simple transparent diagnostic baseline. If licenses, data, and interfaces permit, include applicable TESS-ExoClass or ExoMiner++ outputs as comparator evidence rather than claiming to replace them. Document each comparator version and the exact information it received.
7. **Measure investigator work.** Predeclare a fixed review budget, such as 5% and 10%. Report useful labelled cases found, precision and recall at budget, lift over the workflow baseline, cases left unresolved, and label coverage. Report calibration only for a well-defined probability target with adequate data. Treat non-labelled and non-selected events separately rather than calling every unselected case a false positive.
8. **Time a blinded analyst study.** Randomize case order and method presentation. Record active review seconds, review completeness, agreement, confidence, and requests for missing evidence. Reviewers must not see predictions, scores, later outcomes, or competing method identity until their first-pass forms are locked. Do not claim time savings before this comparison is completed.
9. **Test subgroup performance and failure modes.** Stratify by sector, product vintage, number of observing sectors, schema family, key-diagnostic availability, and pipeline version where cohort sizes permit. Report small cells as descriptive, not confirmatory.
10. **Require independent checks.** At least two domain reviewers should assess blinded cases. An independent team should reproduce the data retrieval, eligibility audit, feature construction, holdout, and aggregate metrics from a clean environment. Record disagreements and exact software/data versions.

## Current status and gates

The metadata-only inventory and schema registry are implemented, but the CSV candidate rows are not semantically parsed. A separate experimental DV XML adapter creates a preliminary UERE evidence card for one selected TCE; its tests use a specification-derived fixture and a real MAST XML parse has passed; matching XSD conformance remains pending. No TCE outcome labels, TCE-level model, or TCE benchmark have been created or scored. The existing TOI study remains underpowered and non-confirmatory. Two expert invitations were sent without attachments; neither invitation has been accepted, and no case data, benchmark results, scores, review packet, or reproduction materials have been shared. The invitation monitors remain active until 2026-12-19 09:14:57 UTC.

Keep all mission rows and candidate-level derived files under ignored local storage. Before any wider release, audit the exact changed-file set and all staged data. MIT covers only original project software. CC BY 4.0 covers only the generated IB1.0 `observations.json`, `labels.json`, `partitions.json`, and `manifest.json`. Neither license is extended to MAST products or mission data. No NASA adoption, endorsement, operational use, or independent validation is claimed. [13]

The next acceptance gates are (1) obtain the exact schema version for the already parsed real MAST DV XML product and validate it, (2) review version-specific CSV field semantics rather than reusing XML mappings, and (3) establish first-public-availability evidence for any historical case. Only then should THE UNSEEN consolidate the full evidence card, define mature and unknown outcomes with reviewers, and preregister a held-out human-workflow benchmark.

## References

[1]: https://outerspace.stsci.edu/spaces/TESS/pages/14563420/2.0+-+Data+Product+Overview "TESS Archive Data Product Overview"
[2]: https://archive.stsci.edu/tess/bulk_downloads/bulk_downloads_tce.html "MAST TESS TCE Bulk Downloads"
[3]: https://github.com/christopherburke/TESS-ExoClass "TESS-ExoClass source repository and workflow description"
[4]: https://science.nasa.gov/open-science/deep-learning-exoplanets-tess/ "NASA ExoMiner++ coverage on TESS"
[5]: https://github.com/0ssy/THE_UNSEEN "THE UNSEEN project repository"
[6]: tess_triage_benchmark_protocol.md "Local retrospective TOI-disposition benchmark protocol and results"
[7]: https://archive.stsci.edu/missions/tess/catalogs/tce/ "MAST TESS TCE catalog directory"
[8]: https://archive.stsci.edu/missions/tess/catalogs/tce/prev_ver/ "MAST TCE prior-version archive directory"
[9]: https://archive.stsci.edu/missions/tess/catalogs/tce/new_versions/ "MAST TCE replacement-version directory"
[10]: https://archive.stsci.edu/missions/tess/catalogs/tce/prev_ver/tess2018206190142-s0001-s0001_dvr-tcestats.csv "Archived earlier Sector 1 TCE statistics file"
[11]: https://archive.stsci.edu/missions/tess/catalogs/tce/tess2018206190142-s0001-s0001_dvr-tcestats.csv "Main-directory Sector 1 TCE statistics file"
[12]: https://archive.stsci.edu/missions/tess/catalogs/tce/TCE_csv_description.txt "MAST TCE CSV field descriptions"
[13]: licensing.md "THE UNSEEN software and data license boundaries"
