"""German (de) clinical schedule and route normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._schedule_base import BaseScheduleNormalizer, ScheduleLocaleConfig

CONFIG = ScheduleLocaleConfig(
    locale="de-DE",
    phrase_map={
        "viermal täglich": ("frequency", "QID"),
        "4-mal täglich": ("frequency", "QID"),
        "dreimal täglich": ("frequency", "TID"),
        "3-mal täglich": ("frequency", "TID"),
        "zweimal täglich": ("frequency", "BID"),
        "2-mal täglich": ("frequency", "BID"),
        "einmal täglich": ("frequency", "QD"),
        "bei Bedarf": ("frequency", "PRN"),
        "zur Nacht": ("frequency", "QHS"),
        "vor dem Schlafengehen": ("frequency", "QHS"),
        "jeden zweiten Tag": ("frequency", "QOD"),
        "über den Mund": ("route", "PO"),
        "oral": ("route", "PO"),
        "intravenös": ("route", "IV"),
        "intramuskulär": ("route", "IM"),
        "subkutan": ("route", "SC"),
        "sublingual": ("route", "SL"),
    },
    every_hours_prefixes=("alle", "jede"),
    every_hours_units=("stunden", "stunde", "h"),
)

_SCHEDULE = BaseScheduleNormalizer(CONFIG)
normalizer = Normalizer("schedule", _SCHEDULE)
normalize = _SCHEDULE.normalize
