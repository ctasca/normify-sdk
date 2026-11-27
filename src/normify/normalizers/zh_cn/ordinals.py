"""Chinese (zh) spoken ordinals normalizer."""

from __future__ import annotations

import re

from normify.normalizer import Normalizer
from normify.normalizers._ordinals_base import (
    BaseOrdinalsNormalizer,
    OrdinalsLocaleConfig,
    OrdinalSpan,
)
from normify.normalizers.zh_cn.math import _ZH_NUM_EXPR, _parse_chinese_number

_ZH_ORDINAL_RE = re.compile(rf"第(?P<num>{_ZH_NUM_EXPR})")

CONFIG = OrdinalsLocaleConfig(
    locale="zh-CN",
    default_prefix="第",
    is_cjk=True,
)


class ChineseOrdinalsNormalizer(BaseOrdinalsNormalizer):
    """Chinese ordinals normalizer converting ``第<chinese_numeral>`` to ``第<digits>``."""

    def _collect_candidates(self, text: str) -> list[OrdinalSpan]:
        candidates: list[OrdinalSpan] = []
        for match in _ZH_ORDINAL_RE.finditer(text):
            val = _parse_chinese_number(match.group("num"))
            if val is None or val < 1:
                continue
            candidates.append(
                OrdinalSpan(
                    start=match.start(),
                    end=match.end(),
                    value=val,
                    prefix="第",
                    suffix="",
                )
            )
        return candidates


_ORDINALS = ChineseOrdinalsNormalizer(CONFIG)
normalizer = Normalizer("ordinals", _ORDINALS)
normalize = _ORDINALS.normalize
