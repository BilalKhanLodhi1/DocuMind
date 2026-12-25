"""Splitting long text into pieces that fit a model's input limit."""

import re
from collections.abc import Callable, Sequence

TokenCounter = Callable[[str], int]

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n\s*\n")


def split_sentences(text: str) -> list[str]:
    """Split text after sentence punctuation or at a blank line.

    This is deliberately simple. It also splits after abbreviations such as "Dr.",
    which only affects where a chunk may end and never loses text.
    """
    return [" ".join(part.split()) for part in _SENTENCE_END.split(text) if part.strip()]


def chunk_text(text: str, max_tokens: int, count_tokens: TokenCounter) -> list[str]:
    """Pack whole sentences into chunks of at most ``max_tokens`` tokens.

    Requires: ``max_tokens >= 1``, and longer text never has fewer tokens.
    Ensures: every chunk fits the limit; no text is lost or reordered, apart from
        whitespace; blank text gives no chunks. A sentence that is too long is broken
        between words, and a word that is too long between characters.
    Raises: ``ValueError`` if even a single character is over the limit.
    """
    if max_tokens < 1:
        raise ValueError("max_tokens must be at least 1")

    def fits(candidate: str) -> bool:
        return count_tokens(candidate) <= max_tokens

    chunks: list[str] = []
    current = ""
    for sentence in split_sentences(text):
        for piece in _break_up(sentence, fits):
            joined = f"{current} {piece}" if current else piece
            if fits(joined):
                current = joined
            else:
                chunks.append(current)
                current = piece
    if current:
        chunks.append(current)
    return chunks


def _break_up(sentence: str, fits: Callable[[str], bool]) -> list[str]:
    """Return the sentence whole if it fits, otherwise in pieces that do."""
    if fits(sentence):
        return [sentence]
    words = sentence.split(" ")
    pieces: list[str] = []
    while words:
        taken = _largest_prefix(words, " ", fits)
        if taken:
            pieces.append(" ".join(words[:taken]))
            words = words[taken:]
            continue
        # The first word alone is too long, so take as many characters as fit.
        taken = _largest_prefix(words[0], "", fits)
        if not taken:
            raise ValueError("max_tokens is too small for a single character")
        pieces.append(words[0][:taken])
        words[0] = words[0][taken:]
    return pieces


def _largest_prefix(items: Sequence[str], separator: str, fits: Callable[[str], bool]) -> int:
    """Binary search for how many leading items fit when joined."""
    low, high = 0, len(items)
    while low < high:
        middle = (low + high + 1) // 2
        if fits(separator.join(items[:middle])):
            low = middle
        else:
            high = middle - 1
    return low
