"""French (fr) datetime normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._datetime_base import BaseDatetimeNormalizer, DatetimeLocaleConfig

CONFIG = DatetimeLocaleConfig(
    locale="fr-FR",
    default_date_format="dmy",
    default_time_format="24h",
    month_map={
        "janvier": 1,
        "janv": 1,
        "février": 2,
        "fevrier": 2,
        "févr": 2,
        "mars": 3,
        "avril": 4,
        "avr": 4,
        "mai": 5,
        "juin": 6,
        "juillet": 7,
        "juil": 7,
        "août": 8,
        "aout": 8,
        "septembre": 9,
        "sept": 9,
        "octobre": 10,
        "oct": 10,
        "novembre": 11,
        "nov": 11,
        "décembre": 12,
        "decembre": 12,
        "déc": 12,
    },
    day_word_map={"premier": 1},
    ordinal_suffixes=("er", "e"),
    dmy_connectors=("de", "du"),
    am_tokens=("am", "a.m.", "du matin"),
    pm_tokens=("pm", "p.m.", "de l'après-midi", "de l'apres-midi", "du soir"),
    relative_quarter_tokens=("le quart", "quart"),
    relative_half_tokens=("la demie", "demie", "demi"),
    relative_past_tokens=("et",),
    relative_to_tokens=("moins",),
    relative_order="postfix",
    time_cues=("à", "a", "vers"),
    hour_suffix_tokens=("heures", "heure", "h"),
    spoken_24h_connectors=("heures", "heure", "et"),
    explicit_time_connectors=("heures", "heure", "h"),
    zone_map={
        "utc": "UTC",
        "gmt": "UTC",
        "cet": "CET",
        "cest": "CEST",
        "et": "ET",
        "pt": "PT",
    },
)

_DATETIME = BaseDatetimeNormalizer(CONFIG)
normalizer = Normalizer("datetime", _DATETIME)
normalize = _DATETIME.normalize
