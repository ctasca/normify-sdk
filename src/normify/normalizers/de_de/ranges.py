"""German (de) numeric, currency, unit, time, and weekday range normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._ranges_base import BaseRangesNormalizer, RangesLocaleConfig

CONFIG = RangesLocaleConfig(
    locale="de-DE",
    from_tokens=("von", "zwischen"),
    approx_cues=("etwa", "ungefähr", "circa", "ca."),
    to_tokens=("bis", "und"),
    bare_to_tokens=("bis",),
    weekday_map={
        "montag": "Mo",
        "dienstag": "Di",
        "mittwoch": "Mi",
        "donnerstag": "Do",
        "freitag": "Fr",
        "samstag": "Sa",
        "sonntag": "So",
    },
)

_RANGES = BaseRangesNormalizer(CONFIG)
normalizer = Normalizer("ranges", _RANGES)
normalize = _RANGES.normalize
