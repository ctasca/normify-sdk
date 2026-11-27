"""Spanish (es) spoken email and URL normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._email_url_base import BaseEmailUrlNormalizer, EmailUrlLocaleConfig

CONFIG = EmailUrlLocaleConfig(
    locale="es-ES",
    at_tokens=("arroba",),
    dot_tokens=("punto",),
    dash_tokens=("guión", "guion"),
    underscore_tokens=("guión bajo", "guion bajo"),
    slash_tokens=("barra", "slash"),
    colon_tokens=("dos puntos",),
)

_EMAIL_URL = BaseEmailUrlNormalizer(CONFIG)
normalizer = Normalizer("email_url", _EMAIL_URL)
normalize = _EMAIL_URL.normalize
