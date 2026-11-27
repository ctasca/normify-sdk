"""French (fr) spoken ordinals normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._ordinals_base import BaseOrdinalsNormalizer, OrdinalsLocaleConfig

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:une|la|par|chaque)\s+seconde\b", re.IGNORECASE),
)

_UNITS: dict[str, int] = {
    "unième": 1,
    "unieme": 1,
    "deuxième": 2,
    "deuxieme": 2,
    "troisième": 3,
    "troisieme": 3,
    "quatrième": 4,
    "quatrieme": 4,
    "cinquième": 5,
    "cinquieme": 5,
    "sixième": 6,
    "sixieme": 6,
    "septième": 7,
    "septieme": 7,
    "huitième": 8,
    "huitieme": 8,
    "neuvième": 9,
    "neuvieme": 9,
}

_EXACT: dict[str, int] = {
    "premier": 1,
    "première": 1,
    "premiere": 1,
    "second": 2,
    "seconde": 2,
    **_UNITS,
    "dixième": 10,
    "dixieme": 10,
    "onzième": 11,
    "douzième": 12,
    "treizième": 13,
    "quatorzième": 14,
    "quinzième": 15,
    "seizième": 16,
    "dix-septième": 17,
    "dix-huitième": 18,
    "dix-neuvième": 19,
    "vingtième": 20,
    "trentième": 30,
    "quarantième": 40,
    "cinquantième": 50,
    "soixantième": 60,
    "quatre-vingtième": 80,
    "centième": 100,
}

_TENS: dict[str, int] = {
    "vingt": 20,
    "trente": 30,
    "quarante": 40,
    "cinquante": 50,
    "soixante": 60,
    "quatre-vingt": 80,
}

CONFIG = OrdinalsLocaleConfig(
    locale="fr-FR",
    exact_ordinals=_EXACT,
    compound_tens=_TENS,
    compound_units=_UNITS,
    compound_connectors=("et",),
    default_suffix="e",
    first_masculine_suffix="er",
    feminine_words=frozenset({"première", "premiere"}),
    feminine_suffix="re",
    context_guards=_CONTEXT_GUARDS,
)

_ORDINALS = BaseOrdinalsNormalizer(CONFIG)
normalizer = Normalizer("ordinals", _ORDINALS)
normalize = _ORDINALS.normalize
