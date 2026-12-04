#  Copyright (C) 2025  John Scrudato
import logging
import uuid
from typing import Dict, List, Tuple, Union

import pandas as pd

from plasmapdf.models.types import (
    AnnotationType,
    OpenContractsAnnotationPythonType,
    OpenContractsSinglePageAnnotationType,
    PageAwareTextSpan,
    PawlsPagePythonType,
    PawlsTokenPythonType,
    SpanAnnotation,
    TextSpan,
    TokenIdPythonType,
)

logger = logging.getLogger(__name__)


# OCR sometimes emits characters that look like common ones in place of the common ones. The text layer folds
# these to their common equivalents. Keys are written as escapes so that an editor or formatter that normalises
# quotes cannot silently change the set, which is how U+2019 was lost in 0.1.1.
#
# Every entry maps one code point to one code point, so folding never changes a string's length and offsets into
# folded text are valid offsets into the original. Callers comparing text produced by different releases can rely
# on this: fold both sides with ``consolidate_common_equivalent_chars`` and compare.
EQUIVALENT_CHARS: Dict[str, str] = {
    "\u2019": "'",  # RIGHT SINGLE QUOTATION MARK
    "\u00b4": "'",  # ACUTE ACCENT
    "\u22c5": ".",  # DOT OPERATOR
}
_EQUIVALENT_CHARS_TABLE = str.maketrans(EQUIVALENT_CHARS)


def consolidate_common_equivalent_chars(string: str) -> str:
    """Fold look-alike characters to their common equivalents (see ``EQUIVALENT_CHARS``). Length-preserving."""
    return string.translate(_EQUIVALENT_CHARS_TABLE)


class PdfDataLayer:
    """Text layer and token indices built by :func:`build_translation_layer`.

    ``pawls_tokens`` holds the pages exactly as the caller passed them, with the
    original characters. ``page_tokens`` and ``doc_tokens`` hold copies of each
    token whose ``text`` is folded (:func:`consolidate_common_equivalent_chars`),
    so they match ``doc_text``.
    """

    def __init__(
        self,
        pawls_tokens: List[PawlsPagePythonType],
        page_dataframe: pd.DataFrame,
        lines_dataframe: pd.DataFrame,
        tokens_dataframe: pd.DataFrame,
        doc_text: str,
        doc_tokens: List[PawlsTokenPythonType],
        page_tokens: Dict[Union[int, str], List[PawlsTokenPythonType]],
        human_friendly_full_text: str,
    ) -> None:
        self.pawls_tokens = pawls_tokens
        self.page_dataframe = page_dataframe
        self.lines_dataframe = lines_dataframe
        self.tokens_dataframe = tokens_dataframe
        self.doc_text = doc_text
        self.doc_tokens = doc_tokens
        self.page_tokens = page_tokens
        self.human_friendly_full_text = human_friendly_full_text
        self.log = ""

    def get_raw_text_from_span(self, span: TextSpan) -> str:
        return self.doc_text[span["start"] : span["end"]]

    def convert_doc_span_to_opencontract_annotation_json(
        self,
        span: TextSpan,
        padding: float = 0.1,
        max_bbox_vertical_margin: float = 1,
        max_bbox_horizontal_margin: float = 5,
    ) -> Dict[int, OpenContractsSinglePageAnnotationType]:
        """
        Given the start and end index of a string in the document, return the PAWLS tokens for the annotation, split
        across pages. For a given page, the annotation will look like:
            {
                "bounds": {
                    "top": top,
                    "bottom": bottom,
                    "left": left,
                    "right": right
                },
                "rawText": page_text,
                "tokensJsons": page_tokens
            }

        Each page's bounds enclose only that page's tokens. Every page is padded the same way: ``padding * size / 2``
        on each side, capped at ``max_bbox_vertical_margin`` / ``max_bbox_horizontal_margin``.
        """
        span_start = span["start"]
        span_end = span["end"]

        logger.debug(f"Get tokens in char range {span_start} - {span_end} for span {span['id']}")
        tokens = self.tokens_dataframe[
            (self.tokens_dataframe["Char_Start"] < span_end) & (self.tokens_dataframe["Char_End"] > span_start)
        ]

        # Group the span's tokens by page, keeping document order.
        token_ids_by_page: Dict[int, List[TokenIdPythonType]] = {}
        for token_page, token_page_id in zip(tokens["Page"], tokens["Token_Id"]):
            token_ids_by_page.setdefault(token_page, []).append({"pageIndex": token_page, "tokenIndex": token_page_id})

        return_annotations: Dict[int, OpenContractsSinglePageAnnotationType] = {}
        for token_page, token_ids in token_ids_by_page.items():
            page_token_objs = [self.page_tokens[token_page][token_id["tokenIndex"]] for token_id in token_ids]

            bbox_top = min(token["y"] for token in page_token_objs)
            bbox_bottom = max(token["y"] + token["height"] for token in page_token_objs)
            bbox_left = min(token["x"] for token in page_token_objs)
            bbox_right = max(token["x"] + token["width"] for token in page_token_objs)

            bbox_vertical_margin = min(padding * (bbox_bottom - bbox_top) / 2, max_bbox_vertical_margin)
            bbox_horizontal_margin = min(padding * (bbox_right - bbox_left) / 2, max_bbox_horizontal_margin)

            page_text = ""
            for token in page_token_objs:
                page_text = token["text"] if page_text == "" else page_text + " " + token["text"]

            return_annotations[token_page] = {
                "bounds": {
                    "top": bbox_top - bbox_vertical_margin,
                    "bottom": bbox_bottom + bbox_vertical_margin,
                    "left": bbox_left - bbox_horizontal_margin,
                    "right": bbox_right + bbox_horizontal_margin,
                },
                "rawText": page_text,
                "tokensJsons": token_ids,
            }
            logger.debug(
                f"Final bbox for page {token_page}: {bbox_bottom - bbox_top:.2f}h x {bbox_right - bbox_left:.2f}w "
                f"(margins: {bbox_vertical_margin:.2f}v, {bbox_horizontal_margin:.2f}h)"
            )

        return return_annotations

    def split_span_on_pages(self, span: TextSpan) -> List[PageAwareTextSpan]:
        """
        Splits the given character-based text span by page, returning a list of
        page-aware spans. These will each contain the slice of the doc_text that
        appears on that page only.
        """
        span_start = span["start"]
        span_end = span["end"]

        pages = self.page_dataframe[
            ((span_start >= self.page_dataframe["Start"]) & (span_start <= self.page_dataframe["End"]))
            | ((span_start < self.page_dataframe["Start"]) & (span_end > self.page_dataframe["End"]))
            | ((span_end >= self.page_dataframe["Start"]) & (span_end <= self.page_dataframe["End"]))
        ]

        page_split_spans: List[PageAwareTextSpan] = []

        for page in pages.iterrows():
            page_idx = page[0]
            page_start = page[1]["Start"]
            page_end = page[1]["End"]

            if span_start <= page_start:
                span_page_start = page_start
            else:
                span_page_start = span_start

            if span_end > page_end:
                span_page_end = page_end
            else:
                span_page_end = span_end

            page_split_spans.append(
                {
                    "original_span_id": span["id"],
                    "page": page_idx,
                    "start": span_page_start,
                    "end": span_page_end,
                    "text": self.doc_text[span_page_start:span_page_end],
                }
            )

        return page_split_spans

    def create_opencontract_annotation_from_span(
        self,
        span_annotation: SpanAnnotation,
    ) -> OpenContractsAnnotationPythonType:

        span = span_annotation["span"]
        annotation_label = span_annotation["annotation_label"]

        annot_id = uuid.uuid4().__str__()
        annotation_json = self.convert_doc_span_to_opencontract_annotation_json(span)
        raw_text = self.get_raw_text_from_span(span)
        page = self.split_span_on_pages(span)[0]["page"]  # TODO - this is not working

        return {
            "id": annot_id,
            "annotationLabel": annotation_label,
            "rawText": raw_text,
            "page": page,
            "annotation_json": annotation_json,  # type: ignore
            "annotation_type": AnnotationType.TOKEN_LABEL,
            "parent_id": None,
            "structural": False,
        }


def build_translation_layer(
    pawls_tokens: List[PawlsPagePythonType],
) -> PdfDataLayer:
    """
    Builds a PdfDataLayer from PAWLS pages. Consolidates common equivalent chars so that
    both doc_text and page_tokens match in text transformations (e.g., curly quotes replaced
    with straight quotes).

    The pages passed in are not modified: page_tokens and doc_tokens hold folded copies of
    their tokens. (0.2.0 and earlier wrote the folded text back into the caller's tokens.)
    """
    page_tokens: Dict[Union[int, str], List[PawlsTokenPythonType]] = {}
    doc_tokens: List[PawlsTokenPythonType] = []
    tokens: List[List[int]] = []
    pages: List[List[int]] = []
    lines: List[Tuple[int, int, int, int]] = []
    doc_text = ""
    human_friendly_text = ""
    line_start_char = 0

    last_token_height: Union[int, float] = -1

    for page_num, page in enumerate(pawls_tokens):

        # logger.info(f"Looking at page_num {page_num}:\n\n{page}")

        last_y: Union[int, float] = -1
        line_text = ""
        page_tokens[page_num] = []

        for page_token_index, token in enumerate(page["tokens"]):
            # Consolidate text so this token matches the doc_text. The layer keeps a copy so the
            # caller's token is left as it was.
            token_text = consolidate_common_equivalent_chars(token["text"])
            folded_token = token.copy()
            folded_token["text"] = token_text

            page_tokens[page_num].append(folded_token)
            doc_tokens.append(folded_token)

            new_y = round(token["y"], 0)
            new_token_height = round(token["height"], 0)

            if last_y == -1:
                last_y = new_y

            if last_token_height == -1:
                last_token_height = new_token_height if new_token_height > 0 else 1

            # Heuristic to detect line breaks
            if abs(new_y - last_y) > (0.5 * max(new_token_height, last_token_height)):
                human_friendly_text += ("\n" + token_text) if len(human_friendly_text) > 0 else token_text
                lines.append(
                    (
                        page_num,
                        len(lines),
                        line_start_char,
                        len(line_text) + line_start_char,
                    )
                )
                line_start_char = len(doc_text) + 1
                line_text = token_text
            else:
                line_text += " " if len(line_text) > 0 else ""
                line_text += token_text
                human_friendly_text += (" " + token_text) if len(human_friendly_text) > 0 else token_text

            # Tokens are joined by single spaces; the start is taken after the separator so the first token
            # starts at 0.
            if doc_text:
                doc_text += " "
            token_start = len(doc_text)
            doc_text += token_text

            tokens.append([page_num, len(page_tokens[page_num]) - 1, token_start, len(doc_text)])

            last_y = new_y
            if new_token_height > 0:
                last_token_height = new_token_height

        pages.append(
            [
                page_num,
                (0 if page_num == 0 else pages[page_num - 1][2]),
                len(doc_text),
            ]
        )

    page_dim_df = pd.DataFrame(pages, columns=["Page", "Start", "End"], dtype=object)
    line_dim_df = pd.DataFrame(lines, columns=["Page", "Line", "Char_Start", "Char_End"], dtype=object)
    token_dim_df = pd.DataFrame(tokens, columns=["Page", "Token_Id", "Char_Start", "Char_End"], dtype=object)

    return PdfDataLayer(
        pawls_tokens=pawls_tokens,
        page_dataframe=page_dim_df,
        lines_dataframe=line_dim_df,
        tokens_dataframe=token_dim_df,
        doc_text=doc_text,
        doc_tokens=doc_tokens,
        page_tokens=page_tokens,
        human_friendly_full_text=human_friendly_text,
    )
