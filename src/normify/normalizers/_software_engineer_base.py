"""Shared software engineering normalizer engine parameterized per locale."""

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

_CODE_EXTENSIONS = (
    "py",
    "ts",
    "tsx",
    "js",
    "jsx",
    "json",
    "jsonl",
    "md",
    "yaml",
    "yml",
    "toml",
    "sh",
    "sql",
    "go",
    "rs",
    "css",
    "html",
    "lock",
    "txt",
)
_DOTFILES = ("env", "gitignore", "dockerignore", "eslintrc", "prettierrc")


def _format_identifier(
    words: list[str],
    style: Literal["snake", "camel", "pascal", "kebab", "screaming_snake"],
) -> str:
    clean = [w.lower() for w in words if w]
    if style == "snake":
        return "_".join(clean)
    if style == "screaming_snake":
        return "_".join(w.upper() for w in clean)
    if style == "kebab":
        return "-".join(clean)
    if style == "pascal":
        return "".join(w[:1].upper() + w[1:] for w in clean)
    return clean[0] + "".join(w[:1].upper() + w[1:] for w in clean[1:])


class IdentifierCaseSpan(BaseSpan):
    """Structured spoken identifier casing span (e.g., ``user_id``, ``getUserName``)."""

    kind: Literal["identifier_case"] = "identifier_case"
    style: Literal["snake", "camel", "pascal", "kebab", "screaming_snake"]
    identifier: str = Field(min_length=1)

    def format(self) -> str:
        """Render the cased identifier."""
        return self.identifier


class FilePathSpan(BaseSpan):
    """Structured extension-anchored file path span (e.g., ``src/normify/cli.py``)."""

    kind: Literal["file_path"] = "file_path"
    path: str = Field(min_length=1)

    def format(self) -> str:
        """Render the normalized file path."""
        return self.path


class CliFlagSpan(BaseSpan):
    """Structured CLI flag span (e.g., ``--fallback``, ``-n``)."""

    kind: Literal["cli_flag"] = "cli_flag"
    flag: str = Field(min_length=1)

    def format(self) -> str:
        """Render the CLI flag."""
        return self.flag


class DevRefSpan(BaseSpan):
    """Structured SemVer, PR/issue, or host:port reference (e.g., ``v0.26.0``, ``PR #142``)."""

    kind: Literal["dev_ref"] = "dev_ref"
    ref: str = Field(min_length=1)

    def format(self) -> str:
        """Render the developer reference."""
        return self.ref


class CodeOperatorSpan(BaseSpan):
    """Structured spoken code operator span (e.g., ``==``, ``===``, ``=>``, ``??``)."""

    kind: Literal["code_operator"] = "code_operator"
    symbol: str = Field(min_length=1)

    def format(self) -> str:
        """Render the code operator."""
        return self.symbol


class TechAcronymSpan(BaseSpan):
    """Structured developer acronym or canonical tech name (e.g., ``API``, ``gRPC``, ``JSON``)."""

    kind: Literal["tech_acronym"] = "tech_acronym"
    acronym: str = Field(min_length=1)

    def format(self) -> str:
        """Render the tech acronym."""
        return self.acronym


class SoftwareEngineerLocaleConfig(BaseLocaleConfig):
    """Declarative configuration for a locale ``software_engineer`` normalizer."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    is_cjk: bool = False
    snake_cues: tuple[str, ...] = ()
    camel_cues: tuple[str, ...] = ()
    pascal_cues: tuple[str, ...] = ()
    kebab_cues: tuple[str, ...] = ()
    screaming_snake_cues: tuple[str, ...] = ()
    stop_words: tuple[str, ...] = ()
    slash_words: tuple[str, ...] = ()
    dot_words: tuple[str, ...] = ()
    colon_words: tuple[str, ...] = ()
    double_dash_cues: tuple[str, ...] = ()
    single_dash_cues: tuple[str, ...] = ()
    version_cues: tuple[str, ...] = ()
    pr_cues: tuple[str, ...] = ()
    issue_cues: tuple[str, ...] = ()
    number_words: tuple[str, ...] = ()
    operator_phrases: dict[str, str] = Field(default_factory=dict)
    acronym_map: dict[str, str] = Field(default_factory=dict)
    spaced_acronyms: dict[str, str] = Field(default_factory=dict)
    non_dev_contexts: tuple[re.Pattern[str], ...] = ()


class BaseSoftwareEngineerNormalizer(ScopedMathNormalizerMixin[BaseSpan]):
    """Single-source-of-truth ``software_engineer`` normalizer."""

    def __init__(self, config: SoftwareEngineerLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False
        wb = "" if config.is_cjk else r"\b"
        sep = r"\s*" if config.is_cjk else r"\s+"

        self._stop_lower = {w.lower() for w in config.stop_words}
        self._op_lower = {k.lower(): v for k, v in config.operator_phrases.items()}
        self._acr_lower = {k.lower(): v for k, v in config.acronym_map.items()}
        self._spaced_lower = {k.lower(): v for k, v in config.spaced_acronyms.items()}

        self._case_patterns: list[
            tuple[Literal["snake", "camel", "pascal", "kebab", "screaming_snake"], re.Pattern[str]]
        ] = []
        cue_groups: tuple[
            tuple[Literal["screaming_snake", "snake", "camel", "pascal", "kebab"], tuple[str, ...]],
            ...,
        ] = (
            ("screaming_snake", config.screaming_snake_cues),
            ("snake", config.snake_cues),
            ("camel", config.camel_cues),
            ("pascal", config.pascal_cues),
            ("kebab", config.kebab_cues),
        )
        all_case_cues = [c for _, cues in cue_groups for c in cues]
        self._case_cue_first_words = {c.split()[0].lower() for c in all_case_cues if c.split()}
        for style, cues in cue_groups:
            if not cues:
                continue
            pat = re.compile(
                rf"{wb}(?:{_alt(cues)}){sep}(?P<words>[A-Za-z0-9]+(?:[ \t]+[A-Za-z0-9]+){{0,4}})",
                re.IGNORECASE,
            )
            self._case_patterns.append((style, pat))

        self._path_re: re.Pattern[str] | None = None
        self._slash_split_re: re.Pattern[str] | None = None
        self._dotfile_re: re.Pattern[str] | None = None
        if config.dot_words:
            dot_alt = _alt(config.dot_words)
            ext_alt = _alt(_CODE_EXTENSIONS)
            if config.slash_words:
                slash_alt = _alt(config.slash_words)
                self._slash_split_re = re.compile(rf"\s*(?:{slash_alt})\s*", re.IGNORECASE)
                dir_part = rf"(?:[A-Za-z0-9_.\-]+{sep}(?:{slash_alt}){sep})*"
            else:
                dir_part = ""
            self._path_re = re.compile(
                rf"(?<![A-Za-z0-9_]){dir_part}(?P<stem>[A-Za-z0-9_.\-]+){sep}(?:{dot_alt}){sep}(?P<ext>{ext_alt})\b",
                re.IGNORECASE,
            )
            self._dotfile_re = re.compile(
                rf"{wb}(?:{dot_alt}){sep}(?P<dotfile>{_alt(_DOTFILES)})\b",
                re.IGNORECASE,
            )

        self._semver_re: re.Pattern[str] | None = None
        if config.version_cues:
            ver_alt = _alt(config.version_cues)
            dot_join = (
                rf"(?:{sep}(?:{_alt(config.dot_words)}){sep}|\s*\.\s*)"
                if config.dot_words
                else r"\s*\.\s*"
            )
            self._semver_re = re.compile(
                rf"{wb}(?:{ver_alt}){sep}v?(?P<maj>\d+){dot_join}(?P<min>\d+){dot_join}(?P<pat>\d+)\b",
                re.IGNORECASE,
            )

        num_opt = rf"(?:(?:{_alt(config.number_words)}){sep})?" if config.number_words else ""
        self._pr_re: re.Pattern[str] | None = (
            re.compile(
                rf"{wb}(?:{_alt(config.pr_cues)}){sep}{num_opt}#?(?P<num>\d+)\b",
                re.IGNORECASE,
            )
            if config.pr_cues
            else None
        )
        self._issue_re: re.Pattern[str] | None = (
            re.compile(
                rf"{wb}(?:{_alt(config.issue_cues)}){sep}{num_opt}#?(?P<num>\d+)\b",
                re.IGNORECASE,
            )
            if config.issue_cues
            else None
        )

        self._hostport_re: re.Pattern[str] | None = None
        if config.colon_words:
            col_alt = _alt(config.colon_words)
            self._hostport_re = re.compile(
                rf"(?P<host>localhost|127\.0\.0\.1|0\.0\.0\.0|[A-Za-z0-9\-]+\.[A-Za-z]{{2,}}){sep}(?:{col_alt}){sep}(?P<port>\d{{2,5}})\b",
                re.IGNORECASE,
            )

        self._ddash_re: re.Pattern[str] | None = (
            re.compile(
                rf"{wb}(?:{_alt(config.double_dash_cues)}){sep}(?P<flag>[A-Za-z][A-Za-z0-9\-]*)\b",
                re.IGNORECASE,
            )
            if config.double_dash_cues
            else None
        )
        self._sdash_re: re.Pattern[str] | None = (
            re.compile(
                rf"{wb}(?:{_alt(config.single_dash_cues)}){sep}(?P<flag>[A-Za-z])\b",
                re.IGNORECASE,
            )
            if config.single_dash_cues
            else None
        )

        self._op_re: re.Pattern[str] | None = (
            re.compile(
                rf"{wb}(?P<op>{_alt(tuple(config.operator_phrases.keys()))}){wb}", re.IGNORECASE
            )
            if config.operator_phrases
            else None
        )
        self._spaced_re: re.Pattern[str] | None = (
            re.compile(rf"\b(?P<sp>{_alt(tuple(config.spaced_acronyms.keys()))})\b", re.IGNORECASE)
            if config.spaced_acronyms
            else None
        )
        self._acr_re: re.Pattern[str] | None = (
            re.compile(rf"\b(?P<ac>{_alt(tuple(config.acronym_map.keys()))})\b", re.IGNORECASE)
            if config.acronym_map
            else None
        )

    def _trim_case_words(self, raw_words: str) -> tuple[list[str], int]:
        tokens = list(re.finditer(r"[A-Za-z0-9]+", raw_words))
        kept: list[str] = []
        end_pos = 0
        for tok in tokens:
            low = tok.group(0).lower()
            if kept and (low in self._stop_lower or low in self._case_cue_first_words):
                break
            kept.append(tok.group(0))
            end_pos = tok.end()
        return kept, end_pos

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract structured ``software_engineer`` spans in precedence order."""
        if not text:
            return []

        guard_ranges = [
            (m.start(), m.end()) for pat in self.config.non_dev_contexts for m in pat.finditer(text)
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

        if self._path_re is not None:
            for m in self._path_re.finditer(text):
                full_prefix = text[m.start() : m.start("stem")]
                stem = m.group("stem")
                ext = m.group("ext").lower()
                if full_prefix and self._slash_split_re is not None:
                    dirs = [p for p in self._slash_split_re.split(full_prefix) if p]
                    rendered = "/".join([*dirs, f"{stem}.{ext}"])
                else:
                    rendered = f"{stem}.{ext}"
                _accept(FilePathSpan(start=m.start(), end=m.end(), path=rendered))

        if self._dotfile_re is not None:
            for m in self._dotfile_re.finditer(text):
                _accept(
                    FilePathSpan(
                        start=m.start(), end=m.end(), path=f".{m.group('dotfile').lower()}"
                    )
                )

        for style, pat in self._case_patterns:
            for m in pat.finditer(text):
                kept, rel_end = self._trim_case_words(m.group("words"))
                if not kept:
                    continue
                actual_end = m.start("words") + rel_end
                ident = _format_identifier(kept, style)
                _accept(
                    IdentifierCaseSpan(
                        start=m.start(),
                        end=actual_end,
                        style=style,
                        identifier=ident,
                    )
                )

        if self._semver_re is not None:
            for m in self._semver_re.finditer(text):
                ref = f"v{m.group('maj')}.{m.group('min')}.{m.group('pat')}"
                _accept(DevRefSpan(start=m.start(), end=m.end(), ref=ref))

        if self._pr_re is not None:
            for m in self._pr_re.finditer(text):
                _accept(DevRefSpan(start=m.start(), end=m.end(), ref=f"PR #{m.group('num')}"))

        if self._issue_re is not None:
            for m in self._issue_re.finditer(text):
                _accept(DevRefSpan(start=m.start(), end=m.end(), ref=f"#{m.group('num')}"))

        if self._hostport_re is not None:
            for m in self._hostport_re.finditer(text):
                ref = f"{m.group('host')}:{m.group('port')}"
                _accept(DevRefSpan(start=m.start(), end=m.end(), ref=ref))

        if self._ddash_re is not None:
            for m in self._ddash_re.finditer(text):
                _accept(
                    CliFlagSpan(start=m.start(), end=m.end(), flag=f"--{m.group('flag').lower()}")
                )

        if self._sdash_re is not None:
            for m in self._sdash_re.finditer(text):
                _accept(CliFlagSpan(start=m.start(), end=m.end(), flag=f"-{m.group('flag')}"))

        if self._op_re is not None:
            for m in self._op_re.finditer(text):
                sym = self._op_lower[m.group("op").lower()]
                _accept(CodeOperatorSpan(start=m.start(), end=m.end(), symbol=sym))

        if self._spaced_re is not None:
            for m in self._spaced_re.finditer(text):
                key = re.sub(r"\s+", " ", m.group("sp").lower())
                _accept(
                    TechAcronymSpan(start=m.start(), end=m.end(), acronym=self._spaced_lower[key])
                )

        if self._acr_re is not None:
            for m in self._acr_re.finditer(text):
                acr = self._acr_lower[m.group("ac").lower()]
                _accept(TechAcronymSpan(start=m.start(), end=m.end(), acronym=acr))

        spans.sort(key=lambda s: s.start)
        return spans
