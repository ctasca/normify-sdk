"""German (de) spoken email and URL normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._email_url_base import BaseEmailUrlNormalizer, EmailUrlLocaleConfig

CONFIG = EmailUrlLocaleConfig(
    locale="de-DE",
    at_tokens=("ät", "at"),
    dot_tokens=("punkt",),
    dash_tokens=("bindestrich", "minus"),
    underscore_tokens=("unterstrich",),
    slash_tokens=("schrägstrich", "slash"),
    colon_tokens=("doppelpunkt",),
)

_EMAIL_URL = BaseEmailUrlNormalizer(CONFIG)
normalizer = Normalizer("email_url", _EMAIL_URL)
normalize = _EMAIL_URL.normalize
