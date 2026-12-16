# Proposed TESS matched-candidate sampling protocol: L 98-59 anchor

## Status

This is a predeclared candidate-screen specification for the next TESS
comparison-cohort build. It does **not** identify quiet stars and it does not
assert that any candidate is eligible. The frame must be generated and
cross-checked before any target is admitted to a scientific cohort.

## Anchor

Use L 98-59 (TIC 307210830) as the initial positive/reference anchor because
the NASA TESS Science Support Center's public Target Pixel File tutorial
identifies this TIC, gives its product metadata, and demonstrates SPOC TPF
availability in Sectors 2 and 5. The tutorial's TPF header reports:

- RA = 124.5319 deg
- Dec = -68.3130 deg
- TESS magnitude = 9.393
- Effective temperature = 3469 K
- Surface gravity logg = 4.9401
- TIC version in the displayed TPF header = 7

The displayed header is a historical TPF metadata record, not a guarantee
that the current TIC release reports identical stellar parameters. The current
filtered TIC query's returned values and release context must be retained.

Source: [NASA TESS Science Support Center — Target Pixel File Tutorial](https://heasarc.gsfc.nasa.gov/docs/tess/Target-Pixel-File-Tutorial.html).

## Candidate-screen criteria

The proposed screen uses the standard MAST filtered TIC count and data-only
services with a conservative RA/Dec bounding box. The downloaded rows are then
filtered by exact spherical angular separation:

- Center: RA 124.5319 deg, Dec -68.3130 deg.
- Search radius: 5.0 deg.
- Effective temperature: 3200–3700 K.
- Surface gravity: logg 4.6–5.3.
- TESS magnitude: 8.4–10.4.
- Exclude TIC 307210830 itself from the written candidate frame.

The intervals are intentionally broad around the anchor values. They are a
candidate-matching screen, not a physical equivalence claim. The 5-degree cone
prioritizes a nearby sky field but does not guarantee that a target lies on the
same TESS camera or CCD, nor that it was observed in the same sectors.

The filters are stored in
`configs/tess_l98_59_matched_control_filters.example.json`. MAST's official
documentation demonstrates count-only filtered TIC queries followed by the
data-only rows service:
[MAST TIC filtered-search examples](https://mast.stsci.edu/api/v0/pyex.html).
The RA/Dec bounding box is deliberately conservative; the final 5-degree
spherical cone is applied to the returned coordinates and recorded in the
manifest.

## Required downstream eligibility gates

A TIC row is only a candidate. Before it can be used as a comparison target:

1. Cross-match the TIC ID against frozen ExoFOP TOI and CTOI snapshots.
2. Cross-match against a frozen NASA Exoplanet Archive PSCompPars snapshot.
3. Cross-match against available TESS TCE/DV records and known false-positive,
   eclipsing-binary, and variable-star sources.
4. Verify exact public MAST SPOC light-curve and target-pixel products, sector,
   cadence, processing version, data coverage, quality flags, and usable
   observation intervals.
5. Apply the same predeclared search pipeline and detection criteria as the
   positive/reference targets.
6. Run injection-recovery at matched periods, durations, depths, and observing
   conditions to measure target-specific sensitivity.
7. Record an independent reviewer decision and all exclusions with source
   snapshots, product IDs, and hashes.

No catalogue non-match is sufficient to call a star quiet. If the pipeline
finds no signal, the admissible statement is limited to: no signal was detected
within the specified search scope and measured sensitivity. It is not proof of
physical absence.

## Reproducibility

Use the command in
[the MAST TIC sampling-frame builder guide](mast_tic_sampling_frame.md).
Keep the generated raw MAST count/page responses and
`tic_sampling_frame_manifest.json` with the downstream membership audits.
Do not edit the downloaded candidate frame by hand; record all exclusions
through the CLI or a separately versioned adjudication file.
