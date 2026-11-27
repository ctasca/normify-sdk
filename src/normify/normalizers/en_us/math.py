"""English (en) math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._math_base import (
    BaseMathNormalizer,
    FractionConfig,
    MathLocaleConfig,
)

_SMALL_NUMBERS: dict[str, int] = {
    "zero": 0,
    "oh": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}

_DIGIT_HUNDREDS: dict[str, int] = {
    "one": 100,
    "two": 200,
    "three": 300,
    "four": 400,
    "five": 500,
    "six": 600,
    "seven": 700,
    "eight": 800,
    "nine": 900,
}

_TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_NONZERO_DIGITS = frozenset(
    {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine"}
)
_CENTURY_PREFIXES = ("nineteen", "twenty")


def _en_parse_tokens_hook(parts: list[str], adjacent: bool) -> int | None:
    """Parse spoken 4-digit English years (e.g., ``twenty twenty-seven``, ``twenty oh-seven``)."""
    if not adjacent or len(parts) != 3 or parts[0] not in _CENTURY_PREFIXES:
        return None
    century = _SMALL_NUMBERS[parts[0]] * 100
    if parts[1] in _TENS and parts[2] in _NONZERO_DIGITS:
        return century + _SMALL_NUMBERS[parts[1]] + _SMALL_NUMBERS[parts[2]]
    if parts[1] in ("oh", "zero") and parts[2] in _NONZERO_DIGITS:
        return century + _SMALL_NUMBERS[parts[2]]
    return None


_TEENS_AND_TENS = (
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    *_TENS,
)

CONFIG = MathLocaleConfig(
    locale="en-US",
    small_numbers=_SMALL_NUMBERS,
    digit_words=(
        "zero",
        "oh",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
    ),
    tens=_TENS,
    teens_and_tens=_TEENS_AND_TENS,
    scales={"hundred": 100, "thousand": 1000, "million": 1_000_000},
    connectors=("and",),
    decimal_words=("point",),
    ratio_words=("out of", "slash", "over"),
    sign_words={"minus": "-", "plus": "+"},
    standalone_skip_words=("one", "oh"),
    century_year_prefixes=_CENTURY_PREFIXES,
    parse_tokens_hook=_en_parse_tokens_hook,
    digit_hundreds=_DIGIT_HUNDREDS,
    digit_hundreds_block_suffix=re.compile(
        r"^\s*(?:a\.?m\.?|p\.?m\.?|in\s+the\s+(?:morning|afternoon|evening)|at\s+night)(?!\w)",
        re.IGNORECASE,
    ),
    nonzero_digit_words=("one", "two", "three", "four", "five", "six", "seven", "eight", "nine"),
    zero_words=("oh", "zero"),
    fraction=FractionConfig(
        one_words=("a", "one"),
        two_words=("two",),
        three_words=("three",),
        half_words=("half",),
        quarter_words=("quarter",),
        quarters_words=("quarters",),
        connectors=("and",),
        clock_follow_words=("past", "to"),
    ),
    percent_words=("percent", "per cent"),
    exponent_words=("to the power of", "raised to", "to the"),
    squared_words=("squared",),
    cubed_words=("cubed",),
)

_MATH = BaseMathNormalizer(CONFIG)
normalize = _MATH.normalize
normalizer = Normalizer("math", _MATH)
