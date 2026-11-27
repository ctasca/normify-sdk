"""Italian (it) STT acoustic repair normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._acoustic_base import AcousticLocaleConfig, BaseAcousticNormalizer
from normify.normalizers.it_it.math import CONFIG as _MATH_CONFIG

_NUMBER_WORDS = frozenset(_MATH_CONFIG.small_numbers) | frozenset(_MATH_CONFIG.scales)
_IT_NUM_HEAD = (
    r"(?:\d+|uno|due|tre|quattro|cinque|sei|sette|otto|nove|dieci|"
    r"venti|trenta|quaranta|cinquanta|sessanta|settanta|ottanta|novanta|cento|mille)"
)

CONFIG = AcousticLocaleConfig(
    locale="it-IT",
    fillers=(
        "ehm",
        "eh",
        "uhm",
        "mmh",
        "mm",
        "boh",
        "mah",
        "cioè",
        "beh",
        "ah",
        "oh",
        "uff",
        "uffa",
        "ehi",
        "ahi",
        "ahimè",
        "ecco",
        "embè",
        "oddio",
        "caspita",
        "accidenti",
        "mhm",
    ),
    hedges=(
        "diciamo",
        "forse",
        "tipo",
        "allora",
        "insomma",
        "praticamente",
        "fondamentalmente",
        "essenzialmente",
        "probabilmente",
        "magari",
        "eventualmente",
        "onestamente",
        "sinceramente",
        "chiaramente",
        "ovviamente",
        "in pratica",
        "in sostanza",
        "per così dire",
        "più o meno",
        "pressappoco",
        "circa",
        "praticamente diciamo",
    ),
    correction_markers=(
        "no scusa",
        "scusa",
        "scusami",
        "anzi",
        "volevo dire",
        "cioè no",
        "no aspetta",
        "aspetta",
        "aspetta no",
        "intendo dire",
        "voglio dire",
        "o meglio",
        "per meglio dire",
        "correzione",
        "rettifica",
        "no sbagliato",
        "sbagliato",
        "ops",
        "mi correggo",
        "no cioè",
        "meglio",
        "anzi no",
    ),
    homophone_rules=(
        (re.compile(rf"\bpiu\b(?=\s+{_IT_NUM_HEAD})", re.IGNORECASE), "più"),
        (re.compile(rf"\bmelo\b(?=\s+{_IT_NUM_HEAD})", re.IGNORECASE), "meno"),
        (re.compile(rf"\bmenno\b(?=\s+{_IT_NUM_HEAD})", re.IGNORECASE), "meno"),
        (re.compile(r"\bduemilla\b", re.IGNORECASE), "duemila"),
        (re.compile(r"\btremilla\b", re.IGNORECASE), "tremila"),
        (re.compile(r"\bquattromilla\b", re.IGNORECASE), "quattromila"),
        (re.compile(r"\bcinquemilla\b", re.IGNORECASE), "cinquemila"),
        (re.compile(r"\bseimilla\b", re.IGNORECASE), "seimila"),
        (re.compile(r"\bsettemilla\b", re.IGNORECASE), "settemila"),
        (re.compile(r"\bottomilla\b", re.IGNORECASE), "ottomila"),
        (re.compile(r"\bnovemilla\b", re.IGNORECASE), "novemila"),
        (re.compile(r"\bvent\s+uno\b", re.IGNORECASE), "ventuno"),
        (re.compile(r"\bvent\s+otto\b", re.IGNORECASE), "ventotto"),
        (re.compile(r"\btrent\s+uno\b", re.IGNORECASE), "trentuno"),
        (re.compile(r"\btrent\s+otto\b", re.IGNORECASE), "trentotto"),
        (re.compile(r"\bquarant\s+uno\b", re.IGNORECASE), "quarantuno"),
        (re.compile(r"\bquarant\s+otto\b", re.IGNORECASE), "quarantotto"),
        (re.compile(r"\bcinquant\s+uno\b", re.IGNORECASE), "cinquantuno"),
        (re.compile(r"\bsessant\s+uno\b", re.IGNORECASE), "sessantuno"),
        (re.compile(r"\bottant\s+uno\b", re.IGNORECASE), "ottantuno"),
        (re.compile(rf"\b({_IT_NUM_HEAD})\s+virgule\b", re.IGNORECASE), r"\1 virgola"),
        (re.compile(rf"\b({_IT_NUM_HEAD})\s+frato\b", re.IGNORECASE), r"\1 fratto"),
        (
            re.compile(rf"\b({_IT_NUM_HEAD})\s+bara\b(?=\s+{_IT_NUM_HEAD})", re.IGNORECASE),
            r"\1 barra",
        ),
        (re.compile(r"\botto\s+cento\b", re.IGNORECASE), "ottocento"),
    ),
    stutter_skip_words=_NUMBER_WORDS,
)

_ACOUSTIC = BaseAcousticNormalizer(CONFIG)
normalize = _ACOUSTIC.normalize
normalizer = Normalizer("acoustic", _ACOUSTIC)
