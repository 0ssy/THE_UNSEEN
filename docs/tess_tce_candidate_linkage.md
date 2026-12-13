# TESS same-search candidate product linkage audit

## Purpose

The CSV and DV XML evidence cards can now be checked against Exo.MAST's TCE listing/metadata and the exact MAST product manifest. The audit evaluates whether the records support a link to the same **TESS SPOC search TCE**. It does not validate the astrophysical reality of a planet.

## Reproduction

After the CSV and XML adapters have produced cards, and the Exo.MAST, MAST product-resolution, and download-manifest JSON files have been saved:

```bash
unseen-audit-tess-tce-candidate-linkage \
  --csv-card data/processed/uere/tess_24265684_csv_card.json \
  --xml-card data/processed/uere/tess_24265684_dvr_card.json \
  --exomast-audit data/processed/uere/tess_exomast_cross_reference.json \
  --mast-resolution data/processed/uere/tess_mast_dvr_product_resolution.json \
  --mast-download-manifest data/processed/uere/tess_24265684_dvr_manifest.json \
  --output data/processed/uere/tess_candidate_linkage_audit.json
```

## Reusable live workflow

The GitHub Actions workflow `.github/workflows/tess-exomast-cross-reference.yml` can be run manually with a different exact archive tuple. Open **Actions → TESS Exo.MAST TCE cross-reference audit → Run workflow** and provide:

- numeric TIC identifier;
- TCE planet number;
- exact Exo.MAST sector range, such as `s0012-s0012`;
- exact MAST TCE statistics CSV URL for the same search;
- exact `tceid` value from the selected CSV.

The workflow validates that the CSV URL is HTTPS on `archive.stsci.edu` and points into the TESS TCE catalog path. It then queries Exo.MAST, resolves the linked DVR XML through the DVT observation identifier and exact MAST product manifest, downloads the exact XML dataURI, and runs the CSV adapter, target-level bundle, and candidate-linkage audit. It uploads the evidence cards and audit as a run artifact; raw archive products are not committed.

The workflow does not infer the CSV URL from a TIC alone. The caller must provide the exact CSV product; the adapter can select one row either by exact `tceid` or by the paired exact TIC identifier and TCE planet number, rejecting missing or ambiguous matches. TCE planet numbers are scoped to the exact search product and are not assumed stable across pipeline reruns. The current CSV adapter supports only the registered 123-column schema; a different header is rejected rather than silently mapped. The pull-request integration workflow `.github/workflows/tess-multisector-candidate-linkage.yml` exercises a second public tuple (TIC 346418409, TCE 1, sectors 14–86) and compares the exact CSV row with the matching Exo.MAST/MAST DVR product. It requires exact file context and all identity checks; a measurement conflict is reported separately rather than relabeled as a supported candidate link.

## Linkage evidence required

The audit requires all of the following:

1. Exact TIC identity agreement across the CSV card, XML card, and Exo.MAST metadata.
2. Exact TCE number agreement between the CSV's TCE planet number, Exo.MAST's sector/TCE listing, and the XML's DV planet number.
3. Exact sector-range agreement across the CSV product preamble, Exo.MAST request, DVT observation ID, and MAST DVR XML filename. Single-sector and multi-sector ranges are both supported; the filename's exact range is compared rather than assuming the XML root's observed-sector list has identical formatting.
4. Exact search identifier agreement between the CSV product preamble, Exo.MAST TESSDatetime, the DVT filename, and the MAST-manifest DVR XML filename.
5. The MAST-manifest dataURI must be the same URI recorded by the XML download manifest and XML evidence card.
6. The downloaded XML SHA-256 must agree between the download manifest and XML evidence card.
7. The XML all-transits fit must be marked converged.
8. The mapped CSV all-transits-fit measurements must agree with the XML all-transits-fit model and Exo.MAST DVT header within explicit, field-specific tolerances.

The audit keeps the original CSV and XML measurements separate. It does not overwrite one with the other.

The audit also distinguishes similarly named statistics. In the live example, CSV tce_max_sngle_ev (14.10509) agrees with XML maxSingleEventSigma (14.105093), whereas Exo.MAST MAXSES (6.853539) agrees with XML maxSesInMes (6.853539). MAXSES is therefore not compared directly with the CSV single-event field. The numeric tolerances are provisional, pair-specific comparison bounds—not calibrated uncertainties or global TESS thresholds—and must be re-evaluated on additional products and pipeline versions.

## Important field semantics from the live example

For TIC 24265684 / Sector 1 / TCE 1:

- The CSV TCE row reports a fitted period of about 9.02618 days.
- The XML planetCandidate TPS ephemeris reports about 9.022219 days.
- The XML allTransitsFit model reports about 9.026181934 days, matching the CSV fit and Exo.MAST DVT header.
- These are different pipeline-stage measurements. The TPS candidate ephemeris is not treated as a disagreement with the later all-transits fit.
- The Exo.MAST RESFILE string differs from the exact XML filename returned by the MAST product manifest. The selected XML is linked through the exact DVT observation identifier and product suffix; the mismatch is retained as an explicit caveat.
- The filename pin and XML pipelineTaskId are different identifiers and are not assumed to be interchangeable.

The audit reports **supported_same_search_candidate_link** only when every required identity and fit-consistency check passes. That status means the product records support a same-search TCE link; it is not independent validation, planet confirmation, false-positive classification, or evidence of observation completeness.

## First live archive result

The first integration succeeded for TIC 24265684 / Sector 1 / TCE 1:

- Exo.MAST returned the exact target/sector/TCE listing and matching TIC identity.
- The CSV row, Exo.MAST DVT metadata, and MAST-manifest-selected DV XML shared the same search identifier and TCE number.
- The exact MAST DVR XML product was downloaded by its manifest dataURI; the downloaded SHA-256 matched the XML evidence card.
- All eight identity checks passed.
- All five CSV-versus-XML all-transits-fit measurement checks passed.
- All three CSV-versus-XML candidate-statistic checks passed.
- All seven CSV-versus-Exo.MAST DVT-header measurement checks passed.

The CSV fit period (9.02618 days) agrees with the XML all-transits-fit period (9.026181934 days), while the XML TPS candidate period is 9.022219 days. The two XML periods are distinct pipeline-stage measurements and are retained separately.

The Exo.MAST RESFILE filename did not exactly match the MAST product manifest filename. The XML was resolved using the exact DVT observation identifier and the DVR XML product suffix; that filename mismatch is recorded, not concealed. The XML pipelineTaskId and filename pin are also retained as distinct identifiers.

The derived summary is checked in at [tess_tce_candidate_linkage_tic24265684_sector1_summary.json](../results/real_data/tess_tce_candidate_linkage_tic24265684_sector1_summary.json). The live workflow artifact contains the complete cards, manifests, and detailed comparison audit. Raw XML and CSV archive products are not committed.

## Second multi-sector integration result

The first run of the second live integration exercised TIC 346418409 / TCE 1 / sectors s0014-s0086:

- The Exo.MAST request, CSV preamble, DVT filename, and MAST DVR product filename agreed on the exact TIC/search/sector context.
- The CSV adapter selected the unique row by TIC plus TCE number (zero-based row index 11028) from the registered 123-column schema.
- All eight identity checks passed; all three TPS candidate-statistic comparisons passed.
- Only two of five CSV-versus-XML all-transits-fit comparisons and four of seven CSV-versus-Exo.MAST measurements passed the current strict, pair-specific tolerances.
- Period, duration, and depth differences were small but exceeded the first example's provisional tolerances. The audit therefore returned `same_search_context_with_measurement_conflict`, not a supported candidate link.

The first-run artifact is GitHub Actions run 49096843485, artifact 16669226594. The corrected audit with diagnostic-only precision reporting completed in run 49098049730, artifact 16668778796. It preserves the CSV/XML cards, source hashes, MAST resolution, and comparison audit. The CSV row reports period 2.75639 days, duration 3.31009 hours, and depth 2670.21 ppm; the XML all-transits fit reports 2.756394062 days, 3.310093572 hours, and 2670.214447 ppm. Exo.MAST agrees with the XML values.

The corrected audit retains `same_search_context_with_measurement_conflict`: all eight identity checks and all three candidate-statistic checks pass, but only two of five all-transits-fit comparisons and four of seven Exo.MAST measurement comparisons meet the current strict tolerances. The period, duration, and depth differences exceed their provisional bounds (4.0624e-6 days vs 3e-6; 3.5719e-6 hours vs 1e-6; 0.004447 ppm vs 0.001). The left-value decimal-rounding diagnostic reports that these three pairs round to the same value at the CSV value's shortest decimal representation. The XML all-transits-fit file also reports uncertainties: the period difference is about 1.13 reported XML fit uncertainties, the duration difference about 0.000031, and the depth difference about 0.000040. All three are within three times the corresponding XML fit uncertainty. The audit now reports both diagnostics separately, marks them diagnostic-only, and does not use them to relax strict absolute tolerances or change the status. No tolerance was widened. The status name records failure of the configured strict comparisons, not a claim of astrophysical inconsistency.

This second case demonstrates why product-link identity and measurement consistency must be reported separately. The file context is exact, but the current measurement contract does not yet support an unqualified same-candidate link.

## Scope limits

The first live integration covers one TIC, one sector, one TCE, and one pair of archive products. The second multi-sector integration exercises a separate target and search context; neither example establishes that the mapping generalizes to every TESS pipeline version, every product release, or every mission. Broader product-version coverage, negative controls, expert review, and independent reproduction remain necessary.


## XML uncertainty reference

The TESS Science Data Products Description Document Rev F defines the `allTransitsFit` model and its `modelParameters`; each model parameter carries a value, uncertainty, and fitted/derived flag. THE UNSEEN reports the XML-provided uncertainty alongside the absolute CSV/XML difference as a diagnostic only. It does not treat that uncertainty as a CSV uncertainty, does not combine independent errors without a justified model, and does not override the configured comparison tolerance.

Reference: [TESS Science Data Products Description Document, EXP-TESS-ARC-ICD-0014 Rev F, Tables 38–39](https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf).
