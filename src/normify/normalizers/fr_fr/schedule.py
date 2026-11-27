"""French (fr) clinical schedule and route normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._schedule_base import BaseScheduleNormalizer, ScheduleLocaleConfig

CONFIG = ScheduleLocaleConfig(
    locale="fr-FR",
    phrase_map={
        "quatre fois par jour": ("frequency", "QID"),
        "4 fois par jour": ("frequency", "QID"),
        "trois fois par jour": ("frequency", "TID"),
        "3 fois par jour": ("frequency", "TID"),
        "deux fois par jour": ("frequency", "BID"),
        "2 fois par jour": ("frequency", "BID"),
        "une fois par jour": ("frequency", "QD"),
        "au besoin": ("frequency", "PRN"),
        "au coucher": ("frequency", "QHS"),
        "un jour sur deux": ("frequency", "QOD"),
        "par voie orale": ("route", "PO"),
        "par la bouche": ("route", "PO"),
        "par voie intraveineuse": ("route", "IV"),
        "en intraveineuse": ("route", "IV"),
        "par voie intramusculaire": ("route", "IM"),
        "en intramusculaire": ("route", "IM"),
        "par voie sous-cutanée": ("route", "SC"),
        "en sous-cutané": ("route", "SC"),
        "par voie sublinguale": ("route", "SL"),
        "sublinguale": ("route", "SL"),
    },
    every_hours_prefixes=("toutes les", "chaque"),
    every_hours_units=("heures", "heure", "h"),
)

_SCHEDULE = BaseScheduleNormalizer(CONFIG)
normalizer = Normalizer("schedule", _SCHEDULE)
normalize = _SCHEDULE.normalize
