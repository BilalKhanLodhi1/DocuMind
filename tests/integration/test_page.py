"""Starts the page with fake models and uses it over HTTP."""

from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("gradio")
pptx = pytest.importorskip("pptx")
pymupdf = pytest.importorskip("pymupdf")

from gradio_client import Client, handle_file  # noqa: E402
from gradio_client.exceptions import AppError  # noqa: E402

from documind.adapters.libreoffice_converter import LibreOfficeConverter  # noqa: E402
from documind.adapters.pdf2docx_converter import Pdf2DocxConverter  # noqa: E402
from documind.adapters.pypdf_editor import PypdfEditor  # noqa: E402
from documind.adapters.text_extractor import FileTextExtractor  # noqa: E402
from documind.services.classification import ClassificationService  # noqa: E402
from documind.services.conversion import ConversionService  # noqa: E402
from documind.services.pdf_tools import PdfTools  # noqa: E402
from documind.services.smart_split import SmartSplitService  # noqa: E402
from documind.services.summarization import SummarizationService  # noqa: E402
from documind.ui.handlers import Handlers  # noqa: E402
from documind.ui.layout import build_page  # noqa: E402
from documind.ui.theme import APPEARANCE  # noqa: E402
from tests.fakes import FakeClassifier, FakeLanguageDetector, FakeSummarizer  # noqa: E402

pytestmark = pytest.mark.integration


class BrokenDetector(FakeLanguageDetector):
    def detect(self, text: str) -> str:
        if "crash" in text:
            raise RuntimeError("secret details")
        return "en"


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Client]:
    editor, extractor = PypdfEditor(), FileTextExtractor()
    types = ClassificationService(FakeClassifier(), extractor)
    handlers = Handlers(
        SummarizationService(FakeSummarizer("A summary."), BrokenDetector(), extractor),
        types,
        ConversionService(
            LibreOfficeConverter("docx"), LibreOfficeConverter("pptx"), Pdf2DocxConverter(), editor
        ),
        PdfTools(editor),
        SmartSplitService(types, extractor),
    )
    page = build_page(handlers, hosted=True)
    _, url, _ = page.launch(
        prevent_thread_lock=True, quiet=True, ssr_mode=False, server_name="127.0.0.1", **APPEARANCE
    )
    downloads = tmp_path_factory.mktemp("downloads")
    yield Client(url, verbose=False, download_files=str(downloads))
    page.close()


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    path = tmp_path / "in.pdf"
    with pymupdf.open() as document:
        for text in ("One.", "Two.", "Three."):
            document.new_page().insert_text((72, 72), text)
        document.save(path)
    return path


def page_count(path: str) -> int:
    with pymupdf.open(path) as document:
        return len(document)


def test_summarize_and_classify(client: Client) -> None:
    text, details = client.predict("word " * 60, None, "short", 500, api_name="/summarize")
    assert text == "A summary."
    assert "60 words" in details
    headline, scores = client.predict("An invoice.", None, api_name="/classify")
    assert "Invoice" in headline
    assert scores["label"] == "Invoice"


def test_files_can_be_uploaded_and_downloaded(client: Client, pdf: Path) -> None:
    file = handle_file(str(pdf))
    assert page_count(client.predict([file, file], api_name="/merge")) == 6
    parts = client.predict(file, "2-3,1", api_name="/split")
    assert [page_count(part) for part in parts] == [2, 1]
    assert client.predict(file, api_name="/convert").endswith("converted.docx")


def test_slides_and_a_character_limit(client: Client, tmp_path: Path) -> None:
    path = tmp_path / "in.pptx"
    presentation = pptx.Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.placeholders[1].text = "word " * 60
    presentation.save(path)
    file = handle_file(str(path))
    text, details = client.predict("", file, "characters", 120, api_name="/summarize")
    assert text == "A summary."
    assert "10 of 120 characters" in details
    assert client.predict(file, api_name="/convert").endswith("converted.pdf")


def test_an_unusable_number_matters_only_when_it_is_chosen(client: Client) -> None:
    text = "word " * 60
    with pytest.raises(AppError, match="at least 100 characters"):
        client.predict(text, None, "characters", 50, api_name="/summarize")
    assert client.predict(text, None, "short", 50, api_name="/summarize")[0] == "A summary."


def test_smart_split_suggests_then_splits(client: Client, tmp_path: Path) -> None:
    path = tmp_path / "combined.pdf"
    with pymupdf.open() as document:
        for word in ("invoice", "invoice", "letter"):
            document.new_page().insert_text((72, 72), f"{word} " * 12)
        document.save(path)
    file = handle_file(str(path))
    table, ranges = client.predict(file, api_name="/suggest")
    assert [row[:2] for row in table["data"]] == [["1-2", "Invoice"], ["3", "Letter"]]
    assert ranges == "1-2,3"
    parts = client.predict(file, ranges, api_name="/smart_split")
    assert [page_count(part) for part in parts] == [2, 1]


def test_errors_are_friendly(client: Client, pdf: Path) -> None:
    with pytest.raises(AppError, match="3 words"):
        client.predict("only three words", None, "short", 500, api_name="/summarize")
    with pytest.raises(AppError, match="last page is 3"):
        client.predict(handle_file(str(pdf)), "9", api_name="/split")
    with pytest.raises(AppError, match="Something went wrong") as caught:
        client.predict("crash " * 60, None, "short", 500, api_name="/summarize")
    assert "secret" not in str(caught.value)


def test_server_files_cannot_be_read_by_path(client: Client) -> None:
    file = {"path": "/etc/passwd", "meta": {"_type": "gradio.FileData"}}
    with pytest.raises(AppError) as caught:
        client.predict("", file, api_name="/classify")
    assert "root:" not in str(caught.value)


def test_every_button_is_enabled_again_after_success_and_failure(client: Client) -> None:
    """Regression test for bug 5 in docs/debugging-log.md."""
    steps = client.config["dependencies"]
    actions = [step for step in steps if step["api_visibility"] == "undocumented"]
    assert len(actions) == 7
    for action in actions:
        following = [step for step in steps if step["trigger_after"] == action["id"]]
        assert sorted(step["trigger_only_on_failure"] for step in following) == [False, True]
