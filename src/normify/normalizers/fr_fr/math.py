"""French (fr) math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._math_base import (
    BaseMathNormalizer,
    FractionConfig,
    MathLocaleConfig,
)

_NON_NUMERIC_CONTEXTS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:tout|flambant|remis\s+à)\s+neuf\b|\bà\s+neuf\b(?!\s+heures?\b)",
        re.IGNORECASE,
    ),
)

_SMALL_NUMBERS: dict[str, int] = {
    "zéro": 0,
    "zero": 0,
    "un": 1,
    "une": 1,
    "deux": 2,
    "trois": 3,
    "quatre": 4,
    "cinq": 5,
    "six": 6,
    "sept": 7,
    "huit": 8,
    "neuf": 9,
    "dix": 10,
    "onze": 11,
    "douze": 12,
    "treize": 13,
    "quatorze": 14,
    "quinze": 15,
    "seize": 16,
    "vingt": 20,
    "vingts": 20,
    "trente": 30,
    "quarante": 40,
    "cinquante": 50,
    "soixante": 60,
}

_TENS = ("vingt", "vingts", "trente", "quarante", "cinquante", "soixante")
_TEENS_AND_TENS = ("dix", "onze", "douze", "treize", "quatorze", "quinze", "seize", *_TENS)
_FR_TEENS_10_TO_16 = frozenset({"dix", "onze", "douze", "treize", "quatorze", "quinze", "seize"})
_FR_DIX_UNITS = frozenset({"sept", "huit", "neuf"})


def _fr_adjacent_pair_validator(prev2: str | None, prev: str, word: str) -> bool:
    """Allow French vigesimal (quatre-vingt, soixante-dix) and dix-sept/huit/neuf joins."""
    if prev == "quatre" and word in ("vingt", "vingts"):
        return True
    if prev == "soixante" and word in _FR_TEENS_10_TO_16:
        return True
    if prev2 == "quatre" and prev in ("vingt", "vingts") and word in _FR_TEENS_10_TO_16:
        return True
    return prev == "dix" and word in _FR_DIX_UNITS


def _parse_french_tokens(parts: list[str], _adjacent: bool) -> int | None:
    """Handle French vigesimal forms like ``quatre-vingt-dix`` (80+10) and ``soixante-dix``."""
    if "quatre" not in parts:
        return None
    total = 0
    current = 0
    i = 0
    while i < len(parts):
        word = parts[i]
        if word == "quatre" and i + 1 < len(parts) and parts[i + 1] in ("vingt", "vingts"):
            current += 80
            i += 2
            continue
        if word in _SMALL_NUMBERS:
            current += _SMALL_NUMBERS[word]
        elif word in ("cent", "cents"):
            current = (current if current > 0 else 1) * 100
        elif word == "mille":
            total += (current if current > 0 else 1) * 1000
            current = 0
        elif word in ("million", "millions"):
            total += (current if current > 0 else 1) * 1_000_000
            current = 0
        else:
            return None
        i += 1
    return total + current


CONFIG = MathLocaleConfig(
    locale="fr-FR",
    small_numbers=_SMALL_NUMBERS,
    digit_words=(
        "zéro",
        "zero",
        "un",
        "une",
        "deux",
        "trois",
        "quatre",
        "cinq",
        "six",
        "sept",
        "huit",
        "neuf",
    ),
    tens=_TENS,
    teens_and_tens=_TEENS_AND_TENS,
    scales={"cent": 100, "cents": 100, "mille": 1000, "million": 1_000_000, "millions": 1_000_000},
    connectors=("et",),
    decimal_words=("virgule", "point"),
    ratio_words=("sur", "barre", "slash"),
    sign_words={"moins": "-", "plus": "+"},
    standalone_skip_words=("un", "une"),
    nonzero_digit_words=("un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf"),
    zero_words=("zéro", "zero"),
    fraction=FractionConfig(
        one_words=("un", "une"),
        two_words=("deux",),
        three_words=("trois",),
        half_words=("demi", "demie"),
        quarter_words=("quart",),
        quarters_words=("quarts",),
        connectors=("et",),
    ),
    parse_tokens_hook=_parse_french_tokens,
    connector_validator=lambda prev, nxt: prev in _TENS and nxt in ("un", "une", "onze"),
    adjacent_pair_validator=_fr_adjacent_pair_validator,
    non_numeric_contexts=_NON_NUMERIC_CONTEXTS,
    percent_words=("pourcent", "pour cent"),
    exponent_words=("à la puissance", "puissance", "exposant"),
    squared_words=("au carré",),
    cubed_words=("au cube",),
)

_MATH = BaseMathNormalizer(CONFIG)
normalize = _MATH.normalize
normalizer = Normalizer("math", _MATH)
