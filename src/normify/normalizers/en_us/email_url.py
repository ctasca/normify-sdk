"""English (en) spoken email and URL normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._email_url_base import BaseEmailUrlNormalizer, EmailUrlLocaleConfig

CONFIG = EmailUrlLocaleConfig(
    locale="en-US",
    at_tokens=("at",),
    dot_tokens=("dot",),
    dash_tokens=("dash", "hyphen"),
    underscore_tokens=("underscore",),
    slash_tokens=("forward slash", "slash"),
    colon_tokens=("colon",),
)

_EMAIL_URL = BaseEmailUrlNormalizer(CONFIG)
normalizer = Normalizer("email_url", _EMAIL_URL)
normalize = _EMAIL_URL.normalize
