"""Italian (it) advanced math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._advanced_math_base import (
    AdvancedMathLocaleConfig,
    BaseAdvancedMathNormalizer,
)

CONFIG = AdvancedMathLocaleConfig(
    locale="it-IT",
    times_cues=("per", "moltiplicato per"),
    power_cues=("alla potenza di", "elevato alla", "alla"),
    operator_phrases={
        "maggiore o uguale a": "≥",
        "minore o uguale a": "≤",
        "circa uguale a": "≈",
        "diverso da": "≠",
        "più o meno": "±",
        "maggiore di": ">",
        "minore di": "<",
    },
    infinity_words=("infinito",),
    partial_words=("derivata parziale",),
    integral_words=("integrale",),
    sum_words=("sommatoria", "somma"),
    from_words=("da",),
    to_words=("a",),
    of_words=("di",),
    sqrt_cues=("radice quadrata di",),
    cbrt_cues=("radice cubica di",),
    ln_cues=("logaritmo naturale di",),
    log_base_cues=("logaritmo in base",),
    log_cues=("logaritmo di",),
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
        "epsilon": "ε",
        "teta": "θ",
        "theta": "θ",
        "lambda": "λ",
        "mu": "μ",
        "pi greco": "π",
        "ro": "ρ",
        "sigma": "σ",
        "phi": "φ",
        "omega": "Ω",
    },
    non_math_contexts=(
        re.compile(r"\bversione\s+(?:alfa|beta)\b", re.IGNORECASE),
        re.compile(r"\bomega-?3\b", re.IGNORECASE),
        re.compile(r"\bparte\s+integrale\b", re.IGNORECASE),
    ),
)

_ADVANCED_MATH = BaseAdvancedMathNormalizer(CONFIG)
normalizer = Normalizer("advanced_math", _ADVANCED_MATH)
normalize = _ADVANCED_MATH.normalize
