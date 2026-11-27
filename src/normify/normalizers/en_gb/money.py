"""British English (en-GB) money normalizer (£ / quid / pence)."""

from normify.normalizer import Normalizer
from normify.normalizers._money_base import BaseMoneyNormalizer, CurrencyPair
from normify.normalizers.en_us.money import CONFIG as _EN_US_CONFIG

CONFIG = _EN_US_CONFIG.model_copy(
    update={
        "locale": "en-GB",
        "currency_pairs": (
            CurrencyPair(
                symbol="£",
                major_words=(
                    "pounds sterling",
                    "pound sterling",
                    "pounds",
                    "pound",
                    "quid",
                ),
                minor_words=("pence", "penny", "p"),
            ),
            *(pair for pair in _EN_US_CONFIG.currency_pairs if pair.symbol != "£"),
        ),
        "standalone_minor_map": {
            **_EN_US_CONFIG.standalone_minor_map,
            "p": "£",
        },
        "plain_currency_map": {
            **_EN_US_CONFIG.plain_currency_map,
            "quid": "£",
        },
    }
)

_MONEY = BaseMoneyNormalizer(CONFIG)
normalizer = Normalizer("money", _MONEY)
normalize = _MONEY.normalize
