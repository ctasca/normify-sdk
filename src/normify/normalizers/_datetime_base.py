"""Shared datetime normalizer engine parameterized per locale."""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable
from typing import Literal

from pydantic import Field, model_validator

from normify.api.settings import get_settings
from normify.normalizers._base import (
    BaseLocaleConfig,
    ScopedMathNormalizerMixin,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan


def _parse_year(raw_year: str) -> int:
    digits = re.sub(r"\D+", "", raw_year)
    return int(digits)


def _valid_date(year: int, month: int, day: int) -> bool:
    try:
        dt.date(year, month, day)
    except ValueError:
        return False
    return True


def _format_date(year: int, month: int, day: int, fmt: str) -> str:
    if fmt == "iso":
        return f"{year:04d}-{month:02d}-{day:02d}"
    if fmt == "dmy":
        return f"{day:02d}/{month:02d}/{year:04d}"
    if fmt == "mdy":
        return f"{month:02d}/{day:02d}/{year:04d}"
    if fmt == "dmy_dot":
        return f"{day:02d}.{month:02d}.{year:04d}"
    return dt.date(year, month, day).strftime(fmt)


def _format_time(hour: int, minute: int, zone: str, fmt: str) -> str:
    if fmt == "24h":
        clock = f"{hour:02d}:{minute:02d}"
    elif fmt == "12h":
        meridiem = "AM" if hour < 12 else "PM"
        h12 = hour % 12 or 12
        clock = f"{h12}:{minute:02d} {meridiem}"
    else:
        clock = dt.time(hour, minute).strftime(fmt)
    return f"{clock} {zone}" if zone else clock


class DateSpan(BaseSpan):
    """Structured calendar date span."""

    kind: Literal["date"] = "date"
    year: int = Field(ge=1, le=9999)
    month: int = Field(ge=1, le=12)
    day: int = Field(ge=1, le=31)
    default_format: str = "iso"

    @model_validator(mode="after")
    def _validate_calendar_date(self) -> DateSpan:
        dt.date(self.year, self.month, self.day)
        return self

    def format(self, fmt: str | None = None) -> str:
        """Render the date using ``fmt`` or ``default_format``."""
        return _format_date(self.year, self.month, self.day, fmt or self.default_format)


class TimeSpan(BaseSpan):
    """Structured clock time span."""

    kind: Literal["time"] = "time"
    hour: int = Field(ge=0, le=23)
    minute: int = Field(ge=0, le=59)
    zone: str = ""
    default_format: str = "24h"

    def format(self, fmt: str | None = None) -> str:
        """Render the time using ``fmt`` or ``default_format``."""
        return _format_time(self.hour, self.minute, self.zone, fmt or self.default_format)


class DatetimeLocaleConfig(BaseLocaleConfig):
    """Declarative datetime normalization configuration for a locale."""

    default_date_format: str = "iso"
    default_time_format: str = "24h"
    month_map: dict[str, int] = Field(default_factory=dict)
    day_word_map: dict[str, int] = Field(default_factory=dict)
    ordinal_suffixes: tuple[str, ...] = ()
    dmy_connectors: tuple[str, ...] = ()
    am_tokens: tuple[str, ...] = ("am", "a.m.")
    pm_tokens: tuple[str, ...] = ("pm", "p.m.")
    oh_minute_tokens: tuple[str, ...] = ()
    relative_quarter_tokens: tuple[str, ...] = ()
    relative_half_tokens: tuple[str, ...] = ()
    half_before_hour_tokens: tuple[str, ...] = ()
    relative_past_tokens: tuple[str, ...] = ()
    relative_to_tokens: tuple[str, ...] = ()
    relative_order: Literal["prefix", "postfix", "both"] = "prefix"
    time_cues: tuple[str, ...] = ()
    hour_suffix_tokens: tuple[str, ...] = ()
    spoken_24h_connectors: tuple[str, ...] = ()
    explicit_time_connectors: tuple[str, ...] = ()
    zone_map: dict[str, str] = Field(default_factory=dict)
    is_cjk: bool = False


class BaseDatetimeNormalizer(ScopedMathNormalizerMixin[DateSpan | TimeSpan]):
    """Single-source-of-truth datetime normalizer driven by ``DatetimeLocaleConfig``."""

    _adjacent_gap_fn = staticmethod(lambda prev, cur: " " if type(prev) is not type(cur) else "")

    def __init__(
        self,
        config: DatetimeLocaleConfig,
        *,
        date_format: str | None = None,
        time_format: str | None = None,
    ) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False
        self._date_format_override = date_format
        self._time_format_override = time_format

        self._month_lower = {k.lower(): v for k, v in config.month_map.items()}
        self._day_word_lower = {k.lower(): v for k, v in config.day_word_map.items()}
        self._zone_lower = {k.lower(): v for k, v in config.zone_map.items()}
        self._am_lower = {t.lower().replace(".", "") for t in config.am_tokens}
        self._pm_lower = {t.lower().replace(".", "") for t in config.pm_tokens}
        self._quarter_lower = {t.lower() for t in config.relative_quarter_tokens}
        self._half_lower = {t.lower() for t in config.relative_half_tokens}
        self._past_lower = {t.lower() for t in config.relative_past_tokens}
        self._to_lower = {t.lower() for t in config.relative_to_tokens}

        self._dmy_re: re.Pattern[str] | None = None
        self._mdy_re: re.Pattern[str] | None = None
        if self._month_lower:
            months_alt = "|".join(
                re.escape(m) for m in sorted(self._month_lower, key=len, reverse=True)
            )
            if config.ordinal_suffixes:
                ord_alt = "|".join(
                    re.escape(s) for s in sorted(config.ordinal_suffixes, key=len, reverse=True)
                )
                ord_opt = rf"(?:{ord_alt})?"
            else:
                ord_opt = ""

            if config.dmy_connectors:
                conn_alt = "|".join(
                    re.escape(c) for c in sorted(config.dmy_connectors, key=len, reverse=True)
                )
                dmy_conn_opt = rf"(?:\s+(?:{conn_alt}))?"
            else:
                dmy_conn_opt = ""

            year_expr = r"(?P<year>\d{4}|(?:19|20)\s+(?:and\s+)?\d{2})"
            if self._day_word_lower:
                day_words_alt = "|".join(
                    re.escape(w) for w in sorted(self._day_word_lower, key=len, reverse=True)
                )
                day_expr = rf"(?P<day>\d{{1,2}}{ord_opt}|{day_words_alt})"
            else:
                day_expr = rf"(?P<day>\d{{1,2}}{ord_opt})"
            self._dmy_re = re.compile(
                rf"\b{day_expr}{dmy_conn_opt}\s+"
                rf"(?P<month>{months_alt}),?{dmy_conn_opt}\s+{year_expr}\b",
                re.IGNORECASE,
            )
            self._mdy_re = re.compile(
                rf"\b(?P<month>{months_alt})\s+{day_expr},?\s+"
                rf"{year_expr}\b",
                re.IGNORECASE,
            )

        if self._zone_lower:
            zone_alt = "|".join(
                re.escape(z) for z in sorted(self._zone_lower, key=len, reverse=True)
            )
            zone_suffix = rf"(?:\s+(?P<zone>{zone_alt})\b(?:\s+time\b)?)?"
        else:
            zone_suffix = ""

        merid_tokens = [*config.am_tokens, *config.pm_tokens]
        merid_alt = "|".join(re.escape(t) for t in sorted(merid_tokens, key=len, reverse=True))
        merid_req = rf"(?P<meridiem>{merid_alt})"
        merid_opt = rf"(?:\s*(?P<meridiem>{merid_alt}))?"

        self._time_12h_re: re.Pattern[str] | None = None
        if merid_tokens:
            oh_branch = ""
            if config.oh_minute_tokens:
                oh_alt = "|".join(
                    re.escape(t) for t in sorted(config.oh_minute_tokens, key=len, reverse=True)
                )
                oh_branch = rf"|\s+(?:{oh_alt})\s+(?P<oh_minute>\d)"
            self._time_12h_re = re.compile(
                rf"\b(?P<hour>\d{{1,2}})"
                rf"(?::(?P<minute>\d{{2}})|\s+(?P<space_minute>[0-5]\d){oh_branch})?"
                rf"\s*{merid_req}{zone_suffix}(?!\w)",
                re.IGNORECASE,
            )

        self._time_cue_re: re.Pattern[str] | None = None
        if config.time_cues:
            cue_alt = "|".join(
                re.escape(c) for c in sorted(config.time_cues, key=len, reverse=True)
            )
            self._time_cue_re = re.compile(rf"(?:^|\b)(?:{cue_alt})\s+$", re.IGNORECASE)

        rel_words = [*config.relative_quarter_tokens, *config.relative_half_tokens]
        dir_words = [*config.relative_past_tokens, *config.relative_to_tokens]

        self._rel_prefix_re: re.Pattern[str] | None = None
        self._rel_postfix_re: re.Pattern[str] | None = None
        if dir_words:
            rel_alt = "|".join(
                [*(re.escape(r) for r in sorted(rel_words, key=len, reverse=True)), r"\d{1,2}"]
            )
            dir_alt = "|".join(re.escape(d) for d in sorted(dir_words, key=len, reverse=True))
            if config.hour_suffix_tokens:
                hr_alt = "|".join(
                    re.escape(h) for h in sorted(config.hour_suffix_tokens, key=len, reverse=True)
                )
                hr_opt = rf"(?:\s+(?:{hr_alt}))?"
            else:
                hr_opt = ""

            if config.relative_order in ("prefix", "both"):
                self._rel_prefix_re = re.compile(
                    rf"\b(?P<rel>{rel_alt})\s+(?P<dir>{dir_alt})\s+(?P<hour>\d{{1,2}})"
                    rf"{hr_opt}{merid_opt}{zone_suffix}(?!\w)",
                    re.IGNORECASE,
                )
            if config.relative_order in ("postfix", "both"):
                self._rel_postfix_re = re.compile(
                    rf"\b(?P<hour>\d{{1,2}}){hr_opt}\s+(?P<dir>{dir_alt})\s+(?P<rel>{rel_alt})"
                    rf"{merid_opt}{zone_suffix}(?!\w)",
                    re.IGNORECASE,
                )

        self._half_before_re: re.Pattern[str] | None = None
        if config.half_before_hour_tokens:
            hb_alt = "|".join(
                re.escape(t) for t in sorted(config.half_before_hour_tokens, key=len, reverse=True)
            )
            self._half_before_re = re.compile(
                rf"\b(?:{hb_alt})\s+(?P<hour>\d{{1,2}}){merid_opt}{zone_suffix}(?!\w)",
                re.IGNORECASE,
            )

        self._time_explicit_re: re.Pattern[str] | None = None
        if config.explicit_time_connectors:
            exp_alt = "|".join(
                re.escape(c) for c in sorted(config.explicit_time_connectors, key=len, reverse=True)
            )
            self._time_explicit_re = re.compile(
                rf"\b(?P<hour>[01]?\d|2[0-3])\s+(?:{exp_alt})\s+(?P<minute>[0-5]\d)"
                rf"{merid_opt}{zone_suffix}(?!\w)",
                re.IGNORECASE,
            )
        self._time_24h_spoken_re: re.Pattern[str] | None = None
        if config.spoken_24h_connectors:
            c24_alt = "|".join(
                re.escape(c) for c in sorted(config.spoken_24h_connectors, key=len, reverse=True)
            )
            self._time_24h_spoken_re = re.compile(
                rf"\b(?P<hour>1[3-9]|2[0-3])\s+(?:{c24_alt})\s+(?P<minute>[0-5]\d)"
                rf"{zone_suffix}\b",
                re.IGNORECASE,
            )

    def resolve_date_format(self) -> str:
        """Resolve active date format using instance -> per-locale -> global -> locale default."""
        if self._date_format_override is not None:
            return self._date_format_override
        settings = get_settings()
        per_locale = settings.date_formats.get(self.config.locale)
        if per_locale is not None:
            return self.config.default_date_format if per_locale == "locale" else per_locale
        if settings.date_format != "locale":
            return settings.date_format
        return self.config.default_date_format

    def resolve_time_format(self) -> str:
        """Resolve active time format using instance -> per-locale -> global -> locale default."""
        if self._time_format_override is not None:
            return self._time_format_override
        settings = get_settings()
        per_locale = settings.time_formats.get(self.config.locale)
        if per_locale is not None:
            return self.config.default_time_format if per_locale == "locale" else per_locale
        if settings.time_format != "locale":
            return settings.time_format
        return self.config.default_time_format

    def _resolve_zone(self, match: re.Match[str]) -> str:
        if "zone" not in match.groupdict():
            return ""
        raw_zone = match.group("zone")
        if not raw_zone:
            return ""
        return self._zone_lower.get(raw_zone.lower(), "")

    def _apply_meridiem(self, hour: int, meridiem: str | None) -> int:
        if not meridiem:
            return hour
        cleaned = meridiem.lower().replace(".", "")
        if cleaned in self._pm_lower and hour < 12:
            return hour + 12
        if cleaned in self._am_lower and hour == 12:
            return 0
        return hour

    def _build_relative_span(
        self,
        match: re.Match[str],
        text: str,
        default_time_fmt: str,
    ) -> TimeSpan | None:
        rel = match.group("rel").lower()
        direction = match.group("dir").lower()
        hour = int(match.group("hour"))
        meridiem = match.group("meridiem") if "meridiem" in match.groupdict() else None

        is_word_rel = rel in self._quarter_lower or rel in self._half_lower
        if not is_word_rel and not meridiem:
            if self._time_cue_re is None or self._time_cue_re.search(text[: match.start()]) is None:
                return None

        if rel in self._quarter_lower:
            mins = 15
        elif rel in self._half_lower:
            mins = 30
        else:
            mins = int(rel)

        if not (0 <= mins < 60):
            return None
        if meridiem and not (1 <= hour <= 12):
            return None
        if not meridiem and not (0 <= hour <= 23):
            return None

        if direction in self._to_lower:
            calc_minute = (60 - mins) % 60
            if meridiem or hour <= 12:
                calc_hour = hour - 1 if hour > 1 else 12
            else:
                calc_hour = (hour - 1) % 24
        else:
            calc_minute = mins
            calc_hour = hour

        calc_hour = self._apply_meridiem(calc_hour, meridiem)
        return TimeSpan(
            start=match.start(),
            end=match.end(),
            hour=calc_hour,
            minute=calc_minute,
            zone=self._resolve_zone(match),
            default_format=default_time_fmt,
        )

    def _collect_date_spans(
        self,
        text: str,
        default_date_fmt: str,
    ) -> list[DateSpan]:
        spans: list[DateSpan] = []
        for pattern in (self._dmy_re, self._mdy_re):
            if pattern is None:
                continue
            for match in pattern.finditer(text):
                month = self._month_lower[match.group("month").lower()]
                raw_day = match.group("day").lower()
                if raw_day in self._day_word_lower:
                    day = self._day_word_lower[raw_day]
                else:
                    digits_only = re.sub(r"\D+", "", raw_day)
                    if not digits_only:
                        continue
                    day = int(digits_only)
                year = _parse_year(match.group("year"))
                if not _valid_date(year, month, day):
                    continue
                spans.append(
                    DateSpan(
                        start=match.start(),
                        end=match.end(),
                        year=year,
                        month=month,
                        day=day,
                        default_format=default_date_fmt,
                    )
                )
        return spans

    def _collect_time_spans(
        self,
        text: str,
        default_time_fmt: str,
    ) -> list[TimeSpan]:
        spans: list[TimeSpan] = []
        for pattern in (self._rel_prefix_re, self._rel_postfix_re):
            if pattern is None:
                continue
            for match in pattern.finditer(text):
                span = self._build_relative_span(match, text, default_time_fmt)
                if span is not None:
                    spans.append(span)

        if self._half_before_re is not None:
            for match in self._half_before_re.finditer(text):
                hour = int(match.group("hour"))
                meridiem = match.group("meridiem") if "meridiem" in match.groupdict() else None
                if not (1 <= hour <= 24):
                    continue
                calc_hour = hour - 1 if hour > 1 else 12
                calc_hour = self._apply_meridiem(calc_hour, meridiem)
                if 0 <= calc_hour <= 23:
                    spans.append(
                        TimeSpan(
                            start=match.start(),
                            end=match.end(),
                            hour=calc_hour,
                            minute=30,
                            zone=self._resolve_zone(match),
                            default_format=default_time_fmt,
                        )
                    )

        if self._time_12h_re is not None:
            for match in self._time_12h_re.finditer(text):
                hour = int(match.group("hour"))
                groups = match.groupdict()
                minute_str = (
                    groups.get("minute") or groups.get("space_minute") or groups.get("oh_minute")
                )
                minute = int(minute_str) if minute_str else 0
                meridiem = match.group("meridiem")
                if not (1 <= hour <= 12) or not (0 <= minute < 60):
                    continue
                calc_hour = self._apply_meridiem(hour, meridiem)
                spans.append(
                    TimeSpan(
                        start=match.start(),
                        end=match.end(),
                        hour=calc_hour,
                        minute=minute,
                        zone=self._resolve_zone(match),
                        default_format=default_time_fmt,
                    )
                )

        for pattern in (self._time_24h_spoken_re, self._time_explicit_re):
            if pattern is None:
                continue
            for match in pattern.finditer(text):
                hour = int(match.group("hour"))
                minute = int(match.group("minute"))
                meridiem = match.groupdict().get("meridiem")
                if meridiem:
                    hour = self._apply_meridiem(hour, meridiem)
                if not (0 <= hour <= 23):
                    continue
                spans.append(
                    TimeSpan(
                        start=match.start(),
                        end=match.end(),
                        hour=hour,
                        minute=minute,
                        zone=self._resolve_zone(match),
                        default_format=default_time_fmt,
                    )
                )
        return spans

    def extract_spans(self, text: str) -> list[DateSpan | TimeSpan]:
        """Extract non-overlapping datetime spans using longest-match-first priority."""
        default_date_fmt = self.resolve_date_format()
        default_time_fmt = self.resolve_time_format()
        candidates: list[DateSpan | TimeSpan] = [
            *self._collect_date_spans(text, default_date_fmt),
            *self._collect_time_spans(text, default_time_fmt),
        ]
        candidates.sort(key=lambda s: (-(s.end - s.start), s.start))
        accepted: list[DateSpan | TimeSpan] = []
        occupied: list[tuple[int, int]] = []
        for span in candidates:
            if _overlaps(span.start, span.end, occupied):
                continue
            accepted.append(span)
            occupied.append((span.start, span.end))
        accepted.sort(key=lambda s: s.start)
        return accepted

    def format_span(self, span: DateSpan | TimeSpan) -> str:
        """Render an extracted datetime span into its normalized string."""
        if isinstance(span, DateSpan):
            return span.format(self.resolve_date_format())
        return span.format(self.resolve_time_format())

    def normalize_with_spans(self, text: str) -> tuple[str, list[DateSpan | TimeSpan]]:
        """Apply scoped ``math`` pre-pass for ``datetime`` spans and return output-aligned spans."""
        return super().normalize_with_spans(text)
