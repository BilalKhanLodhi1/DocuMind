import logging
import time
from pathlib import Path

import pytest

from documind.domain.errors import EmptyInputError, InputTooShortError, ValidationError
from documind.services.classification import ClassificationService
from documind.services.conversion import ConversionService
from documind.services.pdf_tools import PdfTools
from documind.services.smart_split import SmartSplitService
from documind.services.summarization import SummarizationService
from documind.ui.handlers import CHARACTERS, Handlers, friendly_message
from documind.ui.work_folder import work_folder
from tests.fakes import (
    FakeClassifier,
    FakeConverter,
    FakeLanguageDetector,
    FakePdfEditor,
    FakeSummarizer,
    FakeTextExtractor,
)

PDF = b"%PDF-fake\none\ntwo\nthree"


def make_handlers(
    reply: str = "Short.",
    scores: dict[str, float] | None = None,
    pages: tuple[str, ...] = ("invoice " * 100,),
) -> Handlers:
    extractor = FakeTextExtractor(*pages)
    editor = FakePdfEditor()
    labels = tuple(scores) if scores else ("invoice", "letter")
    types = ClassificationService(FakeClassifier(scores), extractor, labels)
    return Handlers(
        SummarizationService(FakeSummarizer(reply), FakeLanguageDetector(), extractor),
        types,
        ConversionService(
            FakeConverter(PDF), FakeConverter(PDF), FakeConverter(fails=True), editor
        ),
        PdfTools(editor),
        SmartSplitService(types, extractor),
    )


@pytest.fixture
def pdf(tmp_path: Path) -> str:
    path = tmp_path / "in.pdf"
    path.write_bytes(PDF)
    return str(path)


def test_summary_shows_the_reduction() -> None:
    text, details = make_handlers("Two words.").summarize("word " * 100, None, "short", None)
    assert text == "Two words."
    assert details == "**100 words → 2** (98% shorter)\n\n10 characters, counting spaces"


def test_summary_warns_about_unknown_numbers() -> None:
    _, details = make_handlers("It cost 99.").summarize("word " * 100, None, "short", None)
    assert "Check these numbers" in details
    assert details.endswith("99")


def test_a_file_is_used_instead_of_the_text(pdf: str) -> None:
    _, details = make_handlers().summarize("too short", pdf, "short", None)
    assert "100 words" in details
    assert "Invoice" in make_handlers().classify("a letter", pdf)[0]


def test_classification_headline_and_top_three() -> None:
    scores = {"report": 0.7, "letter": 0.2, "legal": 0.06, "invoice": 0.04}
    headline, top = make_handlers(scores=scores).classify("text", None)
    assert "Report" in headline
    assert "70% confident" in headline
    assert top == {"Report": 0.7, "Letter": 0.2, "Legal": 0.06}


def test_low_confidence_is_shown_as_uncertain() -> None:
    headline, top = make_handlers(scores={"report": 0.4, "letter": 0.35, "legal": 0.25}).classify(
        "text", None
    )
    assert "Uncertain" in headline
    assert len(top) == 3


def test_merge_and_split_return_files(pdf: str) -> None:
    handlers = make_handlers()
    assert Path(handlers.merge([pdf, pdf])).name == "merged.pdf"
    assert [Path(path).name for path in handlers.split(pdf, "1-2,3")] == [
        "pages-1-2.pdf",
        "pages-3.pdf",
    ]


def test_suggestion_can_be_edited_and_split(pdf: str) -> None:
    handlers = make_handlers(pages=("invoice " * 20, "", "letter " * 20))
    rows, ranges = handlers.suggest(pdf, lambda done, total: None)
    assert rows == [["1-2", "Invoice", "90%", "2"], ["3", "Letter", "90%", "None"]]
    assert ranges == "1-2,3"
    assert len(handlers.split(pdf, ranges)) == 2


def test_missing_files_are_explained() -> None:
    handlers = make_handlers()
    with pytest.raises(EmptyInputError, match="Choose a file"):
        handlers.suggest(None, lambda done, total: None)
    with pytest.raises(EmptyInputError, match="Choose a file"):
        handlers.convert(None)
    with pytest.raises(EmptyInputError, match="Choose a file"):
        handlers.split(None, "1")
    with pytest.raises(EmptyInputError, match="Choose the PDF"):
        handlers.merge(None)


def test_expected_errors_are_shown_unchanged() -> None:
    assert friendly_message(InputTooShortError("Too short.")) == "Too short."


def test_unexpected_errors_are_hidden_and_logged_without_their_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Built here, because the log rightly includes the source line that failed.
    document_text = " ".join(["private", "document"])
    try:
        raise RuntimeError(document_text)
    except RuntimeError as error:
        with caplog.at_level(logging.ERROR):
            message = friendly_message(error)
    assert "Something went wrong" in message
    assert "RuntimeError" in caplog.text
    assert "test_handlers.py" in caplog.text
    assert document_text not in caplog.text
    assert document_text not in message


def test_work_folder_is_deleted_after_a_moment() -> None:
    with work_folder(keep_seconds=0.05) as folder:
        (folder / "result.pdf").touch()
    assert folder.exists()
    time.sleep(0.3)
    assert not folder.exists()


def test_work_folder_is_deleted_at_once_after_an_error() -> None:
    with pytest.raises(RuntimeError), work_folder() as folder:
        raise RuntimeError
    assert not folder.exists()


def test_summary_of_a_chosen_number_of_characters() -> None:
    text, details = make_handlers("Two words.").summarize("word " * 100, None, CHARACTERS, 150)
    assert text == "Two words."
    assert details.endswith("10 of 150 characters, counting spaces")


@pytest.mark.parametrize("characters", [None, 0, -5, 150.5])
def test_the_number_of_characters_must_be_a_whole_number(characters: float | None) -> None:
    with pytest.raises(ValidationError, match="whole number"):
        make_handlers().summarize("word " * 100, None, CHARACTERS, characters)
