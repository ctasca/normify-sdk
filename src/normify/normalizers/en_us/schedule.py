"""English (en) clinical schedule and route normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._schedule_base import BaseScheduleNormalizer, ScheduleLocaleConfig

CONFIG = ScheduleLocaleConfig(
    locale="en-US",
    phrase_map={
        "four times a day": ("frequency", "QID"),
        "four times daily": ("frequency", "QID"),
        "4 times a day": ("frequency", "QID"),
        "4 times daily": ("frequency", "QID"),
        "three times a day": ("frequency", "TID"),
        "three times daily": ("frequency", "TID"),
        "3 times a day": ("frequency", "TID"),
        "3 times daily": ("frequency", "TID"),
        "twice a day": ("frequency", "BID"),
        "twice daily": ("frequency", "BID"),
        "2 times a day": ("frequency", "BID"),
        "2 times daily": ("frequency", "BID"),
        "once a day": ("frequency", "QD"),
        "once daily": ("frequency", "QD"),
        "as needed": ("frequency", "PRN"),
        "at bedtime": ("frequency", "QHS"),
        "every other day": ("frequency", "QOD"),
        "by mouth": ("route", "PO"),
        "orally": ("route", "PO"),
        "intravenously": ("route", "IV"),
        "intravenous": ("route", "IV"),
        "intramuscularly": ("route", "IM"),
        "intramuscular": ("route", "IM"),
        "subcutaneously": ("route", "SC"),
        "subcutaneous": ("route", "SC"),
        "sublingually": ("route", "SL"),
        "sublingual": ("route", "SL"),
    },
    every_hours_prefixes=("every",),
    every_hours_units=("hours", "hour", "h"),
)

_SCHEDULE = BaseScheduleNormalizer(CONFIG)
normalizer = Normalizer("schedule", _SCHEDULE)
normalize = _SCHEDULE.normalize
