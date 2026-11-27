"""British English (en-GB) postal address normalizer (Flat, Close, Crescent, Mews)."""

from normify.normalizer import Normalizer
from normify.normalizers._address_base import BaseAddressNormalizer
from normify.normalizers.en_us.address import CONFIG as _EN_US_CONFIG

CONFIG = _EN_US_CONFIG.model_copy(
    update={
        "locale": "en-GB",
        "street_types": {
            **_EN_US_CONFIG.street_types,
            "close": "Cl",
            "crescent": "Cres",
            "gardens": "Gdns",
            "mews": "Mews",
            "terrace": "Terr",
            "high street": "High St",
        },
        "unit_markers": {
            **_EN_US_CONFIG.unit_markers,
            "flat": "Flat",
        },
    }
)

_ADDRESS = BaseAddressNormalizer(CONFIG)
normalizer = Normalizer("address", _ADDRESS)
normalize = _ADDRESS.normalize
