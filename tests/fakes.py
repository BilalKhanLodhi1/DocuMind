"""Simple stand-ins for the real adapters, so logic tests need no models or tools."""

from collections.abc import Mapping, Sequence
from pathlib import Path

from documind.domain.errors import ConversionError, CorruptDocumentError, ModelError
from documind.domain.models import Document, PageRange
from documind.ports import (
    ClassifierModel,
    DocumentConverter,
    LanguageDetector,
    PdfEditor,
    SummarizerModel,
    TextExtractor,
)


class FakeSummarizer:
    """Counts words as tokens. Returns ``reply``, or the first ``max_tokens`` words."""

    def __init__(self, reply: str | None = None, fails: bool = False) -> None:
        self.reply = reply
        self.fails = fails
        self.inputs: list[str] = []
        self.limits: list[tuple[int, int]] = []

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def summarize(self, text: str, min_tokens: int, max_tokens: int) -> str:
        self.inputs.append(text)
        self.limits.append((min_tokens, max_tokens))
        if self.fails:
            raise ModelError("The summary model failed.")
        return self.reply if self.reply is not None else " ".join(text.split()[:max_tokens])


class FakeClassifier:
    """Gives 0.9 to the first label found in the text, or the same low score to all."""

    def __init__(self, scores: Mapping[str, float] | None = None, fails: bool = False) -> None:
        self.scores = scores
        self.fails = fails
        self.inputs: list[str] = []

    def classify(self, text: str, labels: Sequence[str]) -> Mapping[str, float]:
        self.inputs.append(text)
        if self.fails:
            raise ModelError("The classification model failed.")
        if self.scores is not None:
            return self.scores
        found = next((label for label in labels if label in text.lower()), None)
        if found is None:
            return {label: 1 / len(labels) for label in labels}
        rest = 0.1 / max(len(labels) - 1, 1)
        return {label: 0.9 if label == found else rest for label in labels}


class FakeLanguageDetector:
    """Always reports the same language."""

    def __init__(self, language: str = "en") -> None:
        self.language = language

    def detect(self, text: str) -> str:
        return self.language


class FakeTextExtractor:
    """Returns prepared pages for any file."""

    def __init__(self, *pages: str) -> None:
        self.pages = pages

    def extract(self, path: Path) -> Document:
        return Document(path.name, self.pages)


class FakePdfEditor:
    """Uses text files: a PDF header line, then one line per page.

    With ``loses_pages`` it drops the last page of everything it writes.
    """

    def __init__(self, loses_pages: bool = False) -> None:
        self.loses_pages = loses_pages

    def _write(self, output: Path, pages: Sequence[str]) -> None:
        output.write_text("\n".join(["%PDF-fake", *(pages[:-1] if self.loses_pages else pages)]))

    def _read(self, path: Path) -> list[str]:
        pages = path.read_text().splitlines()[1:]
        if not pages:
            raise CorruptDocumentError("The PDF is damaged.")
        return pages

    def page_count(self, path: Path) -> int:
        return len(self._read(path))

    def merge(self, paths: Sequence[Path], output: Path) -> None:
        self._write(output, [page for path in paths for page in self._read(path)])

    def extract_pages(self, path: Path, pages: PageRange, output: Path) -> None:
        self._write(output, self._read(path)[pages.start - 1 : pages.end])


class FakeConverter:
    """Writes ``result``, fails, or writes nothing when ``result`` is ``None``."""

    def __init__(self, result: bytes | None = None, fails: bool = False) -> None:
        self.result = result
        self.fails = fails
        self.calls = 0

    def convert(self, source: Path, output: Path) -> None:
        self.calls += 1
        if self.fails:
            raise ConversionError("The conversion failed.")
        if self.result is not None:
            output.write_bytes(self.result)


# mypy checks here that each fake still matches its port.
_summarizer: SummarizerModel = FakeSummarizer()
_classifier: ClassifierModel = FakeClassifier()
_detector: LanguageDetector = FakeLanguageDetector()
_extractor: TextExtractor = FakeTextExtractor("page")
_editor: PdfEditor = FakePdfEditor()
_converter: DocumentConverter = FakeConverter()
