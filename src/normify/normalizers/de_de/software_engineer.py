"""German (de) software engineering normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._software_engineer_base import (
    BaseSoftwareEngineerNormalizer,
    SoftwareEngineerLocaleConfig,
)
from normify.normalizers.en_us.software_engineer import _SHARED_ACRONYMS, _SHARED_SPACED

CONFIG = SoftwareEngineerLocaleConfig(
    locale="de-DE",
    snake_cues=("snake case",),
    camel_cues=("camel case",),
    pascal_cues=("pascal case",),
    kebab_cues=("kebab case",),
    screaming_snake_cues=("screaming snake case",),
    stop_words=("zu", "in", "auf", "für", "mit", "und", "oder", "von", "jetzt"),
    slash_words=("slash", "schrägstrich"),
    dot_words=("punkt", "dot"),
    colon_words=("doppelpunkt",),
    double_dash_cues=("doppelter bindestrich", "dash dash"),
    single_dash_cues=("bindestrich", "dash"),
    version_cues=("version",),
    pr_cues=("pull request", "pr"),
    issue_cues=("issue", "ticket"),
    number_words=("nummer",),
    operator_phrases={
        "dreifach gleich": "===",
        "doppelt gleich": "==",
        "ungleich": "!=",
        "pfeil": "=>",
    },
    acronym_map={k: v for k, v in _SHARED_ACRONYMS.items() if k != "rest"},
    spaced_acronyms=_SHARED_SPACED,
    non_dev_contexts=(
        re.compile(r"\bder\s+Rest\s+des\b", re.IGNORECASE),
        re.compile(r"\bim\s+Punkt\b", re.IGNORECASE),
    ),
)

_SE = BaseSoftwareEngineerNormalizer(CONFIG)
normalizer = Normalizer("software_engineer", _SE)
normalize = _SE.normalize
