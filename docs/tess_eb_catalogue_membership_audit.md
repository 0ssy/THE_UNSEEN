# TESS-EBs catalogue membership audit

The candidate-pool workflow retrieves the published TESS-EBs v1.0 table through the public VizieR TAP mirror using ADQL. It records the exact table name, query, HTTP response metadata, downloaded catalogue SHA-256, and all matching TIC rows.

The primary catalogue is the [MAST TESS-EBs HLSP](https://archive.stsci.edu/hlsp/tess-ebs), published by Prša et al. 2022 ([DOI 10.17909/t9-9gm4-fx30](https://doi.org/10.17909/t9-9gm4-fx30)). The mirror table is [VizieR J/ApJS/258/16/tess-ebs](https://vizier.cds.unistra.fr/viz-bin/VizieR-3?-source=J/ApJS/258/16). VizieR exposes catalogue tables through the [TAPVizieR ADQL service](https://tapvizier.cds.unistra.fr/adql/about.html).

TESS-EBs v1.0 covers TESS 2-minute Light Curve Files from Sectors 1-26. It is not a complete eclipsing-binary census. A TIC match is a confounder flag, not proof that a particular TCE is caused by an eclipsing binary. A non-match is not evidence that the target is not an eclipsing binary or is astrophysically quiet.

The module preserves multiple signal rows for one TIC, rejects duplicate TICs in the candidate frame, and never creates an EB-free or quiet-star label.
