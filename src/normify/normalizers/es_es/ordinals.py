"""Spanish (es) spoken ordinals normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._ordinals_base import BaseOrdinalsNormalizer, OrdinalsLocaleConfig

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:un|por|cada)\s+segundo\b", re.IGNORECASE),
    re.compile(r"\bsegundo\s+(?:plano|lugar)\b", re.IGNORECASE),
)

_FEMININE: set[str] = set()
_EXACT: dict[str, int] = {}
_UNITS: dict[str, int] = {}

for _masc, _fem, _val in (
    ("primero", "primera", 1),
    ("segundo", "segunda", 2),
    ("tercero", "tercera", 3),
    ("cuarto", "cuarta", 4),
    ("quinto", "quinta", 5),
    ("sexto", "sexta", 6),
    ("séptimo", "séptima", 7),
    ("octavo", "octava", 8),
    ("noveno", "novena", 9),
):
    _UNITS[_masc] = _val
    _UNITS[_fem] = _val
    _EXACT[_masc] = _val
    _EXACT[_fem] = _val
    _FEMININE.add(_fem)

for _masc, _fem, _val in (
    ("décimo", "décima", 10),
    ("undécimo", "undécima", 11),
    ("duodécimo", "duodécima", 12),
    ("vigésimo", "vigésima", 20),
    ("trigésimo", "trigésima", 30),
    ("cuadragésimo", "cuadragésima", 40),
    ("quincuagésimo", "quincuagésima", 50),
    ("sexagésimo", "sexagésima", 60),
    ("septuagésimo", "septuagésima", 70),
    ("octogésimo", "octogésima", 80),
    ("nonagésimo", "nonagésima", 90),
    ("centésimo", "centésima", 100),
):
    _EXACT[_masc] = _val
    _EXACT[_fem] = _val
    _FEMININE.add(_fem)

_TENS: dict[str, int] = {
    "vigésimo": 20,
    "vigésima": 20,
    "trigésimo": 30,
    "trigésima": 30,
    "cuadragésimo": 40,
    "cuadragésima": 40,
    "quincuagésimo": 50,
    "quincuagésima": 50,
    "sexagésimo": 60,
    "sexagésima": 60,
    "septuagésimo": 70,
    "septuagésima": 70,
    "octogésimo": 80,
    "octogésima": 80,
    "nonagésimo": 90,
    "nonagésima": 90,
}

CONFIG = OrdinalsLocaleConfig(
    locale="es-ES",
    exact_ordinals=_EXACT,
    compound_tens=_TENS,
    compound_units=_UNITS,
    default_suffix="°",
    feminine_words=frozenset(_FEMININE),
    feminine_suffix="ª",
    context_guards=_CONTEXT_GUARDS,
)

_ORDINALS = BaseOrdinalsNormalizer(CONFIG)
normalizer = Normalizer("ordinals", _ORDINALS)
normalize = _ORDINALS.normalize
