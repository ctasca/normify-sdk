"""German (de) STT acoustic repair normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._acoustic_base import AcousticLocaleConfig, BaseAcousticNormalizer
from normify.normalizers.de_de.math import CONFIG as _MATH_CONFIG

_NUMBER_WORDS = frozenset(_MATH_CONFIG.small_numbers) | frozenset(_MATH_CONFIG.scales)
_DE_OP_PREFIX = r"\b(minus|plus|komma|punkt|von|aus|durch)"

CONFIG = AcousticLocaleConfig(
    locale="de-DE",
    fillers=(
        "äh",
        "ähm",
        "öhm",
        "hm",
        "hmm",
        "mmh",
        "mm",
        "mhm",
        "uh",
        "um",
        "nanu",
        "oh",
        "tja",
        "na",
        "naja",
        "öha",
        "oho",
        "oha",
        "pff",
        "ups",
        "huch",
        "aha",
    ),
    hedges=(
        "sozusagen",
        "vielleicht",
        "irgendwie",
        "quasi",
        "halt",
        "eben",
        "eigentlich",
        "grundsätzlich",
        "im Grunde",
        "gewissermaßen",
        "wahrscheinlich",
        "vermutlich",
        "möglicherweise",
        "ehrlich gesagt",
        "offen gesagt",
        "praktisch",
        "theoretisch",
        "buchstäblich",
        "ungefähr",
        "etwa",
        "rund",
        "ziemlich",
    ),
    correction_markers=(
        "nein warte",
        "warte nein",
        "ich meine",
        "also nein",
        "nein halt",
        "halt nein",
        "entschuldigung",
        "sorry",
        "verzeihung",
        "vielmehr",
        "oder vielmehr",
        "ich meinte",
        "korrektur",
        "berichtigung",
        "nein falsch",
        "falsch",
        "besser gesagt",
        "genauer gesagt",
        "anders gesagt",
        "warte mal",
        "moment nein",
        "nein moment",
    ),
    homophone_rules=(
        (re.compile(r"\bzwo\b", re.IGNORECASE), "zwei"),
        (re.compile(r"\bfunf\b", re.IGNORECASE), "fünf"),
        (re.compile(r"\bzwolf\b", re.IGNORECASE), "zwölf"),
        (re.compile(r"\bfunfzehn\b", re.IGNORECASE), "fünfzehn"),
        (re.compile(r"\bfunfzig\b", re.IGNORECASE), "fünfzig"),
        (re.compile(r"\bdreissig\b", re.IGNORECASE), "dreißig"),
        (re.compile(rf"{_DE_OP_PREFIX}\s+einz\b", re.IGNORECASE), r"\1 eins"),
        (
            re.compile(
                r"\b(ein|zwei|drei|vier|fünf|sechs|sieben|acht|neun)\s+und\s+"
                r"(zwanzig|dreißig|vierzig|fünfzig|sechzig|siebzig|achtzig|neunzig)\b",
                re.IGNORECASE,
            ),
            r"\1und\2",
        ),
        (re.compile(rf"{_DE_OP_PREFIX}\s+sex\b", re.IGNORECASE), r"\1 sechs"),
        (re.compile(rf"{_DE_OP_PREFIX}\s+ach\b", re.IGNORECASE), r"\1 acht"),
        (
            re.compile(rf"{_DE_OP_PREFIX}\s+für\b(?=\s*(?:hundert|tausend|$))", re.IGNORECASE),
            r"\1 vier",
        ),
        (
            re.compile(r"\bsex\s+(hundert|tausend|komma|punkt|von|aus|durch)\b", re.IGNORECASE),
            r"sechs \1",
        ),
        (re.compile(r"\bfür\s+(hundert|tausend)\b", re.IGNORECASE), r"vier \1"),
        (re.compile(r"\bein\s+hundert\b", re.IGNORECASE), "einhundert"),
        (re.compile(r"\bein\s+tausend\b", re.IGNORECASE), "eintausend"),
        (re.compile(r"\bzwei\s+hundert\b", re.IGNORECASE), "zweihundert"),
        (re.compile(r"\bdrei\s+hundert\b", re.IGNORECASE), "dreihundert"),
        (re.compile(r"\bvier\s+hundert\b", re.IGNORECASE), "vierhundert"),
        (re.compile(r"\bfünf\s+hundert\b", re.IGNORECASE), "fünfhundert"),
        (re.compile(r"\bsechs\s+hundert\b", re.IGNORECASE), "sechshundert"),
        (re.compile(r"\bsieben\s+hundert\b", re.IGNORECASE), "siebenhundert"),
        (re.compile(r"\bacht\s+hundert\b", re.IGNORECASE), "achthundert"),
    ),
    stutter_skip_words=_NUMBER_WORDS,
)

_ACOUSTIC = BaseAcousticNormalizer(CONFIG)
normalize = _ACOUSTIC.normalize
normalizer = Normalizer("acoustic", _ACOUSTIC)
