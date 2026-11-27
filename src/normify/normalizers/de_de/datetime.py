"""German (de) datetime normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._datetime_base import BaseDatetimeNormalizer, DatetimeLocaleConfig

CONFIG = DatetimeLocaleConfig(
    locale="de-DE",
    default_date_format="dmy_dot",
    default_time_format="24h",
    month_map={
        "januar": 1,
        "jan": 1,
        "februar": 2,
        "feb": 2,
        "märz": 3,
        "maerz": 3,
        "april": 4,
        "apr": 4,
        "mai": 5,
        "juni": 6,
        "jun": 6,
        "juli": 7,
        "jul": 7,
        "august": 8,
        "aug": 8,
        "september": 9,
        "sept": 9,
        "sep": 9,
        "oktober": 10,
        "okt": 10,
        "november": 11,
        "nov": 11,
        "dezember": 12,
        "dez": 12,
    },
    ordinal_suffixes=(".", "te", "ten", "ste", "sten"),
    dmy_connectors=(),
    am_tokens=("am", "a.m.", "morgens", "vormittags"),
    pm_tokens=("pm", "p.m.", "nachmittags", "abends", "nachts"),
    relative_quarter_tokens=("viertel",),
    relative_half_tokens=(),
    half_before_hour_tokens=("halb",),
    relative_past_tokens=("nach",),
    relative_to_tokens=("vor",),
    time_cues=("um", "gegen"),
    hour_suffix_tokens=("uhr",),
    spoken_24h_connectors=("uhr", "und"),
    explicit_time_connectors=("uhr",),
    zone_map={
        "utc": "UTC",
        "gmt": "UTC",
        "cet": "CET",
        "cest": "CEST",
        "mez": "CET",
        "mesz": "CEST",
        "et": "ET",
        "pt": "PT",
    },
)

_DATETIME = BaseDatetimeNormalizer(CONFIG)
normalizer = Normalizer("datetime", _DATETIME)
normalize = _DATETIME.normalize
