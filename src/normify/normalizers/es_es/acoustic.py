"""Spanish (es) STT acoustic repair normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._acoustic_base import AcousticLocaleConfig, BaseAcousticNormalizer
from normify.normalizers.es_es.math import CONFIG as _MATH_CONFIG

_NUMBER_WORDS = frozenset(_MATH_CONFIG.small_numbers) | frozenset(_MATH_CONFIG.scales)
_ES_OP_PREFIX = r"\b(menos|más|coma|punto|de|entre|barra)"
_ES_NUM_HEAD = (
    r"(?:\d+|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|"
    r"veinte|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|"
    r"cien|ciento|mil|tos|sien|siento|vente|séis)"
)

CONFIG = AcousticLocaleConfig(
    locale="es-ES",
    fillers=(
        "eh",
        "em",
        "mm",
        "este",
        "mmh",
        "mhm",
        "ah",
        "oh",
        "uff",
        "bah",
        "epa",
        "ea",
        "pues",
        "bueno",
        "vale",
        "oye",
        "mira",
        "ay",
        "ujum",
        "ajá",
        "hm",
        "hmm",
    ),
    hedges=(
        "digamos",
        "o sea",
        "quizás",
        "tal vez",
        "bueno",
        "como que",
        "básicamente",
        "prácticamente",
        "esencialmente",
        "probablemente",
        "posiblemente",
        "aparentemente",
        "supuestamente",
        "honestamente",
        "sinceramente",
        "la verdad",
        "en realidad",
        "en fin",
        "por decirlo así",
        "más o menos",
        "aproximadamente",
        "casi",
    ),
    correction_markers=(
        "no perdón",
        "perdón",
        "perdona",
        "disculpa",
        "quiero decir",
        "mejor dicho",
        "digo",
        "o mejor",
        "espera no",
        "no espera",
        "corrección",
        "rectifico",
        "me corrijo",
        "no quise decir",
        "quise decir",
        "más bien",
        "o sea no",
        "no o sea",
        "ups",
        "perdón no",
        "no disculpa",
        "corrijo",
    ),
    homophone_rules=(
        (re.compile(rf"\bmas\b(?=\s+{_ES_NUM_HEAD})", re.IGNORECASE), "más"),
        (re.compile(rf"{_ES_OP_PREFIX}\s+tos\b", re.IGNORECASE), r"\1 dos"),
        (re.compile(rf"{_ES_OP_PREFIX}\s+sien\b", re.IGNORECASE), r"\1 cien"),
        (re.compile(rf"{_ES_OP_PREFIX}\s+siento\b", re.IGNORECASE), r"\1 ciento"),
        (re.compile(rf"{_ES_OP_PREFIX}\s+vente\b", re.IGNORECASE), r"\1 veinte"),
        (re.compile(rf"{_ES_OP_PREFIX}\s+séis\b", re.IGNORECASE), r"\1 seis"),
        (re.compile(rf"{_ES_OP_PREFIX}\s+catorse\b", re.IGNORECASE), r"\1 catorce"),
        (re.compile(rf"{_ES_OP_PREFIX}\s+kinse\b", re.IGNORECASE), r"\1 quince"),
        (re.compile(r"\bveintiun\b", re.IGNORECASE), "veintiún"),
        (re.compile(r"\bdieciseis\b", re.IGNORECASE), "dieciséis"),
        (re.compile(r"\bveintidos\b", re.IGNORECASE), "veintidós"),
        (re.compile(r"\bveintitres\b", re.IGNORECASE), "veintitrés"),
        (re.compile(r"\bveintiseis\b", re.IGNORECASE), "veintiséis"),
        (re.compile(r"\bmillon\b", re.IGNORECASE), "millón"),
        (
            re.compile(rf"\b({_ES_NUM_HEAD})\s+bara\b(?=\s+{_ES_NUM_HEAD})", re.IGNORECASE),
            r"\1 barra",
        ),
        (re.compile(r"\bsien\s+(mil|millones|millón)\b", re.IGNORECASE), r"cien \1"),
        (re.compile(r"\bvente\s+(y|coma|punto|de|entre|barra)\b", re.IGNORECASE), r"veinte \1"),
        (re.compile(r"\btreinta\s+uno\b", re.IGNORECASE), "treinta y uno"),
        (re.compile(r"\bcuarenta\s+uno\b", re.IGNORECASE), "cuarenta y uno"),
        (re.compile(r"\bcincuenta\s+uno\b", re.IGNORECASE), "cincuenta y uno"),
        (re.compile(r"\bsesenta\s+uno\b", re.IGNORECASE), "sesenta y uno"),
        (re.compile(r"\bsetenta\s+uno\b", re.IGNORECASE), "setenta y uno"),
    ),
    stutter_skip_words=_NUMBER_WORDS,
)

_ACOUSTIC = BaseAcousticNormalizer(CONFIG)
normalize = _ACOUSTIC.normalize
normalizer = Normalizer("acoustic", _ACOUSTIC)
