"""Shared abstract math normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field, field_validator

from normify.normalizers._base import BaseLocaleConfig
from normify.normalizers._base import overlaps as _overlaps
from normify.normalizers.schemas import (
    DecimalSpan,
    ExponentSpan,
    IntegerSpan,
    NormalizedSpan,
    PercentSpan,
    RatioSpan,
    SignedSpan,
)


def _covers_phrase(phrase: str, start: int, end: int) -> bool:
    return not phrase[:start].strip() and not phrase[end:].strip()


_UNICODE_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


class FractionConfig(BaseModel):
    """Locale-specific fraction vocabulary for halves and quarters."""

    model_config = ConfigDict(frozen=True)

    one_words: tuple[str, ...]
    two_words: tuple[str, ...]
    three_words: tuple[str, ...]
    half_words: tuple[str, ...]
    quarter_words: tuple[str, ...]
    quarters_words: tuple[str, ...]
    connectors: tuple[str, ...] = ()
    clock_follow_words: tuple[str, ...] = ()

    @field_validator("one_words", "half_words", "quarter_words")
    @classmethod
    def _validate_non_empty_tuple(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            raise ValueError("FractionConfig word tuples must not be empty.")
        return value


class MathLocaleConfig(BaseLocaleConfig):
    """Declarative vocabulary and rules for a locale math normalizer."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    small_numbers: dict[str, int]
    digit_words: tuple[str, ...]
    tens: tuple[str, ...]
    teens_and_tens: tuple[str, ...]
    scales: dict[str, int]
    connectors: tuple[str, ...]
    decimal_words: tuple[str, ...]
    ratio_words: tuple[str, ...]
    sign_words: dict[str, str]
    standalone_skip_words: tuple[str, ...] = ()
    century_year_prefixes: tuple[str, ...] = ()
    digit_hundreds: dict[str, int] = Field(default_factory=dict)
    nonzero_digit_words: tuple[str, ...] = ()
    zero_words: tuple[str, ...] = ()
    fraction: FractionConfig | None = None
    parse_tokens_hook: Callable[[list[str], bool], int | None] | None = None
    connector_validator: Callable[[str, str], bool] | None = None
    adjacent_pair_validator: Callable[[str | None, str, str], bool] | None = None
    non_numeric_contexts: tuple[re.Pattern[str], ...] = ()
    digit_hundreds_block_suffix: re.Pattern[str] | None = None
    fraction_block_prefix: re.Pattern[str] | None = None
    percent_words: tuple[str, ...] = ()
    exponent_words: tuple[str, ...] = ()
    squared_words: tuple[str, ...] = ()
    cubed_words: tuple[str, ...] = ()

    @field_validator("small_numbers", "scales")
    @classmethod
    def _validate_non_empty_keys(cls, value: dict[str, int]) -> dict[str, int]:
        if any(not k.strip() for k in value):
            raise ValueError("Vocabulary keys must not be empty.")
        return value

    @field_validator("sign_words")
    @classmethod
    def _validate_sign_words(cls, value: dict[str, str]) -> dict[str, str]:
        for k, v in value.items():
            if not k.strip() or not v.strip():
                raise ValueError("sign_words keys and symbols must not be empty.")
        return value


class BaseMathNormalizer:
    """Single-source-of-truth math normalizer driven by ``MathLocaleConfig``."""

    def __init__(self, config: MathLocaleConfig) -> None:
        self.config = config
        self._connectors_lower = frozenset(c.lower() for c in config.connectors)
        self._small_numbers_lower = {k.lower(): v for k, v in config.small_numbers.items()}
        self._scales_map_lower = {k.lower(): v for k, v in config.scales.items()}
        self._digit_words_lower = frozenset(w.lower() for w in config.digit_words)
        self._nonzero_digit_words_lower = frozenset(
            w
            for w in (
                self._digit_words_lower | frozenset(w.lower() for w in config.nonzero_digit_words)
            )
            if self._small_numbers_lower.get(w, 0) != 0
        )
        self._zero_words_lower = (
            frozenset(w.lower() for w in config.zero_words)
            if config.zero_words
            else frozenset(
                w for w in self._digit_words_lower if self._small_numbers_lower.get(w) == 0
            )
        )
        self._tens_lower = frozenset(w.lower() for w in config.tens)
        self._teens_and_tens_lower = frozenset(w.lower() for w in config.teens_and_tens)
        self._teens_lower = self._teens_and_tens_lower - self._tens_lower
        self._digit_hundreds_lower = frozenset(w.lower() for w in config.digit_hundreds)
        self._century_year_prefixes_lower = frozenset(
            w.lower() for w in config.century_year_prefixes
        )
        self._scales_lower = frozenset(self._scales_map_lower)
        self._skip_words_lower = frozenset(w.lower() for w in config.standalone_skip_words)

        all_words = sorted(
            set(config.small_numbers) | set(config.scales),
            key=len,
            reverse=True,
        )
        word_alt = "|".join(re.escape(w) for w in all_words)
        if config.connectors:
            conn_alt = "|".join(re.escape(c) for c in config.connectors)
            joiner = rf"(?:-|\s+)(?:(?:{conn_alt})\s+)?"
        else:
            joiner = r"(?:-|\s+)"

        number_run_expr = rf"(?:{word_alt})(?:{joiner}(?:{word_alt}))*"
        operand_expr = rf"(?:\d+|{number_run_expr})"

        self._number_run = re.compile(rf"\b{number_run_expr}\b", re.IGNORECASE)

        if config.decimal_words:
            dec_alt = "|".join(
                re.escape(w) for w in sorted(config.decimal_words, key=len, reverse=True)
            )
            self._decimal_run: re.Pattern[str] | None = re.compile(
                rf"\b(?P<whole>{operand_expr})(?:-|\s+)(?:{dec_alt})(?:-|\s+)(?P<frac>{operand_expr})\b",
                re.IGNORECASE,
            )
            value_expr = rf"(?:\d+(?:\.\d+)?|{number_run_expr}(?:(?:-|\s+)(?:{dec_alt})(?:-|\s+){operand_expr})?)"
        else:
            self._decimal_run = None
            value_expr = rf"(?:\d+(?:\.\d+)?|{number_run_expr})"

        if config.percent_words:
            pct_alt = "|".join(
                re.escape(w) for w in sorted(config.percent_words, key=len, reverse=True)
            )
            self._percent_run: re.Pattern[str] | None = re.compile(
                rf"\b(?P<val>{value_expr})\s*(?:{pct_alt})\b",
                re.IGNORECASE,
            )
        else:
            self._percent_run = None

        sign_alt = "|".join(re.escape(w) for w in config.sign_words)
        if config.exponent_words:
            exp_alt = "|".join(
                re.escape(w) for w in sorted(config.exponent_words, key=len, reverse=True)
            )
            signed_exp_prefix = rf"(?:(?:{sign_alt})\s+|[+-]\s*)?" if sign_alt else r"(?:[+-]\s*)?"
            self._exponent_run: re.Pattern[str] | None = re.compile(
                rf"\b(?P<base>{value_expr})\s+(?:{exp_alt})\s+(?P<exp>{signed_exp_prefix}{value_expr})\b",
                re.IGNORECASE,
            )
        else:
            self._exponent_run = None

        power_suffix_words = (*config.squared_words, *config.cubed_words)
        if power_suffix_words:
            pow_alt = "|".join(
                re.escape(w) for w in sorted(power_suffix_words, key=len, reverse=True)
            )
            self._power_suffix_run: re.Pattern[str] | None = re.compile(
                rf"\b(?P<base>{value_expr})\s+(?P<pow>{pow_alt})\b",
                re.IGNORECASE,
            )
        else:
            self._power_suffix_run = None
        self._squared_lower = frozenset(w.lower() for w in config.squared_words)
        self._cubed_lower = frozenset(w.lower() for w in config.cubed_words)

        if config.ratio_words:
            ratio_alt = "|".join(
                re.escape(w) for w in sorted(config.ratio_words, key=len, reverse=True)
            )
            self._ratio_run: re.Pattern[str] | None = re.compile(
                rf"\b(?P<num>{operand_expr})\s+(?:{ratio_alt})\s+(?P<den>{operand_expr})\b",
                re.IGNORECASE,
            )
        else:
            self._ratio_run = None

        if config.zero_words and config.nonzero_digit_words and config.tens:
            zero_alt = "|".join(re.escape(w) for w in config.zero_words)
            ten_alt = "|".join(re.escape(w) for w in sorted(config.tens, key=len, reverse=True))
            unit_alt = "|".join(re.escape(w) for w in config.nonzero_digit_words)
            self._oh_hundredths: re.Pattern[str] | None = re.compile(
                rf"\b(?:{zero_alt})(?:-|\s+)(?P<ten>{ten_alt})(?:(?:-|\s+)(?P<unit>{unit_alt}))?\b",
                re.IGNORECASE,
            )
        else:
            self._oh_hundredths = None

        if config.fraction is not None:
            fc = config.fraction
            counts = sorted(
                set(fc.one_words) | set(fc.two_words) | set(fc.three_words),
                key=len,
                reverse=True,
            )
            parts = sorted(
                set(fc.half_words) | set(fc.quarter_words) | set(fc.quarters_words),
                key=len,
                reverse=True,
            )
            count_alt = "|".join(re.escape(w) for w in counts)
            part_alt = "|".join(re.escape(w) for w in parts)
            if fc.connectors:
                fconn_alt = "|".join(re.escape(c) for c in fc.connectors)
                frac_expr = (
                    rf"(?:(?P<whole>{number_run_expr})\s+(?:{fconn_alt})\s+"
                    rf"(?:(?P<wcount>{count_alt})\s+)?(?P<wpart>{part_alt})"
                    rf"|(?P<count>{count_alt})\s+(?P<part>{part_alt}))"
                )
            else:
                frac_expr = rf"(?P<count>{count_alt})\s+(?P<part>{part_alt})"
            if fc.clock_follow_words:
                clock_alt = "|".join(re.escape(w) for w in fc.clock_follow_words)
                clock_suffix = rf"(?P<clock>\s+(?:{clock_alt})\b)?"
            else:
                clock_suffix = ""
            self._fraction: re.Pattern[str] | None = re.compile(
                rf"\b{frac_expr}\b{clock_suffix}",
                re.IGNORECASE,
            )
        else:
            self._fraction = None

        self._sign_patterns: list[tuple[re.Pattern[str], str]] = [
            (re.compile(rf"\b{re.escape(word)}\s*(?=[0-9+-])", re.IGNORECASE), symbol)
            for word, symbol in sorted(
                config.sign_words.items(), key=lambda kv: len(kv[0]), reverse=True
            )
        ]
        self._sign_words_lower = {k.lower(): v for k, v in config.sign_words.items()}
        sign_alt = "|".join(re.escape(w) for w in config.sign_words)
        self._signed_prefix = (
            re.compile(rf"(?:\b(?:{sign_alt})\s+|[+-]\s*)$", re.IGNORECASE)
            if sign_alt
            else re.compile(r"[+-]\s*$")
        )

    def _run_parts(self, run: str) -> list[str]:
        return [w for w in run.lower().replace("-", " ").split() if w not in self._connectors_lower]

    def parse_run(self, run: str) -> int | None:
        """Parse a spoken number-word run into an integer."""
        raw = run.lower().replace("-", " ").split()
        parts = [w for w in raw if w not in self._connectors_lower]
        if not parts:
            return None
        adjacent = not any(w in self._connectors_lower for w in raw)

        if self.config.parse_tokens_hook is not None:
            hook_val = self.config.parse_tokens_hook(parts, adjacent)
            if hook_val is not None:
                return hook_val

        if (
            adjacent
            and self.config.digit_hundreds
            and parts[0] in self.config.digit_hundreds
            and len(parts) >= 2
            and parts[1] in self._teens_and_tens_lower
            and (len(parts) == 2 or (len(parts) == 3 and parts[2] in self.config.small_numbers))
        ):
            base = self.config.digit_hundreds[parts[0]] + self.config.small_numbers[parts[1]]
            if len(parts) == 3:
                return base + self.config.small_numbers[parts[2]]
            return base

        if (
            len(parts) == 2
            and parts[0] in self._tens_lower
            and parts[1] in self.config.small_numbers
        ):
            return self.config.small_numbers[parts[0]] + self.config.small_numbers[parts[1]]

        total = 0
        current = 0
        for word in parts:
            if word in self.config.small_numbers:
                current += self.config.small_numbers[word]
            elif word in self.config.scales:
                scale = self.config.scales[word]
                if scale == 100:
                    current = (current if current > 0 else 1) * 100
                else:
                    total += (current if current > 0 else 1) * scale
                    current = 0
            else:
                return None
        return total + current

    def _parse_operand(self, operand: str) -> int | None:
        stripped = operand.strip()
        if stripped.isdigit():
            return int(stripped)
        return self.parse_run(stripped)

    def _parse_decimal_parts(self, whole: str, frac: str) -> tuple[int, str] | None:
        whole_value = self._parse_operand(whole)
        if whole_value is None:
            return None
        frac_stripped = frac.strip()
        if frac_stripped.isdigit():
            return whole_value, frac_stripped
        frac_tokens = frac_stripped.lower().replace("-", " ").split()
        if frac_tokens and all(word in self._digit_words_lower for word in frac_tokens):
            digits = [str(self.config.small_numbers[word]) for word in frac_tokens]
            return whole_value, "".join(digits)
        parsed_compound = self.parse_run(frac_stripped)
        if parsed_compound is not None:
            return whole_value, str(parsed_compound)
        return None

    def _parse_value_expr(self, expr: str) -> str | None:
        stripped = expr.strip()
        if re.fullmatch(r"\d+(?:\.\d+)?", stripped):
            return stripped
        if self._decimal_run is not None:
            dec_match = self._decimal_run.fullmatch(stripped)
            if dec_match is not None:
                parts_dec = self._parse_decimal_parts(
                    dec_match.group("whole"), dec_match.group("frac")
                )
                if parts_dec is not None:
                    return f"{parts_dec[0]}.{parts_dec[1]}"
        parsed = self.parse_run(stripped)
        return str(parsed) if parsed is not None else None

    def _parse_signed_value_expr(self, expr: str) -> str | None:
        stripped = expr.strip()
        sign_symbol = ""
        if stripped.startswith(("+", "-")):
            sign_symbol = stripped[0]
            stripped = stripped[1:].strip()
        else:
            lowered = stripped.lower()
            for word, sym in sorted(
                self._sign_words_lower.items(), key=lambda kv: len(kv[0]), reverse=True
            ):
                if lowered.startswith(word) and (
                    len(lowered) == len(word) or lowered[len(word)].isspace()
                ):
                    sign_symbol = sym
                    stripped = stripped[len(word) :].strip()
                    break
        val = self._parse_value_expr(stripped)
        return f"{sign_symbol}{val}" if val is not None else None

    def _fraction_parts(self, match: re.Match[str]) -> tuple[int, str] | None:
        fc = self.config.fraction
        if fc is None:
            return None
        groups = match.groupdict()
        whole_raw = groups.get("whole")
        if whole_raw is not None:
            part = (groups.get("wpart") or "").lower()
            count_raw = groups.get("wcount")
            count = count_raw.lower() if count_raw else ""
            if part in fc.half_words:
                frac: str | None = "5" if (not count or count in fc.one_words) else None
            elif part in fc.quarter_words and (not count or count in fc.one_words):
                frac = "25"
            elif part in fc.quarters_words and count in fc.two_words:
                frac = "5"
            elif part in fc.quarters_words and count in fc.three_words:
                frac = "75"
            else:
                frac = None
            if frac is None:
                return None
            whole_val = self.parse_run(whole_raw)
            return (whole_val, frac) if whole_val is not None else None

        count = (groups.get("count") or "").lower()
        part = (groups.get("part") or "").lower()
        frac = None
        if part in fc.half_words:
            frac = "5" if count in fc.one_words else None
        elif part in fc.quarter_words and count in fc.one_words:
            frac = "25"
        elif part in fc.quarters_words:
            if count in fc.two_words:
                frac = "5"
            elif count in fc.three_words:
                frac = "75"
        if frac is None:
            return None
        return 0, frac

    def _is_valid_connector_join(self, prev_word: str, next_word: str) -> bool:
        if prev_word in self._scales_lower:
            return True
        if self.config.connector_validator is not None:
            return self.config.connector_validator(prev_word, next_word)
        return False

    def _can_continue_span(
        self,
        prev2_word: str | None,
        prev_word: str,
        word: str,
        next_word: str | None,
        sub_span_len: int,
        *,
        block_digit_hundreds: bool = False,
    ) -> bool:
        """Return True when ``word`` can validly continue a cardinal span after ``prev_word``."""
        if self.config.adjacent_pair_validator is not None and self.config.adjacent_pair_validator(
            prev2_word, prev_word, word
        ):
            return True

        # 1. Scale following a smaller scale or smaller small_numbers value.
        if word in self._scales_lower:
            target_scale = self._scales_map_lower[word]
            if prev_word in self._scales_lower:
                return self._scales_map_lower[prev_word] < target_scale
            prev_val = self._small_numbers_lower.get(prev_word)
            return prev_val is not None and prev_val < target_scale

        word_val = self._small_numbers_lower.get(word)
        if word_val is None:
            return False

        # 2. Smaller small_numbers value following a scale.
        if prev_word in self._scales_lower:
            return word_val < self._scales_map_lower[prev_word]

        prev_val = self._small_numbers_lower.get(prev_word)
        if prev_val is None:
            return False

        # 3. Smaller small_numbers value following a fused hundred or thousand.
        if prev_val >= 1000 and prev_val % 1000 == 0:
            return word_val < 1000
        if 100 <= prev_val < 1000 and prev_val % 100 == 0:
            return word_val < 100

        # 4. Pure ten followed by nonzero unit, or English century-year continuation.
        if prev_word in self._tens_lower:
            if word in self._nonzero_digit_words_lower:
                return True
            if sub_span_len == 1 and prev_word in self._century_year_prefixes_lower:
                if word in self._tens_lower and next_word in self._nonzero_digit_words_lower:
                    return True
                if word in self._zero_words_lower and next_word in self._nonzero_digit_words_lower:
                    return True
            return False

        # 5. Teen followed by English century-year continuation.
        if prev_word in self._teens_lower:
            if sub_span_len == 1 and prev_word in self._century_year_prefixes_lower:
                if word in self._tens_lower and next_word in self._nonzero_digit_words_lower:
                    return True
                if word in self._zero_words_lower and next_word in self._nonzero_digit_words_lower:
                    return True
            return False

        # 6. Single-digit unit: English digit_hundreds or century-year zero-tens completion.
        if prev_word in self._digit_words_lower:
            if (
                not block_digit_hundreds
                and sub_span_len == 1
                and prev_word in self._digit_hundreds_lower
                and word in self._teens_and_tens_lower
            ):
                return True
            return (
                prev2_word in self._century_year_prefixes_lower
                and prev_word in self._zero_words_lower
                and word in self._nonzero_digit_words_lower
            )

        return False

    def _split_text_spans_with_meta(
        self,
        text: str,
        base: int,
        *,
        block_digit_hundreds: bool = False,
    ) -> list[tuple[int, int, str, bool]]:
        """Split a number-word run into ``(start, end, text, is_adjacent_split)`` tuples."""
        tokens = list(_UNICODE_WORD_RE.finditer(text))
        if len(tokens) < 2:
            return [(base, base + len(text), text, False)]

        spans: list[tuple[int, int, str, bool]] = []
        sub_start = tokens[0].start()
        prev_tok = tokens[0]
        prev2_word: str | None = None
        sub_span_len = 1
        left_adjacent = False
        i = 1
        while i < len(tokens):
            tok = tokens[i]
            word = tok.group(0).lower()
            if word in self._connectors_lower:
                if i + 1 < len(tokens):
                    next_tok = tokens[i + 1]
                    next_word = next_tok.group(0).lower()
                    if self._is_valid_connector_join(prev_tok.group(0).lower(), next_word):
                        prev2_word = prev_tok.group(0).lower()
                        prev_tok = next_tok
                        sub_span_len += 1
                        i += 2
                        continue
                spans.append(
                    (
                        base + sub_start,
                        base + prev_tok.end(),
                        text[sub_start : prev_tok.end()],
                        left_adjacent,
                    )
                )
                if i + 1 < len(tokens):
                    sub_start = tokens[i + 1].start()
                    prev_tok = tokens[i + 1]
                    prev2_word = None
                    sub_span_len = 1
                    left_adjacent = False
                    i += 2
                    continue
                return spans

            prev_word = prev_tok.group(0).lower()
            next_word_opt = tokens[i + 1].group(0).lower() if i + 1 < len(tokens) else None
            if not self._can_continue_span(
                prev2_word,
                prev_word,
                word,
                next_word_opt,
                sub_span_len,
                block_digit_hundreds=block_digit_hundreds,
            ):
                spans.append(
                    (
                        base + sub_start,
                        base + prev_tok.end(),
                        text[sub_start : prev_tok.end()],
                        True,
                    )
                )
                sub_start = tok.start()
                prev2_word = None
                sub_span_len = 1
                left_adjacent = True
            else:
                prev2_word = prev_word
                sub_span_len += 1
            prev_tok = tok
            i += 1

        spans.append(
            (
                base + sub_start,
                base + prev_tok.end(),
                text[sub_start : prev_tok.end()],
                left_adjacent,
            )
        )
        return spans

    def _split_text_spans(self, text: str, base: int) -> list[tuple[int, int, str]]:
        """Split a number-word run at invalid connector joins and independent numbers."""
        return [
            (start, end, span_text)
            for start, end, span_text, _ in self._split_text_spans_with_meta(text, base)
        ]

    def _split_number_spans(
        self,
        match: re.Match[str],
        *,
        block_digit_hundreds: bool = False,
    ) -> list[tuple[int, int, str, bool]]:
        """Split adjacent independent numbers inside a regex match."""
        return self._split_text_spans_with_meta(
            match.group(0),
            match.start(),
            block_digit_hundreds=block_digit_hundreds,
        )

    def _trim_leading_operand(self, text: str, base: int) -> tuple[int, str]:
        """Return (start_offset, operand_text) keeping only the trailing valid span."""
        if text.strip().isdigit():
            return base, text
        spans = self._split_text_spans(text, base)
        last_start, _, last_text = spans[-1]
        return last_start, last_text

    def _trim_trailing_operand(self, text: str, base: int) -> tuple[int, str]:
        """Return (end_offset, operand_text) keeping only the leading valid span."""
        if text.strip().isdigit():
            return base + len(text), text
        spans = self._split_text_spans(text, base)
        _, first_end, first_text = spans[0]
        return first_end, first_text

    def _trim_decimal_frac_operand(self, text: str, base: int) -> tuple[int, str]:
        """Keep a leading contiguous digit-word run for decimals, else trim normally."""
        if text.strip().isdigit():
            return base + len(text), text
        tokens = list(_UNICODE_WORD_RE.finditer(text))
        if len(tokens) >= 2:
            digit_end_idx = 0
            for tok in tokens:
                if tok.group(0).lower() in self._digit_words_lower:
                    digit_end_idx += 1
                else:
                    break
            if digit_end_idx >= 2:
                last_end = tokens[digit_end_idx - 1].end()
                return base + last_end, text[:last_end]
        return self._trim_trailing_operand(text, base)

    def format_span(self, span: NormalizedSpan) -> str:
        """Format a structured span into its string representation."""
        return span.format()

    def _collect_spans(self, phrase: str) -> list[NormalizedSpan]:
        if phrase.isdigit():
            return [IntegerSpan(start=0, end=len(phrase), value=int(phrase))]

        spans: list[NormalizedSpan] = []
        occupied: list[tuple[int, int]] = [
            (ctx_match.start(), ctx_match.end())
            for pattern in self.config.non_numeric_contexts
            for ctx_match in pattern.finditer(phrase)
        ]

        if self._fraction is not None:
            for match in self._fraction.finditer(phrase):
                if (
                    self.config.fraction_block_prefix is not None
                    and self.config.fraction_block_prefix.search(phrase[: match.start()])
                ):
                    continue
                clock = match.groupdict().get("clock")
                end = match.start("clock") if clock else match.end()
                occupied.append((match.start(), end))
                if clock:
                    continue
                parts_frac = self._fraction_parts(match)
                if parts_frac is not None:
                    spans.append(
                        DecimalSpan(
                            start=match.start(),
                            end=end,
                            whole=parts_frac[0],
                            fractional=parts_frac[1],
                        )
                    )

        if self._percent_run is not None:
            pos = 0
            while (pct_match := self._percent_run.search(phrase, pos)) is not None:
                val_raw = pct_match.group("val")
                pct_start = pct_match.start("val")
                if (
                    self._decimal_run is None
                    or self._decimal_run.fullmatch(val_raw.strip()) is None
                ):
                    pct_start, val_raw = self._trim_leading_operand(val_raw, pct_start)
                pct_end = pct_match.end()
                pos = max(pct_end, pct_match.start() + 1)
                if _overlaps(pct_start, pct_end, occupied):
                    continue
                val_str = self._parse_value_expr(val_raw)
                occupied.append((pct_start, pct_end))
                if val_str is not None:
                    spans.append(PercentSpan(start=pct_start, end=pct_end, value=val_str))

        if self._exponent_run is not None:
            pos = 0
            while (exp_match := self._exponent_run.search(phrase, pos)) is not None:
                base_raw = exp_match.group("base")
                exp_start = exp_match.start("base")
                if (
                    self._decimal_run is None
                    or self._decimal_run.fullmatch(base_raw.strip()) is None
                ):
                    exp_start, base_raw = self._trim_leading_operand(base_raw, exp_start)
                exp_end = exp_match.end()
                pos = max(exp_end, exp_match.start() + 1)
                if _overlaps(exp_start, exp_end, occupied):
                    continue
                base_str = self._parse_value_expr(base_raw)
                exp_str = self._parse_signed_value_expr(exp_match.group("exp"))
                occupied.append((exp_start, exp_end))
                if base_str is not None and exp_str is not None:
                    spans.append(
                        ExponentSpan(
                            start=exp_start,
                            end=exp_end,
                            base=base_str,
                            exponent=exp_str,
                        )
                    )

        if self._power_suffix_run is not None:
            pos = 0
            while (pow_match := self._power_suffix_run.search(phrase, pos)) is not None:
                base_raw = pow_match.group("base")
                pow_start = pow_match.start("base")
                if (
                    self._decimal_run is None
                    or self._decimal_run.fullmatch(base_raw.strip()) is None
                ):
                    pow_start, base_raw = self._trim_leading_operand(base_raw, pow_start)
                pow_end = pow_match.end()
                pos = max(pow_end, pow_match.start() + 1)
                if _overlaps(pow_start, pow_end, occupied):
                    continue
                base_str = self._parse_value_expr(base_raw)
                pow_word = pow_match.group("pow").lower()
                exp_val = "2" if pow_word in self._squared_lower else "3"
                occupied.append((pow_start, pow_end))
                if base_str is not None:
                    spans.append(
                        ExponentSpan(
                            start=pow_start,
                            end=pow_end,
                            base=base_str,
                            exponent=exp_val,
                        )
                    )

        if self._decimal_run is not None:
            pos = 0
            while (dec_match := self._decimal_run.search(phrase, pos)) is not None:
                dec_start, whole_text = self._trim_leading_operand(
                    dec_match.group("whole"), dec_match.start("whole")
                )
                dec_end, frac_text = self._trim_decimal_frac_operand(
                    dec_match.group("frac"), dec_match.start("frac")
                )
                pos = max(dec_end, dec_match.start() + 1)
                if _overlaps(dec_start, dec_end, occupied):
                    continue
                parts_dec = self._parse_decimal_parts(whole_text, frac_text)
                occupied.append((dec_start, dec_end))
                if parts_dec is not None:
                    spans.append(
                        DecimalSpan(
                            start=dec_start,
                            end=dec_end,
                            whole=parts_dec[0],
                            fractional=parts_dec[1],
                        )
                    )

        if self._ratio_run is not None:
            pos = 0
            while (ratio_match := self._ratio_run.search(phrase, pos)) is not None:
                rat_start, num_text = self._trim_leading_operand(
                    ratio_match.group("num"), ratio_match.start("num")
                )
                rat_end, den_text = self._trim_trailing_operand(
                    ratio_match.group("den"), ratio_match.start("den")
                )
                pos = max(rat_end, ratio_match.start() + 1)
                if _overlaps(rat_start, rat_end, occupied):
                    continue
                num_val = self._parse_operand(num_text)
                den_val = self._parse_operand(den_text)
                occupied.append((rat_start, rat_end))
                if num_val is not None and den_val is not None:
                    spans.append(
                        RatioSpan(
                            start=rat_start,
                            end=rat_end,
                            numerator=num_val,
                            denominator=den_val,
                        )
                    )

        if self._oh_hundredths is not None:
            for match in self._oh_hundredths.finditer(phrase):
                if _overlaps(match.start(), match.end(), occupied):
                    continue
                ten_val = self.config.small_numbers[match.group("ten").lower()]
                unit_raw = match.group("unit")
                unit_val = self.config.small_numbers[unit_raw.lower()] if unit_raw else 0
                cents = ten_val + unit_val
                occupied.append((match.start(), match.end()))
                spans.append(
                    DecimalSpan(
                        start=match.start(),
                        end=match.end(),
                        whole=0,
                        fractional=f"{cents:02d}",
                    )
                )

        number_spans = [
            span
            for match in self._number_run.finditer(phrase)
            for span in self._split_number_spans(
                match,
                block_digit_hundreds=(
                    self.config.digit_hundreds_block_suffix is not None
                    and self.config.digit_hundreds_block_suffix.search(phrase[match.end() :])
                    is not None
                ),
            )
            if not _overlaps(span[0], span[1], occupied)
        ]

        if (
            len(number_spans) == 1
            and not spans
            and _covers_phrase(phrase, number_spans[0][0], number_spans[0][1])
        ):
            span_start, span_end, span_text, _ = number_spans[0]
            parsed = self.parse_run(span_text)
            if parsed is not None:
                return [IntegerSpan(start=span_start, end=span_end, value=parsed)]

        for span_start, span_end, span_text, is_adjacent_split in number_spans:
            parts = self._run_parts(span_text)
            if (
                len(parts) == 1
                and parts[0] in self._skip_words_lower
                and not self._signed_prefix.search(phrase[:span_start])
                and not (is_adjacent_split and parts[0] not in self._zero_words_lower)
            ):
                continue
            if not any(
                part in self.config.small_numbers or part in self.config.scales for part in parts
            ):
                continue
            parsed = self.parse_run(span_text)
            if parsed is None:
                continue
            spans.append(IntegerSpan(start=span_start, end=span_end, value=parsed))

        return sorted(spans, key=lambda s: s.start)

    def extract_spans(self, text: str) -> list[NormalizedSpan]:
        """Extract validated Pydantic span models from ``text`` in left-to-right order."""
        raw_spans = self._collect_spans(text)
        result: list[NormalizedSpan] = []
        for span in raw_spans:
            if isinstance(span, (IntegerSpan, DecimalSpan, RatioSpan, PercentSpan)):
                prefix_match = self._signed_prefix.search(text[: span.start])
                if prefix_match is not None:
                    token = prefix_match.group(0).strip().lower()
                    sign_sym = (
                        token if token in ("+", "-") else self._sign_words_lower.get(token, "")
                    )
                    if sign_sym in ("+", "-"):
                        result.append(
                            SignedSpan(
                                start=prefix_match.start(),
                                end=span.end,
                                sign=cast(Literal["+", "-"], sign_sym),
                                value=span.format(),
                            )
                        )
                        continue
            result.append(span)
        return result

    def words_to_numbers(self, phrase: str) -> str:
        """Convert spoken numbers, decimals, fractions, and ratios into canonical digits."""
        spans = self._collect_spans(phrase)
        result = phrase
        for span in sorted(spans, key=lambda s: s.start, reverse=True):
            rendered = self.format_span(span)
            if phrase[span.start : span.end] != rendered:
                result = result[: span.start] + rendered + result[span.end :]
        return result

    def replace_signs(self, text: str) -> str:
        """Replace locale sign words with '+' and '-'."""
        result = text
        for pattern, symbol in self._sign_patterns:
            result = pattern.sub(symbol, result)
        return result

    def normalize(self, text: str) -> str:
        """Normalize spoken numbers, decimals, ratios, fractions, and signs."""
        return self.replace_signs(self.words_to_numbers(text))

    def __call__(self, text: str) -> str:
        """Apply math normalization to ``text``."""
        return self.normalize(text)
