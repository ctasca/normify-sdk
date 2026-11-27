"""Spanish (es) numeric, currency, unit, time, and weekday range normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._ranges_base import BaseRangesNormalizer, RangesLocaleConfig

CONFIG = RangesLocaleConfig(
    locale="es-ES",
    from_tokens=("de", "desde", "entre"),
    approx_cues=("aproximadamente", "cerca de", "unos"),
    to_tokens=("a", "hasta", "y"),
    bare_to_tokens=("hasta",),
    weekday_map={
        "lunes": "Lun",
        "martes": "Mar",
        "miércoles": "Mié",
        "miercoles": "Mié",
        "jueves": "Jue",
        "viernes": "Vie",
        "sábado": "Sáb",
        "sabado": "Sáb",
        "domingo": "Dom",
    },
)

_RANGES = BaseRangesNormalizer(CONFIG)
normalizer = Normalizer("ranges", _RANGES)
normalize = _RANGES.normalize
