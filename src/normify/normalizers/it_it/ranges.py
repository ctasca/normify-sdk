"""Italian (it) numeric, currency, unit, time, and weekday range normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._ranges_base import BaseRangesNormalizer, RangesLocaleConfig

CONFIG = RangesLocaleConfig(
    locale="it-IT",
    from_tokens=("da", "tra", "fra"),
    approx_cues=("circa", "intorno a", "all'incirca"),
    to_tokens=("a", "fino a", "e"),
    bare_to_tokens=("fino a",),
    weekday_map={
        "lunedì": "Lun",
        "lunedi": "Lun",
        "martedì": "Mar",
        "martedi": "Mar",
        "mercoledì": "Mer",
        "mercoledi": "Mer",
        "giovedì": "Gio",
        "giovedi": "Gio",
        "venerdì": "Ven",
        "venerdi": "Ven",
        "sabato": "Sab",
        "domenica": "Dom",
    },
)

_RANGES = BaseRangesNormalizer(CONFIG)
normalizer = Normalizer("ranges", _RANGES)
normalize = _RANGES.normalize
