"""The documentation of the columns of the trees over the sources (release 2.0.0).

A candidate is a (protein, GO term) row that some source of a declared stack
proposes on a window; a source may be split into sub-sources (by evidence
channel, or by declaration), each calibrated on its own. These columns read what
the sources stored about the candidate. One producer fills them, the export over
a window's stored sources; the retrieval-path research-dataset export emits NaN
for every one of them, so in that export they are declared absent (ADR-D45).

:mod:`protea_contracts.feature_docs` imports :data:`SOURCE_FEATURE_DOCS` into
its registry, :data:`~protea_contracts.feature_docs.FEATURE_DOCS`, which is the
one to read; this module only keeps that file to a size a reader can hold.
"""

from __future__ import annotations

from protea_contracts.feature_docs import FeatureDoc, FeatureStatus

__all__ = ["SOURCE_FEATURE_DOCS"]

_SOURCES = "protea.core.reranker_sources.features.source_features"
_SOURCES_PRODUCER = (
    f"{_SOURCES} (the export over a window's stored sources; the retrieval-path "
    "research-dataset export emits NaN)"
)
_SOURCES_NOTE = (
    "Declared absent in the retrieval-path research-dataset export, which emits "
    "NaN; filled by the export over a window's stored sources, which the trees "
    "over the sources are fitted and applied on."
)

#: What each source of the source families is, in the words the docs use.
_SOURCE_PHRASES: dict[str, str] = {
    "own_annotations": "the protein's own annotations at the window's opening cut",
    "homology_vote": "the homology vote over the protein's sequence homologs",
    "neighbor": "the nearest neighbours in a protein language model's embedding space",
    "term_frequency": "the term-frequency prior",
    "own_annotations_ranked": "the own-annotation ranker",
    "head_per_term_logistic": "the per-term logistic head over the protein's embedding",
    "head_multilayer_perceptron": "the multilayer perceptron head over the protein's embedding",
    "count_map": "the count map over label-free segment families",
    "own_encoder_neighbor": "the nearest neighbours in the space of the own sequence encoder",
    "co_annotation": "co-annotation from the protein's known GO terms",
    "theme_count_map": "the count map over lexicon themes",
    "residue_words_neighbor": "the nearest neighbours by standardised five-residue words",
    "theme_mass_neighbor": "the nearest neighbours by lexicon theme mass",
}


def _calibrated_doc(source: str, family: str) -> FeatureDoc:
    phrase = _SOURCE_PHRASES[source]
    return FeatureDoc(
        name=f"calibrated_{source}",
        family=family,
        summary=f"The calibrated probability that {phrase} gives the candidate GO term.",
        definition=(
            "The probability the stack's regime calibration of this source gives "
            "the (protein, GO term) candidate: on a fitting window the out-of-fold "
            "probability, from the calibration fitted without the protein's fold; on "
            "the window the trees are applied to, the calibrated set's score. A "
            "source the stack splits into sub-sources gives the largest probability "
            "among its sub-sources that propose the candidate. 0.0 when the source "
            "is in the stack and proposes nothing for the candidate; NaN when the "
            "stack has no such source."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit="probability",
        value_range="0.0..1.0; NaN when the stack has no such source",
        notes=_SOURCES_NOTE,
    )


def _raw_doc(source: str, family: str) -> FeatureDoc:
    phrase = _SOURCE_PHRASES[source]
    return FeatureDoc(
        name=f"raw_{source}",
        family=family,
        summary=f"The score {phrase} wrote for the candidate, before any calibration.",
        definition=(
            "The candidate's score in the source's own prediction set on the "
            "window, as the evaluator reads it (restored to the window's GO "
            f"hierarchy), from the sub-source whose probability calibrated_{source} "
            "took (the first in the stack's declared order on a tie). NaN when the "
            "source proposes nothing for the candidate or the stack has no such "
            "source."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit="source score",
        value_range="the source's own scale; NaN when the source proposes nothing",
        notes=_SOURCES_NOTE,
    )


def _present_doc(source: str, family: str) -> FeatureDoc:
    phrase = _SOURCE_PHRASES[source]
    return FeatureDoc(
        name=f"present_{source}",
        family=family,
        summary=f"Whether {phrase} proposes the candidate at all.",
        definition=(
            "1.0 when at least one of the source's sub-sources proposes the "
            "candidate, 0.0 when the source is in the stack and none does, NaN when "
            "the stack has no such source: a measured zero told apart from an "
            "absent source, as interpro_present does for InterPro."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit="flag",
        value_range="0.0 or 1.0; NaN when the stack has no such source",
        notes=_SOURCES_NOTE,
    )


#: How a sub-source's channels behind a candidate are read, shared by the two
#: channel columns: a sub-source that reads one evidence channel (the homology
#: vote's and the nearest neighbour's split by channel) supports the candidate
#: through that channel; one that reads several and records which imply each term
#: (the own annotations' channel mask) through the channels it records for the
#: candidate; one that reads several and records none through recipe_channels.
_CHANNELS_BEHIND = (
    "A sub-source that reads one evidence channel supports the candidate through "
    "that channel; one that reads several and records the channels behind each "
    "term (the own annotations record a channel mask per term) through the "
    "channels it records for the candidate; one that reads several and records "
    "none through recipe_channels. Only the recipe's channels are read (truth, "
    "curated, phylogenetic, orthology_electronic, reviewed_field_electronic): "
    "signature_electronic, stored and never read by the recipe, is not."
)


def _channel_doc(source: str) -> FeatureDoc:
    return FeatureDoc(
        name=f"channel_{source}",
        family="source_channels",
        summary=(f"The evidence channel of the best supporting row of {_SOURCE_PHRASES[source]}."),
        definition=(
            f"The channel through which the sub-source whose probability "
            f"calibrated_{source} took supports the candidate. {_CHANNELS_BEHIND} "
            "Several channels give the first in that order. Missing (null) when no "
            "sub-source of the source proposes the candidate through a channel read. "
            "Categorical."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit=None,
        value_range="an evidence channel, or recipe_channels; null when absent",
        notes=f"Categorical feature. {_SOURCES_NOTE}",
    )


def _channels_proposing_doc(source: str) -> FeatureDoc:
    return FeatureDoc(
        name=f"channels_proposing_{source}",
        family="source_channels",
        summary=f"How many evidence channels of {_SOURCE_PHRASES[source]} support the candidate.",
        definition=(
            "The number of distinct channels through which the source's sub-sources "
            f"that propose the candidate support it. {_CHANNELS_BEHIND} 0 when no "
            "sub-source proposes the candidate through a channel read; NaN when the "
            "stack has no such source."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit="channels",
        value_range="bare count, 0 upward; NaN when the stack has no such source",
        notes=_SOURCES_NOTE,
    )


_BEST_VOTER = (
    "the best voter the homology vote's evidence names for the term, in the "
    "homology-vote sub-source whose probability calibrated_homology_vote took; a "
    "row the hierarchy restoration added takes the voter of the descendant that "
    "raised it, the highest-scoring one. A twin, a voter with the protein's own "
    "sequence under another accession, aligns the sequence with itself. NaN when no "
    "homology-vote sub-source proposes the candidate."
)


def _homology_doc(
    name: str, summary: str, definition: str, unit: str, value_range: str
) -> FeatureDoc:
    return FeatureDoc(
        name=name,
        family="homology_evidence",
        summary=summary,
        definition=definition,
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit=unit,
        value_range=value_range,
        notes=_SOURCES_NOTE,
    )


#: The sources of the source families, in their columns' order.
_STACK_SOURCES: tuple[str, ...] = (
    "own_annotations",
    "homology_vote",
    "neighbor",
    "term_frequency",
    "own_annotations_ranked",
    "head_per_term_logistic",
    "head_multilayer_perceptron",
    "count_map",
    "own_encoder_neighbor",
    "co_annotation",
)
#: The sources over the ladder's own label-free representations, a family of their own.
_OWN_REPRESENTATION_SOURCES: tuple[str, ...] = (
    "theme_count_map",
    "residue_words_neighbor",
    "theme_mass_neighbor",
)

#: Every column of the nine source families, in the schema's order of families.
SOURCE_FEATURE_DOCS: list[FeatureDoc] = [
    *(_calibrated_doc(source, "source_calibrated") for source in _STACK_SOURCES),
    FeatureDoc(
        name="sources_proposing",
        family="source_calibrated",
        summary="How many of the stack's sources propose the candidate.",
        definition=(
            "The number of sources, each the source of one calibrated_<source> "
            "column, with at least one sub-source proposing the candidate; a source "
            "split into sub-sources counts once. At least 1, since a candidate is a "
            "row some source proposes."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit="sources",
        value_range="bare count, 1 upward",
        notes=_SOURCES_NOTE,
    ),
    # Own annotations score every own term 1, so they have no raw column.
    *(_raw_doc(source, "source_raw") for source in _STACK_SOURCES if source != "own_annotations"),
    # The term-frequency prior proposes every term above its floor: no presence flag.
    *(
        _present_doc(source, "source_presence")
        for source in _STACK_SOURCES
        if source != "term_frequency"
    ),
    *(_channel_doc(source) for source in ("own_annotations", "homology_vote", "neighbor")),
    *(
        _channels_proposing_doc(source)
        for source in ("own_annotations", "homology_vote", "neighbor")
    ),
    _homology_doc(
        "homology_identity_local",
        "Local sequence identity of the homology vote's best voter for the candidate.",
        "MMseqs2's fident, the identical positions over the alignment's length, between "
        f"the protein's sequence and that of {_BEST_VOTER} A twin reads 1.0.",
        "fraction",
        "0.0..1.0; NaN when the homology vote proposes nothing",
    ),
    _homology_doc(
        "homology_identity_global",
        "Global sequence identity of the homology vote's best voter for the candidate.",
        "The identical positions over the longer of the two sequences, "
        "nident / max(qlen, slen) with nident = round(fident x alnlen) held to the "
        "shorter sequence's length, between the protein's sequence and that of "
        f"{_BEST_VOTER} A twin reads 1.0.",
        "fraction",
        "0.0..1.0; NaN when the homology vote proposes nothing",
    ),
    _homology_doc(
        "homology_bits",
        "Bit score of the homology vote's best voter for the candidate.",
        "The bit score of the alignment of the protein's sequence with that of "
        f"{_BEST_VOTER} A twin reads the protein's self-alignment score, NaN when the "
        "cut holds none.",
        "bits",
        "non-negative; NaN when the homology vote proposes nothing",
    ),
    _homology_doc(
        "homology_log10_evalue",
        "Decimal logarithm of the e-value of the homology vote's best voter for the candidate.",
        "log10 of the e-value of the alignment of the protein's sequence with that of "
        f"{_BEST_VOTER} An e-value below 1e-300, zero included, reads -300, and so "
        "does a twin, whose alignment with itself the homology table does not hold.",
        "log10(e-value)",
        "-300 upward; NaN when the homology vote proposes nothing",
    ),
    _homology_doc(
        "homology_total_weight",
        "The protein's total homology vote weight, over all its voters.",
        "The sum of the weights of every voter of the protein, whatever GO terms they "
        "carry (GOtcha's total evidence), as the evidence of the homology-vote "
        "sub-source whose probability calibrated_homology_vote took records it. NaN "
        "when no homology-vote sub-source proposes the candidate.",
        "vote weight",
        "non-negative; NaN when the homology vote proposes nothing",
    ),
    _homology_doc(
        "homology_hits_carrying",
        "How many of the protein's homology voters carry the candidate term.",
        "The number of the protein's voters (donor accessions, or donor sequences when "
        "the vote counts each sequence once) whose donor state carries the term, in the "
        "evidence of the homology-vote sub-source whose probability "
        "calibrated_homology_vote took; a row the hierarchy restoration added takes the "
        "count of the descendant that raised it. NaN when no homology-vote sub-source "
        "proposes the candidate.",
        "voters",
        "bare count, 1 upward; NaN when the homology vote proposes nothing",
    ),
    _homology_doc(
        "homology_twin",
        "Whether the homology vote's best voter for the candidate is a twin of the protein.",
        f"1.0 when the voter is a twin, else 0.0; the voter is {_BEST_VOTER}",
        "flag",
        "0.0 or 1.0; NaN when the homology vote proposes nothing",
    ),
    FeatureDoc(
        name="donor_route",
        family="donor_admission",
        summary="The admission route of the best donor behind the candidate.",
        definition=(
            "How the best donor entered the window's opening photo (experimental, "
            "reviewed, curated_inference or uniref_neighbour, its first admission "
            "flag): the donor of the donor sub-source, a homology vote or a nearest "
            "neighbour, with the largest calibrated probability for the candidate "
            "(the first in the stack's declared order on a tie); for a homology vote "
            "its best voter for the term, for a nearest neighbour its closest donor "
            "carrying the term, a restored row taking the donor of the descendant "
            "that raised it. no_donor when no donor sub-source proposes the "
            "candidate. Categorical."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit=None,
        value_range="experimental, reviewed, curated_inference, uniref_neighbour, no_donor",
        notes=f"Categorical feature. {_SOURCES_NOTE}",
    ),
    FeatureDoc(
        name="donor_identity_band",
        family="donor_admission",
        summary="The sequence identity band of the best donor behind the candidate.",
        definition=(
            "The band (none, <=30, 30-60, 60-90, >90) of the local sequence identity, "
            "MMseqs2's fident as a percentage, between the protein and the donor "
            "donor_route reads: for a homology vote its best voter's, for a nearest "
            "neighbour the hit of the cut's homology table between the two sequences. "
            "A twin falls in >90 and a donor without a hit in none. When no donor "
            "sub-source proposes the candidate, the protein's placement band on the "
            "window, the band of its closest measured homolog. Categorical."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit=None,
        value_range="none, <=30, 30-60, 60-90, >90",
        notes=f"Categorical feature. {_SOURCES_NOTE}",
    ),
    FeatureDoc(
        name="maximum_calibrated",
        family="calibrated_maximum",
        summary="The largest calibrated probability any sub-source gives the candidate.",
        definition=(
            "The identity gate's calibrated maximum before its per-cell "
            "recalibration: the largest calibrated probability among every "
            "sub-source of the stack that proposes the candidate."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit="probability",
        value_range="0.0..1.0",
        notes=_SOURCES_NOTE,
    ),
    FeatureDoc(
        name="maximum_winner",
        family="calibrated_maximum",
        summary="The source whose sub-source the calibrated maximum took.",
        definition=(
            "The source of the sub-source with the largest calibrated probability "
            "for the candidate (the first in the stack's declared order on a tie), "
            "named by the suffix of its calibrated_<source> column: own_annotations, "
            "homology_vote, neighbor, term_frequency and so on. Categorical."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit=None,
        value_range="the suffix of a calibrated_<source> column",
        notes=f"Categorical feature. {_SOURCES_NOTE}",
    ),
    FeatureDoc(
        name="maximum_runner_up",
        family="calibrated_maximum",
        summary="The second-largest calibrated probability any sub-source gives the candidate.",
        definition=(
            "The largest calibrated probability among the sub-sources that propose "
            "the candidate other than the one maximum_calibrated took; another "
            "sub-source of the same source counts. NaN when only one sub-source "
            "proposes the candidate."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit="probability",
        value_range="0.0..1.0; NaN when one sub-source proposes the candidate",
        notes=_SOURCES_NOTE,
    ),
    FeatureDoc(
        name="information_accretion",
        family="term_information",
        summary="The candidate GO term's information accretion on the window.",
        definition=(
            "The information the term adds to its parents, read from the window's "
            "information accretion table, the one its evaluation is weighted by, "
            "which counts the annotation corpus over the GO graph at the window's "
            "opening cut, so no label after that cut enters it. The same for every "
            "protein. 0.0 for a term the table does not hold, the weight the "
            "evaluation gives it."
        ),
        producer=_SOURCES_PRODUCER,
        status=FeatureStatus.DECLARED_ABSENT,
        unit="bits",
        value_range="non-negative",
        notes=_SOURCES_NOTE,
    ),
    *(
        builder(source, "own_representation_sources")
        for source in _OWN_REPRESENTATION_SOURCES
        for builder in (_calibrated_doc, _raw_doc, _present_doc)
    ),
]
