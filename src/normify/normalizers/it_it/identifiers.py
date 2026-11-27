"""Italian (it) spoken acronyms, codes & serials normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._identifiers_base import (
    BaseIdentifiersNormalizer,
    IdentifiersLocaleConfig,
)

CONFIG = IdentifiersLocaleConfig(
    locale="it-IT",
    digit_words={
        "zero": "0",
        "uno": "1",
        "due": "2",
        "tre": "3",
        "quattro": "4",
        "cinque": "5",
        "sei": "6",
        "sette": "7",
        "otto": "8",
        "nove": "9",
    },
    dash_words=("trattino", "dash"),
    non_identifier_contexts=(
        re.compile(r"\bversione\s+alfa\b", re.IGNORECASE),
        re.compile(r"\bhotel\s+(?:roma|milano|centrale)\b", re.IGNORECASE),
    ),
)

_IDENTIFIERS = BaseIdentifiersNormalizer(CONFIG)
normalizer = Normalizer("identifiers", _IDENTIFIERS)
normalize = _IDENTIFIERS.normalize
