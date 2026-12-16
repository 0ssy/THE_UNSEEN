# TESS-EBs catalogue membership audit

The candidate-pool workflow retrieves the published TESS-EBs v1.0 table through Astroquery's VizieR catalogue service. It tries the documented CfA Harvard, IDIA, and NAOJ mirrors in that order and records the mirror that served the successful response, returned columns, downloaded catalogue SHA-256, and all matching TIC rows.

The primary catalogue is the [MAST TESS-EBs HLSP](https://archive.stsci.edu/hlsp/tess-ebs), published by Prša et al. 2022 ([DOI 10.17909/t9-9gm4-fx30](https://doi.org/10.17909/t9-9gm4-fx30)). MAST identifies the v1.0 catalogue file as `hlsp_tess-ebs_tess_lcf_s0001-s0026_tess_v1.0_cat.csv`. The VizieR mirror table is [J/ApJS/258/16/tess-ebs](https://vizier.cfa.harvard.edu/viz-bin/VizieR-3?-source=J/ApJS/258/16).

CDS reported degraded availability for its Strasbourg-hosted VizieR services in November 2026. The adapter therefore does not rely on the default Strasbourg endpoint; it uses the explicitly documented mirrors and preserves the selected mirror in the audit output.

TESS-EBs v1.0 covers TESS 2-minute Light Curve Files from Sectors 1-26. It is not a complete eclipsing-binary census. A TIC match is a confounder flag, not proof that a particular TCE is caused by an eclipsing binary. A non-match is not evidence that the target is not an eclipsing binary or is astrophysically quiet.

The module preserves multiple signal rows for one TIC, rejects duplicate TICs in the candidate frame, and never creates an EB-free or quiet-star label.
