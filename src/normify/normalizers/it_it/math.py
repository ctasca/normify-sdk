"""Italian (it) math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._math_base import (
    BaseMathNormalizer,
    FractionConfig,
    MathLocaleConfig,
)

_NON_NUMERIC_CONTEXTS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\bventi\s+(?:forti|deboli|moderati|gelidi|caldi|freddi|tesi|impetuosi|"
        r"sostenuti|costanti|variabili|marini|alpini|occidentali|orientali|"
        r"settentrionali|meridionali|alisei|spirano|soffiano)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:i|dei|dai|ai|nei|sui|forti|deboli|gelidi|caldi|freddi)\s+venti\b",
        re.IGNORECASE,
    ),
)

_UNITS: dict[str, int] = {
    "uno": 1,
    "due": 2,
    "tre": 3,
    "quattro": 4,
    "cinque": 5,
    "sei": 6,
    "sette": 7,
    "otto": 8,
    "nove": 9,
}

_TENS_MAP: dict[str, int] = {
    "venti": 20,
    "trenta": 30,
    "quaranta": 40,
    "cinquanta": 50,
    "sessanta": 60,
    "settanta": 70,
    "ottanta": 80,
    "novanta": 90,
}

_SMALL_NUMBERS: dict[str, int] = {
    "zero": 0,
    "un": 1,
    "una": 1,
    **_UNITS,
    "dieci": 10,
    "undici": 11,
    "dodici": 12,
    "tredici": 13,
    "quattordici": 14,
    "quindici": 15,
    "sedici": 16,
    "diciassette": 17,
    "diciotto": 18,
    "diciannove": 19,
    **_TENS_MAP,
}

# Fused Italian compounds: ventuno, ventidue, ..., novantanove
for _ten_word, _ten_val in _TENS_MAP.items():
    for _unit_word, _unit_val in _UNITS.items():
        _stem = _ten_word[:-1] if _unit_val in (1, 8) else _ten_word
        _SMALL_NUMBERS[f"{_stem}{_unit_word}"] = _ten_val + _unit_val
        if _unit_val == 1:
            _SMALL_NUMBERS[f"{_stem}un"] = _ten_val + 1

# Fused hundreds & thousands: duecento..novecento, duemila..novemila
for _unit_word, _unit_val in _UNITS.items():
    if _unit_val >= 2:
        _SMALL_NUMBERS[f"{_unit_word}cento"] = _unit_val * 100
        _SMALL_NUMBERS[f"{_unit_word}mila"] = _unit_val * 1000

_TENS = tuple(_TENS_MAP)
_TEENS_AND_TENS = (
    "dieci",
    "undici",
    "dodici",
    "tredici",
    "quattordici",
    "quindici",
    "sedici",
    "diciassette",
    "diciotto",
    "diciannove",
    *_TENS,
)


def _it_connector_validator(prev_word: str, next_word: str) -> bool:
    """Allow Italian ``e`` between fused hundreds/thousands (e.g., ``duemila e ventisette``)."""
    prev_val = _SMALL_NUMBERS.get(prev_word)
    next_val = _SMALL_NUMBERS.get(next_word)
    if prev_val is None or next_val is None:
        return False
    if prev_val >= 1000 and prev_val % 1000 == 0 and next_val < 1000:
        return True
    return prev_val >= 100 and prev_val % 100 == 0 and next_val < 100


CONFIG = MathLocaleConfig(
    locale="it-IT",
    small_numbers=_SMALL_NUMBERS,
    digit_words=("zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove"),
    tens=_TENS,
    teens_and_tens=_TEENS_AND_TENS,
    scales={"cento": 100, "mille": 1000, "mila": 1000, "milione": 1_000_000, "milioni": 1_000_000},
    connectors=("e",),
    connector_validator=_it_connector_validator,
    decimal_words=("virgola", "punto"),
    ratio_words=("su", "barra", "fratto"),
    sign_words={"meno": "-", "più": "+", "piu": "+"},
    standalone_skip_words=("uno", "un", "una"),
    nonzero_digit_words=tuple(_UNITS),
    zero_words=("zero",),
    fraction=FractionConfig(
        one_words=("un", "uno", "una"),
        two_words=("due",),
        three_words=("tre",),
        half_words=("mezzo", "mezza"),
        quarter_words=("quarto",),
        quarters_words=("quarti",),
        connectors=("e",),
    ),
    non_numeric_contexts=_NON_NUMERIC_CONTEXTS,
    fraction_block_prefix=re.compile(r"(?:^|\b)(?:alle|verso\s+le)\s+$", re.IGNORECASE),
    percent_words=("percento", "per cento"),
    exponent_words=("elevato alla", "elevato a", "alla"),
    squared_words=("al quadrato",),
    cubed_words=("al cubo",),
)

_MATH = BaseMathNormalizer(CONFIG)
normalize = _MATH.normalize
normalizer = Normalizer("math", _MATH)
