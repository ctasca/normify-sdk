"""German (de) advanced math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._advanced_math_base import (
    AdvancedMathLocaleConfig,
    BaseAdvancedMathNormalizer,
)

CONFIG = AdvancedMathLocaleConfig(
    locale="de-DE",
    times_cues=("mal", "multipliziert mit"),
    power_cues=("hoch",),
    operator_phrases={
        "größer oder gleich": "≥",
        "kleiner oder gleich": "≤",
        "ungefähr gleich": "≈",
        "ungleich": "≠",
        "plus oder minus": "±",
        "größer als": ">",
        "kleiner als": "<",
    },
    infinity_words=("unendlich",),
    partial_words=("partielle Ableitung",),
    integral_words=("Integral",),
    sum_words=("Summe",),
    from_words=("von",),
    to_words=("bis",),
    of_words=("von",),
    sqrt_cues=("Quadratwurzel aus",),
    cbrt_cues=("Kubikwurzel aus",),
    ln_cues=("natürlicher Logarithmus von",),
    log_base_cues=("Logarithmus zur Basis",),
    log_cues=("Logarithmus von",),
    trig_map={
        "Sinus": "sin",
        "Kosinus": "cos",
        "Tangens": "tan",
        "Kotangens": "cot",
    },
    greek_map={
        "Alpha": "α",
        "Beta": "β",
        "Gamma": "γ",
        "Delta": "Δ",
        "Epsilon": "ε",
        "Theta": "θ",
        "Lambda": "λ",
        "My": "μ",
        "Pi": "π",
        "Rho": "ρ",
        "Sigma": "σ",
        "Phi": "φ",
        "Omega": "Ω",
    },
    non_math_contexts=(
        re.compile(r"\b(?:Alpha|Beta)-Version\b", re.IGNORECASE),
        re.compile(r"\bOmega-?3\b", re.IGNORECASE),
    ),
)

_ADVANCED_MATH = BaseAdvancedMathNormalizer(CONFIG)
normalizer = Normalizer("advanced_math", _ADVANCED_MATH)
normalize = _ADVANCED_MATH.normalize
