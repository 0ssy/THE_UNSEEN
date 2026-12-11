# License scope and attribution

**Prepared by:** Manus AI  
**Owner-approved choices:** MIT for original project software; CC BY 4.0 for the generated IB1.0 core dataset.

## Original software

The root [`LICENSE`](../LICENSE) applies the MIT License to original software source code and software configuration maintained by THE UNSEEN project. This includes the package source in `src/unseen/`, the test suite in `tests/`, benchmark configuration in `configs/`, and the package/build metadata used to install the software. The copyright notice identifies the project contributor group pending any owner-supplied individual or institutional attribution.

The MIT notice does not cover third-party libraries, externally sourced content, mission archive observations, legacy model weights, or any file carrying a separate license or provenance notice.

## Generated IB1.0 benchmark

The CC BY 4.0 notice in [`data/benchmark/independent_v1/LICENSE`](../data/benchmark/independent_v1/LICENSE) applies only to the four project-generated IB1.0 core files in that directory: `observations.json`, `labels.json`, `partitions.json`, and `manifest.json`. The recommended attribution is: “THE UNSEEN project contributors, Independent Benchmark IB1.0, 2026,” with a link to the [project repository](https://github.com/0ssy/THE_UNSEEN) and the CC BY 4.0 license. Reusers must give appropriate credit, link the license, and indicate changes, as required by the [CC BY 4.0 deed and legal code](https://creativecommons.org/licenses/by/4.0/deed.en).

The notice does not cover the `quarantine/` subdirectory, the generator or evaluator code, other benchmark versions, legacy synthetic data, TESS/Kepler/Gaia records, raw or processed astronomical observations, model files, or other repository documentation. Those items retain their own terms or are not licensed by these two notices.

## Astronomical archive products and model files

The project does not relicense MAST observations or products. The included `data/provenance/kepler10_mast_search_20261208.json` is a query-metadata record for product selection, not a FITS science product, and is not covered by the project licenses. It remains subject to applicable source-archive terms. MAST states that most hosted data are under CC0, lists product-specific exceptions, and provides mission acknowledgement guidance. Follow the [MAST data-use policy](https://archive.stsci.edu/publishing/data-use) and its [mission acknowledgement instructions](https://archive.stsci.edu/publishing/mission-acknowledgements) for any product used or redistributed. Raw archive files remain outside the default release package.

The legacy Random Forest model files are not covered by the MIT or CC BY notices until their provenance and redistribution rights are established. Private provenance under `data/private/` is excluded.

## Citation metadata

A `CITATION.cff` file is not yet included because the project owner has not supplied final author names and affiliations or a release identifier. Citation metadata is separate from license terms. See [GitHub’s citation-file guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-citation-files).
