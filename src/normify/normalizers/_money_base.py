"""Shared money normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field

from normify.normalizers._base import (
    BaseLocaleConfig,
    ScopedMathNormalizerMixin,
    alt_pattern,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan


def _split_sign(raw_num: str) -> tuple[Literal["", "+", "-"], str]:
    if raw_num.startswith(("+", "-")):
        return cast(Literal["+", "-"], raw_num[0]), raw_num[1:]
    return "", raw_num


class MoneySpan(BaseSpan):
    """Structured monetary amount span."""

    kind: Literal["money"] = "money"
    currency: str = Field(min_length=1)
    amount: str = Field(min_length=1)
    sign: Literal["", "+", "-"] = ""

    def format(self) -> str:
        """Render the normalized monetary amount."""
        return f"{self.sign}{self.currency}{self.amount}"


class CurrencyPair(BaseModel):
    """Major and minor unit vocabulary for a single currency."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(min_length=1)
    major_words: tuple[str, ...] = Field(min_length=1)
    minor_words: tuple[str, ...] = Field(min_length=1)


class MoneyLocaleConfig(BaseLocaleConfig):
    """Declarative monetary normalization configuration for a locale."""

    currency_pairs: tuple[CurrencyPair, ...] = ()
    connectors: tuple[str, ...] = ()
    standalone_minor_map: dict[str, str] = Field(default_factory=dict)
    plain_currency_map: dict[str, str] = Field(default_factory=dict)
    is_cjk: bool = False


class BaseMoneyNormalizer(ScopedMathNormalizerMixin[MoneySpan]):
    """Single-source-of-truth money normalizer driven by ``MoneyLocaleConfig``."""

    def __init__(self, config: MoneyLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False
        self._minor_lower = {k.lower(): v for k, v in config.standalone_minor_map.items()}
        self._plain_lower = {k.lower(): v for k, v in config.plain_currency_map.items()}

        sep = r"\s*" if config.is_cjk else r"\s+"
        if config.connectors:
            conn_alt = "|".join(re.escape(c) for c in config.connectors)
            mid_sep = rf"(?:{sep}(?:{conn_alt}))?{sep}"
        else:
            mid_sep = sep

        self._pair_patterns: list[tuple[re.Pattern[str], str]] = []
        for pair in config.currency_pairs:
            maj_alt = alt_pattern(pair.major_words)
            min_alt = "|".join(
                re.escape(w) for w in sorted(pair.minor_words, key=len, reverse=True)
            )
            if config.is_cjk:
                pat = re.compile(
                    rf"(?P<major>[+-]?\d+){sep}(?:{maj_alt}){mid_sep}"
                    rf"(?P<minor>\d+){sep}(?:{min_alt})"
                )
            else:
                pat = re.compile(
                    rf"(?<![\w.])(?P<major>[+-]?\d+){sep}(?:{maj_alt}){mid_sep}"
                    rf"(?P<minor>\d+){sep}(?:{min_alt})\b",
                    re.IGNORECASE,
                )
            self._pair_patterns.append((pat, pair.symbol))

        if config.standalone_minor_map:
            smin_alt = "|".join(
                re.escape(k) for k in sorted(config.standalone_minor_map, key=len, reverse=True)
            )
            if config.is_cjk:
                self._standalone_minor_re: re.Pattern[str] | None = re.compile(
                    rf"(?P<minor>[+-]?\d+){sep}(?P<unit>{smin_alt})"
                )
            else:
                self._standalone_minor_re = re.compile(
                    rf"(?<![\w.])(?P<minor>[+-]?\d+){sep}(?P<unit>{smin_alt})\b",
                    re.IGNORECASE,
                )
        else:
            self._standalone_minor_re = None

        if config.plain_currency_map:
            curr_alt = "|".join(
                re.escape(k) for k in sorted(config.plain_currency_map, key=len, reverse=True)
            )
            num_expr = r"(?P<num>[+-]?\d+(?:\.\d+)?)"
            if config.is_cjk:
                self._num_curr_re: re.Pattern[str] | None = re.compile(
                    rf"{num_expr}{sep}(?P<curr>{curr_alt})"
                )
                self._curr_num_re: re.Pattern[str] | None = re.compile(
                    rf"(?P<curr>{curr_alt}){sep}{num_expr}"
                )
            else:
                self._num_curr_re = re.compile(
                    rf"(?<![\w.]){num_expr}{sep}(?P<curr>{curr_alt})\b",
                    re.IGNORECASE,
                )
                self._curr_num_re = re.compile(
                    rf"\b(?P<curr>{curr_alt}){sep}{num_expr}(?![\w.])",
                    re.IGNORECASE,
                )
        else:
            self._num_curr_re = None
            self._curr_num_re = None

    def format_span(self, span: MoneySpan) -> str:
        """Format a ``MoneySpan`` into its string representation."""
        return span.format()

    def _collect_candidates(self, text: str) -> list[MoneySpan]:
        candidates: list[MoneySpan] = []

        for pattern, symbol in self._pair_patterns:
            for match in pattern.finditer(text):
                sign, major_digits = _split_sign(match.group("major"))
                total_cents = int(major_digits) * 100 + int(match.group("minor"))
                candidates.append(
                    MoneySpan(
                        start=match.start(),
                        end=match.end(),
                        currency=symbol,
                        amount=f"{total_cents // 100}.{total_cents % 100:02d}",
                        sign=sign,
                    )
                )

        if self._standalone_minor_re is not None:
            for match in self._standalone_minor_re.finditer(text):
                sign, minor_digits = _split_sign(match.group("minor"))
                cents = int(minor_digits)
                symbol = self._minor_lower[match.group("unit").lower()]
                candidates.append(
                    MoneySpan(
                        start=match.start(),
                        end=match.end(),
                        currency=symbol,
                        amount=f"{cents // 100}.{cents % 100:02d}",
                        sign=sign,
                    )
                )

        for curr_pattern in (self._num_curr_re, self._curr_num_re):
            if curr_pattern is None:
                continue
            for match in curr_pattern.finditer(text):
                sign, amount = _split_sign(match.group("num"))
                symbol = self._plain_lower[match.group("curr").lower()]
                candidates.append(
                    MoneySpan(
                        start=match.start(),
                        end=match.end(),
                        currency=symbol,
                        amount=amount,
                        sign=sign,
                    )
                )

        return candidates

    def extract_spans(self, text: str) -> list[MoneySpan]:
        """Extract validated ``MoneySpan`` models from ``text`` in left-to-right order."""
        candidates = self._collect_candidates(text)
        spans: list[MoneySpan] = []
        occupied: list[tuple[int, int]] = []
        for cand in sorted(candidates, key=lambda s: (-(s.end - s.start), s.start)):
            if _overlaps(cand.start, cand.end, occupied):
                continue
            occupied.append((cand.start, cand.end))
            spans.append(cand)
        return sorted(spans, key=lambda s: s.start)
