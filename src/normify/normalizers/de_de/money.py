"""German (de) money normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._money_base import (
    BaseMoneyNormalizer,
    CurrencyPair,
    MoneyLocaleConfig,
)

CONFIG = MoneyLocaleConfig(
    locale="de-DE",
    currency_pairs=(
        CurrencyPair(
            symbol="€",
            major_words=("euro",),
            minor_words=("cent",),
        ),
        CurrencyPair(
            symbol="$",
            major_words=("us-dollar", "dollar"),
            minor_words=("cent",),
        ),
        CurrencyPair(
            symbol="£",
            major_words=("pfund",),
            minor_words=("pence", "penny"),
        ),
    ),
    connectors=("und",),
    standalone_minor_map={
        "cent": "€",
        "pence": "£",
        "penny": "£",
    },
    plain_currency_map={
        "euro": "€",
        "us-dollar": "$",
        "dollar": "$",
        "pfund": "£",
        "yen": "¥",
        "yuan": "¥",
        "schweizer franken": "CHF",
        "franken": "CHF",
    },
)

_MONEY = BaseMoneyNormalizer(CONFIG)
normalize = _MONEY.normalize
normalizer = Normalizer("money", _MONEY)
