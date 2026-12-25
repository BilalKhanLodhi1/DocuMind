from pathlib import Path

import pytest

from documind import config
from documind.domain.errors import (
    EmptyInputError,
    InputTooLongError,
    ModelError,
    NoExtractableTextError,
    UnsupportedFileError,
)
from documind.services.classification import ClassificationService
from documind.services.document_reader import read_document
from tests.fakes import FakeClassifier, FakeTextExtractor

LABELS = ("invoice", "letter", "report")


def service(model: FakeClassifier, *pages: str) -> ClassificationService:
    return ClassificationService(model, FakeTextExtractor(*pages), LABELS)


def test_returns_the_best_label_with_sorted_scores() -> None:
    model = FakeClassifier({"letter": 0.2, "invoice": 0.7, "report": 0.1})
    result = service(model).classify("Total due: 90")
    assert (result.label, result.confidence) == ("invoice", 0.7)
    assert result.scores == (("invoice", 0.7), ("letter", 0.2), ("report", 0.1))


@pytest.mark.parametrize(("score", "expected"), [(0.5, True), (0.49, False)])
def test_confidence_threshold(score: float, expected: bool) -> None:
    other = (1 - score) / 2
    model = FakeClassifier({"invoice": score, "letter": other, "report": other})
    assert ClassificationService.is_confident(service(model).classify("text")) is expected


@pytest.mark.parametrize(
    "scores",
    [
        {"invoice": 1.5, "letter": 0.0, "report": 0.0},
        {"invoice": float("nan"), "letter": 0.0, "report": 0.0},
        {"invoice": 1.0},
        {"invoice": 0.5, "letter": 0.3, "report": 0.1, "poem": 0.1},
        {},
    ],
    ids=["above 1", "not a number", "missing labels", "unknown label", "nothing"],
)
def test_unusable_model_output_is_an_error(scores: dict[str, float]) -> None:
    with pytest.raises(ModelError):
        service(FakeClassifier(scores)).classify("text")


def test_model_failure_is_passed_on() -> None:
    with pytest.raises(ModelError):
        service(FakeClassifier(fails=True)).classify("text")


def test_blank_text_never_reaches_the_model() -> None:
    model = FakeClassifier()
    with pytest.raises(EmptyInputError):
        service(model).classify(" \n ")
    assert model.inputs == []


def test_very_long_text_is_cut_before_the_model() -> None:
    model = FakeClassifier()
    service(model).classify("invoice " * 100_000)
    assert len(model.inputs[0]) == config.MAX_TEXT_CHARACTERS


@pytest.mark.parametrize("labels", [(), ("invoice",), ("invoice", "invoice")])
def test_needs_two_different_labels(labels: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="two different labels"):
        ClassificationService(FakeClassifier(), FakeTextExtractor("x"), labels)


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    path = tmp_path / "in.pdf"
    path.write_bytes(b"%PDF-fake")
    return path


def test_classifies_a_file(pdf: Path) -> None:
    assert service(FakeClassifier(), "", "A letter to you").classify_file(pdf).label == "letter"


def test_a_scanned_document_is_explained(pdf: Path) -> None:
    with pytest.raises(NoExtractableTextError, match="Scanned"):
        read_document(FakeTextExtractor("", "  "), pdf)


def test_document_limits_are_checked(pdf: Path, tmp_path: Path) -> None:
    with pytest.raises(InputTooLongError):
        read_document(FakeTextExtractor(*["x"] * (config.MAX_PAGES + 1)), pdf)
    fake = tmp_path / "fake.pdf"
    fake.write_bytes(b"not a pdf")
    with pytest.raises(UnsupportedFileError):
        read_document(FakeTextExtractor("x"), fake)
