"""Chinese (zh) telephone number normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._phone_base import BasePhoneNormalizer, PhoneLocaleConfig

CONFIG = PhoneLocaleConfig(
    locale="zh-CN",
    is_cjk=True,
    default_country_code="86",
    digit_words={
        "零": "0",
        "〇": "0",
        "一": "1",
        "幺": "1",
        "二": "2",
        "两": "2",
        "三": "3",
        "四": "4",
        "五": "5",
        "六": "6",
        "七": "7",
        "八": "8",
        "九": "9",
    },
    repeat_words={"双": 2},
    plus_words=("加", "plus", "+"),
    extension_words=("分机", "转", "ext"),
    phone_cues=("电话", "致电", "拨打", "手机", "传真"),
    non_phone_contexts=(re.compile(r"(?:19|20)\d{2}年"),),
)

_PHONE = BasePhoneNormalizer(CONFIG)
normalizer = Normalizer("phone", _PHONE)
normalize = _PHONE.normalize
