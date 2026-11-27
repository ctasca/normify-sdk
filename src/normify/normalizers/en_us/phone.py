"""English (en) telephone number normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._phone_base import BasePhoneNormalizer, PhoneLocaleConfig

CONFIG = PhoneLocaleConfig(
    locale="en-US",
    default_country_code="1",
    digit_words={
        "zero": "0",
        "oh": "0",
        "o": "0",
        "one": "1",
        "two": "2",
        "three": "3",
        "four": "4",
        "five": "5",
        "six": "6",
        "seven": "7",
        "eight": "8",
        "nine": "9",
    },
    multi_digit_words={
        "thirty-nine": "39",
        "thirty-three": "33",
        "thirty-four": "34",
        "forty-four": "44",
        "forty-nine": "49",
        "eighty-six": "86",
    },
    repeat_words={"double": 2, "triple": 3},
    plus_words=("plus", "+"),
    extension_words=("extension", "ext", "x"),
    phone_cues=("call", "phone", "tel", "telephone", "fax", "dial", "number"),
    non_phone_contexts=(
        re.compile(r"\b(?:19|20)\d{2}\b"),
        re.compile(r"\$\s*\d"),
    ),
)

_PHONE = BasePhoneNormalizer(CONFIG)
normalizer = Normalizer("phone", _PHONE)
normalize = _PHONE.normalize
