"""Use case: summarize text or a document."""

import re
from dataclasses import dataclass
from pathlib import Path

from documind import config
from documind.domain.chunking import chunk_text
from documind.domain.errors import ModelError
from documind.domain.models import Summary, SummaryLength
from documind.domain.summary_check import find_unsupported_numbers
from documind.ports import LanguageDetector, SummarizerModel, TextExtractor
from documind.services.document_reader import read_document
from documind.services.validation import validate_language, validate_text


@dataclass(frozen=True, slots=True)
class _Target:
    """How long a summary may be, in model tokens and in percent of the source."""

    tokens: int
    percent: int


_TARGETS = {
    SummaryLength.SHORT: _Target(tokens=60, percent=30),
    SummaryLength.MEDIUM: _Target(tokens=130, percent=50),
    SummaryLength.DETAILED: _Target(tokens=250, percent=80),
}
_SMALLEST_TARGET = 20
_SPACE_BEFORE_PUNCTUATION = re.compile(r"\s+([.,!?;:])(?=\s|$)")
_COMPLETE_SENTENCES = re.compile(r".*[.!?][\"')\u201d\u2019]*(?=\s|$)", re.DOTALL)


class SummarizationService:
    """Summarizes English text of any allowed length."""

    def __init__(
        self, model: SummarizerModel, detector: LanguageDetector, extractor: TextExtractor
    ) -> None:
        self._model = model
        self._detector = detector
        self._extractor = extractor

    def summarize_file(self, path: Path, length: SummaryLength) -> Summary:
        """Summarize a PDF or DOCX. See ``summarize`` for the rules on its text."""
        return self.summarize(read_document(self._extractor, path).text, length)

    def summarize(self, text: str, length: SummaryLength) -> Summary:
        """Summarize text.

        Requires: English text with at least 50 words and at most 50,000 characters.
        Ensures: the summary is not blank, its counts are correct, and numbers that do
            not appear in the source are listed.
        Raises: ``ValidationError`` or ``ModelError``.
        """
        validate_text(text, min_words=config.MIN_SUMMARY_WORDS)
        validate_language(text, self._detector)

        chunks = self._chunk(text)
        summary = self._reduce(chunks, length)
        return Summary(
            text=summary,
            source_words=len(text.split()),
            summary_words=len(summary.split()),
            chunks=len(chunks),
            unsupported_numbers=find_unsupported_numbers(text, summary),
        )

    def _reduce(self, chunks: list[str], length: SummaryLength) -> str:
        """Summarize the parts, then their summaries, until one part is left.

        The number of rounds is limited, so this always ends. If several parts are still
        left after the last round, their summaries are joined.
        """
        for _ in range(config.MAX_REDUCTION_ROUNDS):
            if len(chunks) == 1:
                break
            partial = [self._summarize_chunk(chunk, SummaryLength.MEDIUM) for chunk in chunks]
            chunks = self._chunk("\n\n".join(partial))
        return " ".join(self._summarize_chunk(chunk, length) for chunk in chunks)

    def _chunk(self, text: str) -> list[str]:
        return chunk_text(text, config.SUMMARY_CHUNK_TOKENS, self._model.count_tokens)

    def _summarize_chunk(self, chunk: str, length: SummaryLength) -> str:
        target = _TARGETS[length]
        # The percentage keeps a summary shorter than a short source.
        share = self._model.count_tokens(chunk) * target.percent // 100
        largest = max(_SMALLEST_TARGET, min(target.tokens, share))
        # The model tends to stop at the minimum, so the minimum decides the real length.
        summary = self._model.summarize(chunk, largest * 2 // 3, largest).strip()
        if not summary:
            raise ModelError("The summary model returned no text. Try a different text.")
        return _tidy(summary)


def _tidy(summary: str) -> str:
    """Fix spacing, and drop a last sentence that was cut off by the length limit."""
    summary = _SPACE_BEFORE_PUNCTUATION.sub(r"\1", summary)
    complete = _COMPLETE_SENTENCES.match(summary)
    return complete[0] if complete else summary
