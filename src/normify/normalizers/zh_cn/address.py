"""Chinese (zh) postal address normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._address_base import AddressLocaleConfig, BaseAddressNormalizer

CONFIG = AddressLocaleConfig(
    locale="zh-CN",
    is_cjk=True,
    street_order="cjk",
    non_address_contexts=(re.compile(r"一路顺风"),),
)

_ADDRESS = BaseAddressNormalizer(CONFIG)
normalizer = Normalizer("address", _ADDRESS)
normalize = _ADDRESS.normalize
