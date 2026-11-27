"""French (fr) money normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._money_base import (
    BaseMoneyNormalizer,
    CurrencyPair,
    MoneyLocaleConfig,
)

CONFIG = MoneyLocaleConfig(
    locale="fr-FR",
    currency_pairs=(
        CurrencyPair(
            symbol="€",
            major_words=("euros", "euro"),
            minor_words=("centimes", "centime"),
        ),
        CurrencyPair(
            symbol="$",
            major_words=("dollars américains", "dollar américain", "dollars", "dollar"),
            minor_words=("cents", "cent"),
        ),
        CurrencyPair(
            symbol="£",
            major_words=("livres sterling", "livre sterling", "livres", "livre"),
            minor_words=("pence", "penny"),
        ),
    ),
    connectors=("et",),
    standalone_minor_map={
        "centimes": "€",
        "centime": "€",
        "cents": "$",
        "cent": "$",
        "pence": "£",
        "penny": "£",
    },
    plain_currency_map={
        "euros": "€",
        "euro": "€",
        "dollars américains": "$",
        "dollar américain": "$",
        "dollars": "$",
        "dollar": "$",
        "livres sterling": "£",
        "livre sterling": "£",
        "livres": "£",
        "livre": "£",
        "yens": "¥",
        "yen": "¥",
        "yuans": "¥",
        "yuan": "¥",
        "francs suisses": "CHF",
        "franc suisse": "CHF",
    },
)

_MONEY = BaseMoneyNormalizer(CONFIG)
normalize = _MONEY.normalize
normalizer = Normalizer("money", _MONEY)
