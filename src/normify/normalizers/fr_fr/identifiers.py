"""French (fr) spoken acronyms, codes & serials normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._identifiers_base import (
    BaseIdentifiersNormalizer,
    IdentifiersLocaleConfig,
)

CONFIG = IdentifiersLocaleConfig(
    locale="fr-FR",
    digit_words={
        "zéro": "0",
        "zero": "0",
        "un": "1",
        "deux": "2",
        "trois": "3",
        "quatre": "4",
        "cinq": "5",
        "six": "6",
        "sept": "7",
        "huit": "8",
        "neuf": "9",
    },
    dash_words=("tiret", "dash"),
    non_identifier_contexts=(re.compile(r"\bversion\s+alpha\b", re.IGNORECASE),),
)

_IDENTIFIERS = BaseIdentifiersNormalizer(CONFIG)
normalizer = Normalizer("identifiers", _IDENTIFIERS)
normalize = _IDENTIFIERS.normalize
