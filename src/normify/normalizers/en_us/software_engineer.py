"""English (en) software engineering normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._software_engineer_base import (
    BaseSoftwareEngineerNormalizer,
    SoftwareEngineerLocaleConfig,
)

_SHARED_ACRONYMS = {
    "api": "API",
    "cli": "CLI",
    "json": "JSON",
    "yaml": "YAML",
    "sql": "SQL",
    "uuid": "UUID",
    "jwt": "JWT",
    "http": "HTTP",
    "https": "HTTPS",
    "rest": "REST",
    "grpc": "gRPC",
    "graphql": "GraphQL",
    "oauth": "OAuth",
    "sdk": "SDK",
    "ide": "IDE",
}

_SHARED_SPACED = {
    "a p i": "API",
    "c l i": "CLI",
    "j s o n": "JSON",
    "y a m l": "YAML",
    "s q l": "SQL",
    "u u i d": "UUID",
    "j w t": "JWT",
    "s d k": "SDK",
    "g r p c": "gRPC",
}

CONFIG = SoftwareEngineerLocaleConfig(
    locale="en-US",
    snake_cues=("snake case",),
    camel_cues=("camel case",),
    pascal_cues=("pascal case",),
    kebab_cues=("kebab case",),
    screaming_snake_cues=("screaming snake case", "constant case"),
    stop_words=("to", "in", "on", "for", "with", "and", "or", "is", "are", "from", "now", "please"),
    slash_words=("slash",),
    dot_words=("dot", "point"),
    colon_words=("colon",),
    double_dash_cues=("dash dash", "double dash"),
    single_dash_cues=("dash",),
    version_cues=("version",),
    pr_cues=("pull request", "pr"),
    issue_cues=("issue",),
    number_words=("number",),
    operator_phrases={
        "triple equals": "===",
        "double equals": "==",
        "not equals": "!=",
        "fat arrow": "=>",
        "nullish coalescing": "??",
    },
    acronym_map=_SHARED_ACRONYMS,
    spaced_acronyms=_SHARED_SPACED,
    non_dev_contexts=(
        re.compile(r"\bdot\s+the\s+i\b", re.IGNORECASE),
        re.compile(r"\bdash\s+to\s+the\b", re.IGNORECASE),
        re.compile(r"\bslash\s+the\s+(?:budget|prices|costs)\b", re.IGNORECASE),
        re.compile(r"\bversion\s+of\s+the\b", re.IGNORECASE),
        re.compile(r"\btake\s+a\s+rest\b", re.IGNORECASE),
        re.compile(r"\bthe\s+rest\s+of\b", re.IGNORECASE),
    ),
)

_SE = BaseSoftwareEngineerNormalizer(CONFIG)
normalizer = Normalizer("software_engineer", _SE)
normalize = _SE.normalize
