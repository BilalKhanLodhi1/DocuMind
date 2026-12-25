"""Scoring rules for the evaluation. Written before any result was seen."""

import re
from collections import Counter
from collections.abc import Sequence


def accuracy(pairs: Sequence[tuple[str, str]]) -> float:
    """Return the share of (expected, predicted) pairs that match."""
    return sum(expected == predicted for expected, predicted in pairs) / len(pairs)


def boundaries(lengths: Sequence[int]) -> set[int]:
    """Return the first page of every document except the first one."""
    starts, page = set(), 1
    for length in lengths[:-1]:
        page += length
        starts.add(page)
    return starts


def precision_recall(expected: set[int], found: set[int]) -> tuple[float, float]:
    """Return how many found boundaries are right, and how many real ones were found."""
    correct = len(expected & found)
    precision = correct / len(found) if found else float(not expected)
    recall = correct / len(expected) if expected else 1.0
    return precision, recall


def words_kept(before: str, after: str) -> float:
    """Return the share of words in ``before`` that are still in ``after``, in any order."""
    source = Counter(re.findall(r"\w+", before.lower()))
    result = Counter(re.findall(r"\w+", after.lower()))
    return sum((source & result).values()) / sum(source.values())
