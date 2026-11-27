"""French (fr) spoken punctuation normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._punctuation_base import (
    BasePunctuationNormalizer,
    PunctuationLocaleConfig,
)

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:au|à\s+ce|sur\s+le)\s+point\b", re.IGNORECASE),
    re.compile(r"\bpoint\s+(?:de\s+vue|de\s+départ|d'arrivée)\b", re.IGNORECASE),
)

CONFIG = PunctuationLocaleConfig(
    locale="fr-FR",
    attach_left={
        "virgule": ",",
        "point-virgule": ";",
        "point virgule": ";",
        "deux-points": ":",
        "deux points": ":",
        "point d'interrogation": "?",
        "point d'exclamation": "!",
        "points de suspension": "...",
        "point final": ".",
        "point": ".",
        "fermez la parenthèse": ")",
        "fermer la parenthèse": ")",
        "fermez les guillemets": '"',
        "fermer les guillemets": '"',
    },
    attach_right={
        "ouvrez la parenthèse": "(",
        "ouvrir la parenthèse": "(",
        "ouvrez les guillemets": '"',
        "ouvrir les guillemets": '"',
    },
    newlines={
        "nouveau paragraphe": "\n\n",
        "à la ligne": "\n",
        "nouvelle ligne": "\n",
    },
    context_guards=_CONTEXT_GUARDS,
)

_PUNCTUATION = BasePunctuationNormalizer(CONFIG)
normalizer = Normalizer("punctuation", _PUNCTUATION)
normalize = _PUNCTUATION.normalize
