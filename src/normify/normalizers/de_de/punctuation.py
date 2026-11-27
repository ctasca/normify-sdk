"""German (de) spoken punctuation normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._punctuation_base import (
    BasePunctuationNormalizer,
    PunctuationLocaleConfig,
)

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:auf\s+den|am|im)\s+punkt\b", re.IGNORECASE),
    re.compile(r"\bpunkt\s+(?:für\s+punkt)\b", re.IGNORECASE),
)

CONFIG = PunctuationLocaleConfig(
    locale="de-DE",
    attach_left={
        "komma": ",",
        "strichpunkt": ";",
        "semikolon": ";",
        "doppelpunkt": ":",
        "fragezeichen": "?",
        "ausrufezeichen": "!",
        "auslassungspunkte": "...",
        "punkt": ".",
        "klammer zu": ")",
        "anführungszeichen zu": '"',
    },
    attach_right={
        "klammer auf": "(",
        "anführungszeichen auf": '"',
    },
    newlines={
        "neuer absatz": "\n\n",
        "neue zeile": "\n",
    },
    context_guards=_CONTEXT_GUARDS,
)

_PUNCTUATION = BasePunctuationNormalizer(CONFIG)
normalizer = Normalizer("punctuation", _PUNCTUATION)
normalize = _PUNCTUATION.normalize
