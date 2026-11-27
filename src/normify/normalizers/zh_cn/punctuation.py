"""Chinese (zh) spoken punctuation normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._punctuation_base import (
    BasePunctuationNormalizer,
    PunctuationLocaleConfig,
)

CONFIG = PunctuationLocaleConfig(
    locale="zh-CN",
    attach_left={
        "逗号": "，",
        "句号": "。",
        "问号": "？",
        "感叹号": "！",
        "叹号": "！",
        "分号": "；",
        "冒号": "：",
        "顿号": "、",
        "省略号": "……",
        "右括号": "）",
        "反括号": "）",
        "右引号": "”",
    },
    attach_right={
        "左括号": "（",
        "正括号": "（",
        "左引号": "“",
    },
    newlines={
        "另起一段": "\n\n",
        "换行": "\n",
    },
    is_cjk=True,
)

_PUNCTUATION = BasePunctuationNormalizer(CONFIG)
normalizer = Normalizer("punctuation", _PUNCTUATION)
normalize = _PUNCTUATION.normalize
