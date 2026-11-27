"""German (de) math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._math_base import (
    BaseMathNormalizer,
    FractionConfig,
    MathLocaleConfig,
)
from normify.normalizers.schemas import BaseSpan, IntegerSpan

_COMPOUND_UNITS: dict[str, int] = {
    "ein": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fünf": 5,
    "funf": 5,
    "sechs": 6,
    "sieben": 7,
    "acht": 8,
    "neun": 9,
}

_TENS_MAP: dict[str, int] = {
    "zwanzig": 20,
    "dreißig": 30,
    "dreissig": 30,
    "vierzig": 40,
    "fünfzig": 50,
    "funfzig": 50,
    "sechzig": 60,
    "siebzig": 70,
    "achtzig": 80,
    "neunzig": 90,
}

_SMALL_NUMBERS: dict[str, int] = {
    "null": 0,
    "eins": 1,
    "eine": 1,
    **_COMPOUND_UNITS,
    "zehn": 10,
    "elf": 11,
    "zwölf": 12,
    "zwolf": 12,
    "dreizehn": 13,
    "vierzehn": 14,
    "fünfzehn": 15,
    "funfzehn": 15,
    "sechzehn": 16,
    "siebzehn": 17,
    "achtzehn": 18,
    "neunzehn": 19,
    **_TENS_MAP,
}

# German reversed unit-before-ten compounds: einundzwanzig..neunundneunzig
for _unit_word, _unit_val in _COMPOUND_UNITS.items():
    for _ten_word, _ten_val in _TENS_MAP.items():
        _SMALL_NUMBERS[f"{_unit_word}und{_ten_word}"] = _ten_val + _unit_val
    _SMALL_NUMBERS[f"{_unit_word}hundert"] = _unit_val * 100
    _SMALL_NUMBERS[f"{_unit_word}tausend"] = _unit_val * 1000

_TENS = tuple(_TENS_MAP)
_TEENS_AND_TENS = (
    "zehn",
    "elf",
    "zwölf",
    "zwolf",
    "dreizehn",
    "vierzehn",
    "fünfzehn",
    "funfzehn",
    "sechzehn",
    "siebzehn",
    "achtzehn",
    "neunzehn",
    *_TENS,
)


def _de_connector_validator(prev_word: str, next_word: str) -> bool:
    """Allow German ``und`` in unit-before-ten and fused hundred/thousand phrases."""
    if prev_word in _COMPOUND_UNITS and next_word in _TENS_MAP:
        return True
    prev_val = _SMALL_NUMBERS.get(prev_word)
    next_val = _SMALL_NUMBERS.get(next_word)
    if prev_val is None or next_val is None:
        return False
    if prev_val >= 1000 and prev_val % 1000 == 0 and next_val < 1000:
        return True
    return prev_val >= 100 and prev_val % 100 == 0 and next_val < 100


_SMALL_ALT = "|".join(re.escape(k) for k in sorted(_SMALL_NUMBERS, key=len, reverse=True))
_DE_THOUSAND_COMPOUND_RE = re.compile(
    rf"\b(?P<prefix>{'|'.join(_COMPOUND_UNITS)})tausend(?:und)?(?P<tail>{_SMALL_ALT})\b",
    re.IGNORECASE,
)
_DE_CENTURY_COMPOUND_RE = re.compile(
    rf"\b(?P<century>elf|zwölf|zwolf|dreizehn|vierzehn|fünfzehn|funfzehn|"
    rf"sechzehn|siebzehn|achtzehn|neunzehn)hundert(?:und)?(?P<tail>{_SMALL_ALT})?\b",
    re.IGNORECASE,
)


CONFIG = MathLocaleConfig(
    locale="de-DE",
    small_numbers=_SMALL_NUMBERS,
    digit_words=(
        "null",
        "eins",
        "ein",
        "zwei",
        "drei",
        "vier",
        "fünf",
        "funf",
        "sechs",
        "sieben",
        "acht",
        "neun",
    ),
    tens=_TENS,
    teens_and_tens=_TEENS_AND_TENS,
    scales={"hundert": 100, "tausend": 1000, "million": 1_000_000, "millionen": 1_000_000},
    connectors=("und",),
    decimal_words=("komma", "punkt"),
    ratio_words=("von", "aus", "durch", "slash"),
    sign_words={"minus": "-", "plus": "+"},
    standalone_skip_words=("eins", "ein", "eine"),
    nonzero_digit_words=tuple(_COMPOUND_UNITS),
    zero_words=("null",),
    fraction=FractionConfig(
        one_words=("ein", "eine", "eins"),
        two_words=("zwei",),
        three_words=("drei",),
        half_words=("halb", "halbe"),
        quarter_words=("viertel",),
        quarters_words=("viertel",),
        connectors=("und",),
    ),
    connector_validator=_de_connector_validator,
    percent_words=("prozent",),
    exponent_words=("hoch",),
    squared_words=("zum quadrat",),
)


class GermanMathNormalizer(BaseMathNormalizer):
    """German math normalizer adding unspaced compound thousand/century years."""

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract German math spans including unspaced compound thousand/century years."""
        compound_spans: list[BaseSpan] = []
        occupied: list[tuple[int, int]] = []

        for m in _DE_THOUSAND_COMPOUND_RE.finditer(text):
            val = (
                _COMPOUND_UNITS[m.group("prefix").lower()] * 1000
                + _SMALL_NUMBERS[m.group("tail").lower()]
            )
            compound_spans.append(IntegerSpan(start=m.start(), end=m.end(), value=val))
            occupied.append((m.start(), m.end()))

        for m in _DE_CENTURY_COMPOUND_RE.finditer(text):
            if any(m.start() < stop and m.end() > begin for begin, stop in occupied):
                continue
            val = _SMALL_NUMBERS[m.group("century").lower()] * 100 + (
                _SMALL_NUMBERS[m.group("tail").lower()] if m.group("tail") else 0
            )
            compound_spans.append(IntegerSpan(start=m.start(), end=m.end(), value=val))
            occupied.append((m.start(), m.end()))

        base_spans = [
            sp
            for sp in super().extract_spans(text)
            if not any(sp.start < stop and sp.end > begin for begin, stop in occupied)
        ]
        merged = compound_spans + base_spans
        merged.sort(key=lambda sp: sp.start)
        return merged

    def normalize(self, text: str) -> str:
        """Normalize unspaced German compound years before delegating to ``BaseMathNormalizer``."""
        updated = _DE_THOUSAND_COMPOUND_RE.sub(
            lambda m: str(
                _COMPOUND_UNITS[m.group("prefix").lower()] * 1000
                + _SMALL_NUMBERS[m.group("tail").lower()]
            ),
            text,
        )
        updated = _DE_CENTURY_COMPOUND_RE.sub(
            lambda m: str(
                _SMALL_NUMBERS[m.group("century").lower()] * 100
                + (_SMALL_NUMBERS[m.group("tail").lower()] if m.group("tail") else 0)
            ),
            updated,
        )
        return super().normalize(updated)


_MATH = GermanMathNormalizer(CONFIG)
normalize = _MATH.normalize
normalizer = Normalizer("math", _MATH)
