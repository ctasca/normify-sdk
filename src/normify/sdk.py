"""Public in-process Python SDK for normify."""

from __future__ import annotations

import re
import time
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from normify.api.settings import (
    get_settings,
    normalize_locale,
)
from normify.api.settings import (
    supported_locales as supported_locales,
)
from normify.api.settings import (
    supported_presets as supported_presets,
)
from normify.normalizer import (
    Normalizer as Normalizer,
)
from normify.normalizer import (
    apply_normalizers_with_spans,
    get_normalizer,
    load_locale_normalizer,
    resolve_preset_specs,
)
from normify.normalizer import (
    normalizer_labels as normalizer_labels,
)
from normify.normalizer import (
    preset_labels as preset_labels,
)
from normify.normalizer import (
    register_locale as register_locale,
)
from normify.normalizer import (
    register_normalizer as register_normalizer,
)
from normify.normalizer import (
    register_preset as register_preset,
)
from normify.normalizer import (
    set_normalizer_label as set_normalizer_label,
)
from normify.normalizer import (
    set_preset_label as set_preset_label,
)
from normify.normalizer import (
    unregister_locale as unregister_locale,
)
from normify.normalizer import (
    unregister_normalizer as unregister_normalizer,
)
from normify.normalizer import (
    unregister_preset as unregister_preset,
)
from normify.normalizers._builtin_sequences import (
    builtin_sequence_names as builtin_sequence_names,
)
from normify.normalizers._builtin_sequences import (
    get_builtin_sequence as get_builtin_sequence,
)
from normify.normalizers._builtin_sequences import (
    register_sequence as register_sequence,
)
from normify.normalizers._builtin_sequences import (
    resolve_sequence_rules,
)
from normify.normalizers._builtin_sequences import (
    sequence_labels as sequence_labels,
)
from normify.normalizers._builtin_sequences import (
    set_sequence_label as set_sequence_label,
)
from normify.normalizers._builtin_sequences import (
    unregister_sequence as unregister_sequence,
)
from normify.normalizers._corpus_memory import CorpusMemory, CorpusTemplate
from normify.normalizers._sequence_matcher import SequenceMatcher, SequenceRule


class NormalizeResult(BaseModel):
    """Structured result returned by :func:`normify.normalize_with_spans`."""

    original_text: str
    normalized: str
    locale: str
    spans: list[dict[str, Any]] = Field(default_factory=list)
    latency_ms: float = Field(ge=0.0)


def _resolve_locale(locale: str | None) -> str:
    raw = locale if locale is not None else get_settings().default_locale
    return normalize_locale(raw)


def _load_spec(spec: str, locale: str) -> Normalizer:
    prefix, sep, name = spec.partition(":")
    if sep:
        try:
            canonical_prefix = normalize_locale(prefix)
        except ValueError:
            canonical_prefix = None
        if canonical_prefix is not None:
            return load_locale_normalizer(name, locale=canonical_prefix, fallback_to_en=False)
    return get_normalizer(spec, locale=locale)


def _resolve_pipeline(
    *,
    locale: str,
    normalizers: Sequence[str],
    preset: str | None,
) -> list[Normalizer]:
    effective_preset = (
        preset
        if preset is not None
        else (get_settings().default_preset if not normalizers else None)
    )
    specs = resolve_preset_specs(effective_preset, list(normalizers))
    return [_load_spec(spec, locale) for spec in specs]


_VALID_NORMALIZER_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def _normalize_normalizer_name(normalizer: str) -> str:
    cleaned = normalizer.strip()
    if not cleaned:
        raise ValueError("Normalizer name must not be empty.")
    candidate = Path(cleaned).stem if cleaned.endswith(".py") else cleaned.split(":")[-1]
    if not _VALID_NORMALIZER_NAME_RE.fullmatch(candidate):
        raise ValueError(
            f"Invalid normalizer name {normalizer!r}: must match ^[A-Za-z][A-Za-z0-9_]*$."
        )
    return candidate


def _resolve_sequence_rules(
    sequences: Sequence[str | SequenceRule | Path] | Path | None,
    *,
    locale: str = "en-US",
) -> tuple[SequenceRule, ...] | None:
    if isinstance(sequences, Path):
        return resolve_sequence_rules(sequences, locale=locale, allow_file_paths=True)
    if sequences is None:
        return resolve_sequence_rules(None, locale=locale, allow_file_paths=False)
    resolved: list[SequenceRule] = []
    for item in sequences:
        if isinstance(item, Path):
            if not item.is_file():
                raise ValueError(f"Sequence rules file '{item}' does not exist.")
            resolved.extend(SequenceMatcher.from_json(item).rules)
        else:
            part = resolve_sequence_rules([item], locale=locale, allow_file_paths=False)
            if part:
                resolved.extend(part)
    return tuple(resolved) if resolved else None


def normalize_with_spans(
    text: str,
    *,
    locale: str | None = None,
    normalizers: Sequence[str] = (),
    preset: str | None = None,
    fallback_mode: Literal["off", "memory"] | None = None,
    sequences: Sequence[str | SequenceRule | Path] | Path | None = None,
) -> NormalizeResult:
    """Normalize ``text`` and return a :class:`NormalizeResult` with span provenance."""
    started = time.perf_counter()
    resolved_locale = _resolve_locale(locale)
    pipeline = _resolve_pipeline(
        locale=resolved_locale,
        normalizers=normalizers,
        preset=preset,
    )
    sequence_rules = _resolve_sequence_rules(sequences, locale=resolved_locale)
    normalized, spans = apply_normalizers_with_spans(
        text,
        pipeline,
        locale=resolved_locale,
        fallback_mode=fallback_mode,
        sequence_rules=sequence_rules,
    )
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return NormalizeResult(
        original_text=text,
        normalized=normalized,
        locale=resolved_locale,
        spans=spans,
        latency_ms=elapsed_ms,
    )


def normalize(
    text: str,
    *,
    locale: str | None = None,
    normalizers: Sequence[str] = (),
    preset: str | None = None,
    fallback_mode: Literal["off", "memory"] | None = None,
    sequences: Sequence[str | SequenceRule | Path] | Path | None = None,
) -> str:
    """Normalize ``text`` through the selected normalizers/preset and return plain text."""
    return normalize_with_spans(
        text,
        locale=locale,
        normalizers=normalizers,
        preset=preset,
        fallback_mode=fallback_mode,
        sequences=sequences,
    ).normalized


def teach(
    raw: str,
    normalized: str,
    *,
    locale: str | None = None,
    normalizer: str,
    learned_dir: Path | None = None,
) -> Path:
    """Persist a phrase or ``{slot}`` template to Stage 2 ``CorpusMemory``."""
    if not raw.strip():
        raise ValueError("Raw phrase must not be empty.")
    if not normalized.strip():
        raise ValueError("Normalized output must not be empty.")
    resolved_locale = _resolve_locale(locale)
    norm_name = _normalize_normalizer_name(normalizer)
    return CorpusMemory.teach(
        raw,
        normalized,
        locale=resolved_locale,
        normalizer_name=norm_name,
        learned_dir=learned_dir,
    )


def forget(
    raw: str,
    *,
    locale: str | None = None,
    normalizer: str,
    learned_dir: Path | None = None,
) -> tuple[int, Path]:
    """Delete matching user-learned entries from Stage 2 ``CorpusMemory`` and re-induce."""
    if not raw.strip():
        raise ValueError("Raw phrase must not be empty.")
    resolved_locale = _resolve_locale(locale)
    norm_name = _normalize_normalizer_name(normalizer)
    return CorpusMemory.forget(
        raw,
        locale=resolved_locale,
        normalizer_name=norm_name,
        learned_dir=learned_dir,
    )


def update_learned(
    old_raw: str,
    new_raw: str,
    new_normalized: str,
    *,
    locale: str | None = None,
    normalizer: str,
    learned_dir: Path | None = None,
) -> tuple[int, int, Path]:
    """Edit an existing user-learned entry in place and automatically re-induce templates."""
    if not old_raw.strip():
        raise ValueError("Original raw phrase must not be empty.")
    if not new_raw.strip():
        raise ValueError("New raw phrase must not be empty.")
    if not new_normalized.strip():
        raise ValueError("Normalized output must not be empty.")
    resolved_locale = _resolve_locale(locale)
    norm_name = _normalize_normalizer_name(normalizer)
    return CorpusMemory.update(
        old_raw,
        new_raw,
        new_normalized,
        locale=resolved_locale,
        normalizer_name=norm_name,
        learned_dir=learned_dir,
    )


def induce(
    *,
    locale: str | None = None,
    normalizer: str,
    negative_guards: Iterable[tuple[str, str]] = (),
    learned_dir: Path | None = None,
) -> tuple[list[CorpusTemplate], Path]:
    """Induce generalized slot templates from built-in and learned corpus entries."""
    resolved_locale = _resolve_locale(locale)
    norm_name = _normalize_normalizer_name(normalizer)
    return CorpusMemory.induce_for_normalizer(
        resolved_locale,
        norm_name,
        negative_guards=negative_guards,
        learned_dir=learned_dir,
    )
