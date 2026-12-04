"""Regression tests for the text layer and span projection.

Covers the three defects reported in OpenContracts issue #2611, and that building a layer leaves the
caller's pages unchanged:

* the equivalent-character fold lost U+2019 when a formatter flattened it to an ASCII apostrophe;
* the first token of a document was indexed one character late;
* bounds for every page but the last were padded without the margin cap and absorbed the next page's first token.
"""

import copy
import json
import os
import unittest
from typing import Any, Dict, List

from plasmapdf.models.PdfDataLayer import (
    EQUIVALENT_CHARS,
    build_translation_layer,
    consolidate_common_equivalent_chars,
)
from plasmapdf.models.types import BoundingBoxPythonType, PawlsPagePythonType, TextSpan


def _token(x: float, y: float, width: float, height: float, text: str) -> Dict[str, Any]:
    return {"x": x, "y": y, "width": width, "height": height, "text": text}


def _page(index: int, tokens: List[Dict[str, Any]]) -> PawlsPagePythonType:
    return {"page": {"width": 612, "height": 792, "index": index}, "tokens": tokens}  # type: ignore[typeddict-item]


def _span(start: int, end: int) -> TextSpan:
    return TextSpan(id="span", start=start, end=end, text="")


class TestEquivalentCharFold(unittest.TestCase):
    def test_fold_set_by_code_point(self) -> None:
        # The set is pinned by code point so an editor or formatter that normalises quotes cannot change it
        # unnoticed: that is how U+2019 became a second ASCII apostrophe in 0.1.1.
        self.assertEqual(
            {ord(source): ord(target) for source, target in EQUIVALENT_CHARS.items()},
            {0x2019: ord("'"), 0x00B4: ord("'"), 0x22C5: ord(".")},
        )

    def test_right_single_quote_folds_to_apostrophe(self) -> None:
        self.assertEqual(consolidate_common_equivalent_chars("Party\u2019s"), "Party's")

    def test_acute_accent_and_dot_operator_fold(self) -> None:
        self.assertEqual(consolidate_common_equivalent_chars("a\u00b4b\u22c5c"), "a'b.c")

    def test_left_single_quote_is_not_folded(self) -> None:
        # No release, nor the code PlasmaPDF was extracted from, ever folded U+2018. Folding it would change doc_text
        # for every document containing it, whichever release built the stored layer.
        self.assertEqual(consolidate_common_equivalent_chars("\u2018x"), "\u2018x")

    def test_fold_preserves_length(self) -> None:
        # Consumers rely on this: folding both sides of a comparison leaves offsets into the original text valid.
        text = "".join(EQUIVALENT_CHARS) + "plain \u2018text\u201d"
        self.assertEqual(len(consolidate_common_equivalent_chars(text)), len(text))
        for source, target in EQUIVALENT_CHARS.items():
            self.assertEqual((len(source), len(target)), (1, 1), f"{source!r} -> {target!r}")

    def test_fold_is_idempotent(self) -> None:
        folded = consolidate_common_equivalent_chars("Party\u2019s \u00b4 \u22c5")
        self.assertEqual(consolidate_common_equivalent_chars(folded), folded)

    def test_translation_layer_folds_doc_text_and_tokens(self) -> None:
        layer = build_translation_layer(
            [_page(0, [_token(10, 10, 50, 10, "Party\u2019s"), _token(70, 10, 20, 10, "x")])]
        )
        self.assertEqual(layer.doc_text, "Party's x")
        self.assertEqual(layer.page_tokens[0][0]["text"], "Party's")


class TestInputPagesUnchanged(unittest.TestCase):
    def setUp(self) -> None:
        self.pages = [
            _page(0, [_token(10, 10, 50, 10, "Party\u2019s"), _token(70, 10, 20, 10, "x\u00b4")]),
            _page(1, [_token(10, 10, 50, 10, "a\u22c5b")]),
        ]

    def test_build_leaves_the_pages_as_given(self) -> None:
        given = copy.deepcopy(self.pages)
        build_translation_layer(self.pages)
        self.assertEqual(self.pages, given)

    def test_layer_tokens_are_folded_copies(self) -> None:
        layer = build_translation_layer(self.pages)
        self.assertEqual(layer.page_tokens[0][0]["text"], "Party's")
        self.assertEqual(layer.doc_tokens[1]["text"], "x'")
        self.assertEqual(layer.page_tokens[1][0]["text"], "a.b")
        self.assertIsNot(layer.page_tokens[0][0], self.pages[0]["tokens"][0])
        self.assertEqual(self.pages[0]["tokens"][0]["text"], "Party\u2019s")

    def test_pawls_tokens_keeps_the_original_characters(self) -> None:
        layer = build_translation_layer(self.pages)
        self.assertEqual(layer.pawls_tokens[0]["tokens"][0]["text"], "Party\u2019s")

    def test_projection_uses_the_folded_text(self) -> None:
        layer = build_translation_layer(self.pages)
        page = layer.convert_doc_span_to_opencontract_annotation_json(_span(0, len("Party's x'")))[0]
        self.assertEqual(page["rawText"], "Party's x'")


class TestTokenCharOffsets(unittest.TestCase):
    def setUp(self) -> None:
        fixture_path = os.path.join(os.path.dirname(__file__), "fixtures", "pawls.json")
        with open(fixture_path, "r") as f:
            self.pawls_full = json.load(f)

    def test_first_token_starts_at_zero(self) -> None:
        layer = build_translation_layer([_page(0, [_token(10, 10, 5, 10, "A"), _token(20, 10, 30, 10, "bc")])])
        self.assertEqual(layer.doc_text, "A bc")
        first, second = layer.tokens_dataframe.to_dict("records")
        self.assertEqual((first["Char_Start"], first["Char_End"]), (0, 1))
        self.assertEqual((second["Char_Start"], second["Char_End"]), (2, 4))

    def test_span_ending_at_offset_one_selects_first_token(self) -> None:
        layer = build_translation_layer([_page(0, [_token(10, 10, 5, 10, "A"), _token(20, 10, 30, 10, "bc")])])
        annotation_json = layer.convert_doc_span_to_opencontract_annotation_json(_span(0, 1))
        self.assertEqual(list(annotation_json), [0])
        self.assertEqual(annotation_json[0]["tokensJsons"], [{"pageIndex": 0, "tokenIndex": 0}])
        self.assertEqual(annotation_json[0]["rawText"], "A")

    def test_every_token_offset_indexes_its_own_text(self) -> None:
        layer = build_translation_layer(self.pawls_full)
        for row in layer.tokens_dataframe.to_dict("records"):
            token_text = layer.page_tokens[row["Page"]][row["Token_Id"]]["text"]
            self.assertEqual(layer.doc_text[row["Char_Start"] : row["Char_End"]], token_text, row)

    def test_leading_empty_token_does_not_shift_offsets(self) -> None:
        layer = build_translation_layer([_page(0, [_token(10, 10, 0, 10, ""), _token(20, 10, 30, 10, "bc")])])
        self.assertEqual(layer.doc_text, "bc")
        rows = layer.tokens_dataframe.to_dict("records")
        self.assertEqual([(r["Char_Start"], r["Char_End"]) for r in rows], [(0, 0), (0, 2)])


class TestPageBounds(unittest.TestCase):
    """Every page of a projected span gets the same capped margins and only its own tokens."""

    def _bounds(self, pages: List[PawlsPagePythonType]) -> Dict[int, BoundingBoxPythonType]:
        layer = build_translation_layer(copy.deepcopy(pages))
        annotation_json = layer.convert_doc_span_to_opencontract_annotation_json(_span(0, len(layer.doc_text)))
        return {page: annotation["bounds"] for page, annotation in annotation_json.items()}

    def test_two_page_span_bounds(self) -> None:
        bounds = self._bounds(
            [
                _page(0, [_token(100, 700, 100, 10, "end"), _token(210, 700, 100, 10, "page0")]),
                _page(1, [_token(10, 50, 50, 10, "top"), _token(70, 50, 50, 10, "page1")]),
            ]
        )
        # Height 10 -> vertical margin 0.1 * 10 / 2 = 0.5 (under the 1pt cap). Width 210 -> 10.5, capped to 5.
        self.assertEqual(bounds[0], {"top": 699.5, "bottom": 710.5, "left": 95, "right": 315})
        # Width 110 -> 5.5, capped to 5.
        self.assertEqual(bounds[1], {"top": 49.5, "bottom": 60.5, "left": 5, "right": 125})

    def test_middle_page_is_isolated_from_both_neighbours(self) -> None:
        bounds = self._bounds(
            [
                _page(0, [_token(500, 750, 40, 10, "a")]),
                _page(1, [_token(300, 300, 20, 10, "b"), _token(330, 300, 20, 10, "c")]),
                _page(2, [_token(5, 5, 40, 10, "d")]),
            ]
        )
        # Width 50 -> horizontal margin 2.5; height 10 -> vertical margin 0.5.
        self.assertEqual(bounds[1], {"top": 299.5, "bottom": 310.5, "left": 297.5, "right": 352.5})
        self.assertEqual(bounds[0], {"top": 749.5, "bottom": 760.5, "left": 498, "right": 542})
        self.assertEqual(bounds[2], {"top": 4.5, "bottom": 15.5, "left": 3, "right": 47})

    def test_earlier_page_margins_are_capped(self) -> None:
        tall_block = [_token(50, 100 + 20 * line, 400, 10, f"line{line}") for line in range(20)]
        bounds = self._bounds([_page(0, tall_block), _page(1, [_token(10, 10, 10, 10, "x")])])
        # 390pt tall and 400pt wide: uncapped 10% padding would add 39pt and 40pt on each side.
        self.assertEqual(bounds[0], {"top": 99, "bottom": 491, "left": 45, "right": 455})

    def test_each_page_matches_its_single_page_projection(self) -> None:
        fixture_path = os.path.join(os.path.dirname(__file__), "fixtures", "pawls.json")
        with open(fixture_path, "r") as f:
            pawls_full = json.load(f)
        layer = build_translation_layer(pawls_full)
        whole = layer.convert_doc_span_to_opencontract_annotation_json(_span(0, len(layer.doc_text)))
        self.assertEqual(sorted(whole), [p for p, page in enumerate(pawls_full) if page["tokens"]])

        pages = layer.page_dataframe.to_dict("records")
        for page in pages:
            page_tokens = layer.tokens_dataframe[layer.tokens_dataframe["Page"] == page["Page"]]
            if page_tokens.empty:
                continue
            alone = layer.convert_doc_span_to_opencontract_annotation_json(
                _span(page_tokens["Char_Start"].min(), page_tokens["Char_End"].max())
            )
            self.assertEqual(list(alone), [page["Page"]])
            self.assertEqual(whole[page["Page"]], alone[page["Page"]], f"page {page['Page']}")


if __name__ == "__main__":
    unittest.main()
