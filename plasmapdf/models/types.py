"""
The OpenContracts data model types PlasmaPDF reads and writes.

They are declared in ``contract-data-model``, the package OpenContracts, Doc Chipper and Tabula Razer take them
from too, so a PAWLS page or an annotation means the same thing in each. This module re-exports the ones PlasmaPDF
has always offered: ``from plasmapdf.models.types import TextSpan`` works as before. Change a shape in that
package, not here.
"""

from contract_data_model import (
    AnalyzerManifest,
    AnalyzerMetaDataType,
    AnnotatedDocumentData,
    AnnotationGroup,
    AnnotationLabelPythonType,
    BoundingBoxPythonType,
    FunsdAnnotationLoaderMapType,
    FunsdAnnotationLoaderOutputType,
    FunsdAnnotationType,
    FunsdTokenType,
    LabelLookupPythonType,
    LabelType,
    OpenContractCorpusTemplateType,
    OpenContractCorpusType,
    OpenContractDocExport,
    OpenContractsAnalysisTaskResult,
    OpenContractsAnnotatedDocumentImportType,
    OpenContractsAnnotationPythonType,
    OpenContractsDocAnnotations,
    OpenContractsExportDataJsonPythonType,
    OpenContractsGeneratedCorpusPythonType,
    OpenContractsLabelSetType,
    OpenContractsRelationshipPythonType,
    OpenContractsSinglePageAnnotationType,
    PageAwareTextSpan,
    PageFundsAnnotationsExportType,
    PawlsPageBoundaryPythonType,
    PawlsPagePythonType,
    PawlsTokenPythonType,
    SpanAnnotation,
    TextSpan,
    TextSpanData,
    TokenIdPythonType,
)

# An annotation's type is the type of its label. This was a second enum listing the same values.
AnnotationType = LabelType

__all__ = [
    "AnalyzerManifest",
    "AnalyzerMetaDataType",
    "AnnotatedDocumentData",
    "AnnotationGroup",
    "AnnotationLabelPythonType",
    "AnnotationType",
    "BoundingBoxPythonType",
    "FunsdAnnotationLoaderMapType",
    "FunsdAnnotationLoaderOutputType",
    "FunsdAnnotationType",
    "FunsdTokenType",
    "LabelLookupPythonType",
    "LabelType",
    "OpenContractCorpusTemplateType",
    "OpenContractCorpusType",
    "OpenContractDocExport",
    "OpenContractsAnalysisTaskResult",
    "OpenContractsAnnotatedDocumentImportType",
    "OpenContractsAnnotationPythonType",
    "OpenContractsDocAnnotations",
    "OpenContractsExportDataJsonPythonType",
    "OpenContractsGeneratedCorpusPythonType",
    "OpenContractsLabelSetType",
    "OpenContractsRelationshipPythonType",
    "OpenContractsSinglePageAnnotationType",
    "PageAwareTextSpan",
    "PageFundsAnnotationsExportType",
    "PawlsPageBoundaryPythonType",
    "PawlsPagePythonType",
    "PawlsTokenPythonType",
    "SpanAnnotation",
    "TextSpan",
    "TextSpanData",
    "TokenIdPythonType",
]
