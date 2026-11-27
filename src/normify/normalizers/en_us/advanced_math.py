"""English (en) advanced math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._advanced_math_base import (
    AdvancedMathLocaleConfig,
    BaseAdvancedMathNormalizer,
)

CONFIG = AdvancedMathLocaleConfig(
    locale="en-US",
    times_cues=("times", "multiplied by"),
    power_cues=("to the power of", "to the", "raised to the", "raised to"),
    operator_phrases={
        "greater than or equal to": "≥",
        "less than or equal to": "≤",
        "approximately equal to": "≈",
        "not equal to": "≠",
        "plus or minus": "±",
        "greater than": ">",
        "less than": "<",
    },
    infinity_words=("infinity",),
    partial_words=("partial derivative",),
    integral_words=("integral",),
    sum_words=("sum", "summation"),
    from_words=("from",),
    to_words=("to",),
    of_words=("of",),
    sqrt_cues=("square root of", "sqrt of"),
    cbrt_cues=("cube root of", "cubic root of"),
    ln_cues=("natural log of", "natural logarithm of", "ln of"),
    log_base_cues=("log base", "logarithm base"),
    log_cues=("log of", "logarithm of"),
    trig_map={
        "sine": "sin",
        "cosine": "cos",
        "tangent": "tan",
        "secant": "sec",
        "cosecant": "csc",
        "cotangent": "cot",
    },
    greek_map={
        "alpha": "α",
        "beta": "β",
        "gamma": "γ",
        "delta": "Δ",
        "epsilon": "ε",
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
        re.compile(r"\balpha\s+(?:version|release|build|test|male)\b", re.IGNORECASE),
        re.compile(r"\bbeta\s+(?:version|release|build|test|testing|blocker)\b", re.IGNORECASE),
        re.compile(r"\bdelta\s+(?:airlines|force|variant|flight)\b", re.IGNORECASE),
        re.compile(r"\bomega-?3\b", re.IGNORECASE),
        re.compile(r"\btimes\s+square\b", re.IGNORECASE),
        re.compile(r"\broot\s+cause\b", re.IGNORECASE),
        re.compile(r"\blog\s+(?:in|on|out|off|file)\b", re.IGNORECASE),
        re.compile(r"\bintegral\s+part\b", re.IGNORECASE),
    ),
)

_ADVANCED_MATH = BaseAdvancedMathNormalizer(CONFIG)
normalizer = Normalizer("advanced_math", _ADVANCED_MATH)
normalize = _ADVANCED_MATH.normalize
