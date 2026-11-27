"""Chinese (zh) numeric, currency, unit, time, and weekday range normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._ranges_base import BaseRangesNormalizer, RangesLocaleConfig

CONFIG = RangesLocaleConfig(
    locale="zh-CN",
    from_tokens=("从",),
    approx_cues=("大约", "约"),
    to_tokens=("到", "至"),
    bare_to_tokens=("到", "至"),
    weekday_map={
        "星期一": "周一",
        "星期1": "周一",
        "周一": "周一",
        "周1": "周一",
        "星期二": "周二",
        "星期2": "周二",
        "周二": "周二",
        "周2": "周二",
        "星期三": "周三",
        "星期3": "周三",
        "周三": "周三",
        "周3": "周三",
        "星期四": "周四",
        "星期4": "周四",
        "周四": "周四",
        "周4": "周四",
        "星期五": "周五",
        "星期5": "周五",
        "周五": "周五",
        "周5": "周五",
        "星期六": "周六",
        "星期6": "周六",
        "周六": "周六",
        "周6": "周六",
        "星期日": "周日",
        "星期天": "周日",
        "周日": "周日",
    },
    is_cjk=True,
)

_RANGES = BaseRangesNormalizer(CONFIG)
normalizer = Normalizer("ranges", _RANGES)
normalize = _RANGES.normalize
