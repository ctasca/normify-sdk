"""French (fr) software engineering normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._software_engineer_base import (
    BaseSoftwareEngineerNormalizer,
    SoftwareEngineerLocaleConfig,
)
from normify.normalizers.en_us.software_engineer import _SHARED_ACRONYMS, _SHARED_SPACED

CONFIG = SoftwareEngineerLocaleConfig(
    locale="fr-FR",
    snake_cues=("snake case",),
    camel_cues=("camel case",),
    pascal_cues=("pascal case",),
    kebab_cues=("kebab case",),
    screaming_snake_cues=("screaming snake case",),
    stop_words=("à", "en", "sur", "pour", "avec", "et", "ou", "de", "maintenant"),
    slash_words=("slash", "barre"),
    dot_words=("point", "dot"),
    colon_words=("deux-points", "deux points", "2 points"),
    double_dash_cues=("double tiret", "dash dash"),
    single_dash_cues=("tiret", "dash"),
    version_cues=("version",),
    pr_cues=("pull request", "pr"),
    issue_cues=("issue", "ticket"),
    number_words=("numéro",),
    operator_phrases={
        "triple égal": "===",
        "double égal": "==",
        "différent de": "!=",
        "flèche": "=>",
    },
    acronym_map={k: v for k, v in _SHARED_ACRONYMS.items() if k != "rest"},
    spaced_acronyms=_SHARED_SPACED,
    non_dev_contexts=(
        re.compile(r"\bversion\s+de\s+l'histoire\b", re.IGNORECASE),
        re.compile(r"\ble\s+point\s+de\b", re.IGNORECASE),
    ),
)

_SE = BaseSoftwareEngineerNormalizer(CONFIG)
normalizer = Normalizer("software_engineer", _SE)
normalize = _SE.normalize
