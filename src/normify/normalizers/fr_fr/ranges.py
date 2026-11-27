"""French (fr) numeric, currency, unit, time, and weekday range normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._ranges_base import BaseRangesNormalizer, RangesLocaleConfig

CONFIG = RangesLocaleConfig(
    locale="fr-FR",
    from_tokens=("de", "du", "entre"),
    approx_cues=("environ", "à peu près"),
    to_tokens=("à", "a", "au", "jusqu'à", "et"),
    bare_to_tokens=("jusqu'à",),
    weekday_map={
        "lundi": "Lun",
        "mardi": "Mar",
        "mercredi": "Mer",
        "jeudi": "Jeu",
        "vendredi": "Ven",
        "samedi": "Sam",
        "dimanche": "Dim",
    },
)

_RANGES = BaseRangesNormalizer(CONFIG)
normalizer = Normalizer("ranges", _RANGES)
normalize = _RANGES.normalize
