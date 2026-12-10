# Changelog

All notable changes to `protea-contracts` are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Because every consumer in the PROTEA stack pins this package, breaking changes
(removed or renamed exports, payload field changes, ABC signature changes, or a
moved `compute_schema_sha` / `axis_tuple_shortid` digest) require a major bump.

## [Unreleased]

### Documentation

- The README and the quickstart install the package from the repository, pinned
  to a commit, instead of `pip install protea-contracts`: the package is not on
  PyPI yet, so the bare name would install whatever someone registers under it.
  The PyPI badge is removed until the first release is published.

## [2.0.0]

The feature schema gains the columns of the trees over the sources: for each
candidate (protein, GO term) of a window, what a stack of calibrated sources
stored about it. The digest of `ALL_FEATURES` moves, so the release is major.
Every family that was there keeps its columns and its family-aware hash, so a
booster trained on them keeps its key; a consumer that selects the whole of
`ALL_FEATURES` needs the 57 new columns, NaN where it has nothing for them.

### Added

- Nine feature families, 57 columns: schema `v7`, 135 columns.
  - `source_calibrated`: each source's calibrated probability for the
    candidate, and `sources_proposing`, how many sources propose it. The
    sources are the protein's own annotations, the homology vote, the nearest
    neighbour, the term-frequency prior, the own-annotation ranker, the
    per-term logistic and multilayer perceptron heads, the count map, the own
    sequence encoder's neighbour and co-annotation.
  - `source_raw`: each source's score before calibration (none for own
    annotations, which score every own term 1).
  - `source_presence`: whether each source proposes the candidate (none for
    the term-frequency prior, which proposes every term above its floor).
  - `source_channels`: the evidence channel of the best supporting row of own
    annotations, the homology vote and the nearest neighbour (categorical),
    and how many channels support the candidate.
  - `homology_evidence`: the homology vote's best voter for the term (local
    and global identity, bit score, log10 e-value, whether a twin), the
    protein's total vote weight and the voters carrying the term.
  - `donor_admission`: the best donor's admission route and identity band
    (categorical).
  - `calibrated_maximum`: the largest calibrated probability, the source it
    came from (categorical), and the runner-up.
  - `term_information`: the term's information accretion on the window.
  - `own_representation_sources`: the calibrated, raw and presence columns of
    the sources over the ladder's own label-free representations (the count
    map over lexicon themes, the nearest neighbours by five-residue words and
    by theme mass), a family of their own so a booster can leave them out.

  Each column has its `FeatureDoc`, declared absent in the retrieval-path
  research-dataset export, which emits NaN for every one of them; the export
  over a window's stored sources fills them.
- `whiten_above_storage_noise`, an `EmbeddingTransform` value: whitening
  through the covariance's own eigenvalues, each floored at the rounding
  variance of the bank's float16 storage. The space statistics PROTEA recorded
  for 17 bank configurations (revision `ce227f85`) count eigenvalues below
  Ledoit-Wolf's shrinkage floor or below that rounding variance in 11 of them,
  so whitening has a second value beside `whiten`.
- The package metadata names its homepage, repository, documentation,
  changelog and issue tracker.

### Changed

- `SCHEMA_VERSION` `v6` to `v7`; `compute_schema_sha(ALL_FEATURES)`
  `bcb5453c5a0e` to `8e9b2908e40b`. The 21 earlier families keep their
  family-aware hashes, which a test now pins one by one.
- `NUMERIC_FEATURES` gains 51 columns after its 73 and
  `CATEGORICAL_FEATURES` six after its five; no earlier column moves within
  its list.
- One version string: `pyproject.toml` holds it, `protea_contracts.__version__`
  and the documentation read it from the installed distribution, and a test
  checks that the README's status line and this file's newest entry agree.
- The schema fork guard compares a pull request into `develop` with `main`
  only when `main` holds commits the pull request lacks. `develop` is the
  trunk and each release fast-forwards `main` to it, so while `main` is an
  ancestor a schema change only leads the last release.

## [1.8.0]

The predict payloads can now name what a comparison with the literature's
baselines needs: the space the search runs in, the donor set, the evidence
channels, and an exclusion of the query after retrieval. Every new field and
value defaults to what stored payloads did.

### Added

- `EmbeddingTransform` and the `embedding_transform` field on
  `PredictGOTermsPayload` and `PredictGOTermsBatchPayload` (#55): the space
  the neighbour search runs in. `center`, `standardize`, `whiten` (through a
  Ledoit-Wolf shrunk covariance), `remove_dominant_directions` (as many
  leading principal directions as the scree elbow of the bank's spectrum
  chooses) and `remove_dominant_directions_fixed_count` (the literal
  `floor(d / 100)`, reported and never adopted). Unset is the configuration's
  own space; an unknown name such as `none`, `centre`, `zca`,
  `all-but-the-top` or the empty string is refused.
- `EvidenceChannel`, the seven evidence channels of PROTEA's partition of GOA
  rows: `truth`, `curated`, `phylogenetic`, `orthology_electronic`,
  `reviewed_field_electronic`, `signature_electronic` and `no_data` (#55).
- `DonorPolicy.donor_set_id`, which admits only the donors a declared set of
  photo members lists, and `DonorPolicy.evidence_channels`, which admits only
  the annotations whose channel at the cut is listed (non-empty, each channel
  once) (#55). Either makes the policy non-permissive and is appended to
  `cache_discriminator()` only when set, as `donors=<id>` and as
  `channels=<a,b>` with the channels sorted. While unset, each is left out of
  the dump, so every policy recorded before this release dumps byte-identical
  and keeps its cache key.
- `accession_after_retrieval`, a `SelfExclusion` value (#55): the search
  returns the asked depth from the pool as it stands and the query's own
  accession is dropped afterwards, as LAFA's embedding baseline does, so a
  query in the pool keeps one neighbour fewer. A payload that names it must
  set `exclude_self_neighbour` to true.
- First released here, after landing on `main` without a version of their
  own: `exclude_self_neighbour` on both predict payloads (#51),
  `DonorPolicy.admitted_by_release` (#52), and the `self_exclusion` rule with
  `none`, `sequence` and `accession` (#54).

### Changed

- `ProteaPayload` refuses a key its model does not declare (`extra="forbid"`)
  instead of dropping it (#50). Of the 1,727 job payloads on record when it
  landed, none carried one.

The feature contract does not move: `ALL_FEATURES` keeps its 78 columns and
its digest (`bcb5453c5a0e`, schema `v6`), and no export was removed or
renamed.

## [1.3.0]

### Added

- `feature_docs` module: the single source of truth for what each canonical
  feature column measures, how it is computed in words, who produces it, and
  whether a producer runs in the default export. Exposes the frozen
  `FeatureDoc` dataclass, the `FeatureStatus` enum (`PRODUCED`,
  `DECLARED_ABSENT`, `POOL_INJECTED`, `BROKEN`) and the
  `FEATURE_DOCS` mapping with one entry per column in `ALL_FEATURES` (71
  entries). The six LAFA columns (`classifier_*`, `self_prior_score`,
  `association_*`) are recorded as `DECLARED_ABSENT` per ADR-D45: their
  producers exist but no producer runs in the default export, so it emits
  `NaN`.
- `scripts/check_feature_docs.py` drift lint (also asserted in
  `tests/test_feature_docs.py`): fails if a declared feature lacks a
  `FeatureDoc`, if a doc names an undeclared column, or if a doc's family
  disagrees with `FEATURE_FAMILIES`. Wired into the `ci` workflow.
- Sphinx reference page `reference/feature_docs` rendered at build time from
  `FEATURE_DOCS` via a `feature-docs-table` directive, so the docs cannot
  drift from the registry.

This release is additive: no export was removed or renamed, no payload or ABC
signature changed, and the `ALL_FEATURES` fingerprint is unchanged
(`8cc4cabded9b`). `__all__` remains a superset of the previous surface.

## [1.1.0]

### Added

- `interpro` feature family in `feature_schema`: `interpro_hit`,
  `interpro_score`, `interpro_n_signatures`, the member-DB one-hots
  (`interpro_db_pfam`, `interpro_db_panther`, `interpro_db_superfamily`,
  `interpro_db_smart`, `interpro_db_cdd`, `interpro_db_prosite`) and the
  per-source presence flags (`knn_present`, `interpro_present`). The columns
  join `ALL_FEATURES` (numeric block) and a new `interpro` entry in
  `FEATURE_FAMILIES` so the export producer and reranker lab can reference the
  InterPro signature-to-GO mapping features. The `ALL_FEATURES` golden digest
  moves from `a0986dedd912` to `8d9a1668b1a2`.

## [Unreleased]

### Added

- Quickstart guide for plugin authors in the Sphinx docs.
- API reference page and concepts section for the `axis_tuple` module
  (`CANONICAL_AXIS_KEYS`, `axis_tuple_shortid`), previously undocumented.
- `docs.yml` CI workflow that builds the docs with warnings-as-errors and
  publishes them to GitHub Pages from `develop`.
- This changelog.

### Changed

- Internal refactor (behaviour-preserving, public surface unchanged): the
  shared `sha256(...)[:12]` short-digest formula now lives in a single private
  `_hashing.short_sha` helper used by `axis_tuple_shortid`,
  `compute_schema_sha`, `compute_feature_schema_sha` and `DatasetSpec.hash`.
  The duplicated non-empty-string field validators in `payloads.py` collapse
  into one helper.
- Reworked the docs toctree into a narrative (getting started, the contract
  model, API reference, development) and refreshed README badges, hosted-docs
  link, and version references to the 1.x line.

## [1.0.1] - 2026-06-07

### Fixed

- Restored the `axis_tuple` module (`CANONICAL_AXIS_KEYS`,
  `axis_tuple_shortid`) that the 1.0.0 bump dropped from the public surface,
  which had broken consumers that join on the axis-tuple shortid.

## [1.0.0] - 2026-06-07

### Added

- Pool-context feature families (`plm_context`, `k_neighborhood`) and the
  matching `plm_id` / `k_context` columns in `ALL_FEATURES`.

## [0.3.0] - 2026-05-12

### Added

- Streaming record and payload types for the UniProt and QuickGO sources.

## [0.2.0] - 2026-05-08

### Added

- Embedding payload contract (`EmbeddingPayload`) with mean-pool and
  per-residue granularities.

## [0.1.0] - 2026-05-05

### Added

- Initial contract surface: the four plugin ABCs, the canonical feature
  schema with `compute_schema_sha`, the prediction payloads, the dataset
  manifest, and the pure-function bio utilities.

[Unreleased]: https://github.com/frapercan/protea-contracts/compare/v1.0.1...HEAD
[1.0.1]: https://github.com/frapercan/protea-contracts/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/frapercan/protea-contracts/compare/v0.3.0...v1.0.0
[0.3.0]: https://github.com/frapercan/protea-contracts/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/frapercan/protea-contracts/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/frapercan/protea-contracts/releases/tag/v0.1.0
