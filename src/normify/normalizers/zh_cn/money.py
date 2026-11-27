"""Chinese (zh) money normalizer."""

from __future__ import annotations

import re

from normify.normalizer import Normalizer
from normify.normalizers._money_base import (
    BaseMoneyNormalizer,
    CurrencyPair,
    MoneyLocaleConfig,
    MoneySpan,
    _split_sign,
)

_ZH_CNY_FULL_RE = re.compile(
    r"(?:人民币\s*)?(?P<yuan>[+-]?\d+)\s*[元块]\s*(?P<jiao>\d+)\s*[角毛](?:\s*(?P<fen>\d+)\s*分)?"
)
_ZH_JIAO_RE = re.compile(r"(?P<jiao>[+-]?\d+)\s*[角毛](?:\s*(?P<fen>\d+)\s*分)?")
_ZH_RMB_WRAPPED_RE = re.compile(r"人民币\s*(?P<num>[+-]?\d+(?:\.\d+)?)\s*[元块]")

CONFIG = MoneyLocaleConfig(
    locale="zh-CN",
    currency_pairs=(
        CurrencyPair(
            symbol="$",
            major_words=("美元", "美金"),
            minor_words=("美分",),
        ),
        CurrencyPair(
            symbol="€",
            major_words=("欧元",),
            minor_words=("欧分",),
        ),
        CurrencyPair(
            symbol="¥",
            major_words=("元", "块", "人民币"),
            minor_words=("分",),
        ),
    ),
    standalone_minor_map={
        "美分": "$",
        "欧分": "€",
        "分": "¥",
    },
    plain_currency_map={
        "美元": "$",
        "美金": "$",
        "欧元": "€",
        "英镑": "£",
        "日元": "¥",
        "人民币": "¥",
        "元": "¥",
        "块": "¥",
        "瑞士法郎": "CHF",
    },
    is_cjk=True,
)


class ChineseMoneyNormalizer(BaseMoneyNormalizer):
    """Money normalizer supporting Chinese ``元/块 + 角/毛 + 分`` amounts."""

    def _collect_candidates(self, text: str) -> list[MoneySpan]:
        candidates = [
            s
            for s in super()._collect_candidates(text)
            if not (
                text[s.end - 1 : s.end] == "分"
                and s.start > 0
                and text[: s.start].rstrip().endswith(("点", "时", "."))
            )
        ]

        for match in _ZH_RMB_WRAPPED_RE.finditer(text):
            sign, amount = _split_sign(match.group("num"))
            candidates.append(
                MoneySpan(
                    start=match.start(),
                    end=match.end(),
                    currency="¥",
                    amount=amount,
                    sign=sign,
                )
            )

        for match in _ZH_CNY_FULL_RE.finditer(text):
            sign, yuan_digits = _split_sign(match.group("yuan"))
            jiao_val = int(match.group("jiao"))
            fen_val = int(match.group("fen") or 0)
            total_cents = int(yuan_digits) * 100 + jiao_val * 10 + fen_val
            candidates.append(
                MoneySpan(
                    start=match.start(),
                    end=match.end(),
                    currency="¥",
                    amount=f"{total_cents // 100}.{total_cents % 100:02d}",
                    sign=sign,
                )
            )

        for match in _ZH_JIAO_RE.finditer(text):
            sign, jiao_digits = _split_sign(match.group("jiao"))
            fen_val = int(match.group("fen") or 0)
            total_cents = int(jiao_digits) * 10 + fen_val
            candidates.append(
                MoneySpan(
                    start=match.start(),
                    end=match.end(),
                    currency="¥",
                    amount=f"{total_cents // 100}.{total_cents % 100:02d}",
                    sign=sign,
                )
            )

        return candidates


_MONEY = ChineseMoneyNormalizer(CONFIG)
normalize = _MONEY.normalize
normalizer = Normalizer("money", _MONEY)
