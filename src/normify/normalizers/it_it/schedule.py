"""Italian (it) clinical schedule and route normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._schedule_base import BaseScheduleNormalizer, ScheduleLocaleConfig

CONFIG = ScheduleLocaleConfig(
    locale="it-IT",
    phrase_map={
        "quattro volte al giorno": ("frequency", "QID"),
        "4 volte al giorno": ("frequency", "QID"),
        "tre volte al giorno": ("frequency", "TID"),
        "3 volte al giorno": ("frequency", "TID"),
        "due volte al giorno": ("frequency", "BID"),
        "2 volte al giorno": ("frequency", "BID"),
        "una volta al giorno": ("frequency", "QD"),
        "al bisogno": ("frequency", "PRN"),
        "prima di coricarsi": ("frequency", "QHS"),
        "a giorni alterni": ("frequency", "QOD"),
        "per via orale": ("route", "PO"),
        "per bocca": ("route", "PO"),
        "per via endovenosa": ("route", "IV"),
        "endovena": ("route", "IV"),
        "per via intramuscolare": ("route", "IM"),
        "intramuscolo": ("route", "IM"),
        "per via sottocutanea": ("route", "SC"),
        "sottocute": ("route", "SC"),
        "per via sublinguale": ("route", "SL"),
        "sublinguale": ("route", "SL"),
    },
    every_hours_prefixes=("ogni",),
    every_hours_units=("ore", "ora", "h"),
)

_SCHEDULE = BaseScheduleNormalizer(CONFIG)
normalizer = Normalizer("schedule", _SCHEDULE)
normalize = _SCHEDULE.normalize
