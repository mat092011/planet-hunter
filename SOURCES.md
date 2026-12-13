# Sources and reuse

## Project snapshots

- [Research code and experiment records](https://github.com/mat092011/halo/tree/e0986321de0f0f2c09abcf9992fec988bb1ae751/competition/planet) from the public Halo fork, preserved under `competition/planet/`. The standalone repository does not include Halo itself or its Git history.
- [Observatory files](https://huggingface.co/spaces/mat092011/planet-hunter-search/tree/deafc90fce115ca74384e225b12b9a97d8f0a9ff) from the public Space. [Checksums](observatory/SHA256SUMS) cover the bundled snapshot. The screenshots show the project interface and saved measurements.
- Training used White Circle Halo 1.3.1 and [OpenAI GPT-OSS-20B](https://huggingface.co/openai/gpt-oss-20b/tree/6cee5e81ee83917806bbde320786a8fb61efebee). See the [original manifest](https://github.com/mat092011/halo/blob/e0986321de0f0f2c09abcf9992fec988bb1ae751/competition/submission.yaml) for model versions, evaluation conditions, reused work and agent disclosures.

## Observations

The measurements draw on NASA TESS and Kepler observations from [MAST](https://archive.stsci.edu/), including SPOC products and the [MIT Quick-Look Pipeline](https://archive.stsci.edu/hlsp/qlp). Stellar and planetary information comes from the TESS Input Catalog, [ExoFOP](https://exofop.ipac.caltech.edu/tess/) and the [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/). See the [survey data card](competition/planet/search/cards/dataset.md), [literature record](competition/planet/search/LITERATURE.md) and [equations and publications](competition/planet/study/ARCHIVE.md).

The companion study uses [ESA Gaia](https://www.cosmos.esa.int/gaia) observations processed by the [Gaia Data Processing and Analysis Consortium](https://www.cosmos.esa.int/web/gaia/dpac/consortium). Credit ESA/Gaia/DPAC. The project computes the response maps, simulations and fits. Gaia data are subject to [CC BY-NC 3.0 IGO](https://creativecommons.org/licenses/by-nc/3.0/igo/) and [ESA archive terms](https://www.cosmos.esa.int/web/esdc/terms-and-conditions). See the [Gaia references](competition/planet/search/GAIA.md) and [full study credits](https://mat092011-planet-hunter-search.static.hf.space/study.html#sources).

## Licensing

The original standalone project code is provided under [Apache 2.0](LICENSE). Third-party work, data and model weights retain their own terms. See [White Circle competition terms, section 6](https://whitecircle.com/halo/competition/terms.md) and the [Halo license](https://github.com/whitecircle/halo/blob/main/LICENSE). Preserve the source acknowledgments and check provider restrictions before redistributing data or using them commercially.
