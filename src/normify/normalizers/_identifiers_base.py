"""Shared spoken acronyms, alphanumeric codes & serials normalizer engine."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import ConfigDict, Field

from normify.normalizers._base import (
    BaseLocaleConfig,
    SpanNormalizerMixin,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan

_TOKEN_RE = re.compile(r"[A-Za-zÀ-ÿ0-9]+|[\u4e00-\u9fff]")

_SHARED_NATO: dict[str, str] = {
    "alpha": "A",
    "alfa": "A",
    "bravo": "B",
    "charlie": "C",
    "delta": "D",
    "echo": "E",
    "foxtrot": "F",
    "golf": "G",
    "hotel": "H",
    "india": "I",
    "juliet": "J",
    "juliett": "J",
    "kilo": "K",
    "lima": "L",
    "mike": "M",
    "november": "N",
    "oscar": "O",
    "papa": "P",
    "quebec": "Q",
    "romeo": "R",
    "sierra": "S",
    "tango": "T",
    "uniform": "U",
    "victor": "V",
    "whiskey": "W",
    "x-ray": "X",
    "xray": "X",
    "yankee": "Y",
    "zulu": "Z",
}


class AcronymSpan(BaseSpan):
    """Structured uppercase acronym span (e.g., ``PDF``, ``USA``)."""

    kind: Literal["acronym"] = "acronym"
    acronym: str = Field(min_length=2)

    def format(self) -> str:
        """Render the uppercase acronym."""
        return self.acronym


class SerialCodeSpan(BaseSpan):
    """Structured alphanumeric / dash-joined serial code span (e.g., ``ABC-123``, ``AB3``)."""

    kind: Literal["serial_code"] = "serial_code"
    code: str = Field(min_length=2)

    def format(self) -> str:
        """Render the serial code."""
        return self.code


class IdentifiersLocaleConfig(BaseLocaleConfig):
    """Declarative configuration for a locale ``identifiers`` normalizer."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    is_cjk: bool = False
    digit_words: dict[str, str] = Field(default_factory=dict)
    dash_words: tuple[str, ...] = ("dash", "hyphen")
    nato_map: dict[str, str] = Field(default_factory=lambda: dict(_SHARED_NATO))
    non_identifier_contexts: tuple[re.Pattern[str], ...] = ()


class BaseIdentifiersNormalizer(SpanNormalizerMixin[BaseSpan]):
    """Single-source-of-truth ``identifiers`` normalizer."""

    def __init__(self, config: IdentifiersLocaleConfig) -> None:
        self.config = config
        self._digit_lower = {k.lower(): v for k, v in config.digit_words.items()}
        self._dash_lower = {w.lower() for w in config.dash_words}
        self._nato_lower = {k.lower(): v for k, v in config.nato_map.items()}

    def _classify(self, tok: str) -> tuple[str, str] | None:
        low = tok.lower()
        if low in self._dash_lower:
            return ("dash", "-")
        if low in self._nato_lower:
            return ("nato", self._nato_lower[low])
        if tok.isdigit():
            return ("digit", tok)
        if low in self._digit_lower:
            return ("digit", self._digit_lower[low])
        if len(tok) == 1 and tok.isascii() and tok.isalpha():
            return ("letter", tok.upper())
        return None

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract structured ``AcronymSpan`` and ``SerialCodeSpan`` intervals."""
        if not text:
            return []

        guard_ranges = [
            (m.start(), m.end())
            for pat in self.config.non_identifier_contexts
            for m in pat.finditer(text)
        ]
        tokens = list(_TOKEN_RE.finditer(text))
        spans: list[BaseSpan] = []
        i = 0
        n = len(tokens)

        while i < n:
            first = self._classify(tokens[i].group(0))
            if first is None or first[0] == "dash":
                i += 1
                continue

            run: list[tuple[int, int, str, str]] = [
                (tokens[i].start(), tokens[i].end(), first[0], first[1])
            ]
            j = i + 1
            while j < n:
                gap = text[tokens[j - 1].end() : tokens[j].start()]
                if not re.fullmatch(r"[ \t]+", gap):
                    break
                cls_tok = self._classify(tokens[j].group(0))
                if cls_tok is None:
                    break
                if cls_tok[0] == "dash" and run[-1][2] == "dash":
                    break
                run.append((tokens[j].start(), tokens[j].end(), cls_tok[0], cls_tok[1]))
                j += 1

            while run and run[-1][2] == "dash":
                run.pop()
                j -= 1

            if not run:
                i += 1
                continue

            start_pos = run[0][0]
            end_pos = run[-1][1]
            if _overlaps(start_pos, end_pos, guard_ranges):
                i += 1
                continue

            kinds = [r[2] for r in run]
            has_dash = "dash" in kinds
            has_digit = "digit" in kinds
            nato_count = kinds.count("nato")
            letter_count = kinds.count("letter")
            alpha_count = nato_count + letter_count
            digit_count = kinds.count("digit")
            rendered = "".join(r[3] for r in run)

            if has_dash and (alpha_count + digit_count) >= 3:
                spans.append(SerialCodeSpan(start=start_pos, end=end_pos, code=rendered))
                i = j
            elif nato_count >= 2 or (
                nato_count >= 1 and (letter_count + digit_count) >= 1 and len(run) >= 2
            ):
                if has_digit:
                    spans.append(SerialCodeSpan(start=start_pos, end=end_pos, code=rendered))
                else:
                    spans.append(AcronymSpan(start=start_pos, end=end_pos, acronym=rendered))
                i = j
            elif letter_count >= 3 and not has_digit:
                spans.append(AcronymSpan(start=start_pos, end=end_pos, acronym=rendered))
                i = j
            elif letter_count >= 2 and digit_count >= 1:
                spans.append(SerialCodeSpan(start=start_pos, end=end_pos, code=rendered))
                i = j
            else:
                i += 1

        return spans
