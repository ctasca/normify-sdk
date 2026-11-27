"""British English (en-GB) units normalizer (metres, litres, stone, quid)."""

from normify.normalizer import Normalizer
from normify.normalizers._units_base import BaseUnitsNormalizer
from normify.normalizers.en_us.units import CONFIG as _EN_US_CONFIG

CONFIG = _EN_US_CONFIG.model_copy(
    update={
        "locale": "en-GB",
        "currency_map": {
            **_EN_US_CONFIG.currency_map,
            "quid": "£",
        },
        "unit_map": {
            **_EN_US_CONFIG.unit_map,
            "metre": "m",
            "metres": "m",
            "kilometre": "km",
            "kilometres": "km",
            "centimetre": "cm",
            "centimetres": "cm",
            "millimetre": "mm",
            "millimetres": "mm",
            "litre": "L",
            "litres": "L",
            "millilitre": "mL",
            "millilitres": "mL",
            "gramme": "g",
            "grammes": "g",
            "kilogramme": "kg",
            "kilogrammes": "kg",
            "tonne": "t",
            "tonnes": "t",
            "stone": "st",
            "stones": "st",
        },
    }
)

_UNITS = BaseUnitsNormalizer(CONFIG)
normalizer = Normalizer("units", _UNITS)
normalize = _UNITS.normalize
