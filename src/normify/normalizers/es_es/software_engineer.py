"""Spanish (es) software engineering normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._software_engineer_base import (
    BaseSoftwareEngineerNormalizer,
    SoftwareEngineerLocaleConfig,
)
from normify.normalizers.en_us.software_engineer import _SHARED_ACRONYMS, _SHARED_SPACED

CONFIG = SoftwareEngineerLocaleConfig(
    locale="es-ES",
    snake_cues=("snake case",),
    camel_cues=("camel case",),
    pascal_cues=("pascal case",),
    kebab_cues=("kebab case",),
    screaming_snake_cues=("screaming snake case",),
    stop_words=("a", "en", "sobre", "para", "con", "y", "o", "de", "ahora"),
    slash_words=("slash", "barra"),
    dot_words=("punto", "dot"),
    colon_words=("dos puntos", "2 puntos"),
    double_dash_cues=("doble guion", "dash dash"),
    single_dash_cues=("guion", "dash"),
    version_cues=("versión", "version"),
    pr_cues=("pull request", "pr"),
    issue_cues=("issue",),
    number_words=("número", "numero"),
    operator_phrases={
        "triple igual": "===",
        "doble igual": "==",
        "distinto de": "!=",
        "flecha": "=>",
    },
    acronym_map={k: v for k, v in _SHARED_ACRONYMS.items() if k != "rest"},
    spaced_acronyms=_SHARED_SPACED,
    non_dev_contexts=(
        re.compile(r"\bversión\s+de\s+los\s+hechos\b", re.IGNORECASE),
        re.compile(r"\bpunto\s+de\s+vista\b", re.IGNORECASE),
    ),
)

_SE = BaseSoftwareEngineerNormalizer(CONFIG)
normalizer = Normalizer("software_engineer", _SE)
normalize = _SE.normalize
