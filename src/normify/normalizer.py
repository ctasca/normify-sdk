"""Normalizer abstraction, built-in registry, and locale-aware discovery."""

import importlib
import inspect
import pkgutil
import re
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from difflib import SequenceMatcher as _DiffSequenceMatcher
from difflib import get_close_matches as _get_close_matches
from pathlib import Path
from typing import Any

from normify.api.settings import (
    _register_locale_meta,
    _register_preset_name,
    _unregister_locale_meta,
    _unregister_preset_name,
    get_settings,
    locale_package,
    locale_parent_chain,
    locale_to_package,
    normalize_locale,
)
from normify.normalizers._corpus_memory import CorpusMemory
from normify.normalizers._sequence_matcher import SequenceMatcher, SequenceRule

_PUBLIC_MODULE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def _accepts_locale(fn: Callable[..., str]) -> bool:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    return "locale" in sig.parameters or any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
    )


def _map_span_forward(
    opcodes: Sequence[tuple[str, int, int, int, int]],
    start: int,
    end: int,
) -> tuple[int, int] | None:
    new_start: int | None = None
    new_end: int | None = None
    for tag, i1, i2, j1, j2 in opcodes:
        if new_start is None and i1 <= start <= i2:
            if tag == "equal":
                new_start = j1 + (start - i1)
            elif start == i1:
                new_start = j1
            elif start == i2:
                new_start = j2
        if i1 <= end <= i2:
            if tag == "equal":
                new_end = j1 + (end - i1)
            elif end == i2:
                new_end = j2
            elif end == i1:
                new_end = j1
    if new_start is None or new_end is None or new_end <= new_start:
        return None
    return new_start, new_end


def _remap_stage1_records(
    orig_text: str, out_text: str, records: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    if not records or orig_text == out_text:
        return records
    delta = 0
    opcodes: Sequence[tuple[str, int, int, int, int]] | None = None
    remapped: list[dict[str, Any]] = []
    for rec in records:
        orig_s = int(rec.get("start", 0))
        orig_e = int(rec.get("end", 0))
        formatted = str(rec.get("formatted") or "")
        if not formatted:
            remapped.append(rec)
            continue
        cand_s = orig_s + delta
        cand_e = cand_s + len(formatted)
        if 0 <= cand_s < cand_e <= len(out_text) and out_text[cand_s:cand_e] == formatted:
            rec["start"] = cand_s
            rec["end"] = cand_e
            delta += len(formatted) - (orig_e - orig_s)
            remapped.append(rec)
            continue
        if opcodes is None:
            opcodes = _DiffSequenceMatcher(None, orig_text, out_text, autojunk=False).get_opcodes()
        mapped = _map_span_forward(opcodes, orig_s, orig_e)
        if mapped is not None and out_text[mapped[0] : mapped[1]] == formatted:
            rec["start"], rec["end"] = mapped
            remapped.append(rec)
    return remapped


@dataclass(frozen=True)
class Normalizer:
    """Callable wrapper for a text normalization step."""

    name: str
    fn: Callable[..., str]
    corpus_path: Path | None = None
    corpus: tuple[tuple[str, str], ...] = ()
    label: str | None = None

    def run_with_spans(
        self,
        text: str,
        *,
        locale: str | None = None,
        fallback_mode: str | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Apply this normalizer and return ``(normalized_text, span_records)``."""
        settings = get_settings()
        resolved_locale = locale if locale is not None else settings.default_locale
        resolved_fallback = fallback_mode if fallback_mode is not None else settings.fallback_mode

        nws_fn = getattr(self.fn, "normalize_with_spans", None)
        records: list[dict[str, Any]] = []
        stage1_out_box: list[str] = []

        format_span_fn = getattr(self.fn, "format_span", None)

        def _dump_stage1_span(span: Any) -> dict[str, Any]:
            dumped = span.model_dump() if hasattr(span, "model_dump") else dict(span)
            dumped["normalizer"] = self.name
            dumped["stage"] = "stage1"
            if callable(format_span_fn):
                dumped["formatted"] = format_span_fn(span)
            elif hasattr(span, "format"):
                dumped["formatted"] = span.format()
            return dumped

        if callable(nws_fn):

            def _stage1(raw_text: str) -> str:
                if _accepts_locale(nws_fn):
                    s1_text, s1_spans = nws_fn(raw_text, locale=resolved_locale)
                else:
                    s1_text, s1_spans = nws_fn(raw_text)
                stage1_out_box.clear()
                stage1_out_box.append(s1_text)
                records.clear()
                records.extend(_dump_stage1_span(sp) for sp in s1_spans)
                return str(s1_text)

            if resolved_fallback != "memory":
                out_text = _stage1(text)
                return out_text, records
        else:

            def _stage1(raw_text: str) -> str:
                if _accepts_locale(self.fn):
                    return self.fn(raw_text, locale=resolved_locale)
                return self.fn(raw_text)

            extract_fn = getattr(self.fn, "extract_spans", None)
            if callable(extract_fn):
                records.extend(_dump_stage1_span(sp) for sp in extract_fn(text))

            if resolved_fallback != "memory":
                out_text = _stage1(text)
                return out_text, _remap_stage1_records(text, out_text, records)

        stage1_out = _stage1(text)
        if not stage1_out_box:
            records = _remap_stage1_records(text, stage1_out, records)

        stage1_out, records = _apply_user_superseding_spans(
            text, stage1_out, records, (self,), resolved_locale
        )

        out_text, records, _ = _apply_stage2_for_normalizer(
            text, stage1_out, records, self, resolved_locale
        )
        records.sort(key=lambda s: (int(s.get("start", 0)), int(s.get("end", 0))))
        return out_text, records

    def __call__(
        self,
        text: str,
        *,
        locale: str | None = None,
        fallback_mode: str | None = None,
    ) -> str:
        """Apply this normalizer to ``text`` (with optional Stage 2 corpus memory fallback)."""
        return self.run_with_spans(text, locale=locale, fallback_mode=fallback_mode)[0]


BUILTIN_NORMALIZERS: dict[str, Normalizer] = {}


_REGISTRY_LOCK = threading.RLock()
_LOCALE_NORMALIZERS: dict[str, dict[str, Normalizer]] = {}


BUILTIN_NORMALIZER_LABELS: dict[str, str] = {
    "acoustic": "Acoustic",
    "email_url": "Emails & URLs",
    "phone": "Phone Numbers",
    "address": "Addresses",
    "datetime": "Dates & Times",
    "clinical": "Clinical",
    "schedule": "Schedules",
    "ranges": "Ranges",
    "money": "Money & Currency",
    "units": "Units",
    "ordinals": "Ordinals",
    "identifiers": "Identifiers",
    "software_engineer": "Software Engineering",
    "data_science": "Data Science",
    "advanced_math": "Advanced Math",
    "physics": "Physics",
    "chemistry": "Chemistry",
    "math": "Math & Numbers",
    "punctuation": "Punctuation",
}

BUILTIN_PRESET_LABELS: dict[str, str] = {
    "dictation": "Dictation",
    "clinical": "Clinical",
    "dev": "Developer",
    "stem": "STEM",
    "all": "All Normalizers",
}

_NORMALIZER_LABELS: dict[str, str] = dict(BUILTIN_NORMALIZER_LABELS)
_PRESET_LABELS: dict[str, str] = dict(BUILTIN_PRESET_LABELS)


def _humanize_identifier(name: str) -> str:
    return name.replace("_", " ").strip().title()


def _coerce_normalizer(name: str, obj: Normalizer | Callable[..., str]) -> Normalizer:
    if isinstance(obj, Normalizer):
        return obj if obj.name == name else replace(obj, name=name)
    if callable(obj):
        return Normalizer(name, obj)
    raise TypeError(f"Expected Normalizer or callable for {name!r}, got {type(obj).__name__}.")


def register_normalizer(
    normalizer: Normalizer,
    *,
    locale: str | None = None,
    label: str | None = None,
) -> None:
    """Register a normalizer globally (``locale=None``) or scoped to a single BCP-47 locale."""
    explicit_label = label.strip() if isinstance(label, str) and label.strip() else None
    stored = replace(normalizer, label=explicit_label) if explicit_label is not None else normalizer
    resolved_label = (
        stored.label.strip() if isinstance(stored.label, str) and stored.label.strip() else None
    )
    with _REGISTRY_LOCK:
        if locale is None:
            BUILTIN_NORMALIZERS[stored.name] = stored
        else:
            canonical = normalize_locale(locale)
            _LOCALE_NORMALIZERS.setdefault(canonical, {})[stored.name] = stored
        if resolved_label is not None:
            _NORMALIZER_LABELS[stored.name] = resolved_label
        elif stored.name not in _NORMALIZER_LABELS:
            _NORMALIZER_LABELS[stored.name] = _humanize_identifier(stored.name)


def unregister_normalizer(name: str, *, locale: str | None = None) -> None:
    """Remove a previously registered global or locale-scoped normalizer."""
    with _REGISTRY_LOCK:
        if locale is None:
            if name not in BUILTIN_NORMALIZERS:
                raise ValueError(f"No globally registered normalizer named {name!r}.")
            BUILTIN_NORMALIZERS.pop(name, None)
        else:
            canonical = normalize_locale(locale)
            bucket = _LOCALE_NORMALIZERS.get(canonical)
            if not bucket or name not in bucket:
                raise ValueError(
                    f"No locale-scoped normalizer named {name!r} registered for {canonical!r}."
                )
            bucket.pop(name, None)
            if not bucket:
                _LOCALE_NORMALIZERS.pop(canonical, None)
        still_registered = name in BUILTIN_NORMALIZERS or any(
            name in bucket for bucket in _LOCALE_NORMALIZERS.values()
        )
        if not still_registered:
            if name in BUILTIN_NORMALIZER_LABELS:
                _NORMALIZER_LABELS[name] = BUILTIN_NORMALIZER_LABELS[name]
            else:
                _NORMALIZER_LABELS.pop(name, None)


def set_normalizer_label(name: str, label: str) -> None:
    """Set or override the UI display label for a built-in or custom normalizer."""
    cleaned = name.strip()
    cleaned_label = label.strip()
    if not cleaned:
        raise ValueError("Normalizer name must not be empty.")
    if not cleaned_label:
        raise ValueError("Normalizer label must not be empty.")
    with _REGISTRY_LOCK:
        _NORMALIZER_LABELS[cleaned] = cleaned_label


def normalizer_labels(locale: str | None = None) -> dict[str, str]:
    """Return a ``{name: label}`` mapping for all available normalizers in ``locale``."""
    names = builtin_normalizer_names(locale)
    with _REGISTRY_LOCK:
        return {name: _NORMALIZER_LABELS.get(name, _humanize_identifier(name)) for name in names}


def register_locale(
    code: str,
    *,
    parent: str | None = None,
    package: str | None = None,
    corpus_dir: Path | str | None = None,
    normalizers: Mapping[str, Normalizer | Callable[..., str]] | None = None,
    label: str | None = None,
    speech_lang: str | None = None,
) -> str:
    """Register a custom BCP-47 locale (with optional parent inheritance, package, corpus, and normalizers)."""
    canonical = _register_locale_meta(
        code,
        parent=parent,
        package=package,
        corpus_dir=corpus_dir,
        label=label,
        speech_lang=speech_lang,
    )
    if normalizers is not None:
        with _REGISTRY_LOCK:
            bucket = _LOCALE_NORMALIZERS.setdefault(canonical, {})
            for norm_name, norm_obj in normalizers.items():
                coerced = _coerce_normalizer(norm_name, norm_obj)
                bucket[norm_name] = coerced
                if isinstance(coerced.label, str) and coerced.label.strip():
                    _NORMALIZER_LABELS[norm_name] = coerced.label.strip()
                elif norm_name not in _NORMALIZER_LABELS:
                    _NORMALIZER_LABELS[norm_name] = _humanize_identifier(norm_name)
    return canonical


def unregister_locale(code: str) -> None:
    """Unregister a custom BCP-47 locale and clear its locale-scoped normalizer overrides."""
    canonical = _unregister_locale_meta(code)
    with _REGISTRY_LOCK:
        _LOCALE_NORMALIZERS.pop(canonical, None)


def _discover_module_corpus(mod: Any) -> tuple[Path | None, tuple[tuple[str, str], ...]]:
    corpus_path: Path | None = None
    explicit_path = getattr(mod, "CORPUS_PATH", None)
    if explicit_path is not None:
        corpus_path = Path(explicit_path)
    else:
        mod_file = getattr(mod, "__file__", None)
        if isinstance(mod_file, str) and mod_file:
            base = Path(mod_file)
            for ext in (".corpus.jsonl", ".corpus.json"):
                candidate = base.with_suffix(ext)
                if candidate.is_file():
                    corpus_path = candidate
                    break

    raw_corpus = getattr(mod, "corpus", None)
    extra: tuple[tuple[str, str], ...] = ()
    if isinstance(raw_corpus, (list, tuple)):
        extra = tuple((str(a), str(b)) for a, b in raw_corpus if len(a) and len(b))
    return corpus_path, extra


def extract_normalizer_from_module(mod: Any, fallback_name: str) -> Normalizer:
    """Extract a ``Normalizer`` from a module exporting ``normalizer`` or ``normalize``."""
    corpus_path, extra = _discover_module_corpus(mod)
    raw_label = getattr(mod, "LABEL", None)
    mod_label = raw_label.strip() if isinstance(raw_label, str) and raw_label.strip() else None
    candidate = getattr(mod, "normalizer", None)
    if isinstance(candidate, Normalizer):
        extracted = replace(
            candidate,
            corpus_path=candidate.corpus_path or corpus_path,
            corpus=candidate.corpus or extra,
            label=candidate.label or mod_label,
        )
    elif callable(candidate):
        extracted = Normalizer(
            fallback_name, candidate, corpus_path=corpus_path, corpus=extra, label=mod_label
        )
    else:
        normalize_fn = getattr(mod, "normalize", None)
        if not callable(normalize_fn):
            raise AttributeError(
                f"Module '{fallback_name}' must define a 'normalize' callable or 'normalizer'."
            )
        extracted = Normalizer(
            fallback_name, normalize_fn, corpus_path=corpus_path, corpus=extra, label=mod_label
        )
    if isinstance(extracted.label, str) and extracted.label.strip():
        with _REGISTRY_LOCK:
            _NORMALIZER_LABELS.setdefault(extracted.name, extracted.label.strip())
    return extracted


_DISCOVERED_NORMALIZERS: dict[tuple[str, tuple[str, ...]], tuple[str, ...]] = {}


def _resolve_locale_pkg_path(locale: str) -> str:
    custom_pkg = locale_package(locale)
    if custom_pkg is not None:
        return custom_pkg
    return f"normify.normalizers.{locale_to_package(locale)}"


def _discover_package_modules(full_pkg_name: str) -> list[str]:
    try:
        pkg = importlib.import_module(full_pkg_name)
    except ModuleNotFoundError:
        return []
    pkg_paths = getattr(pkg, "__path__", None)
    if not pkg_paths:
        return []
    cache_key = (full_pkg_name, tuple(pkg_paths))
    cached = _DISCOVERED_NORMALIZERS.get(cache_key)
    if cached is None:
        cached = tuple(
            sorted(
                info.name
                for info in pkgutil.iter_modules(pkg_paths)
                if _PUBLIC_MODULE_RE.fullmatch(info.name)
            )
        )
        _DISCOVERED_NORMALIZERS[cache_key] = cached
    return list(cached)


def discover_normalizers(locale: str | None = None) -> list[str]:
    """Return sorted public module & locale-override names across the locale's parent chain."""
    raw_locale = locale if locale is not None else get_settings().default_locale
    target_locale = normalize_locale(raw_locale)
    names: set[str] = set()
    with _REGISTRY_LOCK:
        for loc in locale_parent_chain(target_locale):
            names.update(_discover_package_modules(_resolve_locale_pkg_path(loc)))
            names.update(_LOCALE_NORMALIZERS.get(loc, ()))
    return sorted(names)


def builtin_normalizer_names(locale: str | None = None) -> list[str]:
    """Return sorted names of registered and discovered built-in normalizers."""
    discovered = discover_normalizers(locale)
    with _REGISTRY_LOCK:
        return sorted(set(BUILTIN_NORMALIZERS) | set(discovered))


def load_locale_normalizer(
    name: str,
    locale: str | None = None,
    *,
    fallback_to_en: bool = True,
) -> Normalizer:
    """Resolve a normalizer across locale overrides, custom/built-in packages, and parent chain."""
    raw_locale = locale if locale is not None else get_settings().default_locale
    target_locale = normalize_locale(raw_locale)
    chain = locale_parent_chain(target_locale)

    with _REGISTRY_LOCK:
        for loc in chain:
            override = _LOCALE_NORMALIZERS.get(loc, {}).get(name)
            if override is not None:
                return override
            if _PUBLIC_MODULE_RE.fullmatch(name):
                pkg_path = _resolve_locale_pkg_path(loc)
                if name in _discover_package_modules(pkg_path):
                    mod = importlib.import_module(f"{pkg_path}.{name}")
                    return extract_normalizer_from_module(mod, name)

    if (
        fallback_to_en
        and _PUBLIC_MODULE_RE.fullmatch(name)
        and "en-US" not in chain
        and name in _discover_package_modules("normify.normalizers.en_us")
    ):
        mod = importlib.import_module(f"normify.normalizers.en_us.{name}")
        return extract_normalizer_from_module(mod, name)

    names_list = builtin_normalizer_names(target_locale)
    available = ", ".join(names_list) or "none"
    matches = _get_close_matches(name, names_list, n=1, cutoff=0.5)
    hint = f" Did you mean '{matches[0]}'?" if matches else ""
    raise ValueError(f"Unknown built-in normalizer '{name}'.{hint} Available: {available}.")


def get_normalizer(name: str, locale: str | None = None) -> Normalizer:
    """Return a locale-scoped, globally registered, or locale-discovered normalizer."""
    raw_locale = locale if locale is not None else get_settings().default_locale
    target_locale = normalize_locale(raw_locale)
    with _REGISTRY_LOCK:
        for loc in locale_parent_chain(target_locale):
            override = _LOCALE_NORMALIZERS.get(loc, {}).get(name)
            if override is not None:
                return override
        if name in BUILTIN_NORMALIZERS:
            return BUILTIN_NORMALIZERS[name]
    return load_locale_normalizer(name, locale=target_locale)


def _remap_pipeline_spans(
    prev_text: str, current: str, spans: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    opcodes = _DiffSequenceMatcher(None, prev_text, current, autojunk=False).get_opcodes()
    kept_spans: list[dict[str, Any]] = []
    for prior in spans:
        mapped = _map_span_forward(opcodes, int(prior["start"]), int(prior["end"]))
        formatted = str(prior.get("formatted") or "")
        if mapped is None:
            continue
        if formatted and current[mapped[0] : mapped[1]] != formatted:
            continue
        prior["start"], prior["end"] = mapped
        kept_spans.append(prior)
    return kept_spans


def _map_span_to_orig(
    opcodes: Sequence[tuple[str, int, int, int, int]], c_start: int, c_end: int
) -> tuple[int, int] | None:
    """Map a span ``[c_start, c_end)`` in ``current`` back to ``orig_text``."""
    o_start: int | None = None
    o_end: int | None = None
    for tag, i1, i2, j1, j2 in opcodes:
        if j2 < c_start or j1 > c_end:
            continue
        if o_start is None and j1 <= c_start <= j2:
            if tag == "equal":
                o_start = i1 + (c_start - j1)
            elif c_start == j1:
                o_start = i1
            elif c_start == j2:
                o_start = i2
            else:
                return None
        if j1 <= c_end <= j2:
            if tag == "equal":
                o_end = i1 + (c_end - j1)
            elif c_end == j2:
                o_end = i2
            elif c_end == j1:
                o_end = i1
            else:
                return None
    if o_start is None or o_end is None or o_end <= o_start:
        return None
    return (o_start, o_end)


def _apply_user_superseding_spans(
    orig_text: str,
    current: str,
    spans: list[dict[str, Any]],
    normalizers: Sequence[Normalizer],
    locale: str,
) -> tuple[str, list[dict[str, Any]]]:
    """Allow a user-taught match on normalizer ``N`` to supersede strictly shorter
    Stage-1 spans owned by the same normalizer ``N``.
    """
    if not orig_text or not spans:
        return current, spans

    for normalizer in normalizers:
        user_mem = CorpusMemory.for_normalizer_user_only(
            locale,
            normalizer.name,
            extra_entries=normalizer.corpus,
        )
        if user_mem.is_empty:
            continue
        user_spans = user_mem.extract_spans(orig_text)
        if not user_spans:
            continue

        opcodes = _DiffSequenceMatcher(None, orig_text, current, autojunk=False).get_opcodes()
        span_orig_ranges: list[tuple[int, int] | None] = [
            _map_span_to_orig(opcodes, int(sp.get("start", 0)), int(sp.get("end", 0)))
            for sp in spans
        ]

        replacements: list[tuple[int, int, str, Any, set[int]]] = []
        used_current_ranges: list[tuple[int, int]] = []
        for uspan in user_spans:
            u_start, u_end = uspan.start, uspan.end
            overlapping_indices: list[int] = []
            for idx, o_range in enumerate(span_orig_ranges):
                if o_range is None:
                    continue
                if u_start < o_range[1] and o_range[0] < u_end:
                    overlapping_indices.append(idx)
            if not overlapping_indices:
                continue

            # Every overlapping span must belong to this same normalizer (or catch-all
            # Stage-1 math on a bare spoken number) and be strictly covered by the
            # longer user span.
            valid = True
            for idx in overlapping_indices:
                sp = spans[idx]
                o_range = span_orig_ranges[idx]
                if (
                    sp.get("normalizer") not in (normalizer.name, "math")
                    or sp.get("stage") != "stage1"
                    or o_range is None
                    or not (
                        u_start <= o_range[0]
                        and o_range[1] <= u_end
                        and (u_end - u_start) > (o_range[1] - o_range[0])
                    )
                ):
                    valid = False
                    break
            if not valid:
                continue

            # Map [u_start, u_end) in orig_text forward to [c_start, c_end) in current.
            c_start = _map_span_forward(opcodes, u_start, u_end)
            if c_start is None:
                continue
            cur_s, cur_e = c_start
            if any(cur_s < ue and us < cur_e for us, ue in used_current_ranges):
                continue

            # Ensure no non-span diff edit inside [u_start, u_end) belongs outside
            # the superseded same-normalizer Stage-1 spans.
            superseded_orig: list[tuple[int, int]] = [
                r for idx in overlapping_indices if (r := span_orig_ranges[idx]) is not None
            ]
            has_foreign_edit = False
            for tag, i1, i2, _j1, _j2 in opcodes:
                if tag == "equal":
                    continue
                if i1 < u_end and u_start < i2:
                    if not any(os <= i1 and i2 <= oe for os, oe in superseded_orig):
                        has_foreign_edit = True
                        break
            if has_foreign_edit:
                continue

            used_current_ranges.append((cur_s, cur_e))
            replacements.append((cur_s, cur_e, uspan.format(), uspan, set(overlapping_indices)))

        if not replacements:
            continue

        replacements.sort(key=lambda item: item[0])
        dropped_indices: set[int] = set()
        for _cs, _ce, _fmt, _usp, dropped in replacements:
            dropped_indices.update(dropped)

        prev_text = current
        parts: list[str] = []
        new_stage2: list[dict[str, Any]] = []
        cursor = 0
        out_cursor = 0
        for cur_s, cur_e, formatted, uspan, _dropped in replacements:
            prefix = current[cursor:cur_s]
            parts.append(prefix)
            out_cursor += len(prefix)
            parts.append(formatted)
            dumped = uspan.model_dump()
            dumped["start"] = out_cursor
            dumped["end"] = out_cursor + len(formatted)
            dumped["normalizer"] = normalizer.name
            dumped["stage"] = "stage2"
            dumped["formatted"] = formatted
            new_stage2.append(dumped)
            out_cursor += len(formatted)
            cursor = cur_e
        parts.append(current[cursor:])
        current = "".join(parts)

        kept = [sp for idx, sp in enumerate(spans) if idx not in dropped_indices]
        if kept and prev_text != current:
            kept = _remap_pipeline_spans(prev_text, current, kept)
        kept.extend(new_stage2)
        spans = kept

    return current, spans


def _unclaimed_ranges(
    orig_text: str, current: str, spans: Sequence[dict[str, Any]]
) -> list[tuple[int, int]]:
    claimed: list[tuple[int, int]] = []
    for sp in spans:
        s = int(sp.get("start", 0))
        e = int(sp.get("end", 0))
        if 0 <= s < e <= len(current):
            claimed.append((s, e))

    if orig_text != current:
        opcodes = _DiffSequenceMatcher(None, orig_text, current, autojunk=False).get_opcodes()
        for tag, _i1, _i2, j1, j2 in opcodes:
            if tag != "equal" and j2 > j1:
                claimed.append((j1, j2))

    if not claimed:
        return [(0, len(current))] if current else []

    claimed.sort()
    merged: list[tuple[int, int]] = []
    for s, e in claimed:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    gaps: list[tuple[int, int]] = []
    cursor = 0
    for s, e in merged:
        if s > cursor:
            gaps.append((cursor, s))
        cursor = max(cursor, e)
    if cursor < len(current):
        gaps.append((cursor, len(current)))
    return gaps


def _apply_stage2_for_normalizer(
    orig_text: str,
    current: str,
    spans: list[dict[str, Any]],
    normalizer: Normalizer,
    locale: str,
) -> tuple[str, list[dict[str, Any]], bool]:
    """Apply Stage-2 ``CorpusMemory`` strictly on unclaimed ranges for ``normalizer``.

    Returns ``(updated_text, updated_spans, has_unclaimed_ranges)``.
    """
    unclaimed = _unclaimed_ranges(orig_text, current, spans)
    if not unclaimed:
        return current, spans, False

    memory = CorpusMemory.for_normalizer(
        locale,
        normalizer.name,
        corpus_path=normalizer.corpus_path,
        extra_entries=normalizer.corpus,
    )
    prev_text = current
    updated, learned_spans = memory.apply_on_ranges_with_spans(current, unclaimed)
    if not learned_spans:
        return updated, spans, True
    if spans and prev_text != updated:
        spans = _remap_pipeline_spans(prev_text, updated, spans)
    for lspan in learned_spans:
        dumped = lspan.model_dump()
        dumped["normalizer"] = normalizer.name
        dumped["stage"] = "stage2"
        dumped["formatted"] = lspan.format()
        spans.append(dumped)
    return updated, spans, True


def apply_normalizers_with_spans(
    text: str,
    normalizers: list[Normalizer],
    *,
    locale: str | None = None,
    fallback_mode: str | None = None,
    sequence_rules: Sequence[SequenceRule] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Pipe ``text`` through ``normalizers`` and return ``(normalized_text, span_records)``."""
    settings = get_settings()
    resolved_locale = locale if locale is not None else settings.default_locale
    resolved_fallback = fallback_mode if fallback_mode is not None else settings.fallback_mode

    # Pass 1: Run deterministic Stage-1 across all normalizers first so Stage-1 rules
    # across the entire pipeline always take precedence over Stage-2 corpus memory.
    current = text
    all_spans: list[dict[str, Any]] = []
    for normalizer in normalizers:
        prev_text = current
        current, step_spans = normalizer.run_with_spans(
            current, locale=resolved_locale, fallback_mode="off"
        )
        if all_spans and prev_text != current:
            all_spans = _remap_pipeline_spans(prev_text, current, all_spans)
        all_spans.extend(step_spans)

    # Pass 2: When fallback_mode == "memory", first allow strictly longer user-taught
    # spans to supersede partial Stage-1 spans owned by the same normalizer, then apply
    # Stage-2 CorpusMemory strictly on unclaimed gaps.
    if resolved_fallback == "memory":
        current, all_spans = _apply_user_superseding_spans(
            text, current, all_spans, normalizers, resolved_locale
        )
        for normalizer in normalizers:
            current, all_spans, has_unclaimed = _apply_stage2_for_normalizer(
                text, current, all_spans, normalizer, resolved_locale
            )
            if not has_unclaimed:
                break

    if sequence_rules:
        matcher = SequenceMatcher(sequence_rules)
        current, all_spans = matcher.apply(current, all_spans, locale=resolved_locale)
    all_spans.sort(key=lambda s: (int(s.get("start", 0)), int(s.get("end", 0))))
    return current, all_spans


def apply_normalizers(
    text: str,
    normalizers: list[Normalizer],
    *,
    locale: str | None = None,
    fallback_mode: str | None = None,
    sequence_rules: Sequence[SequenceRule] | None = None,
) -> str:
    """Pipe ``text`` sequentially through ``normalizers``."""
    return apply_normalizers_with_spans(
        text,
        normalizers,
        locale=locale,
        fallback_mode=fallback_mode,
        sequence_rules=sequence_rules,
    )[0]


CANONICAL_NORMALIZER_ORDER: tuple[str, ...] = (
    "acoustic",
    "email_url",
    "phone",
    "address",
    "datetime",
    "clinical",
    "schedule",
    "ranges",
    "money",
    "units",
    "ordinals",
    "identifiers",
    "software_engineer",
    "data_science",
    "advanced_math",
    "physics",
    "chemistry",
    "math",
    "punctuation",
)

PIPELINE_PRESETS: dict[str, tuple[str, ...]] = {
    "dictation": (
        "acoustic",
        "email_url",
        "phone",
        "address",
        "datetime",
        "ranges",
        "money",
        "units",
        "ordinals",
        "math",
        "punctuation",
    ),
    "clinical": (
        "acoustic",
        "clinical",
        "schedule",
        "datetime",
        "ranges",
        "units",
        "math",
        "punctuation",
    ),
    "dev": (
        "acoustic",
        "email_url",
        "identifiers",
        "software_engineer",
        "data_science",
        "ranges",
        "math",
        "punctuation",
    ),
    "stem": (
        "acoustic",
        "data_science",
        "advanced_math",
        "physics",
        "chemistry",
        "ranges",
        "units",
        "math",
        "punctuation",
    ),
    "all": CANONICAL_NORMALIZER_ORDER,
}


def register_preset(
    name: str,
    normalizers: Iterable[str],
    *,
    label: str | None = None,
) -> None:
    """Register or update a named pipeline preset (available across SDK, CLI, and FastAPI)."""
    chain = tuple(stripped for item in normalizers if (stripped := item.strip()))
    if not chain:
        raise ValueError(f"Preset {name!r} must include at least one normalizer.")
    cleaned = _register_preset_name(name)
    explicit_label = label.strip() if isinstance(label, str) and label.strip() else None
    with _REGISTRY_LOCK:
        PIPELINE_PRESETS[cleaned] = chain
        if explicit_label is not None:
            _PRESET_LABELS[cleaned] = explicit_label
        elif cleaned not in _PRESET_LABELS:
            _PRESET_LABELS[cleaned] = _humanize_identifier(cleaned)


def unregister_preset(name: str) -> None:
    """Remove a custom-registered preset (built-in presets cannot be unregistered)."""
    cleaned = _unregister_preset_name(name)
    with _REGISTRY_LOCK:
        PIPELINE_PRESETS.pop(cleaned, None)
        _PRESET_LABELS.pop(cleaned, None)


def set_preset_label(name: str, label: str) -> None:
    """Set or override the UI display label for a built-in or custom preset."""
    cleaned = name.strip().lower()
    cleaned_label = label.strip()
    if not cleaned:
        raise ValueError("Preset name must not be empty.")
    if not cleaned_label:
        raise ValueError("Preset label must not be empty.")
    with _REGISTRY_LOCK:
        _PRESET_LABELS[cleaned] = cleaned_label


def preset_labels() -> dict[str, str]:
    """Return a ``{name: label}`` mapping for all built-in and registered presets."""
    with _REGISTRY_LOCK:
        return {
            name: _PRESET_LABELS.get(name, _humanize_identifier(name)) for name in PIPELINE_PRESETS
        }


def resolve_preset_specs(
    preset: str | None,
    extra_specs: Iterable[str] = (),
) -> list[str]:
    """Expand ``preset`` + ``extra_specs`` in canonical order, or keep ``extra_specs`` order."""
    extras = list(extra_specs)
    if preset is None:
        return extras

    key = preset.strip().lower()
    if key not in PIPELINE_PRESETS:
        allowed = ", ".join(PIPELINE_PRESETS)
        raise ValueError(f"Unknown preset '{preset}'. Available: {allowed}.")

    order_index = {name: idx for idx, name in enumerate(CANONICAL_NORMALIZER_ORDER)}
    combined: list[str] = list(PIPELINE_PRESETS[key])
    for spec in extras:
        if spec not in combined:
            combined.append(spec)

    builtins_in = [s for s in combined if s in order_index]
    custom_or_other = [s for s in combined if s not in order_index]
    builtins_sorted = sorted(builtins_in, key=lambda name: order_index[name])
    return [*builtins_sorted, *custom_or_other]
