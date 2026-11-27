"""Chinese (zh) spoken acronyms, codes & serials normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._identifiers_base import (
    BaseIdentifiersNormalizer,
    IdentifiersLocaleConfig,
)

CONFIG = IdentifiersLocaleConfig(
    locale="zh-CN",
    is_cjk=True,
    digit_words={
        "零": "0",
        "一": "1",
        "幺": "1",
        "二": "2",
        "三": "3",
        "四": "4",
        "五": "5",
        "六": "6",
        "七": "7",
        "八": "8",
        "九": "9",
    },
    dash_words=("杠", "dash", "hyphen"),
    non_identifier_contexts=(re.compile(r"阿尔法版本"),),
)

_IDENTIFIERS = BaseIdentifiersNormalizer(CONFIG)
normalizer = Normalizer("identifiers", _IDENTIFIERS)
normalize = _IDENTIFIERS.normalize
