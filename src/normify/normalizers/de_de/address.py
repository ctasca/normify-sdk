"""German (de) postal address normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._address_base import AddressLocaleConfig, BaseAddressNormalizer

CONFIG = AddressLocaleConfig(
    locale="de-DE",
    street_order="compound_de",
    street_types={
        "straße": "Str.",
        "strasse": "Str.",
        "platz": "Pl.",
        "allee": "Allee",
        "weg": "Weg",
        "gasse": "Gasse",
    },
    unit_markers={
        "wohnung": "Whg.",
        "etage": "Et.",
        "aufgang": "Aufg.",
        "haus": "Hs.",
    },
    non_address_contexts=(re.compile(r"\bauf\s+der\s+straße\b", re.IGNORECASE),),
)

_ADDRESS = BaseAddressNormalizer(CONFIG)
normalizer = Normalizer("address", _ADDRESS)
normalize = _ADDRESS.normalize
