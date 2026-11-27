"""Spanish (es) advanced math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._advanced_math_base import (
    AdvancedMathLocaleConfig,
    BaseAdvancedMathNormalizer,
)

CONFIG = AdvancedMathLocaleConfig(
    locale="es-ES",
    times_cues=("por", "multiplicado por"),
    power_cues=("elevado a la", "a la potencia de", "a la"),
    operator_phrases={
        "mayor o igual que": "≥",
        "menor o igual que": "≤",
        "aproximadamente igual a": "≈",
        "distinto de": "≠",
        "más o menos": "±",
        "mayor que": ">",
        "menor que": "<",
    },
    infinity_words=("infinito",),
    partial_words=("derivada parcial",),
    integral_words=("integral",),
    sum_words=("sumatoria", "suma"),
    from_words=("desde", "de"),
    to_words=("hasta", "a"),
    of_words=("de",),
    sqrt_cues=("raíz cuadrada de",),
    cbrt_cues=("raíz cúbica de",),
    ln_cues=("logaritmo natural de",),
    log_base_cues=("logaritmo en base",),
    log_cues=("logaritmo de",),
    trig_map={
        "seno": "sin",
        "coseno": "cos",
        "tangente": "tan",
        "cotangente": "cot",
    },
    greek_map={
        "alfa": "α",
        "beta": "β",
        "gamma": "γ",
        "delta": "Δ",
        "épsilon": "ε",
        "theta": "θ",
        "lambda": "λ",
        "mu": "μ",
        "pi": "π",
        "rho": "ρ",
        "sigma": "σ",
        "phi": "φ",
        "omega": "Ω",
    },
    non_math_contexts=(
        re.compile(r"\bversión\s+(?:alfa|beta)\b", re.IGNORECASE),
        re.compile(r"\bomega-?3\b", re.IGNORECASE),
    ),
)

_ADVANCED_MATH = BaseAdvancedMathNormalizer(CONFIG)
normalizer = Normalizer("advanced_math", _ADVANCED_MATH)
normalize = _ADVANCED_MATH.normalize
