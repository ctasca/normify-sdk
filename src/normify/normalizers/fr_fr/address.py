"""French (fr) postal address normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._address_base import AddressLocaleConfig, BaseAddressNormalizer

CONFIG = AddressLocaleConfig(
    locale="fr-FR",
    street_order="prefix_type",
    street_types={
        "rue": "Rue",
        "avenue": "Av.",
        "boulevard": "Bd",
        "place": "Pl.",
        "allée": "All.",
        "impasse": "Imp.",
        "chemin": "Ch.",
    },
    unit_markers={
        "bâtiment": "Bât.",
        "batiment": "Bât.",
        "appartement": "App.",
        "étage": "Ét.",
        "escalier": "Esc.",
    },
    non_address_contexts=(re.compile(r"\ben\s+place\b", re.IGNORECASE),),
)

_ADDRESS = BaseAddressNormalizer(CONFIG)
normalizer = Normalizer("address", _ADDRESS)
normalize = _ADDRESS.normalize
