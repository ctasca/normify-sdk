"""Chinese (zh) spoken email and URL normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._email_url_base import BaseEmailUrlNormalizer, EmailUrlLocaleConfig

CONFIG = EmailUrlLocaleConfig(
    locale="zh-CN",
    at_tokens=("艾特", "at"),
    dot_tokens=("点", "dot"),
    dash_tokens=("横杠", "杠"),
    underscore_tokens=("下划线",),
    slash_tokens=("斜杠", "slash"),
    colon_tokens=("冒号",),
    is_cjk=True,
)

_EMAIL_URL = BaseEmailUrlNormalizer(CONFIG)
normalizer = Normalizer("email_url", _EMAIL_URL)
normalize = _EMAIL_URL.normalize
