"""Italian (it) telephone number normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._phone_base import BasePhoneNormalizer, PhoneLocaleConfig

CONFIG = PhoneLocaleConfig(
    locale="it-IT",
    default_country_code="39",
    digit_words={
        "zero": "0",
        "uno": "1",
        "due": "2",
        "tre": "3",
        "quattro": "4",
        "cinque": "5",
        "sei": "6",
        "sette": "7",
        "otto": "8",
        "nove": "9",
    },
    multi_digit_words={
        "trentanove": "39",
        "trentatre": "33",
        "trentatré": "33",
        "trentaquattro": "34",
        "quarantaquattro": "44",
        "quarantanove": "49",
        "ottantasei": "86",
    },
    repeat_words={"doppio": 2, "doppia": 2, "triplo": 3, "tripla": 3},
    plus_words=("più", "plus", "+"),
    extension_words=("interno", "int", "estensione", "ext"),
    phone_cues=("chiama", "chiamami", "telefono", "tel", "fax", "numero"),
    non_phone_contexts=(re.compile(r"\b(?:19|20)\d{2}\b"),),
)

_PHONE = BasePhoneNormalizer(CONFIG)
normalizer = Normalizer("phone", _PHONE)
normalize = _PHONE.normalize
