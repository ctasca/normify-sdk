"""Shared advanced math normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal

from pydantic import ConfigDict, Field

from normify.normalizers._base import (
    BaseLocaleConfig,
    ScopedMathNormalizerMixin,
)
from normify.normalizers._base import (
    alt_pattern as _alt,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan


class ScientificNotationSpan(BaseSpan):
    """Structured scientific notation or base-10 power span (e.g. ``3.2e-6``, ``10^-9``)."""

    kind: Literal["scientific_notation"] = "scientific_notation"
    mantissa: str | None = None
    exponent: str = Field(min_length=1)

    def format(self) -> str:
        """Render canonical scientific notation."""
        if self.mantissa is not None:
            return f"{self.mantissa}e{self.exponent}"
        return f"10^{self.exponent}"


class MathOperatorSpan(BaseSpan):
    """Structured mathematical operator or relation symbol (e.g. ``≥``, ``≈``, ``±``)."""

    kind: Literal["math_operator"] = "math_operator"
    symbol: str = Field(min_length=1)

    def format(self) -> str:
        """Render the mathematical operator symbol."""
        return self.symbol


class MathFunctionSpan(BaseSpan):
    """Structured root, logarithm, or trigonometric function span."""

    kind: Literal["math_function"] = "math_function"
    func: str = Field(min_length=1)
    arg: str = Field(min_length=1)
    base: str | None = None

    def format(self) -> str:
        """Render canonical function notation."""
        if self.func in ("√", "∛"):
            return f"{self.func}({self.arg})"
        if self.base is not None:
            return f"{self.func}_{self.base}({self.arg})"
        return f"{self.func}({self.arg})"


class GreekSymbolSpan(BaseSpan):
    """Structured Greek mathematical symbol span (e.g. ``α``, ``θ``, ``π``, ``Ω``)."""

    kind: Literal["greek_symbol"] = "greek_symbol"
    symbol: str = Field(min_length=1)

    def format(self) -> str:
        """Render the Greek symbol."""
        return self.symbol


class CalculusSpan(BaseSpan):
    """Structured calculus/infinity symbol or bounded operator (e.g. ``∫_0^π``, ``∞``)."""

    kind: Literal["calculus"] = "calculus"
    rendered: str = Field(min_length=1)

    def format(self) -> str:
        """Render the calculus expression."""
        return self.rendered


class AdvancedMathLocaleConfig(BaseLocaleConfig):
    """Declarative vocabulary and rules for a locale ``advanced_math`` normalizer."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    is_cjk: bool = False
    times_cues: tuple[str, ...] = ()
    power_cues: tuple[str, ...] = ()
    operator_phrases: dict[str, str] = Field(default_factory=dict)
    infinity_words: tuple[str, ...] = ()
    partial_words: tuple[str, ...] = ()
    integral_words: tuple[str, ...] = ()
    sum_words: tuple[str, ...] = ()
    from_words: tuple[str, ...] = ()
    to_words: tuple[str, ...] = ()
    of_words: tuple[str, ...] = ()
    sqrt_cues: tuple[str, ...] = ()
    cbrt_cues: tuple[str, ...] = ()
    ln_cues: tuple[str, ...] = ()
    log_base_cues: tuple[str, ...] = ()
    log_cues: tuple[str, ...] = ()
    trig_map: dict[str, str] = Field(default_factory=dict)
    greek_map: dict[str, str] = Field(default_factory=dict)
    non_math_contexts: tuple[re.Pattern[str], ...] = ()


class BaseAdvancedMathNormalizer(ScopedMathNormalizerMixin[BaseSpan]):
    """Single-source-of-truth advanced math normalizer driven by ``AdvancedMathLocaleConfig``."""

    def __init__(self, config: AdvancedMathLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False
        wb = "" if config.is_cjk else r"\b"
        sep = r"\s*" if config.is_cjk else r"\s+"
        num = r"-?\d+(?:\.\d+)?"
        arg_tok = r"[^\s,.;:!?()]+(?:\^[^\s,.;:!?()]+)?"

        self._greek_lower = {k.lower(): v for k, v in config.greek_map.items()}
        self._op_lower = {k.lower(): v for k, v in config.operator_phrases.items()}
        self._trig_lower = {k.lower(): v for k, v in config.trig_map.items()}

        exp_val = r"(?:(?P<neg>negative|minus)\s+)?(?P<exp>-?\d+)"
        self._sci_re: re.Pattern[str] | None = None
        if config.times_cues and config.power_cues:
            times_alt = _alt(config.times_cues)
            pwr_alt = _alt(config.power_cues)
            self._sci_re = re.compile(
                rf"(?P<mant>{num}){sep}(?:{times_alt}){sep}10(?:{sep}(?:{pwr_alt}){sep}|\^){exp_val}(?!\w)",
                re.IGNORECASE,
            )

        self._ten_pow_re: re.Pattern[str] | None = None
        if config.power_cues:
            pwr_alt = _alt(config.power_cues)
            self._ten_pow_re = re.compile(
                rf"(?<!\w)10{sep}(?:{pwr_alt}){sep}{exp_val}(?!\w)",
                re.IGNORECASE,
            )

        self._int_bounds_re: re.Pattern[str] | None = None
        if config.integral_words and config.from_words and config.to_words:
            int_alt = _alt(config.integral_words)
            from_alt = _alt(config.from_words)
            to_alt = _alt(config.to_words)
            self._int_bounds_re = re.compile(
                rf"{wb}(?:{int_alt}){sep}(?:{from_alt}){sep}(?P<a>\S+){sep}(?:{to_alt}){sep}(?P<b>\S+)",
                re.IGNORECASE,
            )

        self._sum_bounds_re: re.Pattern[str] | None = None
        if config.sum_words and config.from_words and config.to_words:
            sum_alt = _alt(config.sum_words)
            from_alt = _alt(config.from_words)
            to_alt = _alt(config.to_words)
            self._sum_bounds_re = re.compile(
                rf"{wb}(?:{sum_alt}){sep}(?:{from_alt}){sep}(?P<a>\S+){sep}(?:{to_alt}){sep}(?P<b>\S+)",
                re.IGNORECASE,
            )

        self._partial_re: re.Pattern[str] | None = (
            re.compile(rf"{wb}(?:{_alt(config.partial_words)}){wb}", re.IGNORECASE)
            if config.partial_words
            else None
        )
        self._inf_re: re.Pattern[str] | None = (
            re.compile(rf"{wb}(?:{_alt(config.infinity_words)}){wb}", re.IGNORECASE)
            if config.infinity_words
            else None
        )

        self._sqrt_re: re.Pattern[str] | None = (
            re.compile(rf"{wb}(?:{_alt(config.sqrt_cues)}){sep}(?P<arg>{arg_tok})", re.IGNORECASE)
            if config.sqrt_cues
            else None
        )
        self._cbrt_re: re.Pattern[str] | None = (
            re.compile(rf"{wb}(?:{_alt(config.cbrt_cues)}){sep}(?P<arg>{arg_tok})", re.IGNORECASE)
            if config.cbrt_cues
            else None
        )
        self._ln_re: re.Pattern[str] | None = (
            re.compile(rf"{wb}(?:{_alt(config.ln_cues)}){sep}(?P<arg>{arg_tok})", re.IGNORECASE)
            if config.ln_cues
            else None
        )
        self._log_base_re: re.Pattern[str] | None = None
        if config.log_base_cues and config.of_words:
            lb_alt = _alt(config.log_base_cues)
            of_alt = _alt(config.of_words)
            self._log_base_re = re.compile(
                rf"{wb}(?:{lb_alt}){sep}(?P<base>{num}|[A-Za-z])(?:{sep}(?:{of_alt}){sep}|/)(?P<arg>{arg_tok})",
                re.IGNORECASE,
            )
        self._log_re: re.Pattern[str] | None = (
            re.compile(rf"{wb}(?:{_alt(config.log_cues)}){sep}(?P<arg>{arg_tok})", re.IGNORECASE)
            if config.log_cues
            else None
        )
        self._trig_re: re.Pattern[str] | None = None
        if config.trig_map and config.is_cjk:
            trig_alt = _alt(tuple(config.trig_map.keys()))
            of_opt = rf"(?:(?:{_alt(config.of_words)})\s*)?" if config.of_words else ""
            self._trig_re = re.compile(rf"(?P<fn>{trig_alt})\s*{of_opt}(?P<arg>{arg_tok})")
        elif config.trig_map and config.of_words:
            trig_alt = _alt(tuple(config.trig_map.keys()))
            of_alt = _alt(config.of_words)
            self._trig_re = re.compile(
                rf"{wb}(?P<fn>{trig_alt}){sep}(?:{of_alt}){sep}(?P<arg>{arg_tok})",
                re.IGNORECASE,
            )

        self._op_re: re.Pattern[str] | None = (
            re.compile(
                rf"{wb}(?P<op>{_alt(tuple(config.operator_phrases.keys()))}){wb}", re.IGNORECASE
            )
            if config.operator_phrases
            else None
        )
        self._greek_re: re.Pattern[str] | None = (
            re.compile(rf"{wb}(?P<sym>{_alt(tuple(config.greek_map.keys()))}){wb}", re.IGNORECASE)
            if config.greek_map
            else None
        )

    def _resolve_atom(self, token: str) -> str:
        low = token.lower()
        if low in self._greek_lower:
            return self._greek_lower[low]
        if self._inf_re is not None and self._inf_re.fullmatch(token):
            return "∞"
        return token

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract structured ``advanced_math`` spans in deterministic precedence order."""
        if not text:
            return []

        guard_ranges = [
            (m.start(), m.end())
            for pat in self.config.non_math_contexts
            for m in pat.finditer(text)
        ]
        spans: list[BaseSpan] = []
        occupied: list[tuple[int, int]] = []

        def _accept(span: BaseSpan) -> None:
            if _overlaps(span.start, span.end, guard_ranges) or _overlaps(
                span.start, span.end, occupied
            ):
                return
            spans.append(span)
            occupied.append((span.start, span.end))

        if self._sci_re is not None:
            for m in self._sci_re.finditer(text):
                exp = m.group("exp")
                if m.group("neg") and not exp.startswith("-"):
                    exp = f"-{exp}"
                _accept(
                    ScientificNotationSpan(
                        start=m.start(),
                        end=m.end(),
                        mantissa=m.group("mant"),
                        exponent=exp,
                    )
                )

        if self._ten_pow_re is not None:
            for m in self._ten_pow_re.finditer(text):
                exp = m.group("exp")
                if m.group("neg") and not exp.startswith("-"):
                    exp = f"-{exp}"
                _accept(
                    ScientificNotationSpan(
                        start=m.start(),
                        end=m.end(),
                        mantissa=None,
                        exponent=exp,
                    )
                )

        if self._int_bounds_re is not None:
            for m in self._int_bounds_re.finditer(text):
                a = self._resolve_atom(m.group("a"))
                b = self._resolve_atom(m.group("b"))
                _accept(CalculusSpan(start=m.start(), end=m.end(), rendered=f"∫_{a}^{b}"))

        if self._sum_bounds_re is not None:
            for m in self._sum_bounds_re.finditer(text):
                a = self._resolve_atom(m.group("a"))
                b = self._resolve_atom(m.group("b"))
                _accept(CalculusSpan(start=m.start(), end=m.end(), rendered=f"∑_{a}^{b}"))

        if self._partial_re is not None:
            for m in self._partial_re.finditer(text):
                _accept(CalculusSpan(start=m.start(), end=m.end(), rendered="∂"))

        for pat, fn_name in (
            (self._sqrt_re, "√"),
            (self._cbrt_re, "∛"),
            (self._ln_re, "ln"),
            (self._log_re, "log"),
        ):
            if pat is not None:
                for m in pat.finditer(text):
                    arg = self._resolve_atom(m.group("arg"))
                    _accept(MathFunctionSpan(start=m.start(), end=m.end(), func=fn_name, arg=arg))

        if self._log_base_re is not None:
            for m in self._log_base_re.finditer(text):
                arg = self._resolve_atom(m.group("arg"))
                _accept(
                    MathFunctionSpan(
                        start=m.start(),
                        end=m.end(),
                        func="log",
                        base=m.group("base"),
                        arg=arg,
                    )
                )

        if self._trig_re is not None:
            for m in self._trig_re.finditer(text):
                fn = self._trig_lower[m.group("fn").lower()]
                arg = self._resolve_atom(m.group("arg"))
                _accept(MathFunctionSpan(start=m.start(), end=m.end(), func=fn, arg=arg))

        if self._op_re is not None:
            for m in self._op_re.finditer(text):
                sym = self._op_lower[m.group("op").lower()]
                _accept(MathOperatorSpan(start=m.start(), end=m.end(), symbol=sym))

        if self._inf_re is not None:
            for m in self._inf_re.finditer(text):
                _accept(CalculusSpan(start=m.start(), end=m.end(), rendered="∞"))

        if self._greek_re is not None:
            for m in self._greek_re.finditer(text):
                sym = self._greek_lower[m.group("sym").lower()]
                _accept(GreekSymbolSpan(start=m.start(), end=m.end(), symbol=sym))

        spans.sort(key=lambda s: s.start)
        return spans

    def normalize_with_spans(self, text: str) -> tuple[str, list[BaseSpan]]:
        """Normalize spoken numbers via Stage-1 ``math`` (no corpus memory), apply ``advanced_math`` spans, and return output-aligned spans."""
        if not text:
            return text, []
        math_fn = self._get_math_fn()
        pre = math_fn(text) if math_fn is not None else text
        spans = self.extract_spans(pre)
        if not spans:
            return pre, []
        parts: list[str] = []
        out_spans: list[BaseSpan] = []
        cursor = 0
        out_cursor = 0
        for span in spans:
            prefix = pre[cursor : span.start]
            parts.append(prefix)
            out_cursor += len(prefix)
            formatted = span.format()
            parts.append(formatted)
            out_spans.append(
                span.model_copy(update={"start": out_cursor, "end": out_cursor + len(formatted)})
            )
            out_cursor += len(formatted)
            cursor = span.end
        parts.append(pre[cursor:])
        return "".join(parts), out_spans

    def normalize(self, text: str) -> str:
        """Normalize spoken numbers via ``math`` then apply ``advanced_math`` spans."""
        return self.normalize_with_spans(text)[0]

    def __call__(self, text: str) -> str:
        return self.normalize(text)
