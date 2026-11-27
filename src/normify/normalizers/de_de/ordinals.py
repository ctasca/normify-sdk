"""German (de) spoken ordinals normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._ordinals_base import BaseOrdinalsNormalizer, OrdinalsLocaleConfig

_EXACT: dict[str, int] = {}

_BASE: dict[str, int] = {
    "erste": 1,
    "zweite": 2,
    "dritte": 3,
    "vierte": 4,
    "fünfte": 5,
    "funfte": 5,
    "sechste": 6,
    "siebte": 7,
    "siebente": 7,
    "achte": 8,
    "neunte": 9,
    "zehnte": 10,
    "elfte": 11,
    "zwölfte": 12,
    "zwolfte": 12,
    "dreizehnte": 13,
    "vierzehnte": 14,
    "fünfzehnte": 15,
    "sechzehnte": 16,
    "siebzehnte": 17,
    "achtzehnte": 18,
    "neunzehnte": 19,
    "zwanzigste": 20,
    "dreißigste": 30,
    "dreissigste": 30,
    "vierzigste": 40,
    "fünfzigste": 50,
    "sechzigste": 60,
    "siebzigste": 70,
    "achtzigste": 80,
    "neunzigste": 90,
    "hundertste": 100,
}

for _w, _v in _BASE.items():
    for _inf in ("", "n", "r", "s", "m"):
        _EXACT[f"{_w}{_inf}"] = _v

_COMPOUND_UNITS: dict[str, int] = {
    "ein": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fünf": 5,
    "sechs": 6,
    "sieben": 7,
    "acht": 8,
    "neun": 9,
}
_TENS_ORD: dict[str, int] = {
    "zwanzigste": 20,
    "dreißigste": 30,
    "vierzigste": 40,
    "fünfzigste": 50,
    "sechzigste": 60,
    "siebzigste": 70,
    "achtzigste": 80,
    "neunzigste": 90,
}
for _u, _uv in _COMPOUND_UNITS.items():
    for _t, _tv in _TENS_ORD.items():
        for _inf in ("", "n", "r", "s", "m"):
            _EXACT[f"{_u}und{_t}{_inf}"] = _tv + _uv

CONFIG = OrdinalsLocaleConfig(
    locale="de-DE",
    exact_ordinals=_EXACT,
    default_suffix=".",
)

_ORDINALS = BaseOrdinalsNormalizer(CONFIG)
normalizer = Normalizer("ordinals", _ORDINALS)
normalize = _ORDINALS.normalize
