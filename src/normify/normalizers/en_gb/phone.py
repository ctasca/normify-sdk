"""British English (en-GB) telephone number normalizer (+44 / UK formats)."""

from normify.normalizer import Normalizer
from normify.normalizers._phone_base import BasePhoneNormalizer
from normify.normalizers.en_us.phone import CONFIG as _EN_US_CONFIG

CONFIG = _EN_US_CONFIG.model_copy(
    update={
        "locale": "en-GB",
        "default_country_code": "44",
    }
)

_PHONE = BasePhoneNormalizer(CONFIG)
normalizer = Normalizer("phone", _PHONE)
normalize = _PHONE.normalize
