"""Chinese (zh) advanced math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._advanced_math_base import (
    AdvancedMathLocaleConfig,
    BaseAdvancedMathNormalizer,
)

CONFIG = AdvancedMathLocaleConfig(
    locale="zh-CN",
    is_cjk=True,
    times_cues=("乘以", "乘"),
    power_cues=("的次方", "的幂", "次方"),
    operator_phrases={
        "大于等于": "≥",
        "小于等于": "≤",
        "约等于": "≈",
        "不等于": "≠",
        "正负": "±",
        "大于": ">",
        "小于": "<",
    },
    infinity_words=("无穷大", "无穷"),
    partial_words=("偏导数", "偏导"),
    integral_words=("积分",),
    sum_words=("求和",),
    from_words=("从",),
    to_words=("到",),
    of_words=("的",),
    sqrt_cues=("平方根", "根号"),
    cbrt_cues=("立方根",),
    ln_cues=("自然对数",),
    log_base_cues=("以",),
    log_cues=("对数",),
    trig_map={
        "正弦": "sin",
        "余弦": "cos",
        "正切": "tan",
        "余切": "cot",
    },
    greek_map={
        "阿尔法": "α",
        "贝塔": "β",
        "伽马": "γ",
        "德尔塔": "Δ",
        "西塔": "θ",
        "兰姆达": "λ",
        "缪": "μ",
        "圆周率": "π",
        "西格玛": "σ",
        "欧米伽": "Ω",
    },
    non_math_contexts=(
        re.compile(r"(?:内测|测试)贝塔版"),
        re.compile(r"欧米伽-?3"),
    ),
)

_ADVANCED_MATH = BaseAdvancedMathNormalizer(CONFIG)
normalizer = Normalizer("advanced_math", _ADVANCED_MATH)
normalize = _ADVANCED_MATH.normalize
