"""Italian (it) spoken ordinals normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._ordinals_base import BaseOrdinalsNormalizer, OrdinalsLocaleConfig

_CONTEXT_GUARDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsecondo\s+(?:me|te|lui|lei|noi|voi|loro|quanto|la|il)\b", re.IGNORECASE),
    re.compile(r"\b(?:un|al|ogni|per)\s+secondo\b", re.IGNORECASE),
)

_FEMININE: set[str] = set()
_EXACT: dict[str, int] = {}

for _masc, _fem, _val in (
    ("primo", "prima", 1),
    ("secondo", "seconda", 2),
    ("terzo", "terza", 3),
    ("quarto", "quarta", 4),
    ("quinto", "quinta", 5),
    ("sesto", "sesta", 6),
    ("settimo", "settima", 7),
    ("ottavo", "ottava", 8),
    ("nono", "nona", 9),
    ("decimo", "decima", 10),
    ("undicesimo", "undicesima", 11),
    ("dodicesimo", "dodicesima", 12),
    ("tredicesimo", "tredicesima", 13),
    ("quattordicesimo", "quattordicesima", 14),
    ("quindicesimo", "quindicesima", 15),
    ("sedicesimo", "sedicesima", 16),
    ("diciassettesimo", "diciassettesima", 17),
    ("diciottesimo", "diciottesima", 18),
    ("diciannovesimo", "diciannovesima", 19),
    ("ventesimo", "ventesima", 20),
    ("trentesimo", "trentesima", 30),
    ("quarantesimo", "quarantesima", 40),
    ("cinquantesimo", "cinquantesima", 50),
    ("sessantesimo", "sessantesima", 60),
    ("settantesimo", "settantesima", 70),
    ("ottantesimo", "ottantesima", 80),
    ("novantesimo", "novantesima", 90),
    ("centesimo", "centesima", 100),
):
    _EXACT[_masc] = _val
    _EXACT[_fem] = _val
    _FEMININE.add(_fem)

_TENS_STEMS: dict[str, int] = {
    "venti": 20,
    "trenta": 30,
    "quaranta": 40,
    "cinquanta": 50,
    "sessanta": 60,
    "settanta": 70,
    "ottanta": 80,
    "novanta": 90,
}
_UNIT_ORD: dict[str, int] = {
    "unesimo": 1,
    "duesimo": 2,
    "treesimo": 3,
    "quattresimo": 4,
    "cinquesimo": 5,
    "seiesimo": 6,
    "settesimo": 7,
    "ottesimo": 8,
    "novesimo": 9,
}
for _t_word, _t_val in _TENS_STEMS.items():
    for _u_word, _u_val in _UNIT_ORD.items():
        _stem = _t_word[:-1] if _u_val in (1, 8) else _t_word
        _m = f"{_stem}{_u_word}"
        _f = f"{_m[:-1]}a"
        _EXACT[_m] = _t_val + _u_val
        _EXACT[_f] = _t_val + _u_val
        _FEMININE.add(_f)

CONFIG = OrdinalsLocaleConfig(
    locale="it-IT",
    exact_ordinals=_EXACT,
    default_suffix="°",
    feminine_words=frozenset(_FEMININE),
    feminine_suffix="ª",
    context_guards=_CONTEXT_GUARDS,
)

_ORDINALS = BaseOrdinalsNormalizer(CONFIG)
normalizer = Normalizer("ordinals", _ORDINALS)
normalize = _ORDINALS.normalize
