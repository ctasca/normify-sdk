"""Italian (it) money normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._money_base import (
    BaseMoneyNormalizer,
    CurrencyPair,
    MoneyLocaleConfig,
)

CONFIG = MoneyLocaleConfig(
    locale="it-IT",
    currency_pairs=(
        CurrencyPair(
            symbol="€",
            major_words=("euro",),
            minor_words=("centesimi", "centesimo", "cent"),
        ),
        CurrencyPair(
            symbol="$",
            major_words=("dollari americani", "dollaro americano", "dollari", "dollaro"),
            minor_words=("centesimi", "centesimo", "cent"),
        ),
        CurrencyPair(
            symbol="£",
            major_words=("sterline", "sterlina"),
            minor_words=("pence", "penny"),
        ),
    ),
    connectors=("e",),
    standalone_minor_map={
        "centesimi": "€",
        "centesimo": "€",
        "pence": "£",
        "penny": "£",
    },
    plain_currency_map={
        "euro": "€",
        "dollari americani": "$",
        "dollaro americano": "$",
        "dollari": "$",
        "dollaro": "$",
        "sterline": "£",
        "sterlina": "£",
        "yen": "¥",
        "yuan": "¥",
        "franchi svizzeri": "CHF",
        "franco svizzero": "CHF",
    },
)

_MONEY = BaseMoneyNormalizer(CONFIG)
normalize = _MONEY.normalize
normalizer = Normalizer("money", _MONEY)
