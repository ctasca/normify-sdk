"""Shared abstract acoustic repair engine parameterized per locale."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal

from pydantic import ConfigDict

from normify.normalizers._base import BaseLocaleConfig, alt_pattern
from normify.normalizers.schemas import BaseSpan

RepairCategory = Literal[
    "elongation",
    "partial_stutter",
    "correction",
    "filler",
    "hedge",
    "stutter",
    "homophone",
]


class AcousticRepairSpan(BaseSpan):
    """Structured audit record for an STT acoustic repair."""

    kind: Literal["acoustic_repair"] = "acoustic_repair"
    category: RepairCategory
    original: str
    replacement: str

    def format(self) -> str:
        """Render the repaired replacement text."""
        return self.replacement


_ELONGATION_RE = re.compile(r"([^\W\d_])\1{2,}", re.UNICODE)
_PARTIAL_STUTTER_RE = re.compile(
    r"\b([^\W\d_]{1,2})-\s+(?=\1[^\W\d_]*\b)", re.IGNORECASE | re.UNICODE
)
_WORD_STUTTER_RE = re.compile(r"\b([^\W\d_]+)(?:\s+\1)+\b", re.IGNORECASE | re.UNICODE)
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.;:!?])")
_ORPHAN_COMMA_RE = re.compile(r"(?:^|\s),\s*(?=,|$)")


class AcousticLocaleConfig(BaseLocaleConfig):
    """Declarative STT acoustic repair rules for a locale."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    fillers: tuple[str, ...] = ()
    hedges: tuple[str, ...] = ()
    correction_markers: tuple[str, ...] = ()
    homophone_rules: tuple[tuple[re.Pattern[str], str], ...] = ()
    stutter_skip_words: frozenset[str] = frozenset()
    strip_hedges: bool = True
    collapse_stutters: bool = True
    apply_corrections: bool = True
    is_cjk: bool = False


class BaseAcousticNormalizer:
    """Single-source-of-truth STT acoustic repair layer driven by ``AcousticLocaleConfig``."""

    def __init__(self, config: AcousticLocaleConfig) -> None:
        self.config = config
        self._stutter_skip_lower = frozenset(w.lower() for w in config.stutter_skip_words)
        self._hedges_lower = frozenset(h.lower() for h in config.hedges)

        terms = list(config.fillers)
        if config.strip_hedges:
            terms.extend(config.hedges)
        sorted_terms = sorted({t for t in terms if t}, key=len, reverse=True)
        if sorted_terms:
            alt = alt_pattern(sorted_terms)
            if config.is_cjk:
                self._filler_re: re.Pattern[str] | None = re.compile(
                    rf"[，,]?\s*(?:{alt})\s*[，,]?"
                )
            else:
                self._filler_re = re.compile(
                    rf"(?<!\w)(?:{alt})(?!\w)\s*,?",
                    re.IGNORECASE | re.UNICODE,
                )
        else:
            self._filler_re = None

        if config.correction_markers:
            corr_alt = alt_pattern(config.correction_markers)
            if config.is_cjk:
                self._correction_re: re.Pattern[str] | None = re.compile(
                    rf"(?:[^\s，,。！？]+)[，,\s]*(?:{corr_alt})[，,\s]*"
                )
            else:
                self._correction_re = re.compile(
                    rf"(?:^|(?<=\s))[^\s,.;:!?]+(?:\s*,)?\s+(?:{corr_alt})(?!\w)\s*,?\s*",
                    re.IGNORECASE | re.UNICODE,
                )
        else:
            self._correction_re = None

    def normalize_elongations(self, text: str) -> str:
        """Collapse 3+ repeated identical letters (e.g. ``ehhhm`` -> ``ehm``)."""
        return _ELONGATION_RE.sub(r"\1", text)

    def strip_partial_stutters(self, text: str) -> str:
        """Remove hyphenated false-start stutters (e.g. ``v- venti`` -> ``venti``)."""
        if self.config.is_cjk:
            return text
        return _PARTIAL_STUTTER_RE.sub("", text)

    def apply_self_corrections(self, text: str) -> str:
        """Drop the immediately retracted token before a self-correction marker."""
        if not self.config.apply_corrections or self._correction_re is None:
            return text
        return self._correction_re.sub("", text)

    def strip_fillers_and_hedges(self, text: str) -> str:
        """Remove filled pauses and configured discourse hedges."""
        if self._filler_re is None:
            return text
        return self._filler_re.sub(" " if not self.config.is_cjk else "", text)

    def collapse_word_stutters(self, text: str) -> str:
        """Collapse immediate repeated non-numeric words (e.g. ``su su`` -> ``su``)."""
        if not self.config.collapse_stutters or self.config.is_cjk:
            return text

        def _repl(match: re.Match[str]) -> str:
            word = match.group(1)
            if word.lower() in self._stutter_skip_lower:
                return match.group(0)
            return word

        return _WORD_STUTTER_RE.sub(_repl, text)

    def apply_homophone_repairs(self, text: str) -> str:
        """Apply context-anchored ASR homophone corrections."""
        result = text
        for pattern, replacement in self.config.homophone_rules:
            result = pattern.sub(replacement, result)
        return result

    def cleanup_whitespace_and_punctuation(self, text: str) -> str:
        """Normalize spacing and orphaned punctuation after acoustic stripping."""
        result = _ORPHAN_COMMA_RE.sub("", text)
        result = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", result)
        result = _MULTI_SPACE_RE.sub(" ", result)
        return result.strip()

    def _collect_sub(
        self,
        text: str,
        pattern: re.Pattern[str],
        repl: str | Callable[[re.Match[str]], str],
        category: RepairCategory | Callable[[str], RepairCategory],
        spans: list[AcousticRepairSpan],
    ) -> str:
        def _wrapped(match: re.Match[str]) -> str:
            original = match.group(0)
            replacement = repl(match) if callable(repl) else match.expand(repl)
            if replacement != original:
                resolved_cat = category(original) if callable(category) else category
                spans.append(
                    AcousticRepairSpan(
                        start=match.start(),
                        end=match.end(),
                        category=resolved_cat,
                        original=original,
                        replacement=replacement,
                    )
                )
            return replacement

        return pattern.sub(_wrapped, text)

    def _filler_category(self, original: str) -> RepairCategory:
        cleaned = original.strip(" \t\n\r,，").lower()
        return "hedge" if cleaned in self._hedges_lower else "filler"

    def extract_spans(self, text: str) -> list[AcousticRepairSpan]:
        """Extract categorized ``AcousticRepairSpan`` audit records across all repair stages."""
        spans: list[AcousticRepairSpan] = []
        current = self._collect_sub(text, _ELONGATION_RE, r"\1", "elongation", spans)
        if not self.config.is_cjk:
            current = self._collect_sub(current, _PARTIAL_STUTTER_RE, "", "partial_stutter", spans)
        if self.config.apply_corrections and self._correction_re is not None:
            current = self._collect_sub(current, self._correction_re, "", "correction", spans)
        if self._filler_re is not None:
            filler_repl = "" if self.config.is_cjk else " "
            current = self._collect_sub(
                current, self._filler_re, filler_repl, self._filler_category, spans
            )
        if self.config.collapse_stutters and not self.config.is_cjk:

            def _stutter_repl(match: re.Match[str]) -> str:
                word = match.group(1)
                return match.group(0) if word.lower() in self._stutter_skip_lower else word

            current = self._collect_sub(current, _WORD_STUTTER_RE, _stutter_repl, "stutter", spans)
        for pattern, replacement in self.config.homophone_rules:
            current = self._collect_sub(current, pattern, replacement, "homophone", spans)
        return spans

    def normalize(self, text: str) -> str:
        """Run the full acoustic repair pipeline on ``text``."""
        result = self.normalize_elongations(text)
        result = self.strip_partial_stutters(result)
        result = self.apply_self_corrections(result)
        result = self.strip_fillers_and_hedges(result)
        result = self.collapse_word_stutters(result)
        result = self.apply_homophone_repairs(result)
        return self.cleanup_whitespace_and_punctuation(result)

    def __call__(self, text: str) -> str:
        """Apply acoustic repair to ``text``."""
        return self.normalize(text)
