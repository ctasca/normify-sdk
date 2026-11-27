"""Declarative cue-anchored Sequence Normalizer Matcher over typed spans."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any, Literal

try:
    import re._parser as _re_parser  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - Python < 3.11 fallback
    import sre_parse as _re_parser

from pydantic import BaseModel, Field

from normify.normalizers._base import overlaps as _overlaps
from normify.normalizers.schemas import BaseSpan

_WORD_RE = re.compile(r"\w+")
_CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
_SENTENCE_STOP_RE = re.compile(r"[?!;\n。！？；]|\.(?![A-Za-z0-9])")
_TEMPLATE_SLOT_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
_MAX_REGEX_REPEAT = 100
_REPEAT_OPS = tuple(
    op
    for name in ("MAX_REPEAT", "MIN_REPEAT", "POSSESSIVE_REPEAT")
    if (op := getattr(_re_parser, name, None)) is not None
)
_ATOMIC_GROUP_OP = getattr(_re_parser, "ATOMIC_GROUP", None)
_GROUPREF_EXISTS_OP = getattr(_re_parser, "GROUPREF_EXISTS", None)


def _subpattern_has_nested_repeat_or_branch(nodes: Any) -> bool:
    """Return True if parsed regex AST contains any repeat (max > 1) or alternation branch."""
    for op, av in nodes:
        if op in _REPEAT_OPS:
            _min_rep, max_rep, sub = av
            if max_rep == _re_parser.MAXREPEAT or max_rep > 1:
                return True
            if _subpattern_has_nested_repeat_or_branch(sub):
                return True
        elif op == _re_parser.BRANCH:
            return True
        elif op == _re_parser.SUBPATTERN:
            if _subpattern_has_nested_repeat_or_branch(av[3]):
                return True
        elif _ATOMIC_GROUP_OP is not None and op == _ATOMIC_GROUP_OP:
            if _subpattern_has_nested_repeat_or_branch(av):
                return True
        elif _GROUPREF_EXISTS_OP is not None and op == _GROUPREF_EXISTS_OP:
            _group_id, yes_item, no_item = av
            if _subpattern_has_nested_repeat_or_branch(yes_item):
                return True
            if no_item is not None and _subpattern_has_nested_repeat_or_branch(no_item):
                return True
        elif op in (_re_parser.ASSERT, _re_parser.ASSERT_NOT):
            if _subpattern_has_nested_repeat_or_branch(av[1]):
                return True
    return False


def _walk_regex_ast(nodes: Any) -> None:
    """Validate parsed regex AST against nested quantifiers, quantified alternations, and huge bounds."""
    for op, av in nodes:
        if op in _REPEAT_OPS:
            min_rep, max_rep, sub = av
            if min_rep > _MAX_REGEX_REPEAT or (
                max_rep != _re_parser.MAXREPEAT and max_rep > _MAX_REGEX_REPEAT
            ):
                raise ValueError(
                    f"Unsafe regex pattern: repetition count exceeds {_MAX_REGEX_REPEAT}."
                )
            if max_rep == _re_parser.MAXREPEAT or max_rep > 1:
                if _subpattern_has_nested_repeat_or_branch(sub):
                    raise ValueError(
                        "Unsafe regex pattern: nested quantifiers or quantified alternations are not allowed."
                    )
            _walk_regex_ast(sub)
        elif op == _re_parser.BRANCH:
            for branch in av[1]:
                _walk_regex_ast(branch)
        elif op == _re_parser.SUBPATTERN:
            _walk_regex_ast(av[3])
        elif _ATOMIC_GROUP_OP is not None and op == _ATOMIC_GROUP_OP:
            _walk_regex_ast(av)
        elif _GROUPREF_EXISTS_OP is not None and op == _GROUPREF_EXISTS_OP:
            _group_id, yes_item, no_item = av
            _walk_regex_ast(yes_item)
            if no_item is not None:
                _walk_regex_ast(no_item)
        elif op in (_re_parser.ASSERT, _re_parser.ASSERT_NOT):
            _walk_regex_ast(av[1])


def validate_safe_regex(value: str | None) -> str | None:
    """Validate that a user-supplied regex compiles and avoids catastrophic backtracking structures."""
    if value is None:
        return None
    try:
        parsed = _re_parser.parse(value)
    except re.error as exc:
        raise ValueError(f"Invalid regex pattern: {exc}") from exc
    _walk_regex_ast(parsed)
    try:
        re.compile(value)
    except re.error as exc:
        raise ValueError(f"Invalid regex pattern: {exc}") from exc
    return value


class SequenceStep(BaseModel):
    """Single ordered capture step inside a :class:`SequenceRule`."""

    role: str = Field(min_length=1, max_length=64)
    normalizers: tuple[str, ...] = ()
    span_kinds: tuple[str, ...] = ()
    format_filter: str | None = Field(default=None, max_length=500)
    pattern: str | None = Field(default=None, max_length=500)
    connector_before: tuple[str, ...] = ()
    max_gap_words: int = Field(default=5, ge=0, le=50)
    optional: bool = False
    repeatable: bool = False


class SequenceRule(BaseModel):
    """Declarative cue-anchored multi-span sequence matching rule."""

    name: str = Field(min_length=1, max_length=100)
    anchors: tuple[str, ...] = Field(min_length=1, max_length=50)
    negation_cues: tuple[str, ...] = ()
    negative_guards: tuple[str, ...] = ()
    steps: tuple[SequenceStep, ...] = Field(min_length=1, max_length=20)
    template: str | None = Field(default=None, max_length=500)
    locale: str | None = None
    unordered_steps: bool = False
    label: str | None = Field(default=None, max_length=100)


class SequenceCapture(BaseModel):
    """Captured span or token bound to a named role."""

    role: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str
    formatted: str
    normalizer: str | None = None
    span_kind: str | None = None


class SequenceMatchSpan(BaseSpan):
    """Auto-registered ``BaseSpan`` emitted by :class:`SequenceMatcher`."""

    kind: Literal["sequence_match"] = "sequence_match"
    rule_name: str
    roles: dict[str, str | list[str]]
    captures: dict[str, SequenceCapture | list[SequenceCapture]]
    rendered: str

    def format(self) -> str:
        """Return rendered text (formatted template or matched slice)."""
        return self.rendered


def _compile_cue_regex(cue: str) -> re.Pattern[str]:
    stripped = cue.strip()
    escaped = re.sub(r"\\ +", r"\\s+", re.escape(stripped))
    if _CJK_CHAR_RE.search(stripped):
        return re.compile(escaped)
    prefix = r"(?<!\w)" if stripped and stripped[0].isalnum() else ""
    suffix = r"(?!\w)" if stripped and stripped[-1].isalnum() else ""
    return re.compile(f"{prefix}{escaped}{suffix}", re.IGNORECASE)


def _sentence_bounds(text: str, pos: int) -> tuple[int, int]:
    start = 0
    for m in _SENTENCE_STOP_RE.finditer(text, 0, pos):
        start = m.end()
    end_match = _SENTENCE_STOP_RE.search(text, pos)
    end = end_match.start() if end_match is not None else len(text)
    return start, end


def _count_gap_words(gap: str) -> int:
    return len(_WORD_RE.findall(gap))


def _align_spans(text: str, spans: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Align upstream span offsets onto ``text`` cleanly."""
    aligned: list[dict[str, Any]] = []
    cursor = 0
    for sp in spans:
        formatted = str(sp.get("formatted") or "")
        s_start = int(sp.get("start", 0))
        s_end = int(sp.get("end", 0))
        if formatted and 0 <= s_start < s_end <= len(text) and text[s_start:s_end] == formatted:
            aligned.append({**sp, "start": s_start, "end": s_end})
            cursor = max(cursor, s_end)
            continue
        if formatted:
            search_pos = cursor
            while True:
                idx = text.find(formatted, search_pos)
                if idx == -1:
                    break
                end_idx = idx + len(formatted)
                left_ok = not formatted[0].isalnum() or idx == 0 or not text[idx - 1].isalnum()
                right_ok = (
                    not formatted[-1].isalnum()
                    or end_idx == len(text)
                    or not text[end_idx].isalnum()
                )
                if left_ok and right_ok:
                    aligned.append({**sp, "start": idx, "end": end_idx})
                    cursor = end_idx
                    break
                search_pos = idx + 1
            if (
                aligned
                and aligned[-1].get("formatted") == formatted
                and aligned[-1]["start"] >= cursor - len(formatted)
            ):
                continue
        if 0 <= s_start < s_end <= len(text):
            aligned.append({**sp, "start": s_start, "end": s_end})
    aligned.sort(key=lambda item: (int(item["start"]), int(item["end"])))
    return aligned


def _span_matches_step(
    span: dict[str, Any],
    step: SequenceStep,
    format_re: re.Pattern[str] | None,
) -> bool:
    if step.normalizers and str(span.get("normalizer", "")) not in step.normalizers:
        return False
    if step.span_kinds and str(span.get("kind", "")) not in step.span_kinds:
        return False
    formatted = str(span.get("formatted") or "")
    if format_re is not None and not format_re.search(formatted):
        return False
    return bool(formatted)


def _anchor_distance(cand: SequenceCapture, a_start: int, a_end: int) -> tuple[int, int, int]:
    """Return distance key from anchor ``[a_start, a_end]`` to ``cand`` (either side allowed)."""
    if cand.start >= a_end:
        return (cand.start - a_end, 0, cand.start)
    if cand.end <= a_start:
        return (a_start - cand.end, 1, cand.start)
    return (0, 0, cand.start)


def _range_gap_words(text: str, cand: SequenceCapture, ref_start: int, ref_end: int) -> int:
    """Count words between reference range ``[ref_start, ref_end]`` and ``cand`` on either side."""
    if cand.start >= ref_end:
        return _count_gap_words(text[ref_end : cand.start])
    if cand.end <= ref_start:
        return _count_gap_words(text[cand.end : ref_start])
    return 0


class SequenceMatcher:
    """Cue-anchored ordered sequence matcher over normalized text and typed spans."""

    def __init__(self, rules: Iterable[SequenceRule]) -> None:
        self.rules: tuple[SequenceRule, ...] = tuple(rules)
        for rule in self.rules:
            for step in rule.steps:
                validate_safe_regex(step.pattern)
                validate_safe_regex(step.format_filter)
            for guard in rule.negative_guards:
                if self._find_rule_candidates(rule, guard, (), 0, check_guards=False):
                    raise ValueError(
                        f"SequenceRule {rule.name!r} matched its own negative guard: {guard!r}"
                    )

    @classmethod
    def from_json(cls, path: Path) -> SequenceMatcher:
        """Load ``SequenceRule`` definitions from a JSON file."""
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            raw_rules = payload.get("rules", [])
        elif isinstance(payload, list):
            raw_rules = payload
        else:
            raise ValueError(f"Expected JSON list or {{'rules': [...]}} in {path}.")
        rules = [SequenceRule.model_validate(item) for item in raw_rules]
        return cls(rules)

    def _find_step_candidates(
        self,
        step: SequenceStep,
        text: str,
        spans: Sequence[dict[str, Any]],
        cursor: int,
        sent_end: int,
        *,
        ignore_gap_limit: bool = False,
    ) -> list[SequenceCapture]:
        format_re = re.compile(step.format_filter) if step.format_filter else None
        conn_res = [_compile_cue_regex(c) for c in step.connector_before]
        candidates: list[SequenceCapture] = []

        def _valid_gap(cand_start: int) -> bool:
            if cand_start < cursor or cand_start > sent_end:
                return False
            gap = text[cursor:cand_start]
            if _SENTENCE_STOP_RE.search(gap):
                return False
            if ignore_gap_limit:
                if conn_res:
                    return any(cre.search(gap) is not None for cre in conn_res)
                return True
            if conn_res:
                matched_conn = False
                for cre in conn_res:
                    cm = cre.search(gap)
                    if cm is not None and _count_gap_words(gap[cm.end() :]) <= step.max_gap_words:
                        matched_conn = True
                        break
                if not matched_conn:
                    return False
                return _count_gap_words(gap) <= step.max_gap_words + 2
            return _count_gap_words(gap) <= step.max_gap_words

        use_upstream_spans = step.pattern is None or bool(step.normalizers or step.span_kinds)
        if use_upstream_spans:
            for sp in spans:
                sp_start = int(sp["start"])
                sp_end = int(sp["end"])
                if sp_start < cursor or sp_end > sent_end:
                    continue
                if not _valid_gap(sp_start):
                    continue
                if not _span_matches_step(sp, step, format_re):
                    continue
                formatted = str(sp.get("formatted") or text[sp_start:sp_end])
                candidates.append(
                    SequenceCapture(
                        role=step.role,
                        start=sp_start,
                        end=sp_end,
                        text=text[sp_start:sp_end],
                        formatted=formatted,
                        normalizer=str(sp["normalizer"]) if sp.get("normalizer") else None,
                        span_kind=str(sp["kind"]) if sp.get("kind") else None,
                    )
                )

        if not candidates and step.pattern is not None:
            pat_re = re.compile(step.pattern)
            for pm in pat_re.finditer(text, cursor, sent_end):
                if not _valid_gap(pm.start()):
                    continue
                val = pm.group(0)
                if format_re is not None and not format_re.search(val):
                    continue
                candidates.append(
                    SequenceCapture(
                        role=step.role,
                        start=pm.start(),
                        end=pm.end(),
                        text=val,
                        formatted=val,
                        normalizer=None,
                        span_kind="pattern",
                    )
                )

        candidates.sort(key=lambda c: (c.start, c.end))
        return candidates

    def _find_rule_candidates(
        self,
        rule: SequenceRule,
        text: str,
        spans: Sequence[dict[str, Any]],
        rule_idx: int,
        *,
        check_guards: bool = True,
    ) -> list[tuple[tuple[int, int, int, int], SequenceMatchSpan, SequenceRule]]:
        anchor_res = [_compile_cue_regex(a) for a in rule.anchors]
        neg_res = [_compile_cue_regex(n) for n in rule.negation_cues]
        guard_res = [_compile_cue_regex(g) for g in rule.negative_guards if g.strip()]

        results: list[tuple[tuple[int, int, int, int], SequenceMatchSpan, SequenceRule]] = []
        for anchor_re in anchor_res:
            for anchor_match in anchor_re.finditer(text):
                a_start, a_end = anchor_match.start(), anchor_match.end()
                sent_start, sent_end = _sentence_bounds(text, a_start)
                sentence_slice = text[sent_start:sent_end]
                if check_guards and any(gre.search(sentence_slice) for gre in guard_res):
                    continue
                if any(nre.search(sentence_slice) for nre in neg_res):
                    continue

                captured_list: list[SequenceCapture] = []
                matched_all = True
                if rule.unordered_steps:
                    used_ranges: list[tuple[int, int]] = []
                    for step in rule.steps:
                        ref_ranges = [(a_start, a_end), *used_ranges]
                        step_cands = [
                            cand
                            for cand in self._find_step_candidates(
                                step,
                                text,
                                spans,
                                sent_start,
                                sent_end,
                                ignore_gap_limit=True,
                            )
                            if not _overlaps(cand.start, cand.end, used_ranges)
                            and min(
                                _range_gap_words(text, cand, r_start, r_end)
                                for r_start, r_end in ref_ranges
                            )
                            <= step.max_gap_words
                        ]
                        if not step_cands:
                            if step.optional:
                                continue
                            matched_all = False
                            break
                        step_cands.sort(key=lambda c: _anchor_distance(c, a_start, a_end))
                        first = step_cands[0]
                        captured_list.append(first)
                        used_ranges.append((first.start, first.end))
                        if step.repeatable:
                            for extra in step_cands[1:]:
                                if not _overlaps(extra.start, extra.end, used_ranges):
                                    captured_list.append(extra)
                                    used_ranges.append((extra.start, extra.end))
                else:
                    cursor = a_end
                    for step in rule.steps:
                        step_cands = self._find_step_candidates(step, text, spans, cursor, sent_end)
                        if not step_cands:
                            if step.optional:
                                continue
                            matched_all = False
                            break
                        first = step_cands[0]
                        captured_list.append(first)
                        cursor = first.end
                        if step.repeatable:
                            while True:
                                more = self._find_step_candidates(
                                    step, text, spans, cursor, sent_end
                                )
                                if not more or more[0].end <= cursor:
                                    break
                                captured_list.append(more[0])
                                cursor = more[0].end

                if not matched_all or not captured_list:
                    continue

                roles_map: dict[str, str | list[str]] = {}
                captures_map: dict[str, SequenceCapture | list[SequenceCapture]] = {}
                for cap in captured_list:
                    existing_role = roles_map.get(cap.role)
                    if existing_role is None:
                        roles_map[cap.role] = cap.formatted
                        captures_map[cap.role] = cap
                    elif isinstance(existing_role, list):
                        existing_role.append(cap.formatted)
                        existing_cap = captures_map[cap.role]
                        if isinstance(existing_cap, list):
                            existing_cap.append(cap)
                    else:
                        roles_map[cap.role] = [existing_role, cap.formatted]
                        first_cap = captures_map[cap.role]
                        assert isinstance(first_cap, SequenceCapture)
                        captures_map[cap.role] = [first_cap, cap]

                if rule.unordered_steps:
                    match_start = min(a_start, min(c.start for c in captured_list))
                    match_end = max(a_end, max(c.end for c in captured_list))
                else:
                    match_start = a_start
                    match_end = captured_list[-1].end
                if rule.template is not None:
                    fmt_ctx = {
                        k: (", ".join(v) if isinstance(v, list) else v)
                        for k, v in roles_map.items()
                    }

                    def _replace_slot(match: re.Match[str], ctx: dict[str, str] = fmt_ctx) -> str:
                        return ctx.get(match.group(1), match.group(0))

                    rendered = _TEMPLATE_SLOT_RE.sub(_replace_slot, rule.template)
                else:
                    rendered = text[match_start:match_end]

                span_obj = SequenceMatchSpan(
                    start=match_start,
                    end=match_end,
                    rule_name=rule.name,
                    roles=roles_map,
                    captures=captures_map,
                    rendered=rendered,
                )
                span_len_score = (
                    -(match_end - match_start)
                    if rule.unordered_steps
                    else (match_end - match_start)
                )
                span_len_score = (
                    -(match_end - match_start)
                    if rule.unordered_steps
                    else (match_end - match_start)
                )
                score_key = (
                    len(captured_list),
                    span_len_score,
                    -match_start,
                    -rule_idx,
                )
                results.append((score_key, span_obj, rule))

        return results

    def _select_matches(
        self,
        text: str,
        spans: Sequence[dict[str, Any]] = (),
        *,
        locale: str | None = None,
    ) -> list[tuple[SequenceMatchSpan, SequenceRule]]:
        if not self.rules or not text:
            return []

        aligned = _align_spans(text, spans)
        candidates: list[tuple[tuple[int, int, int, int], SequenceMatchSpan, SequenceRule]] = []
        for idx, rule in enumerate(self.rules):
            if rule.locale is not None and locale is not None and rule.locale != locale:
                continue
            if rule.locale is not None and locale is None:
                continue
            candidates.extend(self._find_rule_candidates(rule, text, aligned, idx))

        candidates.sort(key=lambda item: item[0], reverse=True)
        accepted: list[tuple[SequenceMatchSpan, SequenceRule]] = []
        occupied: list[tuple[int, int]] = []
        for _score, span_obj, rule in candidates:
            if _overlaps(span_obj.start, span_obj.end, occupied):
                continue
            accepted.append((span_obj, rule))
            occupied.append((span_obj.start, span_obj.end))

        accepted.sort(key=lambda pair: pair[0].start)
        return accepted

    def extract_spans(
        self,
        text: str,
        spans: Sequence[dict[str, Any]] = (),
        *,
        locale: str | None = None,
    ) -> list[SequenceMatchSpan]:
        """Extract non-overlapping :class:`SequenceMatchSpan` objects from ``text``."""
        return [sp for sp, _rule in self._select_matches(text, spans, locale=locale)]

    def apply(
        self,
        text: str,
        spans: Sequence[dict[str, Any]] = (),
        *,
        locale: str | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Apply sequence rules, returning updated text (for templated rules) and span dicts."""
        selected = self._select_matches(text, spans, locale=locale)
        if not selected:
            return text, list(spans)

        parts: list[str] = []
        cursor = 0
        delta = 0
        splices: list[tuple[int, int, int]] = []
        seq_records: list[dict[str, Any]] = []
        for m, rule in selected:
            if rule.template is None:
                dumped = m.model_dump()
                dumped["start"] = m.start + delta
                dumped["end"] = m.end + delta
                dumped["normalizer"] = "sequence_matcher"
                dumped["stage"] = "sequence"
                dumped["formatted"] = m.rendered
                seq_records.append(dumped)
                continue
            parts.append(text[cursor : m.start])
            parts.append(m.rendered)
            cursor = m.end
            new_start = m.start + delta
            new_end = new_start + len(m.rendered)
            shift = len(m.rendered) - (m.end - m.start)
            splices.append((m.start, m.end, shift))
            delta += shift
            dumped = m.model_dump()
            dumped["start"] = new_start
            dumped["end"] = new_end
            dumped["normalizer"] = "sequence_matcher"
            dumped["stage"] = "sequence"
            dumped["formatted"] = m.rendered
            seq_records.append(dumped)
        out_text = "".join(parts) + text[cursor:] if parts else text

        out_spans: list[dict[str, Any]] = []
        for sp in spans:
            if not splices:
                out_spans.append(sp)
                continue
            sp_start = int(sp.get("start", 0))
            sp_end = int(sp.get("end", 0))
            sp_delta = 0
            overlaps_splice = False
            for s_start, s_end, shift in splices:
                if sp_start >= s_end:
                    sp_delta += shift
                elif sp_end <= s_start:
                    break
                else:
                    overlaps_splice = True
                    break
            if overlaps_splice:
                continue
            updated = dict(sp)
            updated["start"] = sp_start + sp_delta
            updated["end"] = sp_end + sp_delta
            out_spans.append(updated)
        out_spans.extend(seq_records)
        return out_text, out_spans


def with_sequence_rules(
    fn: Callable[[str], str],
    *,
    rules: Iterable[SequenceRule],
    locale: str | None = None,
) -> Callable[[str], str]:
    """Wrap a custom normalization function with post-step ``SequenceMatcher`` rules."""
    matcher = SequenceMatcher(rules)

    def _wrapped(text: str) -> str:
        out = fn(text)
        return matcher.apply(out, (), locale=locale)[0]

    return _wrapped
