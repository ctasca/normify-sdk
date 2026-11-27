"""Spanish (es) telephone number normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._phone_base import BasePhoneNormalizer, PhoneLocaleConfig

CONFIG = PhoneLocaleConfig(
    locale="es-ES",
    default_country_code="34",
    digit_words={
        "cero": "0",
        "uno": "1",
        "dos": "2",
        "tres": "3",
        "cuatro": "4",
        "cinco": "5",
        "seis": "6",
        "siete": "7",
        "ocho": "8",
        "nueve": "9",
    },
    multi_digit_words={
        "treinta y cuatro": "34",
        "treinta y nueve": "39",
        "cuarenta y nueve": "49",
    },
    repeat_words={"doble": 2, "triple": 3},
    plus_words=("más", "mas", "plus", "+"),
    extension_words=("extensión", "extension", "ext"),
    phone_cues=("llamar", "teléfono", "telefono", "tel", "número", "fax"),
    non_phone_contexts=(re.compile(r"\b(?:19|20)\d{2}\b"),),
)

_PHONE = BasePhoneNormalizer(CONFIG)
normalizer = Normalizer("phone", _PHONE)
normalize = _PHONE.normalize
