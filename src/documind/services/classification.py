"""Use case: recognise the type of a document."""

from pathlib import Path

from documind import config
from documind.domain.errors import EmptyInputError, ModelError
from documind.domain.models import Classification
from documind.ports import ClassifierModel, TextExtractor
from documind.services.document_reader import read_document


class ClassificationService:
    """Chooses the most likely document type from a fixed list of labels."""

    def __init__(
        self,
        model: ClassifierModel,
        extractor: TextExtractor,
        labels: tuple[str, ...] = config.DOCUMENT_LABELS,
    ) -> None:
        if len(set(labels)) != len(labels) or len(labels) < 2:
            raise ValueError("at least two different labels are needed")
        self._model = model
        self._extractor = extractor
        self._labels = labels

    def classify_file(self, path: Path) -> Classification:
        """Classify a PDF or DOCX by the text at its start."""
        return self.classify(read_document(self._extractor, path).text)

    def classify(self, text: str) -> Classification:
        """Classify text. Only its start is read, so there is no upper length limit.

        Requires: text that is not blank.
        Ensures: the label is one of the configured labels, and every label has a score,
            sorted from high to low.
        Raises: ``EmptyInputError`` or ``ModelError``.
        """
        text = text.strip()
        if not text:
            raise EmptyInputError("Enter some text first.")
        scores = self._model.classify(text[: config.MAX_TEXT_CHARACTERS], self._labels)
        if set(scores) != set(self._labels):
            raise ModelError("The classification model returned unexpected labels.")
        ranked = tuple(sorted(scores.items(), key=lambda item: item[1], reverse=True))
        label, confidence = ranked[0]
        try:
            return Classification(label, confidence, ranked)
        except ValueError as error:
            raise ModelError("The classification model returned invalid scores.") from error

    @staticmethod
    def is_confident(result: Classification) -> bool:
        """Return whether the label is sure enough to show without a warning."""
        return result.confidence >= config.MIN_CONFIDENCE
