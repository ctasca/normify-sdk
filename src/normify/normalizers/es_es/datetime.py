"""Spanish (es) datetime normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._datetime_base import BaseDatetimeNormalizer, DatetimeLocaleConfig

CONFIG = DatetimeLocaleConfig(
    locale="es-ES",
    default_date_format="dmy",
    default_time_format="24h",
    month_map={
        "enero": 1,
        "ene": 1,
        "febrero": 2,
        "feb": 2,
        "marzo": 3,
        "mar": 3,
        "abril": 4,
        "abr": 4,
        "mayo": 5,
        "may": 5,
        "junio": 6,
        "jun": 6,
        "julio": 7,
        "jul": 7,
        "agosto": 8,
        "ago": 8,
        "septiembre": 9,
        "setiembre": 9,
        "sept": 9,
        "sep": 9,
        "octubre": 10,
        "oct": 10,
        "noviembre": 11,
        "nov": 11,
        "diciembre": 12,
        "dic": 12,
    },
    day_word_map={"primero": 1},
    ordinal_suffixes=("º", "°"),
    dmy_connectors=("de", "del"),
    am_tokens=("am", "a.m.", "de la mañana", "de la manana", "de la madrugada"),
    pm_tokens=("pm", "p.m.", "de la tarde", "de la noche"),
    relative_quarter_tokens=("cuarto",),
    relative_half_tokens=("media",),
    relative_past_tokens=("y",),
    relative_to_tokens=("menos",),
    relative_order="postfix",
    time_cues=("a las", "a la", "las", "la"),
    hour_suffix_tokens=("horas", "hora"),
    spoken_24h_connectors=("y",),
    explicit_time_connectors=("horas", "hora", "h"),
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
