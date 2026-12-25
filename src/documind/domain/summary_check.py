"""Finding numbers in a summary that the source does not contain."""

import re
from decimal import Decimal

# Either digits with thousands separators (1,234.5) or plain digits (1234.5).
_NUMBER = re.compile(r"[0-9]{1,3}(?:,[0-9]{3})+(?![0-9])(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?")


def find_unsupported_numbers(source: str, summary: str) -> tuple[str, ...]:
    """List numbers in the summary that never appear in the source.

    Ensures: each number appears once, as written, in the order of the summary.
        Formatting is ignored, so ``1,000`` matches ``1000`` and ``2.50`` matches ``2.5``.

    Known limits: numbers written as words are not compared, so "14" is reported when
    the source says "fourteen". A number that is present but used wrongly is not found.
    """
    known = {_value(number) for number in _NUMBER.findall(source)}
    unsupported: list[str] = []
    for number in _NUMBER.findall(summary):
        value = _value(number)
        if value not in known:
            known.add(value)  # report each value only once
            unsupported.append(number)
    return tuple(unsupported)


def _value(number: str) -> Decimal:
    return Decimal(number.replace(",", ""))
