"""Chinese (zh) software engineering normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._software_engineer_base import (
    BaseSoftwareEngineerNormalizer,
    SoftwareEngineerLocaleConfig,
)
from normify.normalizers.en_us.software_engineer import _SHARED_ACRONYMS, _SHARED_SPACED

CONFIG = SoftwareEngineerLocaleConfig(
    locale="zh-CN",
    is_cjk=True,
    snake_cues=("蛇形命名", "snake case"),
    camel_cues=("小驼峰", "驼峰命名", "camel case"),
    pascal_cues=("大驼峰", "帕斯卡命名", "pascal case"),
    kebab_cues=("短横线命名", "kebab case"),
    screaming_snake_cues=("全大写下划线", "screaming snake case"),
    stop_words=("到", "在", "和", "或", "请"),
    slash_words=("斜杠", "slash"),
    dot_words=("点", "dot"),
    colon_words=("冒号", "colon"),
    double_dash_cues=("双短横线", "dash dash"),
    single_dash_cues=("短横线", "dash"),
    version_cues=("版本", "version"),
    pr_cues=("拉取请求", "pull request", "pr"),
    issue_cues=("议题", "issue"),
    number_words=("号", "第"),
    operator_phrases={
        "全等": "===",
        "双等号": "==",
        "不等于": "!=",
        "胖箭头": "=>",
    },
    acronym_map={k: v for k, v in _SHARED_ACRONYMS.items() if k != "rest"},
    spaced_acronyms=_SHARED_SPACED,
    non_dev_contexts=(re.compile(r"几点了"),),
)

_SE = BaseSoftwareEngineerNormalizer(CONFIG)
normalizer = Normalizer("software_engineer", _SE)
normalize = _SE.normalize
