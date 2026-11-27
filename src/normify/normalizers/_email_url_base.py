"""Shared spoken email and URL normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from normify.normalizers._base import (
    BaseLocaleConfig,
    SpanNormalizerMixin,
    select_non_overlapping,
)
from normify.normalizers._base import (
    alt_pattern as _alt,
)
from normify.normalizers.schemas import BaseSpan

DEFAULT_COMMON_TLDS: tuple[str, ...] = (
    "com",
    "org",
    "net",
    "edu",
    "gov",
    "io",
    "ai",
    "dev",
    "co",
    "uk",
    "it",
    "fr",
    "de",
    "es",
    "cn",
    "eu",
    "info",
    "app",
)


def _sep_alt(tokens: tuple[str, ...], is_cjk: bool) -> str:
    """Build separator-wrapped alternation: ``\\s+`` around ASCII tokens, ``\\s*`` around CJK."""
    if not is_cjk:
        return rf"\s+(?:{_alt(tokens)})\s+"
    cjk_toks = tuple(t for t in tokens if not t.isascii())
    ascii_toks = tuple(t for t in tokens if t.isascii())
    parts: list[str] = []
    if cjk_toks:
        parts.append(rf"\s*(?:{_alt(cjk_toks)})\s*")
    if ascii_toks:
        parts.append(rf"\s+(?:{_alt(ascii_toks)})\s+")
    return "(?:" + "|".join(parts) + ")" if len(parts) > 1 else parts[0]


class EmailSpan(BaseSpan):
    """Structured normalized email address span."""

    kind: Literal["email"] = "email"
    address: str = Field(min_length=3)

    def format(self) -> str:
        """Render the normalized email address."""
        return self.address


class UrlSpan(BaseSpan):
    """Structured normalized URL or domain span."""

    kind: Literal["url"] = "url"
    url: str = Field(min_length=3)

    def format(self) -> str:
        """Render the normalized URL."""
        return self.url


class EmailUrlLocaleConfig(BaseLocaleConfig):
    """Declarative spoken email/URL normalization configuration for a locale."""

    at_tokens: tuple[str, ...] = ("at",)
    dot_tokens: tuple[str, ...] = ("dot",)
    dash_tokens: tuple[str, ...] = ("dash", "hyphen")
    underscore_tokens: tuple[str, ...] = ("underscore",)
    slash_tokens: tuple[str, ...] = ("slash", "forward slash")
    colon_tokens: tuple[str, ...] = ("colon",)
    scheme_aliases: dict[str, str] = Field(
        default_factory=lambda: {
            "h t t p s": "https",
            "https": "https",
            "h t t p": "http",
            "http": "http",
        }
    )
    common_tlds: tuple[str, ...] = DEFAULT_COMMON_TLDS
    is_cjk: bool = False


class BaseEmailUrlNormalizer(SpanNormalizerMixin[EmailSpan | UrlSpan]):
    """Single-source-of-truth email & URL normalizer driven by ``EmailUrlLocaleConfig``."""

    def __init__(self, config: EmailUrlLocaleConfig) -> None:
        self.config = config
        self._scheme_lower = {k.lower(): v for k, v in config.scheme_aliases.items()}

        sep = r"\s*" if config.is_cjk else r"\s+"
        left_b = r"(?<![A-Za-z0-9])" if config.is_cjk else r"\b"
        right_b = r"(?![A-Za-z0-9])" if config.is_cjk else r"\b"
        dot_pat = _sep_alt(config.dot_tokens, config.is_cjk)
        at_pat = _sep_alt(config.at_tokens, config.is_cjk)
        slash_pat = _sep_alt(config.slash_tokens, config.is_cjk)
        colon_pat = _sep_alt(config.colon_tokens, config.is_cjk)
        slash_alt = _alt(config.slash_tokens)
        tld_alt = _alt(config.common_tlds)
        scheme_alt = _alt(tuple(config.scheme_aliases))

        local_sep_tokens = (*config.dot_tokens, *config.dash_tokens, *config.underscore_tokens)
        domain_sep_tokens = (*config.dot_tokens, *config.dash_tokens)
        local_sep_pat = _sep_alt(local_sep_tokens, config.is_cjk)
        domain_sep_pat = _sep_alt(domain_sep_tokens, config.is_cjk)
        local_sep = rf"(?:{_alt(local_sep_tokens)})"
        self._dot_set = {t.lower() for t in config.dot_tokens}
        self._dash_set = {t.lower() for t in config.dash_tokens}
        self._under_set = {t.lower() for t in config.underscore_tokens}

        local_tok = r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*"
        domain_tok = r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*"
        dot_or_lit = rf"(?:{dot_pat}|\.)"
        at_or_lit = rf"(?:{at_pat}|@)"

        local_expr = rf"(?P<local>{local_tok}(?:{local_sep_pat}{local_tok})*)"
        domain_expr = (
            rf"(?P<domain>{domain_tok}(?:{domain_sep_pat}{domain_tok})*)"
            rf"{dot_or_lit}(?P<tld>{tld_alt})"
        )
        self._email_re = re.compile(
            rf"{left_b}{local_expr}{at_or_lit}{domain_expr}{right_b}",
            re.IGNORECASE,
        )

        host_expr = (
            rf"(?P<host>{domain_tok}(?:{domain_sep_pat}{domain_tok})*"
            rf"{dot_or_lit}(?:{tld_alt}))"
        )
        path_expr = rf"(?P<path>(?:(?:{slash_pat}|/)[A-Za-z0-9_-]+)*)"

        self._scheme_url_re = re.compile(
            rf"{left_b}(?P<scheme>{scheme_alt})(?:{colon_pat}|:)"
            rf"(?:(?:{slash_alt}){sep}(?:{slash_alt}){sep}|//){host_expr}{path_expr}{right_b}",
            re.IGNORECASE,
        )
        self._www_url_re = re.compile(
            rf"{left_b}(?P<host>www{dot_or_lit}{domain_tok}"
            rf"(?:{domain_sep_pat}{domain_tok})+){path_expr}{right_b}",
            re.IGNORECASE,
        )
        self._bare_url_re = re.compile(
            rf"{left_b}{host_expr}{path_expr}{right_b}",
            re.IGNORECASE,
        )
        self._slash_split_re = re.compile(rf"(?:{slash_pat}|/)", re.IGNORECASE)
        self._sep_token_re = re.compile(
            rf"{sep}(?P<tok>{local_sep}){sep}",
            re.IGNORECASE,
        )

    def _collapse_joined(self, raw: str) -> str:
        def _sub(match: re.Match[str]) -> str:
            tok = match.group("tok").lower()
            if tok in self._dot_set:
                return "."
            if tok in self._dash_set:
                return "-"
            return "_"

        return self._sep_token_re.sub(_sub, raw).lower()

    def _collapse_path(self, raw_path: str) -> str:
        if not raw_path:
            return ""
        parts = [p.strip() for p in self._slash_split_re.split(raw_path) if p.strip()]
        return "/" + "/".join(p.lower() for p in parts) if parts else ""

    def _collect_candidates(self, text: str) -> list[EmailSpan | UrlSpan]:
        candidates: list[EmailSpan | UrlSpan] = []

        for match in self._email_re.finditer(text):
            local = self._collapse_joined(match.group("local"))
            domain = self._collapse_joined(match.group("domain"))
            tld = match.group("tld").lower()
            candidates.append(
                EmailSpan(
                    start=match.start(),
                    end=match.end(),
                    address=f"{local}@{domain}.{tld}",
                )
            )

        for match in self._scheme_url_re.finditer(text):
            scheme = self._scheme_lower[match.group("scheme").lower()]
            host = self._collapse_joined(match.group("host"))
            path = self._collapse_path(match.group("path"))
            candidates.append(
                UrlSpan(
                    start=match.start(),
                    end=match.end(),
                    url=f"{scheme}://{host}{path}",
                )
            )

        for pattern in (self._www_url_re, self._bare_url_re):
            for match in pattern.finditer(text):
                host = self._collapse_joined(match.group("host"))
                path = self._collapse_path(match.group("path"))
                candidates.append(
                    UrlSpan(
                        start=match.start(),
                        end=match.end(),
                        url=f"{host}{path}",
                    )
                )

        return candidates

    def extract_spans(self, text: str) -> list[EmailSpan | UrlSpan]:
        """Extract non-overlapping email and URL spans using longest-match-first priority."""
        return select_non_overlapping(self._collect_candidates(text))
