"""Shared scoped pre-pass engine for domain normalizers that depend on spoken-number conversion."""

from __future__ import annotations

import importlib
from collections.abc import Callable, Sequence
from difflib import SequenceMatcher
from typing import TypeVar

from normify.api.settings import (
    locale_package,
    locale_parent_chain,
    locale_to_package,
    normalize_locale,
)
from normify.normalizers.schemas import BaseSpan

SpanT = TypeVar("SpanT", bound=BaseSpan)


def get_locale_math_fn(locale: str) -> Callable[[str], str] | None:
    """Lazily load Stage-1 ``<pkg>.math.normalize`` across the locale's parent chain (memory off)."""
    candidates: list[str] = []
    try:
        canonical = normalize_locale(locale)
        for loc in locale_parent_chain(canonical):
            custom_pkg = locale_package(loc)
            candidates.append(
                custom_pkg
                if custom_pkg is not None
                else f"normify.normalizers.{locale_to_package(loc)}"
            )
    except ValueError:
        candidates.append(f"normify.normalizers.{locale.strip().lower().replace('-', '_')}")

    for pkg in candidates:
        try:
            mod = importlib.import_module(f"{pkg}.math")
        except (ModuleNotFoundError, ValueError):
            continue
        fn = getattr(mod, "normalize", None)
        if callable(fn):
            return fn
    return None


def _map_pre_span_to_orig(
    opcodes: Sequence[tuple[str, int, int, int, int]],
    j_start: int,
    j_end: int,
) -> tuple[int, int] | None:
    """Map a ``[j_start, j_end)`` interval in ``pre`` back onto ``orig`` text.

    Returns ``None`` if either endpoint falls strictly inside a ``replace`` or
    ``insert`` opcode (no clean original boundary), so callers can safely drop
    the span and preserve the original text slice verbatim.
    """
    orig_start: int | None = None
    orig_end: int | None = None

    for tag, i1, i2, j1, j2 in opcodes:
        if orig_start is None:
            if tag == "equal" and j1 <= j_start < j2:
                orig_start = i1 + (j_start - j1)
            elif tag == "replace" and j_start == j1:
                orig_start = i1

        if orig_end is None:
            if tag == "equal" and j1 < j_end <= j2:
                orig_end = i1 + (j_end - j1)
            elif tag == "replace" and j_end == j2:
                orig_end = i2

        if orig_start is not None and orig_end is not None:
            break

    if orig_start is None or orig_end is None or orig_end <= orig_start:
        return None
    return orig_start, orig_end


def run_scoped_prepass(
    text: str,
    prepass_fn: Callable[[str], str] | None,
    extract_spans_fn: Callable[[str], Sequence[SpanT]],
    *,
    format_span_fn: Callable[[SpanT], str] | None = None,
    adjacent_gap_fn: Callable[[SpanT, SpanT], str] | None = None,
) -> tuple[str, list[SpanT]]:
    """Run ``prepass_fn`` only to discover domain spans, then splice them into original ``text``.

    Guarantees zero leaked pre-pass edits:
    - When ``extract_spans_fn(pre)`` yields no spans, returns ``(text, [])`` verbatim.
    - All non-span gaps are copied strictly from the original ``text``, never from ``pre``.
    - Any ``pre`` span whose endpoints cannot be cleanly mapped back onto ``text`` or
      that overlaps an already-accepted span is dropped (keeping the original slice).
    - Returned spans carry exact output-aligned ``(start, end)`` offsets.
    """
    if not text:
        return text, []

    direct_spans = list(extract_spans_fn(text))
    pre = prepass_fn(text) if prepass_fn is not None else text
    pre_spans = [] if pre == text else list(extract_spans_fn(pre))

    if not direct_spans and not pre_spans:
        return text, []

    def _render(sp: SpanT) -> str:
        return format_span_fn(sp) if format_span_fn is not None else sp.format()

    # Collect candidates as (orig_start, orig_end, priority, span).
    # Priority 0 = pre-pass (resolves spoken numbers inside identical spans like "√(16)"),
    # Priority 1 = direct (rescues spans clobbered by math pre-pass like "25 percent" or "下午4点15分").
    candidates: list[tuple[int, int, int, SpanT]] = []
    if pre_spans:
        opcodes = SequenceMatcher(None, text, pre, autojunk=False).get_opcodes()
        for sp in pre_spans:
            mapped = _map_pre_span_to_orig(opcodes, sp.start, sp.end)
            if mapped is None:
                continue
            orig_s, orig_e = mapped
            if 0 <= orig_s < orig_e <= len(text):
                candidates.append((orig_s, orig_e, 0, sp))

    for sp in direct_spans:
        if 0 <= sp.start < sp.end <= len(text):
            candidates.append((sp.start, sp.end, 1, sp))

    if not candidates:
        return text, []

    # Longest-match-first, preferring direct spans on equal length, then earliest start
    candidates.sort(key=lambda item: (-(item[1] - item[0]), item[2], item[0]))
    accepted: list[tuple[int, int, SpanT]] = []
    occupied: list[tuple[int, int]] = []
    for orig_s, orig_e, _prio, sp in candidates:
        if any(orig_s < stop and orig_e > begin for begin, stop in occupied):
            continue
        accepted.append((orig_s, orig_e, sp))
        occupied.append((orig_s, orig_e))

    accepted.sort(key=lambda item: item[0])

    parts: list[str] = []
    out_spans: list[SpanT] = []
    cursor = 0
    out_cursor = 0
    prev_sp: SpanT | None = None
    for orig_s, orig_e, sp in accepted:
        prefix = text[cursor:orig_s]
        if not prefix and prev_sp is not None and adjacent_gap_fn is not None:
            prefix = adjacent_gap_fn(prev_sp, sp)
        parts.append(prefix)
        out_cursor += len(prefix)
        formatted = _render(sp)
        parts.append(formatted)
        out_spans.append(
            sp.model_copy(update={"start": out_cursor, "end": out_cursor + len(formatted)})
        )
        out_cursor += len(formatted)
        cursor = orig_e
        prev_sp = sp
    parts.append(text[cursor:])
    return "".join(parts), out_spans
