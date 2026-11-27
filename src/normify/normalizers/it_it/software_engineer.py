"""Italian (it) software engineering normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._software_engineer_base import (
    BaseSoftwareEngineerNormalizer,
    SoftwareEngineerLocaleConfig,
)
from normify.normalizers.en_us.software_engineer import _SHARED_ACRONYMS, _SHARED_SPACED

CONFIG = SoftwareEngineerLocaleConfig(
    locale="it-IT",
    snake_cues=("snake case",),
    camel_cues=("camel case",),
    pascal_cues=("pascal case",),
    kebab_cues=("kebab case",),
    screaming_snake_cues=("screaming snake case",),
    stop_words=("a", "in", "su", "per", "con", "e", "o", "da", "adesso"),
    slash_words=("slash", "barra"),
    dot_words=("punto", "dot"),
    colon_words=("due punti", "2 punti"),
    double_dash_cues=("doppio trattino", "dash dash"),
    single_dash_cues=("trattino", "dash"),
    version_cues=("versione",),
    pr_cues=("pull request", "pr"),
    issue_cues=("issue",),
    number_words=("numero",),
    operator_phrases={
        "triplo uguale": "===",
        "doppio uguale": "==",
        "diverso da": "!=",
        "freccia grassa": "=>",
    },
    acronym_map={k: v for k, v in _SHARED_ACRONYMS.items() if k != "rest"},
    spaced_acronyms=_SHARED_SPACED,
    non_dev_contexts=(
        re.compile(r"\bversione\s+dei\s+fatti\b", re.IGNORECASE),
        re.compile(r"\bil\s+punto\s+della\b", re.IGNORECASE),
    ),
)

_SE = BaseSoftwareEngineerNormalizer(CONFIG)
normalizer = Normalizer("software_engineer", _SE)
normalize = _SE.normalize
