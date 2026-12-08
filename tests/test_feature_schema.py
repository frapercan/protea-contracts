"""Tests for protea_contracts.feature_schema (T1.2).

Includes the golden test that pins the SHA of ALL_FEATURES so any
rename, reorder, or addition forces a SemVer major bump.
"""

from __future__ import annotations

import pytest

from protea_contracts import (
    ALL_FEATURES,
    CATEGORICAL_FEATURES,
    EMBEDDING_PCA_DIM,
    FEATURE_FAMILIES,
    LABEL_COLUMN,
    NUMERIC_FEATURES,
    RESERVED_COLUMNS,
    SCHEMA_VERSION,
    compute_feature_schema_sha,
    compute_schema_sha,
    required_columns,
)


class TestConstants:
    def test_schema_version(self) -> None:
        assert SCHEMA_VERSION == "v7"

    def test_label_column(self) -> None:
        assert LABEL_COLUMN == "label"

    def test_embedding_pca_dim(self) -> None:
        assert EMBEDDING_PCA_DIM == 16

    def test_emb_pca_columns_match_dim(self) -> None:
        emb_pca_cols = [c for c in NUMERIC_FEATURES if c.startswith("emb_pca_query_")]
        assert len(emb_pca_cols) == EMBEDDING_PCA_DIM

    def test_all_features_is_numeric_plus_categorical(self) -> None:
        assert ALL_FEATURES == NUMERIC_FEATURES + CATEGORICAL_FEATURES

    def test_no_duplicates_in_all_features(self) -> None:
        assert len(ALL_FEATURES) == len(set(ALL_FEATURES))

    def test_label_in_reserved(self) -> None:
        assert LABEL_COLUMN in RESERVED_COLUMNS


class TestFeatureFamilies:
    def test_every_family_member_lives_in_all_features(self) -> None:
        all_set = set(ALL_FEATURES)
        for family, cols in FEATURE_FAMILIES.items():
            for col in cols:
                assert col in all_set, f"{family}.{col} missing from ALL_FEATURES"

    def test_emb_pca_family_size(self) -> None:
        assert len(FEATURE_FAMILIES["emb_pca"]) == EMBEDDING_PCA_DIM


class TestComputeSchemaSha:
    def test_golden_all_features(self) -> None:
        """Golden digest of ALL_FEATURES.

        Pinned: any change to NUMERIC_FEATURES or CATEGORICAL_FEATURES
        breaks this assertion and forces:
          1. A SemVer major bump on protea-contracts.
          2. Re-training of every downstream LightGBM booster.

        Update the literal below intentionally as part of the bump.

        v3 (1.0.0): added k_context (numeric) + plm_id (categorical)
        as pool-stage-injected features for the universal multi-PLM
        reranker (F-RERANK-UNIVERSAL.2). Both columns are absent from
        the raw parquet dumps and injected at stage time. See
        FEATURE_LEAKAGE_AUDIT.md for GO/NO-GO ruling on plm_id.
        Previous golden (v2 / 0.3.0): 145592ed186c

        1.1.0: added the interpro feature family (interpro_hit,
        interpro_score, interpro_n_signatures, six member-DB one-hots,
        plus knn_present / interpro_present presence flags) for the
        vNext InterPro reranker. Previous golden (v3 / 1.0.x): a0986dedd912

        v4 (1.2.0): added the first-place LAFA system families
        (classifier_score / classifier_present, self_prior_score,
        association_total / association_cross / association_present) for
        the lafa-integrate productisation. Additive: existing boosters
        select only their own families, so their family-aware schema hash
        is unchanged. Previous golden (v3 / 1.1.0): 8d9a1668b1a2

        v5 (1.4.0): reconciles the forked main and develop schemas. The
        lineage family (four columns, main-only since 0.4.0) and the
        pool-injected k_context / plm_id (develop-only) now coexist, giving
        75 columns. Previous goldens: b2a5cd46ec6b on main (73 columns),
        8cc4cabded9b on develop (71 columns).

        v6 (1.5.0): adds the protst_text family (protst_text_score,
        protst_vote_fraction, protst_present) for the ProtST text-to-GO
        transfer lever, giving 78 columns. Additive: existing boosters
        select only their own families, so their family-aware schema hash is
        unchanged. Previous golden (v5 / 1.4.0): 4e2c515273d3.

        v7 (2.0.0): adds the nine families of the trees over the sources
        (source_calibrated, source_raw, source_presence, source_channels,
        homology_evidence, donor_admission, calibrated_maximum,
        term_information, own_representation_sources), 57 columns, giving
        135. Additive: TestTheSourceFamiliesAreAdditive pins every earlier
        family's hash. Previous golden (v6 / 1.5.0 to 1.8.0): bcb5453c5a0e.
        """
        sha = compute_schema_sha(ALL_FEATURES)
        assert sha == "8e9b2908e40b", (
            f"ALL_FEATURES sha drifted from golden: got {sha}. "
            "If this change is intended, bump protea-contracts to "
            "the next major and update this golden literal."
        )

    def test_order_invariant(self) -> None:
        a = compute_schema_sha(ALL_FEATURES)
        shuffled = list(reversed(ALL_FEATURES))
        b = compute_schema_sha(shuffled)
        assert a == b

    def test_membership_sensitive(self) -> None:
        a = compute_schema_sha(ALL_FEATURES)
        b = compute_schema_sha([*ALL_FEATURES, "fake_extra"])
        assert a != b

    def test_returns_12_hex_chars(self) -> None:
        sha = compute_schema_sha(["a", "b"])
        assert len(sha) == 12
        int(sha, 16)  # raises if not hex


class TestComputeFeatureSchemaSha:
    def test_family_order_invariant(self) -> None:
        a = compute_feature_schema_sha(["knn", "alignment_nw"])
        b = compute_feature_schema_sha(["alignment_nw", "knn"])
        assert a == b

    def test_drop_changes_sha(self) -> None:
        a = compute_feature_schema_sha(["knn"])
        b = compute_feature_schema_sha(["knn"], drop=["distance"])
        assert a != b

    def test_unknown_family_raises(self) -> None:
        with pytest.raises(KeyError):
            compute_feature_schema_sha(["does_not_exist"])

    def test_returns_12_hex_chars(self) -> None:
        sha = compute_feature_schema_sha(["knn"])
        assert len(sha) == 12
        int(sha, 16)


class TestRequiredColumns:
    def test_default_includes_reserved_and_all_features(self) -> None:
        cols = required_columns()
        assert RESERVED_COLUMNS[0] in cols
        assert ALL_FEATURES[0] in cols

    def test_drop_excludes(self) -> None:
        cols = required_columns(drop=["distance"])
        assert "distance" not in cols
        # other reserved still present
        assert "protein_accession" in cols

    def test_family_filter(self) -> None:
        cols = required_columns(families=["knn"])
        # reserved always included
        assert "protein_accession" in cols
        assert "distance" in cols
        # alignment family not included
        assert "identity_nw" not in cols

    def test_unknown_family_raises(self) -> None:
        with pytest.raises(KeyError):
            required_columns(families=["does_not_exist"])

    def test_no_duplicates_in_output(self) -> None:
        cols = required_columns()
        assert len(cols) == len(set(cols))


#: The families of release 2.0.0, the trees over the sources.
SOURCE_FAMILIES: tuple[str, ...] = (
    "source_calibrated",
    "source_raw",
    "source_presence",
    "source_channels",
    "homology_evidence",
    "donor_admission",
    "calibrated_maximum",
    "term_information",
    "own_representation_sources",
)

#: Every family of schema v6 and its family-aware hash at v6 (release 1.8.0).
V6_FAMILY_HASHES: dict[str, str] = {
    "knn": "2fe3931d057a",
    "knn_distance": "f6ea5e92d92b",
    "knn_vote": "e367c7e06ba9",
    "alignment_nw": "0a57f6e09b6b",
    "alignment_sw": "f72e93f55c20",
    "length": "a83f8e81bc0e",
    "taxonomy_pair": "51dab0fe641f",
    "taxonomy_voters": "d1de464dbc71",
    "go_context": "1b69f7b6cbf3",
    "anc2vec_neighbor": "d1524f9815f3",
    "anc2vec_query": "1bf2c3ef8fbf",
    "emb_pca": "2f86413268b7",
    "lineage": "63912e081c1e",
    "annotation_meta": "4312c5e736f9",
    "plm_context": "fdf203c71141",
    "k_neighborhood": "986014db8341",
    "interpro": "eacb94af5742",
    "classifier": "b915bce039b0",
    "self_prior": "1eef4f1189be",
    "association": "eda50741977c",
    "protst_text": "16045cecc0f2",
}


class TestTheSourceFamiliesAreAdditive:
    """Release 2.0.0 adds the source families and moves nothing that was there.

    A booster selects its families and is keyed by their family-aware hash, so
    every booster trained on the families of v6 keeps its key; only the digest
    of ALL_FEATURES and SCHEMA_VERSION move.
    """

    def test_the_families_are_the_earlier_ones_then_the_source_families(self) -> None:
        assert list(FEATURE_FAMILIES) == [*V6_FAMILY_HASHES, *SOURCE_FAMILIES]

    @pytest.mark.parametrize(("family", "expected"), sorted(V6_FAMILY_HASHES.items()))
    def test_every_earlier_family_keeps_its_hash(self, family: str, expected: str) -> None:
        assert compute_feature_schema_sha([family]) == expected

    def test_the_earlier_families_together_keep_their_hash(self) -> None:
        assert compute_feature_schema_sha(list(V6_FAMILY_HASHES)) == "92ba5a20c135"

    def test_the_source_families_hash(self) -> None:
        """Pinned like the golden: a source column renamed or moved changes it."""
        assert compute_feature_schema_sha(list(SOURCE_FAMILIES)) == "68ad0ab7d88b"

    def test_no_source_column_belongs_to_an_earlier_family(self) -> None:
        earlier = set().union(*(FEATURE_FAMILIES[f] for f in V6_FAMILY_HASHES))
        source = set().union(*(FEATURE_FAMILIES[f] for f in SOURCE_FAMILIES))
        assert not earlier & source
        assert earlier | source == set(ALL_FEATURES)

    def test_the_source_columns_follow_the_earlier_ones_in_each_list(self) -> None:
        """v6's 73 numeric and 5 categorical columns keep their positions."""
        source = set().union(*(FEATURE_FAMILIES[f] for f in SOURCE_FAMILIES))
        assert not source & set(NUMERIC_FEATURES[:73])
        assert set(NUMERIC_FEATURES[73:]) <= source
        assert CATEGORICAL_FEATURES[:5] == [
            "qualifier",
            "evidence_code",
            "taxonomic_relation",
            "aspect",
            "plm_id",
        ]
        assert set(CATEGORICAL_FEATURES[5:]) <= source
        assert len(NUMERIC_FEATURES) + len(CATEGORICAL_FEATURES) == 135

    def test_the_categorical_source_columns(self) -> None:
        assert CATEGORICAL_FEATURES[5:] == [
            "channel_own_annotations",
            "channel_homology_vote",
            "channel_neighbor",
            "donor_route",
            "donor_identity_band",
            "maximum_winner",
        ]

    def test_each_source_has_its_calibrated_raw_and_presence_columns(self) -> None:
        """Own annotations score every own term 1 (no raw column); the term-frequency
        prior proposes every term above its floor (no presence flag)."""
        columns = set(ALL_FEATURES)
        sources = [c.removeprefix("calibrated_") for c in columns if c.startswith("calibrated_")]
        assert len(sources) == 13
        for source in sources:
            assert (f"raw_{source}" in columns) is (source != "own_annotations"), source
            assert (f"present_{source}" in columns) is (source != "term_frequency"), source

    def test_the_own_representation_sources_are_a_family_of_their_own(self) -> None:
        assert FEATURE_FAMILIES["own_representation_sources"] == [
            f"{kind}_{source}"
            for source in ("theme_count_map", "residue_words_neighbor", "theme_mass_neighbor")
            for kind in ("calibrated", "raw", "present")
        ]
