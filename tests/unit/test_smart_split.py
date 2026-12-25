import itertools
from pathlib import Path

import pytest

from documind.domain.errors import InputTooShortError, ModelError, UnsupportedFileError
from documind.domain.models import Document
from documind.services.classification import ClassificationService
from documind.services.smart_split import SmartSplitService
from tests.fakes import FakeClassifier, FakeTextExtractor

PAGES = {
    "i": "invoice " * 20,
    "l": "letter " * 20,
    "?": "nothing the model knows " * 5,
    "_": "",
    "s": "letter",
}


def service(model: FakeClassifier | None = None, *pages: str) -> SmartSplitService:
    extractor = FakeTextExtractor(*pages)
    labels = ("invoice", "letter", "report")
    types = ClassificationService(model or FakeClassifier(), extractor, labels)
    return SmartSplitService(types, extractor)


def suggest(pages: str) -> list[tuple[str, str, tuple[int, ...]]]:
    document = Document("in.pdf", tuple(PAGES[page] for page in pages))
    return [
        (str(item.page_range), item.label, item.unclear_pages)
        for item in service().suggest_for(document)
    ]


@pytest.mark.parametrize(
    ("pages", "expected"),
    [
        ("iii", [("1-3", "invoice", ())]),
        ("ili", [("1", "invoice", ()), ("2", "letter", ()), ("3", "invoice", ())]),
        ("_il", [("1-2", "invoice", (1,)), ("3", "letter", ())]),
        ("i_l", [("1-2", "invoice", (2,)), ("3", "letter", ())]),
        ("i?l?", [("1-2", "invoice", (2,)), ("3-4", "letter", (4,))]),
        ("is", [("1-2", "invoice", (2,))]),
        ("?_?", [("1-3", "unknown", (1, 2, 3))]),
    ],
    ids=[
        "all the same",
        "alternating",
        "blank first page",
        "blank page between",
        "unclear pages",
        "too few words",
        "no clear page",
    ],
)
def test_suggested_ranges(pages: str, expected: list[tuple[str, str, tuple[int, ...]]]) -> None:
    assert suggest(pages) == expected


def test_every_page_is_covered_once_for_every_combination() -> None:
    for length in (2, 3, 4):
        for pages in itertools.product("il?_", repeat=length):
            document = Document("in.pdf", tuple(PAGES[page] for page in pages))
            covered = [
                number
                for item in service().suggest_for(document)
                for number in range(item.page_range.start, item.page_range.end + 1)
            ]
            assert covered == list(range(1, length + 1)), pages


def test_confidence_ignores_unclear_pages() -> None:
    document = Document("in.pdf", (PAGES["i"], PAGES["_"], PAGES["i"]))
    (item,) = service().suggest_for(document)
    assert item.confidence == pytest.approx(0.9)


def test_nearly_blank_pages_never_reach_the_model() -> None:
    model = FakeClassifier()
    service(model).suggest_for(Document("in.pdf", (PAGES["i"], PAGES["_"], PAGES["s"])))
    assert len(model.inputs) == 1


def test_progress_is_reported_for_every_page() -> None:
    seen: list[tuple[int, int]] = []
    document = Document("in.pdf", (PAGES["i"], PAGES["_"], PAGES["l"]))
    service().suggest_for(document, lambda done, total: seen.append((done, total)))
    assert seen == [(1, 3), (2, 3), (3, 3)]


def test_one_page_cannot_be_split() -> None:
    with pytest.raises(InputTooShortError, match="only one page"):
        service().suggest_for(Document("in.pdf", ("invoice",)))


def test_model_failure_is_passed_on() -> None:
    with pytest.raises(ModelError):
        service(FakeClassifier(fails=True)).suggest_for(
            Document("in.pdf", (PAGES["i"], PAGES["l"]))
        )


def test_only_pdfs_are_accepted(tmp_path: Path) -> None:
    path = tmp_path / "in.pdf"
    path.write_bytes(b"%PDF-fake")
    smart = service(None, PAGES["i"], PAGES["l"])
    assert len(smart.suggest(path, lambda done, total: None)) == 2
    path.write_bytes(b"not a pdf")
    with pytest.raises(UnsupportedFileError, match="PDF file"):
        smart.suggest(path, lambda done, total: None)
