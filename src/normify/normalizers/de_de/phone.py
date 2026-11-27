"""German (de) telephone number normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._phone_base import BasePhoneNormalizer, PhoneLocaleConfig

CONFIG = PhoneLocaleConfig(
    locale="de-DE",
    default_country_code="49",
    digit_words={
        "null": "0",
        "eins": "1",
        "zwei": "2",
        "drei": "3",
        "vier": "4",
        "fünf": "5",
        "sechs": "6",
        "sieben": "7",
        "acht": "8",
        "neun": "9",
    },
    multi_digit_words={
        "neunundvierzig": "49",
        "neununddreißig": "39",
        "dreiunddreißig": "33",
        "vierunddreißig": "34",
        "vierundvierzig": "44",
        "sechsundachtzig": "86",
    },
    repeat_words={"doppel": 2, "dreifach": 3},
    plus_words=("plus", "+"),
    extension_words=("durchwahl", "apparat", "nebenstelle", "ext"),
    phone_cues=("anrufen", "telefon", "tel", "nummer", "fax"),
    non_phone_contexts=(re.compile(r"\b(?:19|20)\d{2}\b"),),
)

_PHONE = BasePhoneNormalizer(CONFIG)
normalizer = Normalizer("phone", _PHONE)
normalize = _PHONE.normalize
