"""Spanish (es) spoken punctuation normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._punctuation_base import (
    BasePunctuationNormalizer,
    PunctuationLocaleConfig,
)

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:a|en\s+este|al)\s+punto\b", re.IGNORECASE),
    re.compile(r"\bpunto\s+(?:de\s+vista|de\s+partida)\b", re.IGNORECASE),
)

CONFIG = PunctuationLocaleConfig(
    locale="es-ES",
    attach_left={
        "coma": ",",
        "punto y coma": ";",
        "dos puntos": ":",
        "signo de interrogación": "?",
        "interrogación": "?",
        "signo de exclamación": "!",
        "exclamación": "!",
        "puntos suspensivos": "...",
        "punto final": ".",
        "punto": ".",
        "cerrar paréntesis": ")",
        "cierra paréntesis": ")",
        "cerrar comillas": '"',
        "cierra comillas": '"',
    },
    attach_right={
        "abrir paréntesis": "(",
        "abre paréntesis": "(",
        "abrir comillas": '"',
        "abre comillas": '"',
    },
    newlines={
        "nuevo párrafo": "\n\n",
        "nueva línea": "\n",
        "salto de línea": "\n",
    },
    context_guards=_CONTEXT_GUARDS,
)

_PUNCTUATION = BasePunctuationNormalizer(CONFIG)
normalizer = Normalizer("punctuation", _PUNCTUATION)
normalize = _PUNCTUATION.normalize
