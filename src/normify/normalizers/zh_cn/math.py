"""Chinese (zh) math normalizer."""

from __future__ import annotations

import re
from typing import Literal, cast

from normify.normalizer import Normalizer
from normify.normalizers._math_base import BaseMathNormalizer, MathLocaleConfig
from normify.normalizers.schemas import (
    BaseSpan,
    DecimalSpan,
    ExponentSpan,
    IntegerSpan,
    PercentSpan,
    RatioSpan,
    SignedSpan,
)

_DIGITS: dict[str, int] = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "壹": 1,
    "二": 2,
    "两": 2,
    "贰": 2,
    "三": 3,
    "叁": 3,
    "四": 4,
    "肆": 4,
    "五": 5,
    "伍": 5,
    "六": 6,
    "陆": 6,
    "七": 7,
    "柒": 7,
    "八": 8,
    "捌": 8,
    "九": 9,
    "玖": 9,
}

_SMALL_SCALES: dict[str, int] = {
    "十": 10,
    "拾": 10,
    "百": 100,
    "佰": 100,
    "千": 1000,
    "仟": 1000,
}

_BIG_SCALES: dict[str, int] = {
    "万": 10_000,
    "亿": 100_000_000,
}

_ZH_CHAR_CLASS = r"零〇一壹二两贰三叁四肆五伍六陆七柒八捌九玖十拾百佰千仟万亿"
_ZH_NUM_EXPR = rf"[{_ZH_CHAR_CLASS}]+"
_OPERAND_EXPR = rf"(?:\d+|{_ZH_NUM_EXPR})"
_ZH_VAL_EXPR = rf"(?:\d+(?:\.\d+)?|{_ZH_NUM_EXPR}(?:点[{_ZH_CHAR_CLASS}\d]+)?)"

_PERCENT_RE = re.compile(rf"百分之(?P<val>{_ZH_VAL_EXPR})")
_EXP_POW_RE = re.compile(rf"(?P<base>{_ZH_VAL_EXPR})的(?P<exp>[负正]?{_ZH_VAL_EXPR})次[方幂]")
_EXP_SQ_RE = re.compile(rf"(?P<base>{_ZH_VAL_EXPR})的(?P<kind>平方|立方)")
_FRAC_RE = re.compile(rf"(?P<den>{_OPERAND_EXPR})分之(?P<num>{_OPERAND_EXPR})")
_RATIO_RE = re.compile(
    rf"(?P<num>{_OPERAND_EXPR})(?:\s*比\s*|\s+slash\s+)(?P<den>{_OPERAND_EXPR})",
    re.IGNORECASE,
)
_DECIMAL_RE = re.compile(rf"(?P<whole>{_OPERAND_EXPR})点(?P<frac>{_OPERAND_EXPR})")
_NUM_RE = re.compile(_ZH_NUM_EXPR)
_SIGN_MINUS_RE = re.compile(r"负\s*(?=[0-9])")
_SIGN_PLUS_RE = re.compile(r"正\s*(?=[0-9])")
_SIGNED_PREFIX_RE = re.compile(r"(?P<sign>[负正])\s*$")
_SIGNED_ASCII_RE = re.compile(r"(?P<sign>[负正])\s*(?P<val>\d+(?:\.\d+)?)")
_WEEKDAY_PREFIXES: tuple[str, ...] = ("周", "星期", "礼拜")
_WEEKDAY_NUMERALS: frozenset[str] = frozenset({"二", "三", "四", "五", "六"})
_OXIDE_NUMERALS: frozenset[str] = frozenset({"一", "二"})
_OXIDE_SUFFIX = "氧化碳"


def _parse_section(section: str) -> int | None:
    """Parse a Chinese numeral section (< 10_000) using 十/百/千 or digit-by-digit."""
    if not section:
        return 0
    if len(section) >= 2 and all(ch in _DIGITS for ch in section):
        return int("".join(str(_DIGITS[ch]) for ch in section))
    total = 0
    current = 0
    for ch in section:
        if ch in _DIGITS:
            current = _DIGITS[ch]
        elif ch in _SMALL_SCALES:
            scale = _SMALL_SCALES[ch]
            total += (current if current > 0 else 1) * scale
            current = 0
        else:
            return None
    return total + current


def _parse_chinese_number(run: str) -> int | None:
    """Parse a contiguous Chinese numeral string including 万 and 亿."""
    if not run:
        return None
    total = 0
    rest = run
    for big_char, big_val in (("亿", 100_000_000), ("万", 10_000)):
        if big_char in rest:
            left, rest = rest.split(big_char, 1)
            left_val = _parse_section(left) if left else 1
            if left_val is None:
                return None
            total += left_val * big_val
    tail_val = _parse_section(rest)
    if tail_val is None:
        return None
    return total + tail_val


CONFIG = MathLocaleConfig(
    locale="zh-CN",
    small_numbers={**_DIGITS, "十": 10, "拾": 10},
    digit_words=tuple(_DIGITS),
    tens=("十", "拾"),
    teens_and_tens=("十", "拾"),
    scales={"百": 100, "佰": 100, "千": 1000, "仟": 1000, **_BIG_SCALES},
    connectors=(),
    decimal_words=("点",),
    ratio_words=("比", "slash"),
    sign_words={"负": "-", "正": "+"},
    standalone_skip_words=("一",),
)


class ChineseMathNormalizer(BaseMathNormalizer):
    """Math normalizer for contiguous Chinese numerals, decimals, ratios, and signs."""

    def parse_run(self, run: str) -> int | None:
        """Parse a Chinese numeral string into an integer."""
        return _parse_chinese_number(run.strip())

    def _parse_zh_operand(self, operand: str) -> int | None:
        stripped = operand.strip()
        if stripped.isdigit():
            return int(stripped)
        return self.parse_run(stripped)

    def _parse_zh_val(self, val: str) -> str | None:
        stripped = val.strip()
        if re.fullmatch(r"\d+(?:\.\d+)?", stripped):
            return stripped
        if "点" in stripped:
            whole_s, frac_s = stripped.split("点", 1)
            whole_val = self._parse_zh_operand(whole_s)
            if whole_val is None:
                return None
            if frac_s.isdigit():
                return f"{whole_val}.{frac_s}"
            digits = [str(_DIGITS[c]) for c in frac_s if c in _DIGITS]
            if len(digits) == len(frac_s) and digits:
                return f"{whole_val}.{''.join(digits)}"
            parsed_frac = self.parse_run(frac_s)
            return f"{whole_val}.{parsed_frac}" if parsed_frac is not None else None
        parsed = self.parse_run(stripped)
        return str(parsed) if parsed is not None else None

    def words_to_numbers(self, phrase: str) -> str:
        """Convert Chinese numerals, decimals (点), percentages, powers, and ratios to digits."""
        if phrase.isdigit():
            return str(int(phrase))

        def _repl_percent(match: re.Match[str]) -> str:
            val_str = self._parse_zh_val(match.group("val"))
            return f"{val_str}%" if val_str is not None else match.group(0)

        def _repl_exp_pow(match: re.Match[str]) -> str:
            base_str = self._parse_zh_val(match.group("base"))
            exp_raw = match.group("exp")
            sign = ""
            if exp_raw.startswith(("负", "正")):
                sign = "-" if exp_raw[0] == "负" else "+"
                exp_raw = exp_raw[1:]
            exp_str = self._parse_zh_val(exp_raw)
            if base_str is not None and exp_str is not None:
                return f"{base_str}^{sign}{exp_str}"
            return match.group(0)

        def _repl_exp_sq(match: re.Match[str]) -> str:
            base_str = self._parse_zh_val(match.group("base"))
            exp_val = "2" if match.group("kind") == "平方" else "3"
            return f"{base_str}^{exp_val}" if base_str is not None else match.group(0)

        def _repl_frac(match: re.Match[str]) -> str:
            num_val = self._parse_zh_operand(match.group("num"))
            den_val = self._parse_zh_operand(match.group("den"))
            if num_val is not None and den_val is not None:
                return f"{num_val}/{den_val}"
            return match.group(0)

        def _repl_ratio(match: re.Match[str]) -> str:
            num_val = self._parse_zh_operand(match.group("num"))
            den_val = self._parse_zh_operand(match.group("den"))
            if num_val is not None and den_val is not None:
                return f"{num_val}/{den_val}"
            return match.group(0)

        def _repl_decimal(match: re.Match[str]) -> str:
            whole_val = self._parse_zh_operand(match.group("whole"))
            frac_raw = match.group("frac").strip()
            if whole_val is None:
                return match.group(0)
            if frac_raw.isdigit():
                return f"{whole_val}.{frac_raw}"
            digits: list[str] = []
            for ch in frac_raw:
                if ch not in _DIGITS:
                    return match.group(0)
                digits.append(str(_DIGITS[ch]))
            return f"{whole_val}.{''.join(digits)}" if digits else match.group(0)

        def _repl_num(match: re.Match[str]) -> str:
            token = match.group(0)
            prefix = result[: match.start()]
            if token == "一" and not prefix.endswith(("负", "正")):
                return token
            if token in _WEEKDAY_NUMERALS and prefix.endswith(_WEEKDAY_PREFIXES):
                return token
            if token in _OXIDE_NUMERALS and result[match.end() :].startswith(_OXIDE_SUFFIX):
                return token
            parsed = self.parse_run(token)
            return str(parsed) if parsed is not None else token

        result = _PERCENT_RE.sub(_repl_percent, phrase)
        result = _EXP_POW_RE.sub(_repl_exp_pow, result)
        result = _EXP_SQ_RE.sub(_repl_exp_sq, result)
        result = _FRAC_RE.sub(_repl_frac, result)
        result = _RATIO_RE.sub(_repl_ratio, result)
        result = _DECIMAL_RE.sub(_repl_decimal, result)
        return _NUM_RE.sub(_repl_num, result)

    def replace_signs(self, text: str) -> str:
        """Replace Chinese sign words ``负`` and ``正`` before numbers with ``-`` and ``+``."""
        result = _SIGN_MINUS_RE.sub("-", text)
        return _SIGN_PLUS_RE.sub("+", result)

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract typed math spans for Chinese numerals, decimals, fractions, ratios, exponents, percentages, and signs."""
        if not text:
            return []

        spans: list[BaseSpan] = []
        occupied: list[tuple[int, int]] = []

        def _overlaps(start: int, end: int) -> bool:
            return any(start < stop and end > begin for begin, stop in occupied)

        def _maybe_wrap_sign(span: BaseSpan) -> BaseSpan:
            prefix_match = _SIGNED_PREFIX_RE.search(text[: span.start])
            if prefix_match is not None and not _overlaps(prefix_match.start(), span.start):
                sign_sym: Literal["+", "-"] = "-" if prefix_match.group("sign") == "负" else "+"
                return SignedSpan(
                    start=prefix_match.start(),
                    end=span.end,
                    sign=sign_sym,
                    value=span.format(),
                )
            return span

        def _accept(span: BaseSpan, *, allow_sign: bool = True) -> None:
            candidate = _maybe_wrap_sign(span) if allow_sign else span
            if _overlaps(candidate.start, candidate.end):
                return
            if text[candidate.start : candidate.end] == candidate.format():
                return
            spans.append(candidate)
            occupied.append((candidate.start, candidate.end))

        for m in _PERCENT_RE.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            val_str = self._parse_zh_val(m.group("val"))
            if val_str is not None:
                _accept(PercentSpan(start=m.start(), end=m.end(), value=val_str))

        for m in _EXP_POW_RE.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            base_str = self._parse_zh_val(m.group("base"))
            exp_raw = m.group("exp")
            sign = ""
            if exp_raw.startswith(("负", "正")):
                sign = "-" if exp_raw[0] == "负" else "+"
                exp_raw = exp_raw[1:]
            exp_str = self._parse_zh_val(exp_raw)
            if base_str is not None and exp_str is not None:
                _accept(
                    ExponentSpan(
                        start=m.start(),
                        end=m.end(),
                        base=base_str,
                        exponent=f"{sign}{exp_str}",
                    )
                )

        for m in _EXP_SQ_RE.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            base_str = self._parse_zh_val(m.group("base"))
            exp_val = "2" if m.group("kind") == "平方" else "3"
            if base_str is not None:
                _accept(ExponentSpan(start=m.start(), end=m.end(), base=base_str, exponent=exp_val))

        for m in _FRAC_RE.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            num_val = self._parse_zh_operand(m.group("num"))
            den_val = self._parse_zh_operand(m.group("den"))
            if num_val is not None and den_val is not None:
                _accept(
                    RatioSpan(start=m.start(), end=m.end(), numerator=num_val, denominator=den_val)
                )

        for m in _RATIO_RE.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            num_val = self._parse_zh_operand(m.group("num"))
            den_val = self._parse_zh_operand(m.group("den"))
            if num_val is not None and den_val is not None:
                _accept(
                    RatioSpan(start=m.start(), end=m.end(), numerator=num_val, denominator=den_val)
                )

        for m in _DECIMAL_RE.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            whole_val = self._parse_zh_operand(m.group("whole"))
            frac_raw = m.group("frac").strip()
            if whole_val is None:
                continue
            if frac_raw.isdigit():
                frac_str = frac_raw
            else:
                digits: list[str] = []
                valid = True
                for ch in frac_raw:
                    if ch not in _DIGITS:
                        valid = False
                        break
                    digits.append(str(_DIGITS[ch]))
                if not valid or not digits:
                    continue
                frac_str = "".join(digits)
            _accept(DecimalSpan(start=m.start(), end=m.end(), whole=whole_val, fractional=frac_str))

        for m in _NUM_RE.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            token = m.group(0)
            prefix = text[: m.start()]
            if token == "一" and not prefix.endswith(("负", "正")):
                continue
            if token in _WEEKDAY_NUMERALS and prefix.endswith(_WEEKDAY_PREFIXES):
                continue
            if token in _OXIDE_NUMERALS and text[m.end() :].startswith(_OXIDE_SUFFIX):
                continue
            parsed = self.parse_run(token)
            if parsed is not None:
                _accept(IntegerSpan(start=m.start(), end=m.end(), value=parsed))

        for m in _SIGNED_ASCII_RE.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            sign_sym = cast(Literal["+", "-"], "-" if m.group("sign") == "负" else "+")
            _accept(
                SignedSpan(start=m.start(), end=m.end(), sign=sign_sym, value=m.group("val")),
                allow_sign=False,
            )

        spans.sort(key=lambda s: s.start)
        return spans

    def normalize_with_spans(self, text: str) -> tuple[str, list[BaseSpan]]:
        """Normalize Chinese math expressions and return output-aligned spans."""
        if not text:
            return text, []
        spans = self.extract_spans(text)
        if not spans:
            return text, []
        parts: list[str] = []
        out_spans: list[BaseSpan] = []
        cursor = 0
        out_cursor = 0
        for sp in spans:
            prefix = text[cursor : sp.start]
            parts.append(prefix)
            out_cursor += len(prefix)
            formatted = sp.format()
            parts.append(formatted)
            out_spans.append(
                sp.model_copy(update={"start": out_cursor, "end": out_cursor + len(formatted)})
            )
            out_cursor += len(formatted)
            cursor = sp.end
        parts.append(text[cursor:])
        return "".join(parts), out_spans

    def normalize(self, text: str) -> str:
        """Normalize Chinese numerals, decimals, ratios, fractions, exponents, and signs."""
        return self.normalize_with_spans(text)[0]


_MATH = ChineseMathNormalizer(CONFIG)
normalize = _MATH.normalize
normalizer = Normalizer("math", _MATH)
