"""
The OpenContracts data model types come from ``contract-data-model``.

``plasmapdf.models.types`` used to declare its own copy of them, which had drifted from what OpenContracts reads
and writes. It now re-exports the shared declarations. These tests cover three things: the names PlasmaPDF has
always offered are still importable and are the shared types; each place the two copies had drifted behaves the
way the shared declaration says; and what the translation layer and the packaging helper produce is valid against
the JSON Schema the shared package ships.
"""

import json
import os
import unittest
from typing import Any, Dict, List, Union

import contract_data_model
from contract_data_model.validation import validate, violations
from typing_extensions import get_type_hints

from plasmapdf.models import types
from plasmapdf.models.PdfDataLayer import build_translation_layer
from plasmapdf.models.types import (
    AnnotationLabelPythonType,
    AnnotationType,
    LabelType,
    OpenContractsAnnotationPythonType,
    OpenContractsDocAnnotations,
    OpenContractsLabelSetType,
    PawlsPagePythonType,
    SpanAnnotation,
    TextSpan,
)
from plasmapdf.utils.utils import (
    is_dict_instance_of_typed_dict,
    package_job_results_to_oc_generated_corpus_type,
)

# Every name plasmapdf.models.types declared in 0.2.1.
NAMES_IN_0_2_1 = [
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

PARTY_LABEL: AnnotationLabelPythonType = {
    "id": "PARTY",
    "color": "#FF0000",
    "description": "A party to the agreement",
    "icon": "user",
    "text": "Party",
    "label_type": LabelType.TOKEN_LABEL,
}
CONTRACT_LABEL: AnnotationLabelPythonType = {
    "id": "CONTRACT",
    "color": "#00FF00",
    "description": "A contract",
    "icon": "file-text",
    "text": "Contract",
    "label_type": LabelType.DOC_TYPE_LABEL,
}
# What an analyzer suggests when it has no icon.
LABEL_SET: OpenContractsLabelSetType = {
    "id": "party-finder-labels",
    "title": "Party finder labels",
    "description": "Labels the party finder applies",
    "icon_data": None,
    "icon_name": None,
    "creator": "analyzer@example.com",
}


def as_json(value: Any) -> Any:
    """``value`` as a reader of the JSON sees it: enum members are their values and page keys are strings."""
    return json.loads(json.dumps(value))


def load_pawls() -> List[PawlsPagePythonType]:
    with open(os.path.join(os.path.dirname(__file__), "fixtures", "pawls.json")) as fixture:
        pages: List[PawlsPagePythonType] = json.load(fixture)
    return pages


class ReExportTests(unittest.TestCase):
    def test_every_name_from_0_2_1_is_still_importable(self) -> None:
        self.assertEqual(sorted(types.__all__), NAMES_IN_0_2_1)
        for name in NAMES_IN_0_2_1:
            self.assertTrue(hasattr(types, name), name)

    def test_the_types_are_the_shared_declarations(self) -> None:
        for name in NAMES_IN_0_2_1:
            if name == "AnnotationType":
                continue
            self.assertIs(getattr(types, name), getattr(contract_data_model, name), name)

    def test_annotation_type_is_the_shared_label_type(self) -> None:
        # The two enums listed the same values; an annotation's type is its label's type.
        self.assertIs(AnnotationType, LabelType)
        self.assertIs(LabelType, contract_data_model.LabelType)
        self.assertEqual(AnnotationType.TOKEN_LABEL.value, "TOKEN_LABEL")
        self.assertEqual(
            json.dumps({"annotation_type": AnnotationType.SPAN_LABEL}), '{"annotation_type": "SPAN_LABEL"}'
        )


class ReconciledDriftTests(unittest.TestCase):
    """One test per place PlasmaPDF's copy differed from what OpenContracts reads and writes."""

    def test_metadata_labels_are_gone_as_they_are_from_opencontracts(self) -> None:
        self.assertEqual(
            {member.name for member in LabelType},
            {"DOC_TYPE_LABEL", "TOKEN_LABEL", "RELATIONSHIP_LABEL", "SPAN_LABEL"},
        )
        metadata_label = {**PARTY_LABEL, "label_type": "METADATA_LABEL"}
        self.assertFalse(is_dict_instance_of_typed_dict(metadata_label, AnnotationLabelPythonType))
        with self.assertRaises(ValueError):
            package_job_results_to_oc_generated_corpus_type(
                {}, [metadata_label], [CONTRACT_LABEL], LABEL_SET  # type: ignore[list-item]
            )
        self.assertNotIn("metadata_labels", get_type_hints(types.OpenContractsAnnotatedDocumentImportType))

    def test_an_image_token_is_a_pawls_token(self) -> None:
        pages: List[PawlsPagePythonType] = [
            {
                "page": {"width": 612, "height": 792, "index": 0},
                "tokens": [
                    {"x": 72, "y": 72, "width": 50, "height": 12, "text": "Figure"},
                    {
                        "x": 72,
                        "y": 90,
                        "width": 200,
                        "height": 120,
                        "text": "",
                        "is_image": True,
                        "image_path": "documents/7/images/page_0_img_0.png",
                        "format": "png",
                        "content_hash": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
                        "original_width": 800,
                        "original_height": 480,
                        "image_type": "embedded",
                    },
                    {"x": 72, "y": 220, "width": 20, "height": 12, "text": "1", "char_start": 8, "char_end": 9},
                ],
            }
        ]
        self.assertTrue(is_dict_instance_of_typed_dict(pages[0], PawlsPagePythonType))
        validate(as_json(pages[0]), "PawlsPagePythonType")

        layer = build_translation_layer(pages)
        self.assertEqual(layer.doc_text, "Figure  1")
        caption = layer.page_tokens[0][2]
        self.assertEqual((caption["char_start"], caption["char_end"]), (8, 9))
        projection = layer.convert_doc_span_to_opencontract_annotation_json(
            TextSpan(id="caption", start=caption["char_start"], end=caption["char_end"], text="1")
        )
        self.assertEqual([ref["tokenIndex"] for ref in projection[0]["tokensJsons"]], [2])
        # The layer's copy of the image token keeps what makes it an image.
        self.assertEqual(layer.page_tokens[0][1], pages[0]["tokens"][1])
        annotation_json = layer.convert_doc_span_to_opencontract_annotation_json(
            TextSpan(id="1", start=0, end=len(layer.doc_text), text=layer.doc_text)
        )
        self.assertEqual([ref["tokenIndex"] for ref in annotation_json[0]["tokensJsons"]], [0, 1, 2])
        validate(as_json(annotation_json)["0"], "OpenContractsSinglePageAnnotationType")

    def test_an_annotation_carries_the_fields_opencontracts_added(self) -> None:
        annotation: OpenContractsAnnotationPythonType = {
            "id": "a-1",
            "annotationLabel": "PARTY",
            "rawText": "Company A",
            "page": 0,
            # The compact position format, which the old union did not include.
            "annotation_json": {"v": 2, "p": {"0": {"b": [100, 50, 150, 120], "t": "3-4"}}},
            "parent_id": None,
            # A plain string, or None on rows written before the field existed.
            "annotation_type": "TOKEN_LABEL",
            "structural": False,
            "content_modalities": ["TEXT"],
            "long_description": "The supplier",
            "link_url": "https://example.com/company-a",
            "data": {"confidence": 0.93},
        }
        job_results: Dict[Union[int, str], OpenContractsDocAnnotations] = {
            "1": {"doc_labels": ["CONTRACT"], "labelled_text": [annotation]},
            "2": {"doc_labels": [], "labelled_text": [{**annotation, "annotation_type": None}]},
        }
        corpus = package_job_results_to_oc_generated_corpus_type(
            job_results, [PARTY_LABEL], [CONTRACT_LABEL], LABEL_SET
        )
        validate(as_json(corpus), "OpenContractsGeneratedCorpusPythonType")

    def test_a_document_export_carries_the_fields_opencontracts_added(self) -> None:
        export: Dict[str, Any] = {
            "title": "Supply Agreement",
            "content": "Company A",
            "description": None,
            "pawls_file_content": [],
            "page_count": 1,
            "doc_labels": [],
            "labelled_text": [],
            "file_type": "application/pdf",
            "pdf_file_hash": None,
            "structural_set_hash": "sha-1",
            "custom_meta": {"matter": "M-17"},
        }
        self.assertTrue(is_dict_instance_of_typed_dict(export, types.OpenContractDocExport))
        self.assertEqual(violations(export, "OpenContractDocExport"), [])
        self.assertFalse(is_dict_instance_of_typed_dict({**export, "file_type": 7}, types.OpenContractDocExport))

    def test_a_label_set_without_an_icon_keeps_a_null_name(self) -> None:
        corpus = package_job_results_to_oc_generated_corpus_type({}, [PARTY_LABEL], [CONTRACT_LABEL], LABEL_SET)
        self.assertIsNone(corpus["label_set"]["icon_name"])
        validate(as_json(corpus), "OpenContractsGeneratedCorpusPythonType")


class AnalyzerOutputTests(unittest.TestCase):
    """A real PAWLS layer through the translation layer and the packaging helper, as an analyzer uses them."""

    def setUp(self) -> None:
        self.pages = load_pawls()
        self.layer = build_translation_layer(self.pages)

    def span(self, phrase: str, id: str = "span-1") -> TextSpan:
        start = self.layer.doc_text.index(phrase)
        return TextSpan(id=id, start=start, end=start + len(phrase), text=phrase)

    def test_the_fixture_is_a_valid_pawls_layer(self) -> None:
        for page in self.pages:
            self.assertEqual(violations(page, "PawlsPagePythonType"), [])

    def test_an_annotation_built_from_a_span_is_one_opencontracts_imports(self) -> None:
        annotation = self.layer.create_opencontract_annotation_from_span(
            SpanAnnotation(span=self.span("Certain information identified"), annotation_label="PARTY")
        )
        as_written = as_json(annotation)
        validate(as_written, "OpenContractsAnnotationPythonType")
        self.assertEqual(as_written["annotation_type"], "TOKEN_LABEL")
        self.assertEqual(list(as_written["annotation_json"]), ["0"])
        self.assertEqual(as_written["annotation_json"]["0"]["rawText"], "Certain information identified")

    def test_a_span_crossing_a_page_break_is_valid_on_each_page(self) -> None:
        page_end = int(self.layer.page_dataframe["End"][0])
        span = TextSpan(id="span-2", start=page_end - 40, end=page_end + 40, text="")
        annotation_json = as_json(self.layer.convert_doc_span_to_opencontract_annotation_json(span))
        self.assertEqual(list(annotation_json), ["0", "1"])
        for page in annotation_json.values():
            validate(page, "OpenContractsSinglePageAnnotationType")
        for part in self.layer.split_span_on_pages(span):
            validate(as_json(part), "PageAwareTextSpan")

    def test_packaged_job_results_are_a_valid_generated_corpus(self) -> None:
        phrases = ["Exhibit 10.1", "Certain information identified"]
        job_results: Dict[Union[int, str], OpenContractsDocAnnotations] = {
            17: {
                "doc_labels": ["CONTRACT"],
                "labelled_text": [
                    self.layer.create_opencontract_annotation_from_span(
                        SpanAnnotation(span=self.span(phrase, id=str(index)), annotation_label="PARTY")
                    )
                    for index, phrase in enumerate(phrases)
                ],
            }
        }
        corpus = package_job_results_to_oc_generated_corpus_type(
            job_results, [PARTY_LABEL], [CONTRACT_LABEL], LABEL_SET
        )
        as_written = as_json(corpus)
        validate(as_written, "OpenContractsGeneratedCorpusPythonType")
        self.assertEqual(
            [annotation["rawText"] for annotation in as_written["annotated_docs"]["17"]["labelled_text"]], phrases
        )
        self.assertEqual(as_written["text_labels"]["PARTY"]["label_type"], "TOKEN_LABEL")
        document = as_written["annotated_docs"]["17"]
        self.assertEqual(document["doc_labels"], ["CONTRACT"])
        doc_label = as_written["doc_labels"][document["doc_labels"][0]]
        self.assertEqual((doc_label["id"], doc_label["text"]), ("CONTRACT", "Contract"))
        for annotation in document["labelled_text"]:
            label = as_written["text_labels"][annotation["annotationLabel"]]
            self.assertEqual((label["id"], label["text"]), ("PARTY", "Party"))


if __name__ == "__main__":
    unittest.main()
