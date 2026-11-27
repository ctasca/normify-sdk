"""French (fr) advanced math normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._advanced_math_base import (
    AdvancedMathLocaleConfig,
    BaseAdvancedMathNormalizer,
)

CONFIG = AdvancedMathLocaleConfig(
    locale="fr-FR",
    times_cues=("fois", "multiplié par"),
    power_cues=("à la puissance", "puissance", "exposant"),
    operator_phrases={
        "supérieur ou égal à": "≥",
        "inférieur ou égal à": "≤",
        "environ égal à": "≈",
        "différent de": "≠",
        "plus ou moins": "±",
        "supérieur à": ">",
        "inférieur à": "<",
    },
    infinity_words=("infini",),
    partial_words=("dérivée partielle",),
    integral_words=("intégrale",),
    sum_words=("somme",),
    from_words=("de",),
    to_words=("à",),
    of_words=("de",),
    sqrt_cues=("racine carrée de",),
    cbrt_cues=("racine cubique de",),
    ln_cues=("logarithme népérien de", "logarithme naturel de"),
    log_base_cues=("logarithme en base",),
    log_cues=("logarithme de",),
    trig_map={
        "sinus": "sin",
        "cosinus": "cos",
        "tangente": "tan",
        "cotangente": "cot",
    },
    greek_map={
        "alpha": "α",
        "bêta": "β",
        "gamma": "γ",
        "delta": "Δ",
        "epsilon": "ε",
        "thêta": "θ",
        "lambda": "λ",
        "mu": "μ",
        "pi": "π",
        "rhô": "ρ",
        "sigma": "σ",
        "phi": "φ",
        "oméga": "Ω",
    },
    non_math_contexts=(
        re.compile(r"\bversion\s+(?:alpha|bêta)\b", re.IGNORECASE),
        re.compile(r"\boméga-?3\b", re.IGNORECASE),
    ),
)

_ADVANCED_MATH = BaseAdvancedMathNormalizer(CONFIG)
normalizer = Normalizer("advanced_math", _ADVANCED_MATH)
normalize = _ADVANCED_MATH.normalize
