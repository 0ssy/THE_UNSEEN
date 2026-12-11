# Real-data source and retrieval log

**Prepared by:** Manus AI  
**Checked:** 2026-12-08

## Target identity and archive coverage

NASA Exoplanet Archive lists Kepler-10 b and c as confirmed transiting planets and Kepler-10 d as confirmed by radial velocity. The archive gives coordinates near RA 285.679220311°, Dec +50.24159806437°. These published objects are reference targets, not detections made by THE UNSEEN. [1]

The ExoFOP-TESS record cross-identifies Kepler-10 as KIC 11904151, TIC 377780790, and Gaia DR3 source 2132155017099178624. It lists the two established Kepler-10 planets and separate TESS Objects of Interest. The catalog entries are retained as external context only; they are not passed to UERE as evidence or ground truth. [6] [9]

## MAST search and selected products

On 2026-12-08 at 18:33:28 UTC, Lightkurve searched MAST using the exact catalog IDs. The Kepler query was `search_lightcurve('KIC 11904151', mission='Kepler', author='Kepler', exptime='long')`; it returned 15 public long-cadence products from Quarters 0–7, 9–11, 13–15, and 17. The TESS query was `search_lightcurve('TIC 377780790', mission='TESS', author='SPOC', exptime=120)`; it returned 11 public 120-second SPOC products from Sectors 14, 40, 41, 53–55, 74–75, and 80–82. Lightkurve’s API describes these MAST searches and their mission/cadence filters. [7]

The complete query metadata, MAST `dataURI` values, product filenames, observation IDs, archive rights fields, time ranges, and reported file sizes are saved in `data/provenance/kepler10_mast_search_20261208.json`. Its SHA-256 is `9088940b18ffbd9e21f1c1c8cc86860a83fa35e96522fedb126c8c64f6f30c32`.

For a limited same-target archive-observation comparison, one Kepler Q1 long-cadence product and one TESS Sector 14 120-second SPOC product were downloaded. The Kepler product has observation ID 582316 and filename `kplr011904151-2009166043257_llc.fits`; its MAST URI is `mast:KEPLER/url/missions/kepler/lightcurves/0119/011904151/kplr011904151-2009166043257_llc.fits`. The TESS product has observation ID 27432276 and filename `tess2019198215352-s0014-0000000377780790-0150-s_lc.fits`; its MAST URI is `mast:TESS/product/tess2019198215352-s0014-0000000377780790-0150-s_lc.fits`. Both search rows report `dataRights=PUBLIC`. That archive field records public availability; it is not, by itself, a separate redistribution license. [2] [3] [8]

The two products observe the same catalog-crossmatched target at different dates, with different cadences and mission pipelines. They support a descriptive comparison of data coverage and cadence. No common detector search has been run on them, so this record does not report a paired detection result or mission sensitivity comparison. Raw products remain under the project’s ignored `data/raw/` directory. The Kepler Q1 product SHA-256 is `a47542bd31fa92111f280a29885f6fbe860f0956012b442f780ca6d2cc3a19c6`; the TESS Sector 14 product SHA-256 is `cb3c03f56e27d7adbef81ac6f71dbb3159587af422a0b1f1d9325d710067f7b6`. The TESS FITS header reports `DATA_REL=73` and `PROCVER=spoc-5.0.96-20230729`; adapter records retain available per-product FITS metadata and quality-filter counts.

## Gaia DR3 scope and retrieval

Gaia DR3 epoch photometry is available only for selected source groups; it is not a uniform high-cadence transit-search time series. Gaia’s scanning-law samples are sparse and irregular. Its photometric variability products therefore remain a different measurement scope from the Kepler and TESS light curves. [4] [5]

A source-level query was attempted against the GAIA@AIP TAP service for `gaiadr3.epoch_photometry` and source ID 2132155017099178624. The service returned its maintenance page instead of query data. This response says nothing about whether that source has epoch-photometry rows. No Gaia epoch-photometry file was retrieved, and no Gaia signal or absence conclusion is assigned.

## Reproduction and release notes

Use `data/provenance/kepler10_mast_search_20261208.json` to reproduce the MAST product selection. For any new archive product, preserve the query, UTC retrieval time, observation and product IDs, data URI, filename, SHA-256, catalog cross-match, pipeline version, quality filter, and data-use acknowledgement. An empty query is not evidence of no observation unless the target coordinate, search scope, archive filters, and query response are retained. MAST provides public Kepler light curves and archive-based product retrieval; cite the appropriate mission and archive products in research outputs. [2] [3] [8]

## References

[1]: https://exoplanetarchive.ipac.caltech.edu/overview/Kepler-10 "NASA Exoplanet Archive Kepler-10 Overview"
[2]: https://archive.stsci.edu/kepler/publiclightcurves.html "MAST Kepler Public Light Curves"
[3]: https://astroquery.readthedocs.io/en/stable/api/astroquery.mast.ObservationsClass.html "Astroquery MAST Observations API"
[4]: https://www.cosmos.esa.int/web/gaia/dr3 "Gaia Data Release 3 Contents Summary"
[5]: https://gaia.aip.de/metadata/gaiadr3/epoch_photometry/ "GAIA@AIP Gaia DR3 Epoch Photometry Table"
[6]: https://exofop.ipac.caltech.edu/tess/gototicid.php?target=Kepler-10 "ExoFOP-TESS Kepler-10 Target Page"
[7]: https://lightkurve.github.io/lightkurve/reference/api/lightkurve.search_lightcurve.html "Lightkurve MAST Search API"
[8]: https://archive.stsci.edu/kepler/s_r.html "MAST Kepler Search and Retrieval"
[9]: https://exofop.ipac.caltech.edu/tess/target.php?id=377780790&json "ExoFOP-TESS Kepler-10 Target Record"
