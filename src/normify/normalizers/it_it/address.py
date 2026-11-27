"""Italian (it) postal address normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._address_base import AddressLocaleConfig, BaseAddressNormalizer

CONFIG = AddressLocaleConfig(
    locale="it-IT",
    street_order="prefix_type",
    street_types={
        "via": "Via",
        "piazza": "P.za",
        "piazzale": "P.le",
        "corso": "C.so",
        "viale": "V.le",
        "largo": "L.go",
        "vicolo": "Vic.",
        "strada": "Str.",
    },
    unit_markers={
        "interno": "Int.",
        "int": "Int.",
        "scala": "Sc.",
        "piano": "P.",
        "appartamento": "App.",
        "edificio": "Ed.",
    },
    non_address_contexts=(
        re.compile(r"\bla\s+via\s+più\s+breve\b", re.IGNORECASE),
        re.compile(r"\bcorso\s+di\s+inglese\b", re.IGNORECASE),
    ),
)

_ADDRESS = BaseAddressNormalizer(CONFIG)
normalizer = Normalizer("address", _ADDRESS)
normalize = _ADDRESS.normalize
