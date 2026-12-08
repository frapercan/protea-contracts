"""Shared contract surface for the PROTEA stack."""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _distribution_version

from protea_contracts.annotation_source import AnnotationSource
from protea_contracts.axis_tuple import (
    CANONICAL_AXIS_KEYS,
    SHORTID_HEX_LEN,
    axis_tuple_shortid,
)
from protea_contracts.bio_utils import compute_sequence_hash, parse_isoform
from protea_contracts.contexts import (
    ExportContext,
    ExportSink,
    FeatureBuildContext,
    KnnContext,
)
from protea_contracts.embedding_backend import EmbeddingBackend
from protea_contracts.embedding_payload import EmbeddingPayload, Granularity
from protea_contracts.experiment_runner import EvalResult, ExperimentRunner, RunResult
from protea_contracts.feature_docs import FEATURE_DOCS, FeatureDoc, FeatureStatus
from protea_contracts.feature_registry import Feature, FeatureDtype, FeatureRegistry
from protea_contracts.feature_schema import (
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
from protea_contracts.manifest import DatasetSpec, ManifestV1
from protea_contracts.payloads import (
    PredictGOTermsBatchPayload,
    PredictGOTermsPayload,
    ProteaPayload,
    RerankerSpec,
    StorePredictionsPayload,
)
from protea_contracts.records import (
    EcoMappingPayload,
    GoaAnnotationRecord,
    GoaStreamPayload,
    QuickGoAnnotationRecord,
    QuickGoStreamPayload,
    UniProtFastaStreamPayload,
    UniProtMetadataRecord,
    UniProtMetadataStreamPayload,
    UniProtProteinRecord,
)

#: The installed distribution's version. pyproject.toml holds the one version
#: string; a source tree read without installing it (the fork guard reads the
#: schema that way) has no distribution and reports "0+unknown".
try:
    __version__ = _distribution_version("protea-contracts")
except PackageNotFoundError:
    __version__ = "0+unknown"

__all__ = [
    "ALL_FEATURES",
    "CANONICAL_AXIS_KEYS",
    "CATEGORICAL_FEATURES",
    "EMBEDDING_PCA_DIM",
    "FEATURE_DOCS",
    "FEATURE_FAMILIES",
    "LABEL_COLUMN",
    "NUMERIC_FEATURES",
    "RESERVED_COLUMNS",
    "SCHEMA_VERSION",
    "SHORTID_HEX_LEN",
    "AnnotationSource",
    "DatasetSpec",
    "EcoMappingPayload",
    "EmbeddingBackend",
    "EmbeddingPayload",
    "EvalResult",
    "ExperimentRunner",
    "ExportContext",
    "ExportSink",
    "Feature",
    "FeatureBuildContext",
    "FeatureDoc",
    "FeatureDtype",
    "FeatureRegistry",
    "FeatureStatus",
    "GoaAnnotationRecord",
    "GoaStreamPayload",
    "Granularity",
    "KnnContext",
    "ManifestV1",
    "PredictGOTermsBatchPayload",
    "PredictGOTermsPayload",
    "ProteaPayload",
    "QuickGoAnnotationRecord",
    "QuickGoStreamPayload",
    "RerankerSpec",
    "RunResult",
    "StorePredictionsPayload",
    "UniProtFastaStreamPayload",
    "UniProtMetadataRecord",
    "UniProtMetadataStreamPayload",
    "UniProtProteinRecord",
    "__version__",
    "axis_tuple_shortid",
    "compute_feature_schema_sha",
    "compute_schema_sha",
    "compute_sequence_hash",
    "parse_isoform",
    "required_columns",
]
