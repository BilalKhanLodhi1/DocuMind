"""Choosing whole sentences that come close to a number of characters."""

import re
from collections.abc import Sequence

_POSSIBLE_END = re.compile(r"(?<=[.!?])\s+|(?<=[.!?][\"')\u201d\u2019])\s+")
# A full stop after these, or after a single letter as in "J. Smith", ends no sentence.
_ABBREVIATION = re.compile(
    r"(?:^|[\s(])(?:Mr|Mrs|Ms|Dr|Prof|St|Sr|Jr|vs|etc|No|Fig|Inc|Ltd|Co|e\.g|i\.e|[A-Za-z])\.$"
)
_STARTS_IN_LOWER_CASE = re.compile(r"[\"'(\u201c\u2018]*[a-z]")
# A selection this close to the limit is close enough to prefer the earlier sentences.
_CLOSE_ENOUGH = 0.95


def whole_sentences(text: str) -> list[str]:
    """Split text into sentences, keeping doubtful cases together.

    A wrong split could leave half a sentence in a summary, so when it is unclear
    whether a sentence has ended, the parts stay together.
    """
    sentences: list[str] = []
    for part in _POSSIBLE_END.split(text.strip()):
        if sentences and (_ABBREVIATION.search(sentences[-1]) or _STARTS_IN_LOWER_CASE.match(part)):
            sentences[-1] += f" {part}"
        elif part:
            sentences.append(part)
    return sentences


def fit_sentences(sentences: Sequence[str], limit: int) -> str:
    """Join the sentences that come close to ``limit`` characters.

    Requires: ``limit >= 1`` and at least one sentence that is not blank.
    Ensures: the result is not blank and has at most ``limit`` characters. Sentences keep
        their order and appear once. Selections within 5 percent of the limit count as
        equally close, and the one that keeps the earlier sentences wins. If not even one
        sentence fits, the first is shortened and ends with an ellipsis.
    """
    if limit < 1:
        raise ValueError("limit must be at least 1")
    unique = list(dict.fromkeys(sentence for sentence in sentences if sentence.strip()))
    if not unique:
        raise ValueError("at least one sentence is needed")

    # For each reachable length, the best selection as bits. The first sentence is the
    # highest bit, so a larger number means that earlier sentences are kept.
    best = {0: 0}
    for position, sentence in enumerate(unique):
        bit = 1 << (len(unique) - 1 - position)
        for length, chosen in list(best.items()):
            longer = length + len(sentence) + (1 if length else 0)
            if longer <= limit:
                best[longer] = max(best.get(longer, 0), chosen | bit)

    longest = max(best)
    if longest == 0:
        return _shorten(unique[0], limit)
    close = [chosen for length, chosen in best.items() if length >= limit * _CLOSE_ENOUGH]
    chosen = max(close) if close else best[longest]
    return " ".join(
        sentence
        for position, sentence in enumerate(unique)
        if chosen >> (len(unique) - 1 - position) & 1
    )


def _shorten(sentence: str, limit: int) -> str:
    start = sentence[: limit - 1]
    # Drop a word that was cut in two, unless it is the only one.
    if " " in start and sentence[limit - 1] != " ":
        start = start[: start.rindex(" ")]
    return start.rstrip(" ,;:") + "\u2026"
