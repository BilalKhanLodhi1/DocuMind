"""Limits, labels and model versions, kept in one place."""

from typing import Final

MIN_SUMMARY_WORDS: Final = 50
MAX_TEXT_CHARACTERS: Final = 50_000
SUPPORTED_LANGUAGE: Final = "en"

# The summarizer reads at most 1024 tokens. This leaves room for special tokens.
SUMMARY_CHUNK_TOKENS: Final = 900
MAX_REDUCTION_ROUNDS: Final = 3
# Limits for a summary length chosen in characters. It must also be clearly shorter than
# the text, or the result would be a copy and not a summary.
MIN_SUMMARY_CHARACTERS: Final = 100
MAX_SUMMARY_CHARACTERS: Final = 5_000
MAX_SUMMARY_PERCENT: Final = 80
CLASSIFIER_TOKENS: Final = 400
# Below this, a label is shown as uncertain. To be tuned with the evaluation.
MIN_CONFIDENCE: Final = 0.50
# Smart Split does not classify pages with fewer words, such as blank pages.
MIN_PAGE_WORDS: Final = 10

MAX_FILE_BYTES: Final = 20 * 1024 * 1024
MAX_UNCOMPRESSED_OFFICE_BYTES: Final = 200 * 1024 * 1024
MAX_PAGES: Final = 100
MIN_MERGE_FILES: Final = 2
MAX_MERGE_FILES: Final = 10

DOCUMENT_LABELS: Final = (
    "assignment",
    "research paper",
    "report",
    "resume",
    "invoice",
    "legal",
    "letter",
)

# Revisions are pinned so that every machine runs exactly the same weights.
SUMMARIZER_MODEL: Final = "sshleifer/distilbart-cnn-12-6"
SUMMARIZER_REVISION: Final = "a4f8f3ea906ed274767e9906dbaede7531d660ff"
CLASSIFIER_MODEL: Final = "MoritzLaurer/deberta-v3-base-zeroshot-v2.0"
CLASSIFIER_REVISION: Final = "8e7e5af5983a0ddb1a5b45a38b129ab69e2258e8"
