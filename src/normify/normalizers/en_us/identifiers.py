"""English (en) spoken acronyms, codes & serials normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._identifiers_base import (
    BaseIdentifiersNormalizer,
    IdentifiersLocaleConfig,
)

CONFIG = IdentifiersLocaleConfig(
    locale="en-US",
    digit_words={
        "zero": "0",
        "oh": "0",
        "one": "1",
        "two": "2",
        "three": "3",
        "four": "4",
        "five": "5",
        "six": "6",
        "seven": "7",
        "eight": "8",
        "nine": "9",
    },
    dash_words=("dash", "hyphen"),
    non_identifier_contexts=(
        re.compile(r"\balpha\s+(?:version|release|build|test)\b", re.IGNORECASE),
        re.compile(r"\bdelta\s+airlines\b", re.IGNORECASE),
        re.compile(r"\bhotel\s+(?:room|lobby|booking)\b", re.IGNORECASE),
        re.compile(r"\bnovember\s+\d+\b", re.IGNORECASE),
    ),
)

_IDENTIFIERS = BaseIdentifiersNormalizer(CONFIG)
normalizer = Normalizer("identifiers", _IDENTIFIERS)
normalize = _IDENTIFIERS.normalize
