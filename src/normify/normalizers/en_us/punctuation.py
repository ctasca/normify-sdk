"""English (en) spoken punctuation normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._punctuation_base import (
    BasePunctuationNormalizer,
    PunctuationLocaleConfig,
)

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:time|short|long|grace|trial|waiting|probation|billing|notice|pay)\s+period\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bperiod\s+(?:of|for)\b", re.IGNORECASE),
    re.compile(r"\bcolon\s+(?:cancer|screening|surgery|polyp)\b", re.IGNORECASE),
)

CONFIG = PunctuationLocaleConfig(
    locale="en-US",
    attach_left={
        "comma": ",",
        "period": ".",
        "full stop": ".",
        "question mark": "?",
        "exclamation mark": "!",
        "exclamation point": "!",
        "semicolon": ";",
        "colon": ":",
        "ellipsis": "...",
        "dot dot dot": "...",
        "close parenthesis": ")",
        "end parenthesis": ")",
        "close quote": '"',
        "end quote": '"',
    },
    attach_right={
        "open parenthesis": "(",
        "open quote": '"',
    },
    newlines={
        "new paragraph": "\n\n",
        "new line": "\n",
        "newline": "\n",
    },
    context_guards=_CONTEXT_GUARDS,
)

_PUNCTUATION = BasePunctuationNormalizer(CONFIG)
normalizer = Normalizer("punctuation", _PUNCTUATION)
normalize = _PUNCTUATION.normalize
