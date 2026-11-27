"""Spanish (es) spoken acronyms, codes & serials normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._identifiers_base import (
    BaseIdentifiersNormalizer,
    IdentifiersLocaleConfig,
)

CONFIG = IdentifiersLocaleConfig(
    locale="es-ES",
    digit_words={
        "cero": "0",
        "uno": "1",
        "dos": "2",
        "tres": "3",
        "cuatro": "4",
        "cinco": "5",
        "seis": "6",
        "siete": "7",
        "ocho": "8",
        "nueve": "9",
    },
    dash_words=("guion", "dash"),
    non_identifier_contexts=(re.compile(r"\bversión\s+alfa\b", re.IGNORECASE),),
)

_IDENTIFIERS = BaseIdentifiersNormalizer(CONFIG)
normalizer = Normalizer("identifiers", _IDENTIFIERS)
normalize = _IDENTIFIERS.normalize
