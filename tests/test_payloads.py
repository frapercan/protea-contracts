"""Tests for protea_contracts.payloads (T1.3)."""

from __future__ import annotations

import uuid
from typing import get_args

import pytest
from pydantic import Field, ValidationError

from protea_contracts import (
    PredictGOTermsBatchPayload,
    PredictGOTermsPayload,
    ProteaPayload,
    RerankerSpec,
    StorePredictionsPayload,
)
from protea_contracts.payloads import EmbeddingTransform, SelfExclusion


def _uuid() -> str:
    return str(uuid.uuid4())


class TestProteaPayloadBase:
    def test_strict_mode_rejects_string_for_bool(self) -> None:
        class _P(ProteaPayload, frozen=True):
            flag: bool = False

        with pytest.raises(ValidationError):
            _P.model_validate({"flag": "yes"})

    def test_frozen(self) -> None:
        class _P(ProteaPayload, frozen=True):
            n: int = 1

        p = _P()
        with pytest.raises(ValidationError):
            p.n = 2  # type: ignore[misc]


class TestPredictGOTermsPayload:
    def _kwargs(self, **overrides: object) -> dict[str, object]:
        defaults: dict[str, object] = {
            "embedding_config_id": _uuid(),
            "annotation_set_id": _uuid(),
            "ontology_snapshot_id": _uuid(),
        }
        defaults.update(overrides)
        return defaults

    def test_minimal_valid_payload(self) -> None:
        p = PredictGOTermsPayload.model_validate(self._kwargs())
        # Defaults preserved exactly.
        assert p.limit_per_entry == 5
        assert p.batch_size == 1024
        assert p.search_backend == "numpy"
        assert p.compute_alignments is True
        assert p.compute_taxonomy is True
        assert p.compute_reranker_features is True
        assert p.compute_v6_features is False
        assert p.compute_lineage_features is False
        assert p.expand_votes_to_ancestors is False
        assert p.aspect_separated_knn is True
        assert p.reranker_model_id is None

    def test_empty_id_raises(self) -> None:
        with pytest.raises(ValidationError):
            PredictGOTermsPayload.model_validate(
                self._kwargs(embedding_config_id="")
            )
        with pytest.raises(ValidationError):
            PredictGOTermsPayload.model_validate(
                self._kwargs(ontology_snapshot_id="   ")
            )

    def test_strips_whitespace(self) -> None:
        p = PredictGOTermsPayload.model_validate(
            self._kwargs(embedding_config_id="  abc  ")
        )
        assert p.embedding_config_id == "abc"

    def test_limit_per_entry_must_be_positive(self) -> None:
        with pytest.raises(ValidationError):
            PredictGOTermsPayload.model_validate(self._kwargs(limit_per_entry=0))

    def test_query_accessions_optional(self) -> None:
        p = PredictGOTermsPayload.model_validate(self._kwargs())
        assert p.query_accessions is None
        p2 = PredictGOTermsPayload.model_validate(
            self._kwargs(query_accessions=["P12345", "Q67890"])
        )
        assert p2.query_accessions == ["P12345", "Q67890"]


class TestPredictGOTermsBatchPayload:
    def _kwargs(self, **overrides: object) -> dict[str, object]:
        defaults: dict[str, object] = {
            "embedding_config_id": _uuid(),
            "annotation_set_id": _uuid(),
            "ontology_snapshot_id": _uuid(),
            "prediction_set_id": _uuid(),
            "parent_job_id": _uuid(),
            "query_accessions": ["P12345"],
        }
        defaults.update(overrides)
        return defaults

    def test_valid_payload(self) -> None:
        p = PredictGOTermsBatchPayload.model_validate(self._kwargs())
        assert p.limit_per_entry == 5
        assert p.aspect_separated_knn is True

    def test_query_accessions_required(self) -> None:
        kwargs = self._kwargs()
        del kwargs["query_accessions"]
        with pytest.raises(ValidationError):
            PredictGOTermsBatchPayload.model_validate(kwargs)

    def test_reranker_context_optional(self) -> None:
        p = PredictGOTermsBatchPayload.model_validate(self._kwargs())
        assert p.reranker_model_id is None
        assert p.reranker_artifact_uri is None
        assert p.reranker_feature_schema_sha is None


class TestStorePredictionsPayload:
    def test_valid_payload(self) -> None:
        p = StorePredictionsPayload.model_validate(
            {
                "parent_job_id": _uuid(),
                "prediction_set_id": _uuid(),
                "predictions": [{"protein": "P1", "go": "GO:1"}],
            }
        )
        assert p.is_final_chunk is True
        assert len(p.predictions) == 1

    def test_is_final_chunk_overridable(self) -> None:
        p = StorePredictionsPayload.model_validate(
            {
                "parent_job_id": _uuid(),
                "prediction_set_id": _uuid(),
                "predictions": [],
                "is_final_chunk": False,
            }
        )
        assert p.is_final_chunk is False


class TestRerankerSpec:
    def test_minimal_valid(self) -> None:
        spec = RerankerSpec.model_validate({"runner": "lightgbm"})
        assert spec.objective == "lambdarank"
        assert spec.enabled_feature_families is None
        assert spec.drop_features == []
        assert spec.seed == 42
        assert spec.extras == {}

    def test_runner_required(self) -> None:
        with pytest.raises(ValidationError):
            RerankerSpec.model_validate({})
        with pytest.raises(ValidationError):
            RerankerSpec.model_validate({"runner": ""})

    def test_runner_stripped(self) -> None:
        spec = RerankerSpec.model_validate({"runner": "  lightgbm  "})
        assert spec.runner == "lightgbm"

    def test_extras_passthrough(self) -> None:
        spec = RerankerSpec.model_validate(
            {"runner": "lightgbm", "extras": {"num_boost_round": 5000}}
        )
        assert spec.extras["num_boost_round"] == 5000

    def test_frozen(self) -> None:
        spec = RerankerSpec.model_validate({"runner": "lightgbm"})
        with pytest.raises(ValidationError):
            spec.runner = "gnn"  # type: ignore[misc]


class TestAProteinIsNotAutomaticallyItsOwnNeighbour:
    """The retriever can be told to exclude the query from its own neighbourhood.

    Recorded rather than assumed, and defaulting to the historical behaviour, so
    that a stored result keeps its meaning and a new one can say which of the two
    it is. The two are levels of the retriever, not a detail of how it ran.
    """

    def test_it_defaults_to_the_behaviour_every_stored_run_had(self) -> None:
        from protea_contracts import PredictGOTermsPayload

        p = PredictGOTermsPayload.model_validate(
            {"embedding_config_id": "22222222-2222-2222-2222-222222222222",
             "annotation_set_id": "33333333-3333-3333-3333-333333333333",
             "ontology_snapshot_id": "44444444-4444-4444-4444-444444444444"}
        )
        assert p.exclude_self_neighbour is False

    def test_it_travels_in_the_dump_so_the_receipt_can_carry_it(self) -> None:
        from protea_contracts import PredictGOTermsPayload

        p = PredictGOTermsPayload.model_validate(
            {"embedding_config_id": "22222222-2222-2222-2222-222222222222",
             "annotation_set_id": "33333333-3333-3333-3333-333333333333",
             "ontology_snapshot_id": "44444444-4444-4444-4444-444444444444",
             "exclude_self_neighbour": True}
        )
        assert p.exclude_self_neighbour is True
        assert p.model_dump()["exclude_self_neighbour"] is True


_PREDICT: dict[str, object] = {
    "embedding_config_id": "22222222-2222-2222-2222-222222222222",
    "annotation_set_id": "33333333-3333-3333-3333-333333333333",
    "ontology_snapshot_id": "44444444-4444-4444-4444-444444444444",
}
_BATCH: dict[str, object] = {
    **_PREDICT,
    "prediction_set_id": "55555555-5555-5555-5555-555555555555",
    "parent_job_id": "66666666-6666-6666-6666-666666666666",
    "query_accessions": ["P69905"],
}
_Predict = type[PredictGOTermsPayload] | type[PredictGOTermsBatchPayload]
_BOTH_PAYLOADS = pytest.mark.parametrize(
    ("model", "body"),
    [(PredictGOTermsPayload, _PREDICT), (PredictGOTermsBatchPayload, _BATCH)],
    ids=["predict", "batch"],
)


class TestTheSelfExclusionRuleIsNamed:
    """Which proteins the exclusion removes: the query's sequence, or the query.

    By sequence, a protein's twins (other proteins with the identical sequence)
    leave with it; by accession they stay as donors, since they are other
    proteins annotated by others. Unset, the flag keeps the meaning it had, so a
    stored payload reads as it did.
    """

    @_BOTH_PAYLOADS
    def test_it_is_unset_by_default_so_the_flag_decides(
        self, model: _Predict, body: dict[str, object]
    ) -> None:
        assert model.model_validate(body).self_exclusion is None

    @_BOTH_PAYLOADS
    @pytest.mark.parametrize("rule", ["none", "sequence", "accession"])
    def test_each_rule_travels_in_the_dump(
        self, model: _Predict, body: dict[str, object], rule: str
    ) -> None:
        p = model.model_validate({**body, "self_exclusion": rule})
        assert p.model_dump()["self_exclusion"] == rule

    def test_the_flag_and_a_rule_that_says_how_go_together(self) -> None:
        p = PredictGOTermsPayload.model_validate(
            {**_PREDICT, "exclude_self_neighbour": True, "self_exclusion": "accession"}
        )
        assert (p.exclude_self_neighbour, p.self_exclusion) == (True, "accession")

    def test_an_unknown_rule_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            PredictGOTermsPayload.model_validate({**_PREDICT, "self_exclusion": "twins"})

    @_BOTH_PAYLOADS
    def test_a_flag_the_rule_contradicts_is_refused(
        self, model: _Predict, body: dict[str, object]
    ) -> None:
        with pytest.raises(ValidationError, match="set one of them, not both"):
            model.model_validate({**body, "exclude_self_neighbour": True, "self_exclusion": "none"})


class TestTheQueryCanLeaveAfterRetrieval:
    """``accession_after_retrieval``: the search returns the asked depth, then the query leaves.

    It is the exclusion LAFA's embedding baseline makes, so a query in the pool
    keeps one neighbour fewer. It removes the query, so a payload that names it
    must also say, in the flag, that the query was excluded; the two older rules
    keep deciding over an unset flag, as they always did.
    """

    def test_it_is_the_fourth_rule(self) -> None:
        assert get_args(SelfExclusion) == (
            "none",
            "sequence",
            "accession",
            "accession_after_retrieval",
        )

    @_BOTH_PAYLOADS
    def test_it_is_accepted_with_the_flag_that_says_the_query_leaves(
        self, model: _Predict, body: dict[str, object]
    ) -> None:
        p = model.model_validate(
            {**body, "exclude_self_neighbour": True, "self_exclusion": "accession_after_retrieval"}
        )
        assert (p.exclude_self_neighbour, p.self_exclusion) == (True, "accession_after_retrieval")
        dump = p.model_dump(mode="json")
        assert (dump["exclude_self_neighbour"], dump["self_exclusion"]) == (
            True,
            "accession_after_retrieval",
        )

    @_BOTH_PAYLOADS
    @pytest.mark.parametrize("flag", [False, None], ids=["flag-false", "flag-unset"])
    def test_it_is_refused_with_the_flag_that_says_the_query_may_stay(
        self, model: _Predict, body: dict[str, object], flag: bool | None
    ) -> None:
        request: dict[str, object] = {**body, "self_exclusion": "accession_after_retrieval"}
        if flag is not None:
            request["exclude_self_neighbour"] = flag
        with pytest.raises(ValidationError, match="set exclude_self_neighbour to true"):
            model.model_validate(request)

    @_BOTH_PAYLOADS
    @pytest.mark.parametrize("rule", ["sequence", "accession"])
    def test_the_older_rules_still_decide_over_an_unset_flag(
        self, model: _Predict, body: dict[str, object], rule: str
    ) -> None:
        p = model.model_validate({**body, "self_exclusion": rule})
        assert (p.exclude_self_neighbour, p.self_exclusion) == (False, rule)


class TestTheSearchSpaceIsNamed:
    """The space the neighbour search runs in: the configuration's own, or a named transform.

    Unset is the configuration's own space, so a stored payload searches as it
    did; a set value travels to every batch, and a name the search does not
    know is refused rather than read as no transform.
    """

    def test_the_vocabulary_is_the_six_accepted_names(self) -> None:
        assert get_args(EmbeddingTransform) == (
            "center",
            "standardize",
            "whiten",
            "remove_dominant_directions",
            "remove_dominant_directions_fixed_count",
            "whiten_above_storage_noise",
        )

    @_BOTH_PAYLOADS
    def test_it_is_unset_by_default_so_the_space_is_the_configurations(
        self, model: _Predict, body: dict[str, object]
    ) -> None:
        assert model.model_validate(body).embedding_transform is None

    @_BOTH_PAYLOADS
    @pytest.mark.parametrize(
        "transform",
        [
            "center",
            "standardize",
            "whiten",
            "remove_dominant_directions",
            "remove_dominant_directions_fixed_count",
            "whiten_above_storage_noise",
        ],
    )
    def test_each_transform_travels_in_the_dump(
        self, model: _Predict, body: dict[str, object], transform: str
    ) -> None:
        p = model.model_validate({**body, "embedding_transform": transform})
        assert p.model_dump()["embedding_transform"] == transform
        assert p.model_dump(mode="json")["embedding_transform"] == transform

    @_BOTH_PAYLOADS
    @pytest.mark.parametrize("transform", ["none", "centre", "zca", "all-but-the-top", ""])
    def test_a_transform_the_search_does_not_know_is_refused(
        self, model: _Predict, body: dict[str, object], transform: str
    ) -> None:
        with pytest.raises(ValidationError):
            model.model_validate({**body, "embedding_transform": transform})


class TestTheBasePayloadRefusesWhatItCannotHonour:
    """The failure the other two settings do not cover.

    ``strict=True`` stops a value being coerced into the wrong type and
    ``frozen=True`` stops it changing afterwards. Neither stops a key the
    model never declared from being dropped on the floor, which is how a
    consumer running older code than its dispatcher does the wrong work and
    reports success.
    """

    def test_an_undeclared_key_is_refused_rather_than_dropped(self) -> None:
        class Demo(ProteaPayload, frozen=True):
            a: int

        with pytest.raises(ValidationError) as exc:
            Demo.model_validate({"a": 1, "max_k_position": 4})
        assert "max_k_position" in str(exc.value)

    def test_the_refusal_names_the_key_so_a_version_skew_is_readable(self) -> None:
        """A dispatcher reading this must be able to tell WHICH field is unknown.

        The whole value of the refusal is that it points at the field the
        consumer is too old to have, so "extra_forbidden" alone would leave
        the reader where the silent drop left them.
        """

        class Demo(ProteaPayload, frozen=True):
            a: int

        with pytest.raises(ValidationError) as exc:
            Demo.model_validate({"a": 1, "unknown_one": 1, "unknown_two": 2})
        message = str(exc.value)
        assert "unknown_one" in message
        assert "unknown_two" in message

    def test_a_declared_field_named_extras_is_untouched(self) -> None:
        """Forbidding extras does not forbid a field that happens to be a mapping."""

        class Demo(ProteaPayload, frozen=True):
            extras: dict[str, int] = Field(default_factory=dict)

        assert Demo.model_validate({"extras": {"k": 1}}).extras == {"k": 1}
