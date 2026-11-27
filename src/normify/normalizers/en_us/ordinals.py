"""English (en) spoken ordinals normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._ordinals_base import BaseOrdinalsNormalizer, OrdinalsLocaleConfig

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:a|one|per|every|wait\s+a|just\s+a|split)\s+second\b", re.IGNORECASE),
    re.compile(r"\bsecond\s+(?:opinion|hand|nature|thoughts|guess)\b", re.IGNORECASE),
)

_UNITS: dict[str, int] = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
}

_EXACT: dict[str, int] = {
    **_UNITS,
    "tenth": 10,
    "eleventh": 11,
    "twelfth": 12,
    "thirteenth": 13,
    "fourteenth": 14,
    "fifteenth": 15,
    "sixteenth": 16,
    "seventeenth": 17,
    "eighteenth": 18,
    "nineteenth": 19,
    "twentieth": 20,
    "thirtieth": 30,
    "fortieth": 40,
    "fiftieth": 50,
    "sixtieth": 60,
    "seventieth": 70,
    "eightieth": 80,
    "ninetieth": 90,
    "one hundredth": 100,
    "hundredth": 100,
}

_TENS: dict[str, int] = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}

CONFIG = OrdinalsLocaleConfig(
    locale="en-US",
    exact_ordinals=_EXACT,
    compound_tens=_TENS,
    compound_units=_UNITS,
    use_english_suffix=True,
    context_guards=_CONTEXT_GUARDS,
)

_ORDINALS = BaseOrdinalsNormalizer(CONFIG)
normalizer = Normalizer("ordinals", _ORDINALS)
normalize = _ORDINALS.normalize
