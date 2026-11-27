"""English (en) postal address normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._address_base import AddressLocaleConfig, BaseAddressNormalizer

CONFIG = AddressLocaleConfig(
    locale="en-US",
    street_order="suffix_type",
    street_types={
        "street": "St",
        "avenue": "Ave",
        "boulevard": "Blvd",
        "road": "Rd",
        "drive": "Dr",
        "lane": "Ln",
        "court": "Ct",
        "place": "Pl",
        "way": "Way",
        "parkway": "Pkwy",
        "circle": "Cir",
        "terrace": "Ter",
    },
    compass_dirs={
        "north": "N",
        "south": "S",
        "east": "E",
        "west": "W",
        "northeast": "NE",
        "north-east": "NE",
        "northwest": "NW",
        "north-west": "NW",
        "southeast": "SE",
        "south-east": "SE",
        "southwest": "SW",
        "south-west": "SW",
    },
    unit_markers={
        "apartment": "Apt",
        "apt": "Apt",
        "suite": "Ste",
        "ste": "Ste",
        "unit": "Unit",
        "floor": "Fl",
        "building": "Bldg",
        "room": "Rm",
    },
    non_address_contexts=(
        re.compile(r"\bwalking\s+down\s+the\s+street\b", re.IGNORECASE),
        re.compile(r"\bnorth\s+of\s+the\b", re.IGNORECASE),
        re.compile(r"\bon\s+the\s+road\b", re.IGNORECASE),
        re.compile(r"\bsuite\s+of\s+tools\b", re.IGNORECASE),
    ),
)

_ADDRESS = BaseAddressNormalizer(CONFIG)
normalizer = Normalizer("address", _ADDRESS)
normalize = _ADDRESS.normalize
