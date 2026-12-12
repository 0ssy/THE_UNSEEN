# TESS SPOC DV XML evidence adapter

## Purpose and boundary

This adapter reads one local TESS Science Processing Operations Center (SPOC) Data Validation Results XML product and creates a standardized UERE evidence case plus an inventory of the diagnostics present in that product. It is an evidence-extraction and provenance utility for human review. It is not a transit detector, a planet classifier, a completeness estimator, or an independent validation system.

A TESS Threshold Crossing Event (TCE) is a detection made by the Transiting Planet Search (TPS) algorithm. It represents a statistically significant periodic transit-like dimming, but a TCE is not confirmation of a transiting planet. The SPOC Data Validation (DV) products provide further diagnostics for the detected event. [1]

A crucial scope limit: MAST states that DV products are generated only for targets with detected TCEs. This XML product is therefore a candidate-level record, not a catalogue of targets with no detected signal. It cannot by itself benchmark THE UNSEEN's ability to reason about non-detections. [2]

## Reproduction

Install the project in editable mode, then run:

```bash
python -m unseen.tess_dvr_xml_adapter \
  --xml path/to/tess_target_dvr.xml.gz \
  --planet-number 1 \
  --output data/processed/uere/tess_dvr_case.json
```

The adapter reads a local `_dvr.xml` or `_dvr.xml.gz` file. It does not download archive products. If the exact MAST product URL is known, provide it with `--source-url`; the URL is never inferred from the filename. If a target has multiple TCEs, `--planet-number` must identify the `planetResults.planetNumber` to extract.

The output contains:
- the standardized UERE evidence case;
- the UERE assessment;
- the diagnostic inventory, with each diagnostic marked `present` or `missing_from_product`;
- raw source attributes and normalized values for selected TCE and DV diagnostic fields;
- the SHA-256 digest of the uncompressed XML payload and the exact on-disk product bytes (the latter distinguishes gzip file versions);
- the namespace, product filename, root target/pipeline/sector metadata, and target-level stellar parameters with their source provenance.

No mission products, candidate rows, or derived case files should be committed unless the project owner has explicitly approved the exact data and license scope.

## Field mapping

The adapter uses the documented TESS DV XML vocabulary and namespace `http://www.nasa.gov/2018/TESS/DV`. The current supported namespace is intentionally explicit. If a future product uses a new namespace or schema revision, the parser fails rather than silently assuming compatibility. MAST documents the DV XML product and a separate XSD schema; the XSD is updated when the structure changes. [1]

| Source field | UERE mapping | Interpretation |
|---|---|---|
| `dvTargetResults@ticId` | `target_id` | Target identifier, prefixed as TIC. |
| `dvTargetResults@pipelineTaskId` | Provenance | Pipeline task identifier. |
| `dvTargetResults@sectorsObserved` | Search scope and provenance | Preserved exactly as supplied. |
| `planetResults@planetNumber` | Investigation identifier | TCE selector within the target DV file. |
| `planetCandidate@orbitalPeriodInDays` | `signal.period_days` and ephemeris provenance | TCE period determined in TPS. |
| `planetCandidate@epochTjd` | Ephemeris provenance | First-transit epoch determined in TPS, retained in TJD (TDB) without conversion. |
| `planetCandidate@trialTransitPulseDurationInHours` | `signal.duration_hours` | Trial pulse duration used by TPS, not necessarily the fitted physical transit duration. |
| `planetCandidate@maxMultipleEventSigma` | `signal.detection_statistic` | Maximum multiple-event statistic; the TESS data dictionary describes it as a point estimate of transit SNR. |
| `planetCandidate@maxSingleEventSigma`, `maxSesInMes`, `robustStatistic` | Candidate metrics provenance | Preserved as normalized numeric diagnostics and as raw source attributes. |
| `planetCandidate@expectedTransitCount`, `observedTransitCount` | Candidate metrics provenance | Preserved as counts; not converted into event-window coverage. |
| `planetCandidate@suspectedEclipsingBinary` | Candidate metrics provenance | Preserved as a boolean pipeline flag, not converted into a false-positive disposition. |
| `planetCandidate@thresholdForDesiredPfa` | Candidate metrics provenance | Preserved as a numeric threshold; the documented -1 invalid sentinel is normalized to null. |
| `planetCandidate/weakSecondary` | Diagnostic provenance | Secondary-event statistics are preserved as raw fields; they are not converted into a candidate disposition. |
| `allTransitsFit/modelParameters/modelParameter[name=transitDepthPpm]` | `signal.depth_fraction` | Converted from ppm to a fraction only if the all-transits fit reports full convergence and the uncertainty is present and valid. |
| `bootstrapResults@significance` | Diagnostic provenance | Bootstrap probability of false alarm; the raw value is preserved and values outside [0,1], including the documented -1 invalid sentinel, are not normalized as a probability. |
| `centroidResults` and `differenceImageResults` | Diagnostic provenance | Difference-image centroid and per-sector diagnostics; offsets retain their source units and uncertainties. |
| `binaryDiscriminationResults` | Diagnostic provenance | Odd/even and period-comparison diagnostic attributes. |

The adapter also preserves target-level stellar context and provenance fields, all raw `planetCandidate` attributes and its nested `weakSecondary` subtree, fitted model parameter attributes, bootstrap histogram attributes and values, centroid fields, and per-sector difference-image attributes. It checks that the root `planetCandidateCount` matches the number of `planetResults` elements and rejects disagreement between the parent and child `planetNumber` values. The Rev F example uses the root attribute `sectorsObserved`, while its schema appendix lists `sectorObserved`; the adapter preserves either spelling without decoding the sector bitmap. It does not convert `observedTransitCount / expectedTransitCount` into UERE `event_coverage`: the documented expected count is the number that would have been observed with complete coverage, while the observed count alone does not describe the fraction of in-transit cadences or the full search window. Both raw counts remain available in provenance. [1]

## Missing evidence and interpretation

The DV XML product does not, by itself, provide enough information to populate:
- observed fraction of the planned observation window;
- calibrated relative sensitivity or injection/recovery completeness;
- a normalized noise measure for the full search window;
- cadence and largest observation gap;
- full event-window coverage.

These fields therefore remain null in `ObservationMetrics`. The adapter explicitly records this limitation in measurement notes. It does not infer sensitivity from the number of observed transits, the detection statistic, or the presence of a fitted model.

A diagnostic absent from the selected XML element is marked `missing_from_product`. That means only that the diagnostic was not present in this file. It does not mean the test failed, that the test was not performed elsewhere, or that the diagnostic was scientifically not applicable. A full review may need the TCE summary PDF, full or mini DV report, DV time-series FITS product, light curve, target-pixel file, and their own product versions. [1] [2]

The presence of a `planetCandidate` element sets `signal.candidate_present=true` and the UERE outcome is `signal_detected`, with confidence `candidate_reported_upstream`. This describes the upstream TESS SPOC TPS report only. The adapter sets `independent_validation=false` and does not populate an independent reference candidate. It does not label the TCE as a planet, false positive, or confirmed object.

## Product provenance and versioning

The TESS Data Products Description Document states that DV products can be replaced when DV is rerun, including products with the same filename. It describes the DV XML schema as a separate product that can change during the mission. It also notes that TCEs can be found in a different order in subsequent DV runs, so the `planetNumber` is not a stable cross-run identifier; cross-run matching requires ephemeris matching rather than relying on the TCE number alone. [1] Therefore:
- the exact local product bytes are fingerprinted with SHA-256;
- the product filename and namespace are preserved;
- the exact source URL is stored only when supplied by the caller;
- the investigation ID scopes the planet number to the pipeline task ID and target; it is not a cross-run candidate identity;
- a filename timestamp, local file timestamp, or current archive presence is not treated as first public availability;
- the local file hash is not a substitute for a release note or point-in-time availability record.

MAST's product table documents the `_dvr.xml` product and the related TCE summary, full DV report, schema, and DV time-series products. TESS-SPOC's product documentation gives the HLSP filename pattern for its DV products. [2] [3]

## Validation status

The automated tests use a compact XML fixture constructed from field names and structures in the TESS Science Data Products Description Document. They test field mapping, multiple-TCE selection, missing diagnostics, invalid sentinels, gzip input, namespace rejection, XML entity-declaration rejection, hashing, and the boundary between pipeline detection and independent validation.

The unit fixture remains specification-derived, but the adapter has now also been run successfully against a real public MAST DVR XML product for TIC 307210830 (Sector 12, TCE 1). The 361,869-byte file parsed successfully; SHA-256 is `9d58bec4b07a4a61274e080efe5811a8599102aa9caa51bfd3362577c9b7c61a`. The evidence card preserved all 13 inventoried diagnostic groups, left observation completeness/sensitivity/noise/cadence/gap metrics unknown, and did not claim independent validation. The exact retrieval record is saved in `results/real_data/tess_dvr_l98_59_sector12_integration.json`; workflow run [49012302444](https://github.com/0ssy/THE_UNSEEN/actions/runs/49012302444) passed. This verifies parsing against one real product, not broad archive compatibility. Matching XSD validation is still pending.

## References

[1] Twicken et al. (2020), *TESS Science Data Products Description Document*, EXP-TESS-ARC-ICD-TM-0014 Rev F, especially Sections 10, 11, 13, 14 and Appendix A: https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf

[2] MAST, *TESS Data Products*: https://archive.stsci.edu/missions-and-data/tess/data-products

[3] MAST, *TESS-SPOC* (DV products are generated for targets with detected TCEs; the page lists the `_dvr.xml` product and naming convention): https://archive.stsci.edu/hlsp/tess-spoc


## Parser safety

The XML reader rejects DTD/entity declarations, mixed-namespace child elements, files above the configured compressed or uncompressed size limit, trees above 500,000 elements, and nesting deeper than 128 levels. These checks run before recursive diagnostic extraction.


## Exact-URI MAST download and evidence-card command

The optional downloader uses Astroquery's documented single-file `Observations.download_file` method. It requires the exact `mast:TESS/product/..._dvr.xml` dataURI from a MAST product manifest; it does not infer a product from a TIC identifier or guess a filename.

Example using the public L98-59 product listed in the STScI MAST tutorial:

```bash
python -m unseen.download_tess_dvr_product \
  --data-uri "mast:TESS/product/tess2019141104532-s0012-s0012-0000000307210830-00219_dvr.xml" \
  --xml-output data/raw/tess_dv/l98_59_sector12_dvr.xml \
  --planet-number 1 \
  --card-output data/processed/uere/l98_59_sector12_evidence.json \
  --manifest-output data/processed/uere/l98_59_sector12_download_manifest.json
```

The downloader writes to a temporary file, parses and validates the selected TCE, and only then atomically replaces the requested XML output. It preserves the exact MAST dataURI, download-request URL, UTC retrieval time, file size, and SHA-256. The retrieval time is not treated as the product's first public availability. An existing file is never overwritten unless `--overwrite` is explicitly supplied.

The command requires network access to MAST. The parser and all unit tests remain usable offline. The example dataURI and product naming are documented by the [STScI MAST TESS DV retrieval tutorial](https://spacetelescope.github.io/mast_notebooks/notebooks/TESS/beginner_astroquery_dv/beginner_astroquery_dv.html).


## Manual real-archive integration workflow

The repository includes `.github/workflows/tess-mast-integration.yml`, a GitHub Actions integration workflow that runs automatically when a pull request changes the DVR adapter, downloader, their tests, or the workflow itself; it can also be triggered manually from the default branch. It downloads the public L98-59 Sector 12 DVR XML product using its exact MAST dataURI, parses TCE 1, and checks the expected evidence boundaries. It verifies the TIC identity, upstream TCE status, lack of independent validation, and that observation completeness/sensitivity/noise/cadence/gap fields remain unknown.

For a pull request, inspect the **TESS MAST archive integration (manual)** check. After the workflow file reaches the default branch, it can also be run from the repository's **Actions** tab using **Run workflow**. The workflow uploads only the evidence card and retrieval manifest as a short-lived artifact; it does not upload the raw XML archive product. It records the exact URI, retrieval time, and SHA-256, but does not infer first public availability.

The real XML parser integration has passed for the selected product. Full schema conformance remains unverified: the documented MAST model-file naming convention is available, but the matching timestamped XSD asset was not retrievable from the guessed MAST product or archive URLs. Do not claim XSD conformance from the successful parser run. Neither one product nor a specification-derived fixture establishes compatibility with every DVR schema revision.


## XSD validation utility

The project includes an optional `xmlschema`-based validator for cases where the exact versioned XSD file has been obtained. MAST's data-products table documents a timestamped DVR schema under `models/`, and the September 2020 TESS Science Data Products Description Document includes a schema in Appendix A. However, the exact schema asset matching the selected 2019 product has not yet been retrieved. The current real-archive workflow therefore verifies parsing and evidence boundaries only; it does not assert XSD conformance.

To validate when the correct XSD is available:

```bash
python -m pip install -e ".[schema-validation]"
python -m unseen.validate_tess_dvr_xml_schema \
  --xml data/raw/tess_dv/l98_59_sector12_dvr.xml \
  --xsd data/raw/tess_dv/tess2019141104532_dvr.xsd \
  --output data/processed/uere/l98_59_sector12_schema_validation.json
```

The schema filename pattern and `models/` location follow the [MAST TESS Data Products table](https://archive.stsci.edu/missions-and-data/tess/data-products). The [September 2020 TESS Science Data Products Description Document](https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf) includes an XSD in Appendix A, but it is not asserted to be the exact schema version used to generate this 2019 product. Preserve the exact schema filename and hash whenever validation is performed.
