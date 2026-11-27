"""French (fr) spoken email and URL normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._email_url_base import BaseEmailUrlNormalizer, EmailUrlLocaleConfig

CONFIG = EmailUrlLocaleConfig(
    locale="fr-FR",
    at_tokens=("arobase",),
    dot_tokens=("point",),
    dash_tokens=("tiret",),
    underscore_tokens=("tiret bas", "underscore"),
    slash_tokens=("barre oblique", "slash"),
    colon_tokens=("deux-points", "deux points"),
)

_EMAIL_URL = BaseEmailUrlNormalizer(CONFIG)
normalizer = Normalizer("email_url", _EMAIL_URL)
normalize = _EMAIL_URL.normalize
