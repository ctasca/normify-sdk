"""Chinese (zh) datetime normalizer."""

from __future__ import annotations

import re

from normify.normalizer import Normalizer
from normify.normalizers._datetime_base import (
    BaseDatetimeNormalizer,
    DateSpan,
    DatetimeLocaleConfig,
    TimeSpan,
    _valid_date,
)

CONFIG = DatetimeLocaleConfig(
    locale="zh-CN",
    default_date_format="iso",
    default_time_format="24h",
    is_cjk=True,
    zone_map={"utc": "UTC", "gmt": "UTC"},
)

_ZH_DATE_RE = re.compile(
    r"(?P<year>\d{4})\s*年\s*(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*[日号]"
)
_ZH_TIME_RE = re.compile(
    r"(?:(?P<period>凌晨|早上|早晨|上午|中午|下午|晚上|傍晚|晚间)\s*)?"
    r"(?P<hour>\d{1,2})\s*[点时]\s*"
    r"(?P<minute>半|三刻|一刻|\d{1,2}\s*分?)?"
)


class ChineseDatetimeNormalizer(BaseDatetimeNormalizer):
    """Chinese datetime normalizer handling ``YYYY年M月D日`` and ``上午/下午 H点M分/半/刻``."""

    def _collect_date_spans(
        self,
        text: str,
        default_date_fmt: str,
    ) -> list[DateSpan]:
        spans = super()._collect_date_spans(text, default_date_fmt)
        for match in _ZH_DATE_RE.finditer(text):
            year = int(match.group("year"))
            month = int(match.group("month"))
            day = int(match.group("day"))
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
        spans = super()._collect_time_spans(text, default_time_fmt)
        for match in _ZH_TIME_RE.finditer(text):
            period = match.group("period") or ""
            hour = int(match.group("hour"))
            raw_min = (match.group("minute") or "").strip()

            if raw_min == "半":
                minute = 30
            elif raw_min == "一刻":
                minute = 15
            elif raw_min == "三刻":
                minute = 45
            elif raw_min:
                minute = int(raw_min.rstrip("分"))
            else:
                minute = 0

            if not (0 <= minute < 60) or not (0 <= hour <= 23):
                continue

            if period in ("下午", "晚上", "傍晚", "晚间") and 1 <= hour < 12:
                hour += 12
            elif period in ("凌晨", "早上", "早晨", "上午") and hour == 12:
                hour = 0

            spans.append(
                TimeSpan(
                    start=match.start(),
                    end=match.end(),
                    hour=hour,
                    minute=minute,
                    default_format=default_time_fmt,
                )
            )
        return spans


_DATETIME = ChineseDatetimeNormalizer(CONFIG)
normalizer = Normalizer("datetime", _DATETIME)
normalize = _DATETIME.normalize
