"""Custom Jira & agile issue-tracker normalizer recipe."""

import re
from collections.abc import Callable
from typing import Literal

from pydantic import Field

from normify.normalizers.schemas import BaseSpan

LABEL = "Jira & Agile"

_TICKET_RE = re.compile(
    r"\b(?P<proj>[a-z]{2,10})\s*(?:dash|-)\s*(?P<num>\d{1,6})\b"
    r"|\b(?:jira|ticket)\s+(?P<cproj>[a-z]{2,10})\s+(?P<cnum>\d{1,6})\b",
    re.IGNORECASE,
)
_STORY_POINTS_RE = re.compile(
    r"\b(?P<pts>\d+(?:\.\d+)?)\s+(?:story\s+points?|sp)\b",
    re.IGNORECASE,
)
_PRIORITY_WORD_MAP = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4"}
_PRIORITY_RE = re.compile(
    r"\b(?:priority|prio)\s*(?P<lvl>[0-4]|zero|one|two|three|four)\b",
    re.IGNORECASE,
)
_SPRINT_RE = re.compile(
    r"\bsprint\s+(?P<num>\d+)\b",
    re.IGNORECASE,
)
_NEG_RE = re.compile(
    r"\b(?:sprint\s+(?:\d+\s+)?to\s+the|points?\s+of\s+interest|story\s+points?\s+to)\b",
    re.IGNORECASE,
)


def _overlaps(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(start < stop and end > begin for begin, stop in spans)


def _get_math_fn() -> Callable[[str], str] | None:
    try:
        from normify.normalizer import get_normalizer

        math_norm = get_normalizer("math", locale="en-US")
        return lambda text: math_norm(text, locale="en-US", fallback_mode="off")
    except Exception:  # noqa: BLE001
        return None


class JiraTicketSpan(BaseSpan):
    """Structured Jira issue key span (e.g. ``ENG-42``, ``PROJ-123``)."""

    kind: Literal["jira_ticket"] = "jira_ticket"
    rendered: str = Field(min_length=1)

    def format(self) -> str:
        """Render canonical uppercase Jira issue key."""
        return self.rendered


class JiraMetricSpan(BaseSpan):
    """Structured Jira priority, story points, or sprint span (e.g. ``P1``, ``5 SP``, ``Sprint 24``)."""

    kind: Literal["jira_metric"] = "jira_metric"
    rendered: str = Field(min_length=1)

    def format(self) -> str:
        """Render canonical Jira metric."""
        return self.rendered


def extract_spans(text: str) -> list[BaseSpan]:
    """Extract Jira ticket keys, story points, priorities, and sprint numbers."""
    if not text:
        return []

    blocked = [(m.start(), m.end()) for m in _NEG_RE.finditer(text)]
    occupied: list[tuple[int, int]] = []
    spans: list[BaseSpan] = []

    def _accept(span: BaseSpan) -> None:
        if _overlaps(span.start, span.end, blocked) or _overlaps(span.start, span.end, occupied):
            return
        occupied.append((span.start, span.end))
        spans.append(span)

    for m in _STORY_POINTS_RE.finditer(text):
        _accept(JiraMetricSpan(start=m.start(), end=m.end(), rendered=f"{m.group('pts')} SP"))

    for m in _PRIORITY_RE.finditer(text):
        raw_lvl = m.group("lvl").lower()
        lvl = _PRIORITY_WORD_MAP.get(raw_lvl, raw_lvl)
        _accept(JiraMetricSpan(start=m.start(), end=m.end(), rendered=f"P{lvl}"))

    for m in _SPRINT_RE.finditer(text):
        _accept(JiraMetricSpan(start=m.start(), end=m.end(), rendered=f"Sprint {m.group('num')}"))

    for m in _TICKET_RE.finditer(text):
        raw_proj = m.group("proj") or m.group("cproj")
        raw_num = m.group("num") or m.group("cnum")
        if raw_proj is None or raw_num is None:
            continue
        proj = raw_proj.upper()
        if proj in {
            "JIRA",
            "TICKET",
            "PRIORITY",
            "PRIO",
            "SPRINT",
            "STORY",
            "WITH",
            "IN",
            "AT",
            "FOR",
            "ON",
            "TO",
            "BY",
            "OF",
            "AND",
            "OR",
        }:
            continue
        start_pos = m.start("proj") if m.group("proj") else m.start("cproj")
        _accept(JiraTicketSpan(start=start_pos, end=m.end(), rendered=f"{proj}-{raw_num}"))

    spans.sort(key=lambda s: s.start)
    return spans


def normalize(text: str) -> str:
    """Normalize Jira issue keys, story points, priorities, and sprint numbers."""
    if not text:
        return text
    math_fn = _get_math_fn()
    preprocessed = math_fn(text) if math_fn is not None else text
    spans = extract_spans(preprocessed)
    if not spans:
        return preprocessed
    parts: list[str] = []
    cursor = 0
    for sp in spans:
        parts.append(preprocessed[cursor : sp.start])
        parts.append(sp.format())
        cursor = sp.end
    parts.append(preprocessed[cursor:])
    return "".join(parts)


normalize.extract_spans = extract_spans  # type: ignore[attr-defined]
