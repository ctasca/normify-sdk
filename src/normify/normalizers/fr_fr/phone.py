"""French (fr) telephone number normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._phone_base import BasePhoneNormalizer, PhoneLocaleConfig

CONFIG = PhoneLocaleConfig(
    locale="fr-FR",
    default_country_code="33",
    digit_words={
        "zéro": "0",
        "zero": "0",
        "un": "1",
        "deux": "2",
        "trois": "3",
        "quatre": "4",
        "cinq": "5",
        "six": "6",
        "sept": "7",
        "huit": "8",
        "neuf": "9",
    },
    multi_digit_words={
        "trente-trois": "33",
        "trente-neuf": "39",
        "trente-quatre": "34",
        "quarante-quatre": "44",
        "quarante-neuf": "49",
        "quatre-vingt-six": "86",
    },
    repeat_words={"double": 2, "triple": 3},
    plus_words=("plus", "+"),
    extension_words=("poste", "extension", "ext"),
    phone_cues=("appeler", "téléphone", "tel", "numéro", "fax"),
    non_phone_contexts=(re.compile(r"\b(?:19|20)\d{2}\b"),),
)

_PHONE = BasePhoneNormalizer(CONFIG)
normalizer = Normalizer("phone", _PHONE)
normalize = _PHONE.normalize
