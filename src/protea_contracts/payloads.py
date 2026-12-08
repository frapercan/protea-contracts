"""Pydantic payloads shared between protea-core and downstream plugins.

These are the immutable, strictly-typed input shapes for the platform
operations. Every Job's ``payload`` JSONB must validate against one of
these models before the worker dispatches the operation.

This module is intentionally separate from
:mod:`protea_contracts.feature_schema` so callers that only need the
payload shape (e.g. the frontend submitting a Job) do not have to
import the feature constants.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, get_args

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
    model_validator,
)

#: Convenience alias used across payload field declarations.
PositiveInt = Annotated[int, Field(gt=0)]

#: Which proteins a query's own-neighbour exclusion removes, and when.
#: ``"sequence"`` drops every reference carrying the query's own sequence: the
#: query and its twins, other proteins with the identical sequence.
#: ``"accession"`` drops the query only and keeps its twins as donors, since they
#: are other proteins annotated by others. Both cost no depth: the search first
#: asks for as many extra neighbours as the drop can remove. ``"none"`` drops
#: nobody.
#:
#: ``"accession_after_retrieval"`` drops the query by accession too, but only
#: after the search has returned the asked depth from the pool as it stands,
#: which is what LAFA's embedding baseline does: a query that is in the pool
#: keeps one neighbour fewer, and any other keeps them all. It reproduces the
#: literal LAFA and CAFA5 baselines, whose depth depends on whether the query is
#: one of their references, and is not a rule for the platform's own arms.
SelfExclusion = Literal["none", "sequence", "accession", "accession_after_retrieval"]

#: The space the neighbour search runs in. Unset is the space the embedding
#: configuration produced, the one every stored payload searched. Every value
#: maps the bank and the queries with statistics read without labels from the
#: bank of the cut the search runs against, never with the queries' own:
#:
#: - ``"center"`` subtracts the bank's mean vector, so a direction every protein
#:   shares stops deciding the cosine: in an anisotropic bank two unrelated
#:   proteins can already score close to 1 and the neighbourhood is ranked
#:   inside that sliver.
#: - ``"standardize"`` subtracts the mean and divides each dimension by its
#:   standard deviation.
#: - ``"whiten"`` centres and gives every direction unit variance, through a
#:   covariance shrunk by Ledoit-Wolf, so no free parameter decides how much the
#:   estimate is trusted.
#: - ``"whiten_above_storage_noise"`` centres and gives every direction unit
#:   variance through the covariance's own eigenvalues, each floored at the
#:   rounding variance of the bank's float16 storage: a direction that varies less
#:   than storing the vectors adds is scaled as if it varied that much, so the
#:   rounding is never amplified into a direction of its own. The space
#:   statistics count such directions; where they find none it equals whitening
#:   without shrinkage.
#: - ``"remove_dominant_directions"`` centres and removes the leading principal
#:   directions, as many as the scree elbow of the bank's spectrum chooses: the
#:   literature's all-but-the-top, with the number of directions read from the
#:   bank instead of fixed.
#: - ``"remove_dominant_directions_fixed_count"`` centres and removes the
#:   ``floor(d / 100)`` leading principal directions of a ``d``-dimensional bank,
#:   Bouras and Edwards' fixed count: the literal variant, reported beside the
#:   adaptive one and never adopted.
EmbeddingTransform = Literal[
    "center",
    "standardize",
    "whiten",
    "remove_dominant_directions",
    "remove_dominant_directions_fixed_count",
    "whiten_above_storage_noise",
]

#: The evidence channel of an annotation at a cut, as PROTEA partitions GOA rows
#: by evidence code, reference and the protein's review status at that cut:
#: ``"truth"``, the experimental codes; ``"curated"``, curator inference that is
#: not phylogenetic; ``"phylogenetic"``, tree-based inference; electronic
#: annotation in three channels, ``"orthology_electronic"`` (projections to
#: orthologs), ``"reviewed_field_electronic"`` (translations of a reviewed
#: entry's own fields) and ``"signature_electronic"`` (signatures, rules, and
#: field translations on an unreviewed entry); and ``"no_data"``, the ND code.
#: The values and their order are PROTEA's ``CHANNELS``, named here so a payload
#: can ask for them without importing the platform.
EvidenceChannel = Literal[
    "truth",
    "curated",
    "phylogenetic",
    "orthology_electronic",
    "reviewed_field_electronic",
    "signature_electronic",
    "no_data",
]


def _require_consistent_self_exclusion(flag: bool, rule: str | None) -> None:
    """Refuse a flag that contradicts the self-exclusion rule.

    Resolving a contradiction either way would leave a neighbourhood nobody
    chose, so both payloads refuse it at validation instead of at the search.
    There are two: the flag asks to exclude the query and the rule says
    ``"none"``; or the rule is ``"accession_after_retrieval"``, which removes
    the query, and the flag says the query may be its own neighbour.

    ``"sequence"`` and ``"accession"`` keep the meaning they were introduced
    with, where a set rule decides over an unset flag. The after-retrieval rule
    has no stored payload to stay compatible with, so it is held to the flag
    from the start: a payload that names it also says, in the field every older
    reader knows, that the query was excluded.
    """
    if flag and rule == "none":
        raise ValueError(
            "exclude_self_neighbour asks to exclude the query and self_exclusion says "
            "'none'; set one of them, not both"
        )
    if not flag and rule == "accession_after_retrieval":
        raise ValueError(
            "self_exclusion 'accession_after_retrieval' removes the query from its own "
            "neighbourhood and exclude_self_neighbour says it may stay; set "
            "exclude_self_neighbour to true"
        )


def _require_non_empty_str(value: str, label: str) -> str:
    """Validate that ``value`` is a non-empty, non-whitespace string.

    Shared by the ``field_validator`` hooks below so the "stringy id"
    rule lives in one place. Returns the stripped value; raises
    ``ValueError`` otherwise.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value.strip()


class ProteaPayload(BaseModel):
    """Immutable, strictly-typed base class for all operation payloads.

    Subclass and declare fields using pydantic annotations. Validation
    runs automatically via :meth:`model_validate`. ``strict=True``
    prevents silent type coercion (``"yes"`` is not a valid ``bool``).

    ``extra="forbid"`` prevents silent DROPPING, which is the failure the
    other two settings do not cover and the one that has actually cost this
    project measurements. Pydantic ignores undeclared keys by default, so a
    worker running code older than the payload it receives accepts the job,
    discards the field it does not know, does the wrong work and reports
    success. That happened: a neighbourhood-depth sweep dispatched with a
    field one consumer did not yet have produced sixteen cells scored against
    the wrong candidate set, every one of them valid-looking and labelled with
    another experiment's parameters. Nothing failed, so nothing was noticed.

    Forbidding extras turns that class of version skew into a refusal at
    validation. Where that refusal lands is worth stating exactly, because the
    obvious reading is the wrong one: it is not at dispatch. In the incident the
    dispatcher was current and validated the payload happily; the consumer was
    the stale one. So the refusal happens in the worker, after the job is
    queued, when the old model meets a key it does not declare. The job fails
    loudly instead of succeeding wrongly, which is the whole of the gain.

    It also only protects a skew the guard itself has reached. A consumer too
    old to carry this setting ignores extras as before, so landing it does not
    repair a fleet already behind: it stops the next one. That is a contract
    rather than a synchronisation discipline, and a discipline is the thing
    that fails.

    Calibrated before landing, as a new guard must be: of 1,727 job payloads
    on record, resolved against the model each one actually validates through,
    **zero carried a key its model does not declare**. The guard rejects
    nothing that exists and everything that would have been silently dropped.
    """

    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")


#: The donor policy's restrictions that arrived after its first three fields.
#: Each is left out of the dump while it is None (see :class:`DonorPolicy`).
_LEFT_OUT_OF_THE_DUMP_WHEN_UNSET: tuple[str, ...] = (
    "admitted_by_release",
    "donor_set_id",
    "evidence_channels",
)


class DonorPolicy(ProteaPayload, frozen=True):
    """Which proteins may donate annotations to a query.

    Until this existed the donor pool was defined only as "has a
    representation under this configuration" and "has some annotation in
    this set". Nothing restricted it by review status or by evidence, and
    nothing recorded which donor a candidate came from, so the moment an
    unreviewed corpus is represented under the same configuration it joins
    every pool silently and the split between a scale claim and a directed
    mining claim stops being measurable.

    Every field defaults to the historical behaviour, so a payload that does
    not mention a policy behaves exactly as before.

    ``exclude_reference_prefixes`` is the subtle one. A large share of
    unreviewed annotation is itself derived from sequence similarity, so
    transferring it through a similarity neighbourhood restates a prediction
    as evidence, and the domain-signature channel is already credited
    separately elsewhere in the method. Excluding those provenance
    references is what keeps the two from being counted twice.

    ``donor_set_id`` and ``evidence_channels`` state exactly, at one cut, what
    the older fields approximate: who was a member of the corpus at that cut,
    by a declared set of the cut's photo, and which channel each annotation
    belonged to there. Every restriction that arrived after the first three
    fields is left out of the dump and of the cache key while unset, so a
    policy recorded before it dumps and keys exactly as it did.
    """

    #: Restrict donors to reviewed entries. False keeps the historical pool.
    reviewed_only: bool = False

    #: Admit only these evidence codes. ``None`` admits every code.
    #: Declared as a list, not a tuple, because payloads validate strictly and
    #: arrive as JSON, where a list is what a caller can actually send.
    evidence_codes: list[str] | None = None

    #: Drop annotations whose provenance reference starts with any of these,
    #: which is how sequence-derived electronic annotation is identified.
    exclude_reference_prefixes: list[str] = Field(default_factory=list)

    #: Admit only donors that were members of the corpus at this GOA release:
    #: ``protein.first_admitted_release`` at or before it. A protein no pass
    #: has admitted is not a member. ``None`` admits every protein the
    #: annotation set carries, the historical pool.
    #:
    #: The annotation set of a release keeps the annotations of every protein
    #: the corpus holds when the set is loaded, so it also carries proteins the
    #: corpus admitted only at a later release. Measured on 2026-11-04 for
    #: release 211: 30,128 such proteins carry annotations in its set, 29,922
    #: of them donate in the full length ankh bank, and none of those
    #: annotations is experimental (166,143 electronic, 20,914 of other
    #: evidence). A bank built at a window's start that admits them was
    #: assembled knowing which proteins the corpus would admit afterwards.
    admitted_by_release: int | None = Field(default=None, ge=1)

    #: Admit only donors listed in this declared set of photo members, by its
    #: id: a set PROTEA declares from one cut's photo, so the pool is the corpus
    #: as it stood at that cut. ``reviewed_only`` cannot say it, because it reads
    #: today's review status, which a protein inserted by a photo does not
    #: carry; nor can ``admitted_by_release``, which reads the first release that
    #: admitted a protein, not its membership at a later cut. ``None`` admits
    #: every protein the annotation set carries, the historical pool.
    donor_set_id: str | None = None

    #: Admit only annotations whose evidence channel at the cut is listed
    #: (:data:`EvidenceChannel`). Codes and reference prefixes cannot say it
    #: exactly: an empty ``GO_REF`` or a reference that is not the first of its
    #: field escapes a prefix test, and a field translation is the curator's on
    #: a reviewed entry and a rule's on an unreviewed one, under the same code
    #: and reference. Combined with ``evidence_codes``, both apply. Non-empty and
    #: without repeats when set, and kept in the partition's order whatever order
    #: it was given in, so two orders of one list are one policy: one dump for
    #: the method seal and one pool. ``None`` admits every channel.
    evidence_channels: list[EvidenceChannel] | None = None

    @field_validator("donor_set_id")
    @classmethod
    def _a_declared_set_is_named(cls, value: str | None) -> str | None:
        """Refuse an empty id: it would key a pool of its own and name no set."""
        return None if value is None else _require_non_empty_str(value, "donor_set_id")

    @field_validator("evidence_channels")
    @classmethod
    def _channels_are_listed_once(
        cls, value: list[EvidenceChannel] | None
    ) -> list[EvidenceChannel] | None:
        """Refuse an empty list and a repeated channel, and put the list in order.

        An empty list would admit no annotation and read as a restriction
        nobody meant; unset is how every channel is admitted. A repeat, or the
        same channels in another order, would give one policy two spellings and
        two dumps for the method seal to tell apart, so the list is returned in
        the order :data:`EvidenceChannel` declares (PROTEA's ``CHANNELS``).
        """
        if value is None:
            return None
        if not value:
            raise ValueError(
                "evidence_channels must list at least one channel; leave it unset to "
                "admit every channel"
            )
        repeated = sorted({channel for channel in value if value.count(channel) > 1})
        if repeated:
            raise ValueError(f"evidence_channels lists {', '.join(repeated)} more than once")
        order = get_args(EvidenceChannel)
        return sorted(value, key=order.index)

    @property
    def is_permissive(self) -> bool:
        """True when the policy admits everything, the historical default.

        Callers use this to skip building a filtered pool at all, so an
        unset policy costs nothing.
        """
        return (
            not self.reviewed_only
            and self.evidence_codes is None
            and not self.exclude_reference_prefixes
            and self.admitted_by_release is None
            and self.donor_set_id is None
            and self.evidence_channels is None
        )

    @model_serializer(mode="wrap")
    def _leave_out_unset_restrictions(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        """Dump exactly what a policy dumped before its later restrictions existed.

        The dump is recorded on every prediction set and compared field by
        field by the method seal, so a policy that grew a key at None would
        stop matching every arm on record without changing what any of them
        did. Each restriction added after the first three fields is left out
        while it is None, and is in the dump once it is set.
        """
        data: dict[str, Any] = handler(self)
        for key in _LEFT_OUT_OF_THE_DUMP_WHEN_UNSET:
            if data.get(key) is None:
                data.pop(key, None)
        return data

    def cache_discriminator(self) -> str:
        """A stable string identifying this policy for cache keys.

        The reference pool is cached on disk by configuration and annotation
        set. Adding a policy without adding it to that key would serve a pool
        built under one policy to a caller asking for another, which is the
        silent-mispairing failure this project has already measured once. The
        permissive policy returns the empty string so existing cache entries
        keep their keys and are not invalidated.
        """
        if self.is_permissive:
            return ""
        parts = [
            f"reviewed={int(self.reviewed_only)}",
            "codes=" + (",".join(sorted(self.evidence_codes)) if self.evidence_codes else "*"),
            "norefs=" + (",".join(sorted(self.exclude_reference_prefixes)) or "*"),
        ]
        # Each later restriction is appended only when set, for the reason the
        # permissive policy returns the empty string: every pool cached under a
        # policy without it keeps its key.
        if self.admitted_by_release is not None:
            parts.append(f"admitted<={self.admitted_by_release}")
        if self.donor_set_id is not None:
            parts.append(f"donors={self.donor_set_id}")
        if self.evidence_channels is not None:
            parts.append("channels=" + ",".join(sorted(self.evidence_channels)))
        return "|".join(parts)


# ---------------------------------------------------------------------------
# predict_go_terms payloads
# ---------------------------------------------------------------------------


class PredictGOTermsPayload(ProteaPayload, frozen=True):
    """Payload for the ``predict_go_terms`` coordinator job."""

    embedding_config_id: str
    annotation_set_id: str
    ontology_snapshot_id: str
    query_accessions: list[str] | None = None
    query_set_id: str | None = None
    limit_per_entry: PositiveInt = 5
    distance_threshold: float | None = None
    #: Whether the query protein may be its own neighbour.
    #:
    #: Default False, which is what every run before 2026-08-28 did, and the
    #: default is preserved so no stored result changes meaning. It is recorded
    #: either way, because a run that allows self-retrieval and a run that
    #: forbids it are two levels of the retriever and the record has to be able
    #: to tell them apart.
    #:
    #: Measured on the campaign that prompted this: with self-retrieval allowed,
    #: the nearest neighbour is the query itself for 95.0 per cent of candidate
    #: rows at depth 1, and 81.8 per cent of the 14,032 query proteins have no
    #: other neighbour at that depth at all. A neighbourhood of one, where the
    #: one is yourself, is not a transfer.
    #:
    #: When true the search drops the query by the rule in ``self_exclusion``.
    #: Under ``"sequence"`` and ``"accession"`` it first asks for as many extra
    #: neighbours as that drop can cost, so ``limit_per_entry`` keeps meaning the
    #: number of real donors rather than the number of rows the index returned.
    #: Under ``"accession_after_retrieval"`` it asks for none, so
    #: ``limit_per_entry`` is the depth retrieved before the query leaves.
    exclude_self_neighbour: bool = False
    #: The rule the exclusion follows (:data:`SelfExclusion`). Unset, the flag
    #: above decides with the meaning protea-method gives it: true is
    #: ``"sequence"``, false is ``"none"``, so every stored payload reads as it
    #: did. Set, it decides; ``"accession"`` is the query only, its twins kept.
    #: ``"accession_after_retrieval"`` is the query only, removed after the
    #: search, and needs the flag true.
    self_exclusion: SelfExclusion | None = None
    #: The space the search runs in (:data:`EmbeddingTransform`). Unset, the
    #: configuration's own space, so every stored payload searches as it did.
    embedding_transform: EmbeddingTransform | None = None
    batch_size: PositiveInt = 1024

    # Search backend
    search_backend: str = "numpy"
    metric: str = "cosine"
    faiss_index_type: str = "Flat"
    faiss_nlist: int = 100
    faiss_nprobe: int = 10
    faiss_hnsw_m: int = 32
    faiss_hnsw_ef_search: int = 64

    # Feature engineering: enabled by default so every PredictionSet
    # carries the full scoring/reranking feature set. Callers must opt
    # *out* explicitly when they want a lean KNN-only run.
    compute_alignments: bool = True
    compute_taxonomy: bool = True
    compute_reranker_features: bool = True

    # v6 reranker features: 6 Anc2Vec + 3 tax_voters + 16 emb_pca.
    # When enabled, PCA state is fit once per ``EmbeddingConfig`` and
    # the 25 extra columns are persisted on every ``GOPrediction`` row.
    compute_v6_features: bool = False

    # Lineage features (4 columns) describing the GO-DAG relation
    # between each candidate term and the query's pre-cutoff known
    # annotations. Default off so existing boosters (trained without
    # the lineage family) continue to score bit-exact.
    compute_lineage_features: bool = False
    # First-place LAFA system producers (lafa-integrate). Opt-in. When set,
    # the batch worker fills the corresponding feature columns with
    # meaningful values; otherwise the export emits NaN (ADR-D45):
    #   compute_classifier    the direct full-catalogue predictor, which also
    #                         contributes additional candidate terms.
    #   compute_self_prior    the query protein's own pre-cutoff non-experimental
    #                         annotations.
    #   compute_association   the cross-aspect conditional probability of each
    #                         candidate given the protein's known pre-cutoff terms.
    compute_classifier: bool = False
    compute_self_prior: bool = False
    compute_association: bool = False
    # compute_protst stamps the ProtST text-to-GO transfer signal
    # (protst_text_score / protst_vote_fraction / protst_present) onto every
    # candidate from a precomputed ProtST kNN vote. Opt-in; when off the
    # export emits NaN for the family (ADR-D45).
    compute_protst: bool = False
    # compute_ia attaches IA(t), the snapshot-invariant information accretion of
    # each candidate term (the go_id-keyed quantity cafaeval f_micro_w weights
    # with), as a booster feature on the GOPrediction features JSONB blob.
    # Default off so existing predictions stay bit-exact. ``ia_file`` overrides
    # the IA table source (else PROTEA_IA_FEATURE_PATH env or the snapshot ia_url).
    compute_ia: bool = False
    ia_file: str | None = None

    # Ancestor expansion of leaf GO predictions (opt-in). When enabled,
    # every leaf candidate gets its is_a / part_of ancestor closure
    # synthesised as additional records, matching the candidate
    # distribution the lab booster saw at training time.

    # Which proteins may donate annotations. Defaults to the historical
    # unrestricted pool; see DonorPolicy for why the default is permissive.
    donor_policy: DonorPolicy = DonorPolicy()

    expand_votes_to_ancestors: bool = False

    # Per-aspect KNN indices (opt-in). When True, three separate KNN
    # indices are built (one per GO aspect P/F/C). Guarantees every
    # query receives BPO/MFO/CCO candidates even if its nearest
    # neighbours in a unified index happen to be annotated only in one
    # or two aspects (a common cause of BPO recall ceilings).
    aspect_separated_knn: bool = True

    # Optional reranker promoted from protea-runners.lightgbm. When
    # set, the batch worker scores predictions with the referenced
    # booster after validating ``feature_schema_sha`` against the live
    # feature set; mismatch degrades to KNN-distance ordering rather
    # than crashing.
    reranker_model_id: str | None = None

    # Per-category (NK / LK / PK) reranker dispatch (lafa-integrate INT-5).
    # The first-place LAFA system trains three LightGBM boosters, one per
    # CAFA partition. When all three are set the batch worker assigns every
    # candidate a category from the query's pre-cutoff EXPERIMENTAL known
    # terms and scores it with the matching booster. Default None keeps the
    # single ``reranker_model_id`` path (no regression).
    reranker_model_id_nk: str | None = None
    reranker_model_id_lk: str | None = None
    reranker_model_id_pk: str | None = None

    @field_validator(
        "embedding_config_id",
        "annotation_set_id",
        "ontology_snapshot_id",
        mode="before",
    )
    @classmethod
    def must_be_non_empty(cls, v: str) -> str:
        return _require_non_empty_str(v, "value")

    @model_validator(mode="after")
    def self_exclusion_is_consistent(self) -> PredictGOTermsPayload:
        _require_consistent_self_exclusion(self.exclude_self_neighbour, self.self_exclusion)
        return self


class PredictGOTermsBatchPayload(ProteaPayload, frozen=True):
    """Payload for one KNN batch dispatched by the coordinator."""

    embedding_config_id: str
    annotation_set_id: str
    ontology_snapshot_id: str
    prediction_set_id: str
    parent_job_id: str
    query_accessions: list[str]
    query_set_id: str | None = None
    limit_per_entry: PositiveInt = 5
    distance_threshold: float | None = None
    exclude_self_neighbour: bool = False
    #: As in :class:`PredictGOTermsPayload`, which hands it to every batch.
    self_exclusion: SelfExclusion | None = None
    #: As in :class:`PredictGOTermsPayload`, which hands it to every batch.
    embedding_transform: EmbeddingTransform | None = None
    search_backend: str = "numpy"
    metric: str = "cosine"
    faiss_index_type: str = "Flat"
    faiss_nlist: int = 100
    faiss_nprobe: int = 10
    faiss_hnsw_m: int = 32
    faiss_hnsw_ef_search: int = 64

    # Feature engineering: kept in sync with PredictGOTermsPayload defaults.
    compute_alignments: bool = True
    compute_taxonomy: bool = True
    compute_reranker_features: bool = True
    compute_v6_features: bool = False
    # First-place LAFA system producers (lafa-integrate). Kept in sync with
    # PredictGOTermsPayload defaults.
    compute_classifier: bool = False
    compute_self_prior: bool = False
    compute_association: bool = False
    # ProtST text-to-GO transfer producer; kept in sync with
    # PredictGOTermsPayload. Opt-in, NaN default (ADR-D45).
    compute_protst: bool = False
    # Lineage features (4 columns) describing the GO-DAG relation
    # between each candidate term and the query's pre-cutoff known
    # annotations. Default off so bit-exact reproducibility against
    # the current lab champion (52 features, no lineage) is preserved.
    compute_lineage_features: bool = False
    # IA information-accretion feature; kept in sync with PredictGOTermsPayload.
    compute_ia: bool = False
    ia_file: str | None = None

    # Which proteins may donate annotations. Defaults to the historical
    # unrestricted pool; see DonorPolicy for why the default is permissive.
    donor_policy: DonorPolicy = DonorPolicy()

    expand_votes_to_ancestors: bool = False
    aspect_separated_knn: bool = True

    # Reranker context propagated from the coordinator. ``artifact_uri``
    # and ``feature_schema_sha`` are snapshotted at dispatch time so the
    # worker does not have to re-query the RerankerModel row.
    reranker_model_id: str | None = None
    reranker_artifact_uri: str | None = None
    reranker_feature_schema_sha: str | None = None

    # Per-category (NK / LK / PK) reranker dispatch (lafa-integrate INT-5).
    # The coordinator snapshots each per-category booster's artifact_uri +
    # feature_schema_sha so the batch worker scores without re-querying the
    # RerankerModel rows. When all three (artifact_uri, feature_schema_sha)
    # pairs are present the worker splits candidates by category and applies
    # the matching booster; otherwise it falls back to the single-booster
    # ``reranker_artifact_uri`` path (no regression).
    reranker_nk_artifact_uri: str | None = None
    reranker_nk_feature_schema_sha: str | None = None
    reranker_lk_artifact_uri: str | None = None
    reranker_lk_feature_schema_sha: str | None = None
    reranker_pk_artifact_uri: str | None = None
    reranker_pk_feature_schema_sha: str | None = None

    @model_validator(mode="after")
    def self_exclusion_is_consistent(self) -> PredictGOTermsBatchPayload:
        _require_consistent_self_exclusion(self.exclude_self_neighbour, self.self_exclusion)
        return self


class StorePredictionsPayload(ProteaPayload, frozen=True):
    """Payload carrying serialized prediction dicts to the write worker."""

    parent_job_id: str
    prediction_set_id: str
    predictions: list[dict[str, Any]]

    # When the upstream batch chunks its predictions across multiple
    # write messages (because the full payload exceeds the RabbitMQ
    # 128 MB limit), only the last chunk should advance the coordinator's
    # batch counter; otherwise ``progress_current`` ticks once per chunk
    # and the parent job marks itself succeeded before all batches finish.
    is_final_chunk: bool = True


# ---------------------------------------------------------------------------
# Reranker training spec (consumed by protea-runners)
# ---------------------------------------------------------------------------


class RerankerSpec(BaseModel):
    """Runner-agnostic spec for a reranker training run.

    Travels in the ``ExperimentRun.hparams`` JSONB and is the input to
    :meth:`protea_contracts.experiment_runner.ExperimentRunner.fit`.
    Concrete runners (``lightgbm``, future ``gnn``, etc.) can validate
    additional knobs through ``extras``.
    """

    runner: str
    """Plugin name resolved against the ``protea.runners`` entry_points."""

    objective: str = "lambdarank"
    """``"binary"`` (logloss + AUC) or ``"lambdarank"`` (listwise)."""

    enabled_feature_families: list[str] | None = None
    """``None`` keeps all feature families. Otherwise the union of the listed."""

    drop_features: list[str] = Field(default_factory=list)
    """Explicit feature names to exclude even when their family is active."""

    seed: int = 42
    extras: dict[str, Any] = Field(default_factory=dict)
    """Runner-specific knobs validated by the implementation."""

    model_config = ConfigDict(strict=True, frozen=True)

    @field_validator("runner", mode="before")
    @classmethod
    def must_be_non_empty(cls, v: str) -> str:
        return _require_non_empty_str(v, "runner")
