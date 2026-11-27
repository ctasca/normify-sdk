"""British English (en-GB) datetime normalizer (DD/MM/YYYY dates, 24h time, UK zones)."""

from normify.normalizer import Normalizer
from normify.normalizers._datetime_base import BaseDatetimeNormalizer
from normify.normalizers.en_us.datetime import CONFIG as _EN_US_CONFIG

CONFIG = _EN_US_CONFIG.model_copy(
    update={
        "locale": "en-GB",
        "default_date_format": "dmy",
        "default_time_format": "24h",
        "zone_map": {
            **_EN_US_CONFIG.zone_map,
            "bst": "BST",
            "gmt": "GMT",
            "british summer": "BST",
        },
    }
)

_DATETIME = BaseDatetimeNormalizer(CONFIG)
normalizer = Normalizer("datetime", _DATETIME)
normalize = _DATETIME.normalize
