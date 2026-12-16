"""Checks that every number in a claim really appears in its sources.

Wrong numbers are the most damaging hallucination in policy documents (30 days instead of 14),
and they can be caught with plain code, without trusting another model.
"""

import re
from decimal import Decimal

_NUMBER = re.compile(r"\d+(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
_WORD = re.compile(r"[a-z]+(?:-[a-z]+)?")

_UNITS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen"
).split()
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_WORD_VALUES = {
    **{word: value for value, word in enumerate(_UNITS)},
    **_TENS,
    **{f"{tens}-{_UNITS[unit]}": value + unit for tens, value in _TENS.items() for unit in range(1, 10)},
}


def unsupported_numbers(claim: str, supporting_texts: list[str]) -> set[str]:
    """Numbers written as digits in the claim that none of the supporting texts contain."""
    allowed: set[Decimal] = set()
    for text in supporting_texts:
        allowed |= {_to_decimal(match) for match in _NUMBER.findall(text)}
        # The source may say "fourteen days" while the claim says "14 days".
        allowed |= {Decimal(_WORD_VALUES[word]) for word in _WORD.findall(text.lower()) if word in _WORD_VALUES}
    return {match for match in _NUMBER.findall(claim) if _to_decimal(match) not in allowed}


def _to_decimal(text: str) -> Decimal:
    return Decimal(text.replace(",", ""))
