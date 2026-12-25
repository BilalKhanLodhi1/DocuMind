"""Use case: summarize text or a document."""

import math
import re
from dataclasses import dataclass
from pathlib import Path

from documind import config
from documind.domain.chunking import chunk_text
from documind.domain.errors import InputTooLongError, InputTooShortError, ModelError
from documind.domain.fitting import fit_sentences, whole_sentences
from documind.domain.models import CharacterLimit, Summary, SummaryLength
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
# The model was trained on summaries of roughly this size, so a longer summary is written
# section by section. Sections that would get fewer tokens than the minimum are combined.
_SECTION_TOKENS = 120
_MIN_SECTION_TOKENS = 40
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

    def summarize_file(self, path: Path, length: SummaryLength | CharacterLimit) -> Summary:
        """Summarize a PDF, DOCX or PPTX. See ``summarize`` for the rules on its text."""
        return self.summarize(read_document(self._extractor, path).text, length)

    def summarize(self, text: str, length: SummaryLength | CharacterLimit) -> Summary:
        """Summarize text.

        Requires: English text with at least 50 words and at most 50,000 characters. A
            character limit is from 100 to 5,000, and at most 80 percent of the text.
        Ensures: the summary is not blank, its counts are correct, and numbers that do
            not appear in the source are listed. It never exceeds a character limit, and
            comes as close to it as whole sentences allow.
        Raises: ``ValidationError`` or ``ModelError``.
        """
        validate_text(text, min_words=config.MIN_SUMMARY_WORDS)
        validate_language(text, self._detector)

        if isinstance(length, CharacterLimit):
            _validate_limit(length.characters, text)
        chunks = self._chunk(text)
        if isinstance(length, CharacterLimit):
            summary = self._fill(chunks, length.characters)
        else:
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
        chunks = self._shrink(chunks, most=1)
        return " ".join(self._summarize_chunk(chunk, length) for chunk in chunks)

    def _shrink(self, chunks: list[str], most: int) -> list[str]:
        for _ in range(config.MAX_REDUCTION_ROUNDS):
            if len(chunks) <= most:
                break
            partial = [self._summarize_chunk(chunk, SummaryLength.MEDIUM) for chunk in chunks]
            chunks = self._chunk("\n\n".join(partial))
        return chunks

    def _fill(self, chunks: list[str], limit: int) -> str:
        """Write a little more than needed, then keep the sentences that fit the limit."""
        text = " ".join(chunks)
        wanted = math.ceil(limit * self._model.count_tokens(text) / len(text))
        chunks = self._shrink(chunks, most=max(1, wanted // _MIN_SECTION_TOKENS))

        sections = math.ceil(wanted / _SECTION_TOKENS)
        if sections > len(chunks):
            text = "\n\n".join(chunks)
            size = math.ceil(self._model.count_tokens(text) / sections)
            chunks = chunk_text(text, size, self._model.count_tokens)

        share = math.ceil(wanted / len(chunks))
        sentences: list[str] = []
        for chunk in chunks:
            available = self._model.count_tokens(chunk)
            largest = max(_SMALLEST_TARGET, min(share * 8 // 5, available))
            smallest = min(share * 5 // 4, largest * 4 // 5)
            sentences += whole_sentences(self._write(chunk, smallest, largest))
        return fit_sentences(sentences, limit)

    def _chunk(self, text: str) -> list[str]:
        return chunk_text(text, config.SUMMARY_CHUNK_TOKENS, self._model.count_tokens)

    def _summarize_chunk(self, chunk: str, length: SummaryLength) -> str:
        target = _TARGETS[length]
        # The percentage keeps a summary shorter than a short source.
        share = self._model.count_tokens(chunk) * target.percent // 100
        largest = max(_SMALLEST_TARGET, min(target.tokens, share))
        # The model tends to stop at the minimum, so the minimum decides the real length.
        return self._write(chunk, largest * 2 // 3, largest)

    def _write(self, chunk: str, smallest: int, largest: int) -> str:
        summary = self._model.summarize(chunk, smallest, largest).strip()
        if not summary:
            raise ModelError("The summary model returned no text. Try a different text.")
        return _tidy(summary)


def _validate_limit(characters: int, text: str) -> None:
    low, high = config.MIN_SUMMARY_CHARACTERS, config.MAX_SUMMARY_CHARACTERS
    if characters < low:
        raise InputTooShortError(f"Choose at least {low} characters for the summary.")
    if characters > high:
        raise InputTooLongError(f"Choose at most {high:,} characters for the summary.")
    longest = len(text.strip()) * config.MAX_SUMMARY_PERCENT // 100
    if characters > longest:
        raise InputTooLongError(
            f"The text has {len(text.strip()):,} characters, so its summary can have at most "
            f"{longest:,}. Choose a smaller number."
        )


def _tidy(summary: str) -> str:
    """Fix spacing, and drop a last sentence that was cut off by the length limit."""
    summary = _SPACE_BEFORE_PUNCTUATION.sub(r"\1", summary)
    complete = _COMPLETE_SENTENCES.match(summary)
    return complete[0] if complete else summary
