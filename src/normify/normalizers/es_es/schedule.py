"""Spanish (es) clinical schedule and route normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._schedule_base import BaseScheduleNormalizer, ScheduleLocaleConfig

CONFIG = ScheduleLocaleConfig(
    locale="es-ES",
    phrase_map={
        "cuatro veces al día": ("frequency", "QID"),
        "4 veces al día": ("frequency", "QID"),
        "tres veces al día": ("frequency", "TID"),
        "3 veces al día": ("frequency", "TID"),
        "dos veces al día": ("frequency", "BID"),
        "2 veces al día": ("frequency", "BID"),
        "una vez al día": ("frequency", "QD"),
        "según necesidad": ("frequency", "PRN"),
        "al acostarse": ("frequency", "QHS"),
        "cada dos días": ("frequency", "QOD"),
        "por vía oral": ("route", "PO"),
        "vía oral": ("route", "PO"),
        "por vía intravenosa": ("route", "IV"),
        "intravenosa": ("route", "IV"),
        "por vía intramuscular": ("route", "IM"),
        "intramuscular": ("route", "IM"),
        "por vía subcutánea": ("route", "SC"),
        "subcutánea": ("route", "SC"),
        "por vía sublingual": ("route", "SL"),
        "sublingual": ("route", "SL"),
    },
    every_hours_prefixes=("cada",),
    every_hours_units=("horas", "hora", "h"),
)

_SCHEDULE = BaseScheduleNormalizer(CONFIG)
normalizer = Normalizer("schedule", _SCHEDULE)
normalize = _SCHEDULE.normalize
