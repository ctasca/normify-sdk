"""Italian (it) datetime normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._datetime_base import BaseDatetimeNormalizer, DatetimeLocaleConfig

CONFIG = DatetimeLocaleConfig(
    locale="it-IT",
    default_date_format="dmy",
    default_time_format="24h",
    month_map={
        "gennaio": 1,
        "gen": 1,
        "febbraio": 2,
        "feb": 2,
        "marzo": 3,
        "mar": 3,
        "aprile": 4,
        "apr": 4,
        "maggio": 5,
        "mag": 5,
        "giugno": 6,
        "giu": 6,
        "luglio": 7,
        "lug": 7,
        "agosto": 8,
        "ago": 8,
        "settembre": 9,
        "set": 9,
        "ottobre": 10,
        "ott": 10,
        "novembre": 11,
        "nov": 11,
        "dicembre": 12,
        "dic": 12,
    },
    day_word_map={"primo": 1},
    ordinal_suffixes=("°", "º"),
    dmy_connectors=("di", "del", "d'"),
    am_tokens=("am", "a.m.", "di mattina", "del mattino", "della mattina"),
    pm_tokens=(
        "pm",
        "p.m.",
        "del pomeriggio",
        "di pomeriggio",
        "di sera",
        "della sera",
        "di notte",
    ),
    relative_quarter_tokens=("un quarto", "quarto"),
    relative_half_tokens=("mezza", "mezzo"),
    relative_past_tokens=("e",),
    relative_to_tokens=("meno",),
    relative_order="postfix",
    time_cues=("alle", "ore", "all'una", "verso le"),
    hour_suffix_tokens=("ore",),
    spoken_24h_connectors=("e",),
    explicit_time_connectors=("ore", "h"),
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
