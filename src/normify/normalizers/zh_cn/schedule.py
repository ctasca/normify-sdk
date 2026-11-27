"""Chinese (zh) clinical schedule and route normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._schedule_base import BaseScheduleNormalizer, ScheduleLocaleConfig

CONFIG = ScheduleLocaleConfig(
    locale="zh-CN",
    phrase_map={
        "每日四次": ("frequency", "QID"),
        "每日4次": ("frequency", "QID"),
        "每天四次": ("frequency", "QID"),
        "每天4次": ("frequency", "QID"),
        "每日三次": ("frequency", "TID"),
        "每日3次": ("frequency", "TID"),
        "每天三次": ("frequency", "TID"),
        "每天3次": ("frequency", "TID"),
        "每日两次": ("frequency", "BID"),
        "每日2次": ("frequency", "BID"),
        "每天两次": ("frequency", "BID"),
        "每天2次": ("frequency", "BID"),
        "每日一次": ("frequency", "QD"),
        "每日1次": ("frequency", "QD"),
        "每天一次": ("frequency", "QD"),
        "每天1次": ("frequency", "QD"),
        "必要时": ("frequency", "PRN"),
        "睡前": ("frequency", "QHS"),
        "隔日一次": ("frequency", "QOD"),
        "口服": ("route", "PO"),
        "静脉注射": ("route", "IV"),
        "静注": ("route", "IV"),
        "肌肉注射": ("route", "IM"),
        "肌注": ("route", "IM"),
        "皮下注射": ("route", "SC"),
        "舌下含服": ("route", "SL"),
    },
    every_hours_prefixes=("每",),
    every_hours_units=("个小时", "小时", "h"),
    is_cjk=True,
)

_SCHEDULE = BaseScheduleNormalizer(CONFIG)
normalizer = Normalizer("schedule", _SCHEDULE)
normalize = _SCHEDULE.normalize
