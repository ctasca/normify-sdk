"""Shared numeric, currency, unit, time, and weekday range normalizer engine."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from normify.normalizers._base import (
    BaseLocaleConfig,
    SpanNormalizerMixin,
    select_non_overlapping,
)
from normify.normalizers._base import (
    alt_pattern as _alt,
)
from normify.normalizers.schemas import BaseSpan

_UNIT_SUFFIX_ALT = (
    r"km/h|mph|m/s|km²|m²|cm²|mm²|m³|cm³|kWh|Wh|kJ|kcal|cal|kPa|MPa|Pa|bar|psi|"
    r"GHz|MHz|kHz|Hz|mV|kV|mA|kΩ|MΩ|bpm|Gbps|Mbps|kbps|km|cm|mm|µm|nm|mi|yd|ft|in|"
    r"kg|mg|µg|lb|oz|mL|dL|cL|µL|gal|pt|min|yr|wk|mo|ms|ns|µs|GB|MB|TB|KB|PB|"
    r"nmi|kn|ha|ac|g|m|L|s|h|d|W|kW|MW|J|V|A|Ω|t|B"
)
_PREFIX_SYM = r"(?:[$€£¥₹₩₿]|CHF\s*)"
_ATTACHED_SYM = rf"(?:\s*%|°[CF]|\s+(?:{_UNIT_SUFFIX_ALT})(?=\b|\s|$|[.,;!?]))"
_QTY_EXPR = rf"(?:{_PREFIX_SYM})?-?\d+(?:\.\d+)?(?:{_ATTACHED_SYM})?"
_QTY_PARTS_RE = re.compile(
    rf"^(?P<prefix>{_PREFIX_SYM})?(?P<num>-?\d+(?:\.\d+)?)(?P<suffix>{_ATTACHED_SYM})?$"
)
_TIME_EXPR = r"\d{1,2}:\d{2}(?:\s*(?:AM|PM))?"


class RangeSpan(BaseSpan):
    """Structured normalized range span (e.g., ``10-20``, ``$10-$20``, ``Mon-Fri``)."""

    kind: Literal["range"] = "range"
    category: Literal["numeric", "currency", "unit", "weekday", "time"]
    start_val: str = Field(min_length=1)
    end_val: str = Field(min_length=1)

    def format(self) -> str:
        """Render the normalized hyphenated range."""
        return f"{self.start_val}-{self.end_val}"


class RangesLocaleConfig(BaseLocaleConfig):
    """Declarative range normalization configuration for a locale."""

    from_tokens: tuple[str, ...] = ()
    approx_cues: tuple[str, ...] = ()
    to_tokens: tuple[str, ...] = ()
    bare_to_tokens: tuple[str, ...] = ()
    weekday_map: dict[str, str] = Field(default_factory=dict)
    is_cjk: bool = False


class BaseRangesNormalizer(SpanNormalizerMixin[RangeSpan]):
    """Single-source-of-truth ranges normalizer driven by ``RangesLocaleConfig``."""

    def __init__(self, config: RangesLocaleConfig) -> None:
        self.config = config
        self._weekday_lower = {k.lower(): v for k, v in config.weekday_map.items()}
        sep = r"\s*" if config.is_cjk else r"\s+"
        wb = "" if config.is_cjk else r"\b"

        all_to = tuple(dict.fromkeys([*config.to_tokens, *config.bare_to_tokens]))
        to_alt = _alt(all_to) if all_to else ""
        bare_alt = _alt(config.bare_to_tokens) if config.bare_to_tokens else ""
        from_alt = _alt(config.from_tokens) if config.from_tokens else ""

        self._approx_re: re.Pattern[str] | None = None
        if config.approx_cues:
            approx_alt = _alt(config.approx_cues)
            self._approx_re = re.compile(rf"(?:{wb}(?:{approx_alt}){sep})$", re.IGNORECASE)

        self._from_qty_re: re.Pattern[str] | None = None
        self._from_time_re: re.Pattern[str] | None = None
        if from_alt and to_alt:
            self._from_qty_re = re.compile(
                rf"{wb}(?:{from_alt}){sep}(?P<start>{_QTY_EXPR}){sep}(?:{to_alt}){sep}(?P<end>{_QTY_EXPR})",
                re.IGNORECASE,
            )
            self._from_time_re = re.compile(
                rf"{wb}(?:{from_alt}){sep}(?P<start>{_TIME_EXPR}){sep}(?:{to_alt}){sep}(?P<end>{_TIME_EXPR})",
                re.IGNORECASE,
            )

        self._approx_qty_re: re.Pattern[str] | None = None
        self._approx_time_re: re.Pattern[str] | None = None
        if to_alt:
            self._approx_qty_re = re.compile(
                rf"(?P<start>{_QTY_EXPR}){sep}(?:{to_alt}){sep}(?P<end>{_QTY_EXPR})",
                re.IGNORECASE,
            )
            self._approx_time_re = re.compile(
                rf"(?P<start>{_TIME_EXPR}){sep}(?:{to_alt}){sep}(?P<end>{_TIME_EXPR})",
                re.IGNORECASE,
            )

        self._bare_qty_re: re.Pattern[str] | None = None
        self._bare_time_re: re.Pattern[str] | None = None
        if bare_alt:
            self._bare_qty_re = re.compile(
                rf"(?P<start>{_QTY_EXPR}){sep}(?:{bare_alt}){sep}(?P<end>{_QTY_EXPR})",
                re.IGNORECASE,
            )
            self._bare_time_re = re.compile(
                rf"(?P<start>{_TIME_EXPR}){sep}(?:{bare_alt}){sep}(?P<end>{_TIME_EXPR})",
                re.IGNORECASE,
            )

        self._from_weekday_re: re.Pattern[str] | None = None
        self._bare_weekday_re: re.Pattern[str] | None = None
        if self._weekday_lower and to_alt:
            wd_alt = _alt(tuple(self._weekday_lower))
            if from_alt:
                self._from_weekday_re = re.compile(
                    rf"{wb}(?:{from_alt}){sep}(?P<w1>{wd_alt}){sep}(?:{to_alt}){sep}(?P<w2>{wd_alt}){wb}",
                    re.IGNORECASE,
                )
            if bare_alt:
                self._bare_weekday_re = re.compile(
                    rf"{wb}(?P<w1>{wd_alt}){sep}(?:{bare_alt}){sep}(?P<w2>{wd_alt}){wb}",
                    re.IGNORECASE,
                )

    @staticmethod
    def _build_qty_span(start: int, end: int, raw_start: str, raw_end: str) -> RangeSpan | None:
        m_s = _QTY_PARTS_RE.match(raw_start.strip())
        m_e = _QTY_PARTS_RE.match(raw_end.strip())
        if m_s is None or m_e is None:
            return None

        s_pre = (m_s.group("prefix") or "").strip()
        s_num = m_s.group("num")
        s_suf = m_s.group("suffix") or ""

        e_pre = (m_e.group("prefix") or "").strip()
        e_num = m_e.group("num")
        e_suf = m_e.group("suffix") or ""

        if e_pre and not s_pre:
            s_pre = e_pre

        start_val = f"{s_pre}{s_num}{s_suf}"
        end_val = f"{e_pre}{e_num}{e_suf}"

        category: Literal["numeric", "currency", "unit"] = "numeric"
        if s_pre or e_pre:
            category = "currency"
        elif s_suf or e_suf:
            category = "unit"

        return RangeSpan(
            start=start,
            end=end,
            category=category,
            start_val=start_val,
            end_val=end_val,
        )

    def _has_approx_cue_before(self, text: str, pos: int) -> bool:
        if self._approx_re is None:
            return False
        return self._approx_re.search(text[:pos]) is not None

    def _collect_candidates(self, text: str) -> list[RangeSpan]:
        candidates: list[RangeSpan] = []

        for pattern in (self._from_time_re, self._bare_time_re):
            if pattern is None:
                continue
            for m in pattern.finditer(text):
                candidates.append(
                    RangeSpan(
                        start=m.start(),
                        end=m.end(),
                        category="time",
                        start_val=m.group("start").strip(),
                        end_val=m.group("end").strip(),
                    )
                )

        if self._approx_time_re is not None:
            for m in self._approx_time_re.finditer(text):
                if self._has_approx_cue_before(text, m.start()):
                    candidates.append(
                        RangeSpan(
                            start=m.start(),
                            end=m.end(),
                            category="time",
                            start_val=m.group("start").strip(),
                            end_val=m.group("end").strip(),
                        )
                    )

        for pattern in (self._from_weekday_re, self._bare_weekday_re):
            if pattern is None:
                continue
            for m in pattern.finditer(text):
                w1 = self._weekday_lower[m.group("w1").lower()]
                w2 = self._weekday_lower[m.group("w2").lower()]
                candidates.append(
                    RangeSpan(
                        start=m.start(),
                        end=m.end(),
                        category="weekday",
                        start_val=w1,
                        end_val=w2,
                    )
                )

        for pattern in (self._from_qty_re, self._bare_qty_re):
            if pattern is None:
                continue
            for m in pattern.finditer(text):
                span = self._build_qty_span(m.start(), m.end(), m.group("start"), m.group("end"))
                if span is not None:
                    candidates.append(span)

        if self._approx_qty_re is not None:
            for m in self._approx_qty_re.finditer(text):
                if self._has_approx_cue_before(text, m.start()):
                    span = self._build_qty_span(
                        m.start(), m.end(), m.group("start"), m.group("end")
                    )
                    if span is not None:
                        candidates.append(span)

        return candidates

    def extract_spans(self, text: str) -> list[RangeSpan]:
        """Extract non-overlapping range spans using longest-match-first priority."""
        return select_non_overlapping(self._collect_candidates(text))
