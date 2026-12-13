# Gaia DR3 epoch-photometry retrieval

THE UNSEEN already has a Gaia DR3 evidence adapter. This workflow adds a real, reproducible input path through the ESA Gaia Archive TAP mirror because the ESA archive endpoint previously used for a Kepler-10 lookup was unavailable.

## Data product and selection

The fetcher queries the public ESA Gaia Archive synchronous TAP GET endpoint and parses the returned VOTable; transient request failures are retried with bounded backoff. It queries gaiadr3.epoch_photometry joined to gaiadr3.vari_rrlyrae. It selects one RR Lyrae source with the largest G-band transit count among sources with both n_transits and num_clean_epochs_g at or above the configured minimum (default 50); ties are resolved by ascending source_id. This is a deliberately selected high-sampling example, not a representative Gaia sample.

The Gaia DR3 epoch_photometry table stores one row per source, with array-valued per-transit G, BP and RP measurements. The fetcher expands the G-band transit arrays into the long-form CSV expected by gaia_evidence_adapter.py. It preserves transit IDs, transit times, G flux/error, flux-over-error, magnitude, contributing CCD count, photometry flags, and the variability-processing flag.

## Time, flux and quality semantics

- G-band flux and uncertainty are transit-averaged electron s-1 values from g_transit_flux and g_transit_flux_error.
- g_transit_time is BJD days from 2010-01-01T00:00:00. Gaia DR3 time coordinates are TCB; the adapter records BJD (TCB), not UTC or TDB.
- Gaia DR3 epoch_photometry does not expose a whole-transit photometry-rejection field. The adapter schema requires rejected_by_photometry, so the fetcher sets it false for all rows rather than inventing a rejection. photometry_flag_noisy_data is preserved separately as a G-band per-transit quality indicator and summarized in provenance; it is not used to exclude rows.
- The individual CCD unavailable/reject flags are retained in the CSV. They are not collapsed into a whole-transit rejection.
- variability_flag_g_reject is retained as provenance only. It is not used as a photometry-quality exclusion because it reflects variability processing, not the photometry quality decision.
- No transit-search result is inferred. observed_fraction, relative_sensitivity and event_coverage remain unknown because this Gaia time series does not define a target-specific planned observing window or transit-search sensitivity.

## Provenance and licensing

The fetcher writes a CSV and a JSON manifest containing the exact ADQL query and hash, source_id, solution_id, RR Lyrae reference period/classification, retrieval timestamp, product/table identifiers, quality-flag mapping and CSV SHA-256.

The ESA Gaia Archive epoch-photometry table is published under CC BY-NC 3.0 IGO and has DOI 10.17876/gaia/dr.3/55. The RR Lyrae reference table is DOI 10.17876/gaia/dr.3/90; it has the same license. Cite the ESA Gaia Archive service (Leibniz-Institute for Astrophysics Potsdam) and include the ESA/DPAC acknowledgement; the workflow artifact includes both attributions. These data are not covered by the repository's software license. The raw epoch-photometry CSV is not committed to the repository; it is provided in the run artifact with its source license and attribution.

## Running the workflow

The GitHub Actions workflow retrieves one source, runs the existing Gaia evidence adapter, and validates that no candidate/non-detection or completeness claim is produced. It uploads the CSV, source manifest and standardized evidence record as a 30-day artifact. Run it manually from Actions after the workflow is available on the default branch.

