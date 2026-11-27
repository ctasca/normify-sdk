"""Spanish (es) money normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._money_base import (
    BaseMoneyNormalizer,
    CurrencyPair,
    MoneyLocaleConfig,
)

CONFIG = MoneyLocaleConfig(
    locale="es-ES",
    currency_pairs=(
        CurrencyPair(
            symbol="€",
            major_words=("euros", "euro"),
            minor_words=("céntimos", "centimos", "céntimo", "centimo"),
        ),
        CurrencyPair(
            symbol="$",
            major_words=(
                "dólares americanos",
                "dólar americano",
                "dólares",
                "dolares",
                "dólar",
                "dolar",
            ),
            minor_words=("centavos", "centavo"),
        ),
        CurrencyPair(
            symbol="£",
            major_words=("libras esterlinas", "libra esterlina", "libras", "libra"),
            minor_words=("peniques", "penique", "pence"),
        ),
    ),
    connectors=("y",),
    standalone_minor_map={
        "céntimos": "€",
        "centimos": "€",
        "céntimo": "€",
        "centimo": "€",
        "centavos": "$",
        "centavo": "$",
        "peniques": "£",
        "penique": "£",
    },
    plain_currency_map={
        "euros": "€",
        "euro": "€",
        "dólares americanos": "$",
        "dólar americano": "$",
        "dólares": "$",
        "dolares": "$",
        "dólar": "$",
        "dolar": "$",
        "libras esterlinas": "£",
        "libra esterlina": "£",
        "libras": "£",
        "libra": "£",
        "yenes": "¥",
        "yen": "¥",
        "yuanes": "¥",
        "yuan": "¥",
        "francos suizos": "CHF",
        "franco suizo": "CHF",
    },
)

_MONEY = BaseMoneyNormalizer(CONFIG)
normalize = _MONEY.normalize
normalizer = Normalizer("money", _MONEY)
