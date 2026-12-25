"""Runs the AI use cases with the real models."""

import pytest

pytest.importorskip("transformers")

from documind import config
from documind.adapters.hf_models import HuggingFaceClassifier, HuggingFaceSummarizer
from documind.adapters.language_detector import LangdetectDetector
from documind.domain.errors import ModelError
from documind.domain.models import CharacterLimit, Document, SummaryLength
from documind.services.classification import ClassificationService
from documind.services.smart_split import SmartSplitService
from documind.services.summarization import SummarizationService
from tests.fakes import FakeTextExtractor

pytestmark = [pytest.mark.integration, pytest.mark.models]

TREES = """Urban trees do more than decorate streets. A three-year study of 12 cities found that
streets with mature trees were on average 2.8 degrees cooler in summer than streets without them.
Shade lowered the use of air conditioning, and residents reported walking more often. Large trees
held back up to 40 percent of the rain that fell on them during light storms, which reduced
flooding in older districts with small drains. Poorer neighbourhoods had half as many trees as
wealthy ones, and newly planted trees there were less likely to survive because watering was not
funded after the first year. The authors recommend paying for five years of care for every new
tree, and planting first in the hottest districts."""


@pytest.fixture(scope="module")
def summarizer() -> HuggingFaceSummarizer:
    return HuggingFaceSummarizer()


@pytest.fixture(scope="module")
def classifier() -> HuggingFaceClassifier:
    return HuggingFaceClassifier()


@pytest.fixture(scope="module")
def summaries(summarizer: HuggingFaceSummarizer) -> SummarizationService:
    return SummarizationService(summarizer, LangdetectDetector(), FakeTextExtractor("unused"))


@pytest.fixture(scope="module")
def types(classifier: HuggingFaceClassifier) -> ClassificationService:
    return ClassificationService(classifier, FakeTextExtractor("unused"))


def test_summary_is_shorter_and_grows_with_the_choice(summaries: SummarizationService) -> None:
    words = []
    for length in SummaryLength:
        result = summaries.summarize(TREES, length)
        print(f"\n{length.value}: {result.summary_words} words: {result.text}")
        assert "trees" in result.text.lower()
        assert result.text.endswith((".", "!", "?"))
        words.append(result.summary_words)
    assert words[0] < words[1] < words[2] < len(TREES.split())


@pytest.mark.parametrize(
    # With room for only one or two sentences, there may be none that fills the rest.
    ("limit", "expected"),
    [(150, 50), (300, 210), (500, 400)],
)
def test_summary_comes_close_to_a_character_limit(
    summaries: SummarizationService, limit: int, expected: int
) -> None:
    result = summaries.summarize(TREES, CharacterLimit(limit))
    print(f"\n{len(result.text)} of {limit}: {result.text}")
    assert expected <= len(result.text) <= limit
    assert result.text.endswith((".", "!", "?"))
    assert result.unsupported_numbers == ()


def test_long_text_uses_several_chunks(summaries: SummarizationService) -> None:
    result = summaries.summarize("\n\n".join([TREES] * 9), SummaryLength.SHORT)
    assert result.chunks == 2
    assert result.summary_words < 60


def test_summarizer_failure_becomes_a_model_error(summarizer: HuggingFaceSummarizer) -> None:
    with pytest.raises(ModelError):
        summarizer.summarize("Some text.", min_tokens=5, max_tokens=-1)


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("INVOICE 88. Bill to: Northwind. 3 desks at $120. Total due $396 in 30 days.", "invoice"),
        (
            "Jane Doe. Software Engineer. Experience: Acme Ltd, 2019-2024. Education: BSc "
            "Computer Science. Skills: Python, SQL, Docker.",
            "resume",
        ),
        (
            "Dear Mr Khan, Thank you for your visit last week. I hope to see you again in "
            "spring. Yours sincerely, Anna Berg",
            "letter",
        ),
    ],
    ids=["invoice", "resume", "letter"],
)
def test_recognises_clear_documents(types: ClassificationService, text: str, label: str) -> None:
    result = types.classify(text)
    assert result.label == label
    assert types.is_confident(result)


def test_smart_split_finds_clear_boundaries(types: ClassificationService) -> None:
    invoice = "INVOICE 88. Bill to: Northwind. 3 desks at $120. Total due $396 within 30 days."
    letter = (
        "Dear Mr Khan, Thank you for your visit last week. I hope to see you again in spring. "
        "Yours sincerely, Anna Berg"
    )
    document = Document("in.pdf", (invoice, "", letter))
    suggestions = SmartSplitService(types, FakeTextExtractor("unused")).suggest_for(document)
    assert [(str(item.page_range), item.label) for item in suggestions] == [
        ("1-2", "invoice"),
        ("3", "letter"),
    ]


def test_meaningless_text_is_not_confident(types: ClassificationService) -> None:
    assert not types.is_confident(types.classify("7"))


def test_only_the_start_of_a_text_is_read(classifier: HuggingFaceClassifier) -> None:
    start = classifier._start_of("word " * 5000)
    assert len(start.split()) == config.CLASSIFIER_TOKENS
