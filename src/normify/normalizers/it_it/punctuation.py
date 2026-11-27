"""Italian (it) spoken punctuation normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._punctuation_base import (
    BasePunctuationNormalizer,
    PunctuationLocaleConfig,
)

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:a\s+questo|in|al|sul)\s+punto\b", re.IGNORECASE),
    re.compile(
        r"\bpunto\s+(?:di\s+vista|di\s+riferimento|di\s+partenza|di\s+arrivo)\b", re.IGNORECASE
    ),
)

CONFIG = PunctuationLocaleConfig(
    locale="it-IT",
    attach_left={
        "virgola": ",",
        "punto e virgola": ";",
        "due punti": ":",
        "punto interrogativo": "?",
        "punto esclamativo": "!",
        "punti di sospensione": "...",
        "puntini di sospensione": "...",
        "punto": ".",
        "chiusa parentesi": ")",
        "chiudi parentesi": ")",
        "chiuse virgolette": '"',
        "chiudi virgolette": '"',
    },
    attach_right={
        "aperta parentesi": "(",
        "apri parentesi": "(",
        "aperte virgolette": '"',
        "apri virgolette": '"',
    },
    newlines={
        "nuovo paragrafo": "\n\n",
        "a capo": "\n",
        "nuova riga": "\n",
    },
    context_guards=_CONTEXT_GUARDS,
)

_PUNCTUATION = BasePunctuationNormalizer(CONFIG)
normalizer = Normalizer("punctuation", _PUNCTUATION)
normalize = _PUNCTUATION.normalize
