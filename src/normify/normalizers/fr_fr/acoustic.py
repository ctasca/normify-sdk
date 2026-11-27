"""French (fr) STT acoustic repair normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._acoustic_base import AcousticLocaleConfig, BaseAcousticNormalizer
from normify.normalizers.fr_fr.math import CONFIG as _MATH_CONFIG

_NUMBER_WORDS = frozenset(_MATH_CONFIG.small_numbers) | frozenset(_MATH_CONFIG.scales)
_FR_OP_PREFIX = r"\b(moins|plus|virgule|point|sur|barre)"
_FR_NUM_HEAD = r"(?:\d+|un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|vingt)"

CONFIG = AcousticLocaleConfig(
    locale="fr-FR",
    fillers=(
        "euh",
        "heu",
        "hum",
        "ben",
        "bah",
        "bon",
        "ah",
        "oh",
        "eh",
        "hm",
        "mmh",
        "mm",
        "mhm",
        "ouf",
        "bof",
        "hop",
        "pff",
        "aïe",
        "tiens",
        "zut",
        "hein",
        "quoi",
    ),
    hedges=(
        "disons",
        "peut-être",
        "enfin",
        "genre",
        "en fait",
        "du coup",
        "en gros",
        "pour ainsi dire",
        "quelque sorte",
        "en quelque sorte",
        "à vrai dire",
        "franchement",
        "honnêtement",
        "probablement",
        "apparemment",
        "normalement",
        "théoriquement",
        "pratiquement",
        "essentiellement",
        "environ",
        "à peu près",
        "vraiment",
    ),
    correction_markers=(
        "enfin non",
        "non pardon",
        "pardon",
        "je veux dire",
        "attends non",
        "non attends",
        "euh non",
        "plutôt",
        "ou plutôt",
        "je voulais dire",
        "c'est-à-dire",
        "rectification",
        "correction",
        "non désolé",
        "désolé",
        "désolé non",
        "non en fait",
        "en fait non",
        "oups",
        "je me trompe",
        "autrement dit",
        "pas ça",
    ),
    homophone_rules=(
        (
            re.compile(r"\b(deux|trois|quatre|cinq|six|sept|huit|neuf)\s+sans\b", re.IGNORECASE),
            r"\1 cents",
        ),
        (
            re.compile(r"\b(deux|trois|quatre|cinq|six|sept|huit|neuf)\s+sang\b", re.IGNORECASE),
            r"\1 cents",
        ),
        (re.compile(rf"{_FR_OP_PREFIX}\s+d'eux\b", re.IGNORECASE), r"\1 deux"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+saint\b", re.IGNORECASE), r"\1 cinq"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+sain\b", re.IGNORECASE), r"\1 cinq"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+seing\b", re.IGNORECASE), r"\1 cinq"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+scie\b", re.IGNORECASE), r"\1 six"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+sis\b", re.IGNORECASE), r"\1 six"),
        (
            re.compile(rf"{_FR_OP_PREFIX}\s+cette\b(?=\s*(?:cent|cents|mille|$))", re.IGNORECASE),
            r"\1 sept",
        ),
        (re.compile(rf"{_FR_OP_PREFIX}\s+sète\b", re.IGNORECASE), r"\1 sept"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+vin\b", re.IGNORECASE), r"\1 vingt"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+vain\b", re.IGNORECASE), r"\1 vingt"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+tante\b", re.IGNORECASE), r"\1 trente"),
        (re.compile(rf"{_FR_OP_PREFIX}\s+dix\s+sète\b", re.IGNORECASE), r"\1 dix-sept"),
        (re.compile(r"\bquatre\s+vin\b", re.IGNORECASE), "quatre-vingt"),
        (re.compile(r"\bquatre\s+vins\b", re.IGNORECASE), "quatre-vingts"),
        (re.compile(r"\bsoixante\s+dis\b", re.IGNORECASE), "soixante-dix"),
        (re.compile(rf"\b({_FR_NUM_HEAD})\s+sur\s+vin\b", re.IGNORECASE), r"\1 sur vingt"),
        (re.compile(rf"\b({_FR_NUM_HEAD})\s+virgul\b", re.IGNORECASE), r"\1 virgule"),
        (
            re.compile(rf"\b({_FR_NUM_HEAD})\s+bar\b(?=\s+{_FR_NUM_HEAD})", re.IGNORECASE),
            r"\1 barre",
        ),
        (re.compile(r"\bvin\s+(cent|cents|mille|sur|virgule|point)\b", re.IGNORECASE), r"vingt \1"),
        (re.compile(r"\bzero\b(?=\s+(?:virgule|point|sur|barre)\b)", re.IGNORECASE), "zéro"),
    ),
    stutter_skip_words=_NUMBER_WORDS,
)

_ACOUSTIC = BaseAcousticNormalizer(CONFIG)
normalize = _ACOUSTIC.normalize
normalizer = Normalizer("acoustic", _ACOUSTIC)
