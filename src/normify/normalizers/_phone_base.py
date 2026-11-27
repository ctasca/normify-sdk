"""Shared telephone number & extension normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import ConfigDict, Field

from normify.api.settings import get_settings
from normify.normalizers._base import (
    BaseLocaleConfig,
    SpanNormalizerMixin,
)
from normify.normalizers._base import (
    alt_pattern as _alt,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan

_TOKEN_RE = re.compile(r"\+|[0-9]+|[^\W\d_]+(?:-[^\W\d_]+)*", re.UNICODE)
_CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")


class PhoneSpan(BaseSpan):
    """Structured normalized telephone number span."""

    kind: Literal["phone"] = "phone"
    country_code: str | None = None
    digits: str = Field(min_length=1)
    extension: str | None = None
    formatted: str = Field(min_length=1)

    def format(self) -> str:
        """Render the formatted telephone number."""
        return self.formatted


class PhoneLocaleConfig(BaseLocaleConfig):
    """Declarative configuration for a locale ``phone`` normalizer."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    is_cjk: bool = False
    format_style: Literal["locale", "e164"] = "locale"
    default_country_code: str = "1"
    digit_words: dict[str, str]
    multi_digit_words: dict[str, str] = Field(default_factory=dict)
    repeat_words: dict[str, int] = Field(default_factory=dict)
    plus_words: tuple[str, ...] = ("plus", "+")
    extension_words: tuple[str, ...] = ("extension", "ext", "x")
    phone_cues: tuple[str, ...] = ()
    non_phone_contexts: tuple[re.Pattern[str], ...] = ()


def _format_national(digits: str, locale: str, has_cc: bool) -> str:
    n = len(digits)
    if locale == "en-US":
        if n == 10:
            return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
        if n == 7:
            return f"{digits[:3]}-{digits[3:]}"
    elif locale == "en-GB":
        if n == 11 and digits.startswith("07"):
            return f"{digits[:5]} {digits[5:]}"
        if n == 11 and digits.startswith("020"):
            return f"{digits[:3]} {digits[3:7]} {digits[7:]}"
        if n == 10 and has_cc and digits.startswith("7"):
            return f"{digits[:4]} {digits[4:]}"
        if n == 10 and has_cc and digits.startswith("20"):
            return f"{digits[:2]} {digits[2:6]} {digits[6:]}"
        if n == 11 and digits.startswith("0"):
            return f"{digits[:4]} {digits[4:7]} {digits[7:]}"
    elif locale == "it-IT":
        if n == 10:
            if digits.startswith("3"):
                return f"{digits[:3]} {digits[3:6]} {digits[6:]}"
            return f"{digits[:2]} {digits[2:6]} {digits[6:]}"
        if n == 9:
            return f"{digits[:2]} {digits[2:5]} {digits[5:]}"
    elif locale == "fr-FR":
        if n == 9 and has_cc:
            return f"{digits[0]} {digits[1:3]} {digits[3:5]} {digits[5:7]} {digits[7:]}"
        if n == 10:
            return f"{digits[:2]} {digits[2:4]} {digits[4:6]} {digits[6:8]} {digits[8:]}"
    elif locale == "de-DE":
        if n >= 8:
            split = 2 if has_cc else 3
            return f"{digits[:split]} {digits[split:]}"
    elif locale == "es-ES":
        if n == 9:
            if digits[0] in ("8", "9"):
                return f"{digits[:2]} {digits[2:5]} {digits[5:7]} {digits[7:]}"
            return f"{digits[:3]} {digits[3:5]} {digits[5:7]} {digits[7:]}"
    elif locale == "zh-CN":
        if n == 11:
            return f"{digits[:3]} {digits[3:7]} {digits[7:]}"
        if n == 10:
            return f"{digits[:3]} {digits[3:6]} {digits[6:]}"
    return digits


class BasePhoneNormalizer(SpanNormalizerMixin[PhoneSpan]):
    """Single-source-of-truth ``phone`` normalizer driven by ``PhoneLocaleConfig``."""

    def __init__(self, config: PhoneLocaleConfig) -> None:
        self.config = config
        self._digit_lower = {k.lower(): v for k, v in config.digit_words.items()}
        self._multi_lower = {k.lower(): v for k, v in config.multi_digit_words.items()}
        self._repeat_lower = {k.lower(): v for k, v in config.repeat_words.items()}
        self._plus_lower = {w.lower() for w in config.plus_words}
        self._ext_lower = {w.lower() for w in config.extension_words}

        wb = "" if config.is_cjk else r"\b"
        self._cue_re: re.Pattern[str] | None = (
            re.compile(rf"{wb}(?:{_alt(config.phone_cues)}){wb}\s*:?\s*$", re.IGNORECASE)
            if config.phone_cues
            else None
        )

    def _tokenize(self, text: str) -> list[tuple[int, int, str]]:
        tokens: list[tuple[int, int, str]] = []
        for m in _TOKEN_RE.finditer(text):
            tok = m.group(0)
            if (
                self.config.is_cjk
                and _CJK_CHAR_RE.search(tok)
                and tok.lower() not in self._ext_lower
                and all(
                    ch in self._digit_lower or ch in self._plus_lower or ch in self._repeat_lower
                    for ch in tok
                )
            ):
                for idx, ch in enumerate(tok):
                    tokens.append((m.start() + idx, m.start() + idx + 1, ch))
            else:
                tokens.append((m.start(), m.end(), tok))
        return tokens

    def _tok_digits(self, tok: str) -> str | None:
        if tok.isdigit():
            return tok
        low = tok.lower()
        if low in self._digit_lower:
            return self._digit_lower[low]
        if low in self._multi_lower:
            return self._multi_lower[low]
        return None

    def _format_phone(self, country_code: str | None, digits: str, extension: str | None) -> str:
        style = get_settings().get_phone_format(
            self.config.locale, default=self.config.format_style
        )
        if style == "e164":
            cc = country_code or self.config.default_country_code
            nat = (
                digits[1:]
                if country_code is None
                and self.config.locale in ("it-IT", "fr-FR", "de-DE")
                and digits.startswith("0")
                else digits
            )
            base = f"+{cc}{nat}"
        else:
            nat_fmt = _format_national(
                digits, self.config.locale, has_cc=(country_code is not None)
            )
            base = f"+{country_code} {nat_fmt}" if country_code else nat_fmt
        if extension is not None:
            return f"{base} ext. {extension}"
        return base

    def extract_spans(self, text: str) -> list[PhoneSpan]:
        """Extract structured ``PhoneSpan`` intervals."""
        if not text:
            return []

        guard_ranges = [
            (m.start(), m.end())
            for pat in self.config.non_phone_contexts
            for m in pat.finditer(text)
        ]
        tokens = self._tokenize(text)
        spans: list[PhoneSpan] = []
        i = 0
        n = len(tokens)

        while i < n:
            start_pos, _, tok = tokens[i]
            low = tok.lower()
            is_plus = low in self._plus_lower
            first_digits = self._tok_digits(tok)
            is_repeat = low in self._repeat_lower

            if not (is_plus or first_digits is not None or is_repeat):
                i += 1
                continue

            prefix_slice = text[max(0, start_pos - 30) : start_pos]
            has_cue = bool(self._cue_re is not None and self._cue_re.search(prefix_slice))

            j = i
            country_code: str | None = None
            digit_buf: list[str] = []
            extension: str | None = None
            last_end = tokens[i][1]

            if is_plus:
                j += 1
                if j >= n:
                    i += 1
                    continue
                cc_val = self._tok_digits(tokens[j][2])
                if cc_val is None or len(cc_val) > 3:
                    i += 1
                    continue
                country_code = cc_val
                last_end = tokens[j][1]
                j += 1
                if country_code not in ("1", "7") and len(country_code) == 1 and j < n:
                    nxt_cc = self._tok_digits(tokens[j][2])
                    if nxt_cc is not None and len(nxt_cc) == 1:
                        country_code = country_code + nxt_cc
                        last_end = tokens[j][1]
                        j += 1

            while j < n:
                gap = text[last_end : tokens[j][0]]
                if j > i and not re.fullmatch(r"[\s\-.()]*", gap):
                    break
                cur_tok = tokens[j][2]
                cur_low = cur_tok.lower()
                if cur_low in self._ext_lower and digit_buf:
                    ext_buf: list[str] = []
                    k = j + 1
                    ext_end = tokens[j][1]
                    while k < n:
                        ext_gap = text[ext_end : tokens[k][0]]
                        if not re.fullmatch(r"[\s.]*", ext_gap):
                            break
                        d_ext = self._tok_digits(tokens[k][2])
                        if d_ext is None:
                            break
                        ext_buf.append(d_ext)
                        ext_end = tokens[k][1]
                        k += 1
                    if ext_buf:
                        extension = "".join(ext_buf)
                        last_end = ext_end
                        j = k
                    break
                if cur_low in self._repeat_lower and j + 1 < n:
                    nxt_d = self._tok_digits(tokens[j + 1][2])
                    if nxt_d is not None and len(nxt_d) == 1:
                        digit_buf.append(nxt_d * self._repeat_lower[cur_low])
                        last_end = tokens[j + 1][1]
                        j += 2
                        continue
                d_val = self._tok_digits(cur_tok)
                if d_val is None:
                    break
                digit_buf.append(d_val)
                last_end = tokens[j][1]
                j += 1

            all_digits = "".join(digit_buf)
            min_len = 5 if (country_code is not None or has_cue or extension is not None) else 7
            if min_len <= len(all_digits) <= 15 and not _overlaps(
                start_pos, last_end, guard_ranges
            ):
                formatted = self._format_phone(country_code, all_digits, extension)
                spans.append(
                    PhoneSpan(
                        start=start_pos,
                        end=last_end,
                        country_code=country_code,
                        digits=all_digits,
                        extension=extension,
                        formatted=formatted,
                    )
                )
                i = j
            else:
                i += 1

        return spans
