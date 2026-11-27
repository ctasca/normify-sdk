"""Delimiter-free StreamingBuffer for real-time ASR, CLI, SDK, and WebSocket streaming."""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from normify.normalizer import Normalizer, apply_normalizers_with_spans
from normify.normalizers._sequence_matcher import SequenceRule
from normify.sdk import (
    NormalizeResult,
    _resolve_locale,
    _resolve_sequence_rules,
    normalize_with_spans,
)

StreamingEventType = Literal["preview", "commit", "reconcile", "session_end"]

_SENTENCE_BOUNDARY_RE = re.compile(r"[?!;]|\.(?!\d)")
_ABBREV_END_RE = re.compile(
    r"(?:^|\s)(?:dr|mr|mrs|ms|prof|sr|jr|st|vs|etc|e\.g|i\.e|a\.m|p\.m)\.$",
    re.IGNORECASE,
)


class StreamingEvent(BaseModel):
    """Structured event emitted by :class:`StreamingBuffer`."""

    event_type: StreamingEventType
    emitted_text: str
    normalized_text: str
    spans: list[dict[str, Any]] = Field(default_factory=list)
    raw_span: tuple[int, int]
    norm_span: tuple[int, int]
    final: bool = False


def _period_still_growing(buffer: str, pos: int) -> bool:
    """Return True if a trailing '.' after a digit or single letter may still be growing."""
    if pos + 1 != len(buffer) or pos <= 0:
        return False
    prev = buffer[pos - 1]
    if prev.isdigit():
        return True
    return prev.isalpha() and (pos == 1 or not buffer[pos - 2].isalpha())


def _split_ready_prefix(buffer: str) -> tuple[str, str]:
    """Split ``buffer`` at the latest valid sentence boundary into ``(ready, remainder)``."""
    if not buffer:
        return "", ""

    last_boundary = -1
    for match in _SENTENCE_BOUNDARY_RE.finditer(buffer):
        pos = match.start()
        if buffer[pos] == ".":
            if _period_still_growing(buffer, pos):
                continue
            if pos > 0 and buffer[pos - 1].isdigit() and buffer[pos + 1 :].lstrip()[:1].isdigit():
                continue
            if pos + 1 < len(buffer) and not buffer[pos + 1].isspace():
                continue
            if _ABBREV_END_RE.search(buffer[: pos + 1]):
                continue
        last_boundary = pos

    if last_boundary == -1:
        return "", buffer

    commit_len = last_boundary + 1
    while commit_len < len(buffer) and buffer[commit_len].isspace():
        commit_len += 1

    return buffer[:commit_len], buffer[commit_len:]


class StreamingBuffer:
    """Incremental, delimiter-free streaming normalizer with preview, commit, and reconcile."""

    def __init__(
        self,
        *,
        locale: str | None = None,
        normalizers: Sequence[str] = (),
        preset: str | None = None,
        fallback_mode: Literal["off", "memory"] | None = None,
        sequences: Sequence[SequenceRule] | Path | None = None,
        max_reconcile_chars: int = 8192,
        max_pending_chars: int = 32768,
        pipeline: Sequence[Normalizer] | None = None,
    ) -> None:
        if max_reconcile_chars < 1:
            raise ValueError("max_reconcile_chars must be >= 1.")
        if max_pending_chars < 1:
            raise ValueError("max_pending_chars must be >= 1.")
        self.locale = _resolve_locale(locale)
        self.normalizers = tuple(normalizers)
        self.preset = preset
        self.fallback_mode = fallback_mode
        self.sequences = sequences
        self.max_reconcile_chars = max_reconcile_chars
        self.max_pending_chars = max_pending_chars
        self._pipeline = list(pipeline) if pipeline is not None else None
        self._resolved_sequence_rules = _resolve_sequence_rules(sequences)

        self._window_segments: deque[tuple[str, str]] = deque()
        self._window_raw_chars = 0
        self._window_raw_offset = 0
        self._window_norm_offset = 0
        self._pending_buffer = ""
        self._interim_text = ""
        self._total_raw_len = 0
        self._total_norm_len = 0

    @property
    def pending_text(self) -> str:
        """Return uncommitted raw text currently buffered."""
        return self._pending_buffer

    @property
    def interim_text(self) -> str:
        """Return active uncommitted interim hypothesis."""
        return self._interim_text

    def _raw_window_text(self) -> str:
        return "".join(r for r, _ in self._window_segments)

    def _norm_window_text(self) -> str:
        return "".join(n for _, n in self._window_segments)

    def _trim_window(self) -> None:
        while len(self._window_segments) > 1 and self._window_raw_chars > self.max_reconcile_chars:
            raw_seg, norm_seg = self._window_segments.popleft()
            self._window_raw_chars -= len(raw_seg)
            self._window_raw_offset += len(raw_seg)
            self._window_norm_offset += len(norm_seg)

    def _normalize(self, text: str) -> NormalizeResult:
        if self._pipeline is not None:
            normalized, spans = apply_normalizers_with_spans(
                text,
                self._pipeline,
                locale=self.locale,
                fallback_mode=self.fallback_mode,
                sequence_rules=self._resolved_sequence_rules,
            )
            return NormalizeResult(
                original_text=text,
                normalized=normalized,
                locale=self.locale,
                spans=spans,
                latency_ms=0.0,
            )
        return normalize_with_spans(
            text,
            locale=self.locale,
            normalizers=self.normalizers,
            preset=self.preset,
            fallback_mode=self.fallback_mode,
            sequences=self._resolved_sequence_rules,
        )

    def _commit_segment(self, segment: str, *, final: bool) -> StreamingEvent:
        result = self._normalize(segment)
        raw_start = self._total_raw_len
        raw_end = raw_start + len(segment)
        norm_start = self._total_norm_len
        norm_end = norm_start + len(result.normalized)

        self._total_raw_len = raw_end
        self._total_norm_len = norm_end
        self._window_segments.append((segment, result.normalized))
        self._window_raw_chars += len(segment)
        self._trim_window()

        window_norm = self._norm_window_text()
        seg_offset = len(window_norm) - len(result.normalized)
        aligned_spans: list[dict[str, Any]] = []
        for span in result.spans:
            if (
                seg_offset > 0
                and isinstance(span.get("start"), int)
                and isinstance(span.get("end"), int)
            ):
                aligned_spans.append(
                    {
                        **span,
                        "start": span["start"] + seg_offset,
                        "end": span["end"] + seg_offset,
                    }
                )
            else:
                aligned_spans.append(span)

        return StreamingEvent(
            event_type="commit",
            emitted_text=result.normalized,
            normalized_text=window_norm,
            spans=aligned_spans,
            raw_span=(raw_start, raw_end),
            norm_span=(norm_start, norm_end),
            final=final,
        )

    def push(self, text: str, *, is_final: bool = True) -> list[StreamingEvent]:
        """Push an interim (``is_final=False``) or finalized (``is_final=True``) chunk."""
        if not text:
            return []

        if not is_final:
            if (
                not self._interim_text
                or text.startswith(self._interim_text)
                or self._interim_text.startswith(text)
            ):
                self._interim_text = text
            else:
                self._interim_text += text
            if len(self._interim_text) > self.max_pending_chars:
                self._interim_text = self._interim_text[-self.max_pending_chars :]
            preview_raw = self._raw_window_text() + self._pending_buffer + self._interim_text
            preview_result = self._normalize(preview_raw)
            return [
                StreamingEvent(
                    event_type="preview",
                    emitted_text=preview_result.normalized,
                    normalized_text=preview_result.normalized,
                    spans=preview_result.spans,
                    raw_span=(self._window_raw_offset, self._window_raw_offset + len(preview_raw)),
                    norm_span=(
                        self._window_norm_offset,
                        self._window_norm_offset + len(preview_result.normalized),
                    ),
                    final=False,
                )
            ]

        interim = self._interim_text
        self._interim_text = ""
        if interim and not text.startswith(interim) and not interim.startswith(text):
            self._pending_buffer += interim + text
        else:
            self._pending_buffer += text
        ready, remainder = _split_ready_prefix(self._pending_buffer)
        if not ready and len(self._pending_buffer) > self.max_pending_chars:
            cut = self._pending_buffer.rfind(" ", 0, self.max_pending_chars)
            split_at = cut + 1 if cut > 0 else self.max_pending_chars
            ready = self._pending_buffer[:split_at]
            remainder = self._pending_buffer[split_at:]
        if not ready:
            return []

        self._pending_buffer = remainder
        return [self._commit_segment(ready, final=False)]

    def flush(self, *, is_session_end: bool = True) -> list[StreamingEvent]:
        """Flush any pending buffer and optionally reconcile the active turn window."""
        events: list[StreamingEvent] = []
        if self._interim_text:
            self._pending_buffer += self._interim_text
            self._interim_text = ""
        if self._pending_buffer:
            pending = self._pending_buffer
            self._pending_buffer = ""
            events.append(self._commit_segment(pending, final=is_session_end))

        if is_session_end:
            raw_window = self._raw_window_text()
            if raw_window:
                reconciled = self._normalize(raw_window)
                self._window_segments.clear()
                self._window_segments.append((raw_window, reconciled.normalized))
                self._window_raw_chars = len(raw_window)
                self._total_norm_len = self._window_norm_offset + len(reconciled.normalized)
                events.append(
                    StreamingEvent(
                        event_type="reconcile",
                        emitted_text=reconciled.normalized,
                        normalized_text=reconciled.normalized,
                        spans=reconciled.spans,
                        raw_span=(self._window_raw_offset, self._total_raw_len),
                        norm_span=(self._window_norm_offset, self._total_norm_len),
                        final=True,
                    )
                )
            events.append(
                StreamingEvent(
                    event_type="session_end",
                    emitted_text="",
                    normalized_text=self._norm_window_text(),
                    spans=[],
                    raw_span=(self._total_raw_len, self._total_raw_len),
                    norm_span=(self._total_norm_len, self._total_norm_len),
                    final=True,
                )
            )

        return events
