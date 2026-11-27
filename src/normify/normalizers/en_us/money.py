"""English (en) money normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._money_base import (
    BaseMoneyNormalizer,
    CurrencyPair,
    MoneyLocaleConfig,
)

CONFIG = MoneyLocaleConfig(
    locale="en-US",
    currency_pairs=(
        CurrencyPair(
            symbol="$",
            major_words=("us dollars", "us dollar", "dollars", "dollar", "bucks", "buck"),
            minor_words=("cents", "cent"),
        ),
        CurrencyPair(
            symbol="£",
            major_words=("pounds sterling", "pound sterling", "pounds", "pound"),
            minor_words=("pence", "penny"),
        ),
        CurrencyPair(
            symbol="€",
            major_words=("euros", "euro"),
            minor_words=("cents", "cent"),
        ),
    ),
    connectors=("and",),
    standalone_minor_map={
        "cents": "$",
        "cent": "$",
        "pence": "£",
        "penny": "£",
    },
    plain_currency_map={
        "us dollars": "$",
        "us dollar": "$",
        "dollars": "$",
        "dollar": "$",
        "bucks": "$",
        "buck": "$",
        "euros": "€",
        "euro": "€",
        "pounds sterling": "£",
        "pound sterling": "£",
        "pounds": "£",
        "pound": "£",
        "yen": "¥",
        "yuan": "¥",
        "swiss francs": "CHF",
        "swiss franc": "CHF",
    },
)

_MONEY = BaseMoneyNormalizer(CONFIG)
normalize = _MONEY.normalize
normalizer = Normalizer("money", _MONEY)
