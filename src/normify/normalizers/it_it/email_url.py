"""Italian (it) spoken email and URL normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._email_url_base import BaseEmailUrlNormalizer, EmailUrlLocaleConfig

CONFIG = EmailUrlLocaleConfig(
    locale="it-IT",
    at_tokens=("chiocciola",),
    dot_tokens=("punto",),
    dash_tokens=("trattino",),
    underscore_tokens=("trattino basso", "underscore"),
    slash_tokens=("barra", "slash"),
    colon_tokens=("due punti",),
)

_EMAIL_URL = BaseEmailUrlNormalizer(CONFIG)
normalizer = Normalizer("email_url", _EMAIL_URL)
normalize = _EMAIL_URL.normalize
