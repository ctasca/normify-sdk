"""Spanish (es) postal address normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._address_base import AddressLocaleConfig, BaseAddressNormalizer

CONFIG = AddressLocaleConfig(
    locale="es-ES",
    street_order="prefix_type",
    street_types={
        "calle": "C/",
        "avenida": "Avda.",
        "plaza": "Pza.",
        "paseo": "P.º",
        "camino": "Cno.",
        "carrera": "Cra.",
    },
    unit_markers={
        "piso": "Piso",
        "apartamento": "Apto.",
        "puerta": "Pta.",
        "bloque": "Blq.",
        "escalera": "Esc.",
    },
    non_address_contexts=(re.compile(r"\ben\s+la\s+calle\b", re.IGNORECASE),),
)

_ADDRESS = BaseAddressNormalizer(CONFIG)
normalizer = Normalizer("address", _ADDRESS)
normalize = _ADDRESS.normalize
