# Public release readiness

**Prepared by:** Manus AI  
**Status date:** 2026-12-12  
**Status:** Development changes are under review on GitHub; no tagged, archived, or preprint research release has been created.

## Current repository state

The public GitHub repository is `0ssy/THE_UNSEEN`, with `main` still at the reviewed baseline while development is isolated in review branches. Pull request [#1](https://github.com/0ssy/THE_UNSEEN/pull/1) adds cross-version CI and makes the TESS adapter test independent of ignored raw files. Pull request [#2](https://github.com/0ssy/THE_UNSEEN/pull/2) adds frozen IB1 observation-condition stratification and case-level error analysis; it is based on the first development branch and should be reviewed after or together with PR #1. Neither pull request has been merged as of this status record. A passing CI run is software verification, not scientific validation or a research release.

The working project now has an MIT license for original software and a CC BY 4.0 notice limited to the four generated IB1.0 core files. `docs/licensing.md` defines those scopes and exclusions. The existing [GitHub repository](https://github.com/0ssy/THE_UNSEEN) has no `CITATION.cff`, release tag, DOI, or preprint for this research closeout. `pyproject.toml` still declares version `0.1.0` and describes the package as a research prototype. The manuscript draft is at [`paper/THE_UNSEEN_research_paper.md`](../paper/THE_UNSEEN_research_paper.md). Its authorship and affiliations still need to be assigned by the project owner.

## Release contents and handling

The source tree includes the IB1.0 observations, labels, partitions, manifest, result JSON files, code, tests, and documentation needed to reproduce the synthetic comparison. The benchmark documentation defines how labels remain separate from evidence during assessment. Reproduction of the real archive example uses documented MAST URIs and hashes rather than requiring raw FITS products to be committed.

The project also contains local-only material. `data/private/` contains original private provenance and must not be published. Raw archive and pilot files are in `data/raw/`. Several generated light-curve, injection, and validation artifacts under `data/processed/` total approximately 87 MB. The current `.gitignore` excludes `data/private/`, `data/raw/*`, `data/training/`, and only top-level JSONL files in `data/processed/`; it does not exclude all processed CSV, JSON, or image outputs. Because the ZIP-derived workspace has no Git index, any staged-file audit must use the separate clone.

MAST states that most hosted data are public domain under CC0, while identifying exceptions such as community high-level science products under CC BY 4.0 and specified GSC/DSS products under CC BY-NC-SA 4.0. Its product-level `PUBLIC` field is not a substitute for checking the applicable product category. MAST also requests mission acknowledgements in scholarly publications. See the [MAST data-use policy](https://archive.stsci.edu/publishing/data-use) and [mission acknowledgements](https://archive.stsci.edu/publishing/mission-acknowledgements). The source log records product identifiers, URIs, retrieval details, hashes, and processing choices in [`real_data_source_log.md`](real_data_source_log.md).

The two legacy Random Forest model files total about 8 MB. Their provenance, intended role, and redistribution status should be documented before deciding whether they belong in a release. Existing assets and experiments have not been deleted or altered as part of this audit.

## License scopes applied locally

The project owner approved the [MIT License](https://opensource.org/license/mit) for original project software and [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.en) for four generated IB1.0 files: `observations.json`, `labels.json`, `partitions.json`, and `manifest.json`. The notices are in the root `LICENSE` and `data/benchmark/independent_v1/LICENSE`. Attribution details and full exclusions are recorded in [`docs/licensing.md`](licensing.md).

The license notices exclude MAST products, private/raw/processed mission data, legacy model files, quarantine data, and other files not specifically listed. The candidate includes one MAST query-metadata JSON record for product selection; it is not a FITS product and is not relicensed by the project. Do not include MAST FITS products; retrieve them from recorded archive URIs. Preserve mission acknowledgements in scholarly work. Keep legacy model files out of any release until their provenance and redistribution status are resolved. Add a [`CITATION.cff`](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-citation-files) after the owner supplies author names, affiliations, and a release identifier. Citation metadata is separate from licensing.

## Required owner decisions before publication

Final manuscript author names and affiliations are still needed for the paper and citation metadata. A GitHub source synchronization does not constitute a tagged or archived research release. The approved licenses do not resolve provenance or redistribution rights for unrelated artifacts.

The proposed source synchronization uses an explicit allowlist: software source, tests, configuration, documentation, the manuscript draft, synthetic IB1.0 data, synthetic benchmark results, and only `data/provenance/kepler10_mast_search_20261208.json`. It excludes private provenance, raw and processed mission data, archive science products, legacy model files, and legacy versions. The candidate file list and content hashes must be reviewed in the separate clone before commit.

## Publication actions not taken

No pull request has been merged by the project owner, and no release tag, archive deposit, DOI, preprint, public announcement, or external scientific review has been created. Development commits and open pull requests are source-control work only; they do not constitute a formal research release. Manuscript authorship and formal release metadata remain open.
