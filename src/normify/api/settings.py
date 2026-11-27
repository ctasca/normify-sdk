"""Typed environment settings for normify.

All environment variables are prefixed with ``NORMIFY_`` via ``pydantic-settings``.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

SUPPORTED_LOCALES: tuple[str, ...] = (
    "en-US",
    "en-GB",
    "it-IT",
    "fr-FR",
    "de-DE",
    "es-ES",
    "zh-CN",
)
_BUILTIN_LOCALE_SET: frozenset[str] = frozenset(SUPPORTED_LOCALES)
LOCALE_PARENT_MAP: dict[str, str] = {"en-GB": "en-US"}
_REGISTRY_LOCK = threading.RLock()
_REGISTERED_LOCALES: list[str] = list(SUPPORTED_LOCALES)
_CANONICAL_LOCALE_LOOKUP: dict[str, str] = {loc.lower(): loc for loc in SUPPORTED_LOCALES}
_LOCALE_PACKAGES: dict[str, str] = {}
_LOCALE_CORPUS_DIRS: dict[str, Path] = {}
_LOCALE_METADATA: dict[str, dict[str, str]] = {
    "en-US": {"label": "en-US — English (US)", "speech_lang": "en-US"},
    "en-GB": {"label": "en-GB — English (UK)", "speech_lang": "en-GB"},
    "it-IT": {"label": "it-IT — Italiano", "speech_lang": "it-IT"},
    "fr-FR": {"label": "fr-FR — Français", "speech_lang": "fr-FR"},
    "de-DE": {"label": "de-DE — Deutsch", "speech_lang": "de-DE"},
    "es-ES": {"label": "es-ES — Español", "speech_lang": "es-ES"},
    "zh-CN": {"label": "zh-CN — 中文", "speech_lang": "zh-CN"},
}
_BCP47_TAG_RE = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z]{4})?-(?:[a-zA-Z]{2}|\d{3})$")

SUPPORTED_LOG_LEVELS: tuple[str, ...] = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
SUPPORTED_DATE_PRESETS: tuple[str, ...] = ("locale", "iso", "dmy", "mdy", "dmy_dot")
SUPPORTED_TIME_PRESETS: tuple[str, ...] = ("locale", "12h", "24h")
SUPPORTED_PRESETS: tuple[str, ...] = ("dictation", "clinical", "dev", "stem", "all")
_BUILTIN_PRESET_SET: frozenset[str] = frozenset(SUPPORTED_PRESETS)
_REGISTERED_PRESETS: list[str] = list(SUPPORTED_PRESETS)


def _canonicalize_bcp47_tag(raw: str) -> str:
    """Validate and canonicalize a regional BCP-47 tag (rejects bare 2-letter codes)."""
    cleaned = raw.strip().replace("_", "-")
    if not _BCP47_TAG_RE.fullmatch(cleaned):
        raise ValueError(
            f"Invalid BCP-47 regional locale {raw!r}: expected '<lang>-<REGION>' "
            "(e.g. 'pt-BR', 'en-AU', 'zh-Hans-CN'); bare language codes are not allowed."
        )
    parts = cleaned.split("-")
    lang = parts[0].lower()
    if len(parts) == 2:
        return f"{lang}-{parts[1].upper()}"
    return f"{lang}-{parts[1].title()}-{parts[2].upper()}"


def supported_locales() -> tuple[str, ...]:
    """Return all built-in and dynamically registered BCP-47 locales in registration order."""
    with _REGISTRY_LOCK:
        return tuple(_REGISTERED_LOCALES)


def supported_presets() -> tuple[str, ...]:
    """Return all built-in and dynamically registered preset names in registration order."""
    with _REGISTRY_LOCK:
        return tuple(_REGISTERED_PRESETS)


def _register_preset_name(name: str) -> str:
    cleaned = name.strip().lower()
    if not cleaned:
        raise ValueError("Preset name must not be empty.")
    with _REGISTRY_LOCK:
        if cleaned not in _REGISTERED_PRESETS:
            _REGISTERED_PRESETS.append(cleaned)
    return cleaned


def _unregister_preset_name(name: str) -> str:
    cleaned = name.strip().lower()
    if cleaned in _BUILTIN_PRESET_SET:
        raise ValueError(f"Cannot unregister built-in preset {cleaned!r}.")
    with _REGISTRY_LOCK:
        if cleaned not in _REGISTERED_PRESETS:
            raise ValueError(f"Unknown preset {name!r}.")
        _REGISTERED_PRESETS.remove(cleaned)
    return cleaned


def _register_locale_meta(
    code: str,
    *,
    parent: str | None = None,
    package: str | None = None,
    corpus_dir: Path | str | None = None,
    label: str | None = None,
    speech_lang: str | None = None,
) -> str:
    canonical = _canonicalize_bcp47_tag(code)
    with _REGISTRY_LOCK:
        resolved_parent: str | None = None
        if parent is not None:
            resolved_parent = normalize_locale(parent)
            if resolved_parent == canonical:
                raise ValueError(f"Locale {canonical!r} cannot inherit from itself.")
            # Detect cycles along the existing parent chain.
            seen = {canonical}
            cur: str | None = resolved_parent
            while cur is not None:
                if cur in seen:
                    raise ValueError(
                        f"Locale parent cycle detected when registering {canonical!r} -> {resolved_parent!r}."
                    )
                seen.add(cur)
                cur = LOCALE_PARENT_MAP.get(cur)

        if canonical.lower() not in _CANONICAL_LOCALE_LOOKUP:
            _REGISTERED_LOCALES.append(canonical)
            _CANONICAL_LOCALE_LOOKUP[canonical.lower()] = canonical

        if resolved_parent is not None:
            LOCALE_PARENT_MAP[canonical] = resolved_parent
        elif canonical not in _BUILTIN_LOCALE_SET:
            LOCALE_PARENT_MAP.pop(canonical, None)

        if package is not None:
            pkg = package.strip()
            if not pkg:
                raise ValueError("Locale package must not be empty.")
            _LOCALE_PACKAGES[canonical] = pkg
        if corpus_dir is not None:
            _LOCALE_CORPUS_DIRS[canonical] = Path(corpus_dir).expanduser().resolve()

        existing_meta = _LOCALE_METADATA.get(canonical, {})
        _LOCALE_METADATA[canonical] = {
            "label": label if label is not None else existing_meta.get("label", canonical),
            "speech_lang": (
                speech_lang
                if speech_lang is not None
                else existing_meta.get("speech_lang", canonical)
            ),
        }
    return canonical


def _unregister_locale_meta(code: str) -> str:
    canonical = normalize_locale(code)
    if canonical in _BUILTIN_LOCALE_SET:
        raise ValueError(f"Cannot unregister built-in locale {canonical!r}.")
    with _REGISTRY_LOCK:
        dependents = [loc for loc, par in LOCALE_PARENT_MAP.items() if par == canonical]
        if dependents:
            deps = ", ".join(sorted(dependents))
            raise ValueError(
                f"Cannot unregister locale {canonical!r}: referenced as parent by {deps}."
            )
        _REGISTERED_LOCALES.remove(canonical)
        _CANONICAL_LOCALE_LOOKUP.pop(canonical.lower(), None)
        LOCALE_PARENT_MAP.pop(canonical, None)
        _LOCALE_PACKAGES.pop(canonical, None)
        _LOCALE_CORPUS_DIRS.pop(canonical, None)
        _LOCALE_METADATA.pop(canonical, None)
    return canonical


def locale_parent_chain(locale: str) -> tuple[str, ...]:
    """Return ``(canonical, parent, grandparent, ...)`` for a supported locale."""
    canonical = normalize_locale(locale)
    chain: list[str] = []
    seen: set[str] = set()
    cur: str | None = canonical
    with _REGISTRY_LOCK:
        while cur is not None and cur not in seen:
            chain.append(cur)
            seen.add(cur)
            cur = LOCALE_PARENT_MAP.get(cur)
    return tuple(chain)


def locale_package(locale: str) -> str | None:
    """Return the custom dotted Python package registered for ``locale``, or ``None``."""
    canonical = normalize_locale(locale)
    with _REGISTRY_LOCK:
        return _LOCALE_PACKAGES.get(canonical)


def locale_corpus_dir(locale: str) -> Path | None:
    """Return the custom Stage-2 corpus directory registered for ``locale``, or ``None``."""
    canonical = normalize_locale(locale)
    with _REGISTRY_LOCK:
        return _LOCALE_CORPUS_DIRS.get(canonical)


def locale_metadata() -> dict[str, dict[str, str]]:
    """Return a copy of display/speech metadata for all supported locales."""
    with _REGISTRY_LOCK:
        return {
            loc: dict(_LOCALE_METADATA.get(loc, {"label": loc, "speech_lang": loc}))
            for loc in _REGISTERED_LOCALES
        }


def normalize_locale(raw: str) -> str:
    """Resolve a BCP-47 locale tag (case and ``_``/``-`` insensitive) to its canonical form.

    Bare language codes (e.g. ``"en"``, ``"it"``) are strictly rejected.
    """
    cleaned = raw.strip().replace("_", "-").lower()
    with _REGISTRY_LOCK:
        canonical = _CANONICAL_LOCALE_LOOKUP.get(cleaned)
        if canonical is None:
            allowed = ", ".join(_REGISTERED_LOCALES)
            raise ValueError(f"Unsupported locale {raw!r}. Supported: {allowed}.")
        return canonical


def locale_to_package(locale: str) -> str:
    """Map a supported BCP-47 locale tag to its Python package name (e.g. ``"en-GB"`` -> ``"en_gb"``)."""
    return normalize_locale(locale).lower().replace("-", "_")


def _validate_format_value(value: str, presets: tuple[str, ...], setting_name: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{setting_name} must not be empty.")
    lowered = stripped.lower()
    if lowered in presets:
        return lowered
    if "%" in stripped:
        return stripped
    allowed = ", ".join(presets)
    raise ValueError(
        f"Invalid {setting_name} {value!r}: must be one of {allowed} or a strftime pattern with '%'."
    )


def _parse_locale_map(
    value: Any,
    *,
    setting_name: str,
    value_validator: Callable[[str, str], str],
) -> dict[str, str]:
    if value is None:
        return {}
    raw_map: dict[str, str]
    if isinstance(value, dict):
        raw_map = {str(k): str(v) for k, v in value.items()}
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return {}
        if stripped.startswith("{"):
            parsed = json.loads(stripped)
            if not isinstance(parsed, dict):
                raise ValueError(f"Invalid {setting_name} {value!r}: expected JSON object.")
            raw_map = {str(k): str(v) for k, v in parsed.items()}
        else:
            raw_map = {}
            for item in stripped.split(","):
                part = item.strip()
                if not part:
                    continue
                if "=" not in part:
                    raise ValueError(
                        f"Invalid {setting_name} entry {part!r}: expected 'locale=format'."
                    )
                k, v = part.split("=", 1)
                raw_map[k] = v
    else:
        raise ValueError(f"Invalid {setting_name} {value!r}: expected dict or string.")

    result: dict[str, str] = {}
    for k, v in raw_map.items():
        try:
            loc = normalize_locale(k)
        except ValueError as exc:
            allowed = ", ".join(supported_locales())
            raise ValueError(
                f"Invalid locale key {k!r} in {setting_name}: must be one of {allowed}."
            ) from exc
        result[loc] = value_validator(loc, v)
    return result


def _parse_locale_format_map(
    value: Any,
    presets: tuple[str, ...],
    setting_name: str,
) -> dict[str, str]:
    return _parse_locale_map(
        value,
        setting_name=setting_name,
        value_validator=lambda loc, v: _validate_format_value(v, presets, f"{setting_name}[{loc}]"),
    )


def _is_writable_dir_candidate(target: Path) -> bool:
    check = target
    while not check.exists() and check != check.parent:
        check = check.parent
    return check.is_dir() and os.access(check, os.W_OK)


def _default_learned_dir() -> Path:
    for candidate in (
        Path.home() / ".normify" / "learned",
        Path.cwd() / ".normify" / "learned",
    ):
        try:
            if _is_writable_dir_candidate(candidate):
                return candidate
        except OSError:
            continue
    uid_suffix = f"-{os.getuid()}" if hasattr(os, "getuid") else ""
    return Path(tempfile.gettempdir()) / f"normify{uid_suffix}" / "learned"


class NormifySettings(BaseSettings):
    """Runtime configuration populated from ``NORMIFY_*`` environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="NORMIFY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    default_locale: str = "en-US"
    default_preset: str | None = None
    logging_enabled: bool = True
    log_level: str = "INFO"
    log_format: str = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    date_format: str = "locale"
    time_format: str = "locale"
    date_formats: Annotated[dict[str, str], NoDecode] = Field(default_factory=dict)
    time_formats: Annotated[dict[str, str], NoDecode] = Field(default_factory=dict)
    phone_format: str | None = None
    phone_formats: Annotated[dict[str, str], NoDecode] = Field(default_factory=dict)
    fallback_mode: Literal["off", "memory"] = "off"
    learned_dir: Path = Field(default_factory=_default_learned_dir)
    max_learned_file_bytes: int = Field(default=1_048_576, ge=1024, le=100_000_000)
    fallback_fuzzy_threshold: float = 0.88
    sequences_file: Path | None = None
    api_namespace: str = "normify"
    api_version: str = "v1"
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)
    include_learned: bool = True
    allow_custom_sequences: bool = True
    max_text_chars: int = Field(default=100_000, ge=1, le=1_000_000)
    rate_limit_enabled: bool = False
    rate_limit_requests: int = Field(default=60, ge=1, le=100_000)
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=86_400)
    ws_max_connections_per_ip: int = Field(default=3, ge=1, le=1000)
    ws_max_total_connections: int = Field(default=50, ge=1, le=10_000)
    ws_idle_timeout_seconds: int = Field(default=60, ge=1, le=3600)
    ws_max_messages_per_second: int = Field(default=15, ge=1, le=1000)
    trust_cf_headers: bool = False
    api_docs_enabled: bool = True
    serve_static_dir: Path | None = None
    contact_enabled: bool = False
    resend_api_key: str = ""
    contact_to_email: str = ""
    contact_from_email: str = "normify.dev <noreply@normify.dev>"
    contact_hmac_secret: str = ""
    contact_rate_limit_requests: int = Field(default=5, ge=1, le=1000)
    contact_rate_limit_window_seconds: int = Field(default=900, ge=1, le=86_400)

    @property
    def api_prefix(self) -> str:
        """Canonical FastAPI route prefix ``/api/<namespace>/<version>``."""
        return f"/api/{self.api_namespace}/{self.api_version}"

    @field_validator("default_locale")
    @classmethod
    def _validate_default_locale(cls, value: str) -> str:
        try:
            return normalize_locale(value)
        except ValueError as exc:
            allowed = ", ".join(supported_locales())
            raise ValueError(
                f"Invalid NORMIFY_DEFAULT_LOCALE {value!r}: must be one of {allowed}."
            ) from exc

    @field_validator("default_preset", mode="before")
    @classmethod
    def _validate_default_preset(cls, value: Any) -> str | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        normalized = str(value).strip().lower()
        presets = supported_presets()
        if normalized not in presets:
            allowed = ", ".join(presets)
            raise ValueError(f"Invalid NORMIFY_DEFAULT_PRESET {value!r}: must be one of {allowed}.")
        return normalized

    @field_validator(
        "logging_enabled",
        "include_learned",
        "allow_custom_sequences",
        "rate_limit_enabled",
        "trust_cf_headers",
        "api_docs_enabled",
        "contact_enabled",
        mode="before",
    )
    @classmethod
    def _validate_bool_setting(cls, value: Any, info: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in ("1", "true", "yes"):
                return True
            if normalized in ("0", "false", "no"):
                return False
            env_name = f"NORMIFY_{str(info.field_name).upper()}"
            raise ValueError(
                f"Invalid {env_name} {value!r}: expected boolean or 1/0/true/false/yes/no."
            )
        return bool(value)

    @field_validator("serve_static_dir", mode="before")
    @classmethod
    def _validate_serve_static_dir(cls, value: Any) -> Path | None:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            return Path(stripped)
        if isinstance(value, Path):
            return value
        raise ValueError(f"Invalid NORMIFY_SERVE_STATIC_DIR {value!r}: expected path string.")

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in SUPPORTED_LOG_LEVELS:
            allowed = ", ".join(SUPPORTED_LOG_LEVELS)
            raise ValueError(f"Invalid NORMIFY_LOG_LEVEL {value!r}: must be one of {allowed}.")
        return normalized

    @field_validator("log_format")
    @classmethod
    def _validate_log_format(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("NORMIFY_LOG_FORMAT must not be empty.")
        return value

    @field_validator("date_format")
    @classmethod
    def _validate_date_format(cls, value: str) -> str:
        return _validate_format_value(value, SUPPORTED_DATE_PRESETS, "NORMIFY_DATE_FORMAT")

    @field_validator("time_format")
    @classmethod
    def _validate_time_format(cls, value: str) -> str:
        return _validate_format_value(value, SUPPORTED_TIME_PRESETS, "NORMIFY_TIME_FORMAT")

    @field_validator("date_formats", mode="before")
    @classmethod
    def _validate_date_formats(cls, value: Any) -> dict[str, str]:
        return _parse_locale_format_map(value, SUPPORTED_DATE_PRESETS, "NORMIFY_DATE_FORMATS")

    @field_validator("time_formats", mode="before")
    @classmethod
    def _validate_time_formats(cls, value: Any) -> dict[str, str]:
        return _parse_locale_format_map(value, SUPPORTED_TIME_PRESETS, "NORMIFY_TIME_FORMATS")

    @field_validator("phone_format", mode="before")
    @classmethod
    def _validate_phone_format(cls, value: Any) -> str | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        normalized = str(value).strip().lower()
        if normalized not in ("locale", "e164"):
            raise ValueError(f"Invalid NORMIFY_PHONE_FORMAT {value!r}: must be 'locale' or 'e164'.")
        return normalized

    @field_validator("phone_formats", mode="before")
    @classmethod
    def _validate_phone_formats(cls, value: Any) -> dict[str, str]:
        def _validate_phone_val(loc: str, raw: str) -> str:
            fmt = raw.strip().lower()
            if fmt not in ("locale", "e164"):
                raise ValueError(
                    f"Invalid phone format {raw!r} for {loc}: must be 'locale' or 'e164'."
                )
            return fmt

        return _parse_locale_map(
            value,
            setting_name="NORMIFY_PHONE_FORMATS",
            value_validator=_validate_phone_val,
        )

    def get_phone_format(self, locale: str, *, default: str = "locale") -> str:
        """Resolve phone format for ``locale``: ``phone_formats[locale]`` -> ``phone_format`` -> ``default``."""
        try:
            loc = normalize_locale(locale)
        except ValueError:
            loc = locale.strip()
        if loc in self.phone_formats:
            return self.phone_formats[loc]
        if self.phone_format is not None:
            return self.phone_format
        return default

    @field_validator("fallback_mode", mode="before")
    @classmethod
    def _validate_fallback_mode(cls, value: Any) -> str:
        normalized = str(value).strip().lower()
        if normalized not in ("off", "memory"):
            raise ValueError(f"Invalid NORMIFY_FALLBACK_MODE {value!r}: must be 'off' or 'memory'.")
        return normalized

    @field_validator("fallback_fuzzy_threshold")
    @classmethod
    def _validate_fallback_fuzzy_threshold(cls, value: float) -> float:
        if not (0.5 <= value <= 1.0):
            raise ValueError(
                f"Invalid NORMIFY_FALLBACK_FUZZY_THRESHOLD {value!r}: must be in [0.5, 1.0]."
            )
        return value

    @field_validator("api_namespace", "api_version")
    @classmethod
    def _validate_api_slug(cls, value: str, info: Any) -> str:
        cleaned = value.strip().strip("/")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", cleaned):
            raise ValueError(
                f"Invalid {info.field_name!r} {value!r}: must match ^[A-Za-z0-9][A-Za-z0-9_-]*$."
            )
        return cleaned

    @field_validator("port")
    @classmethod
    def _validate_port(cls, value: int) -> int:
        if not (1 <= value <= 65535):
            raise ValueError(f"Invalid NORMIFY_PORT {value!r}: must be in [1, 65535].")
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _validate_cors_origins(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError(f"Invalid NORMIFY_CORS_ORIGINS {value!r}: expected JSON list.")
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [part.strip() for part in stripped.split(",") if part.strip()]
        raise ValueError(f"Invalid NORMIFY_CORS_ORIGINS {value!r}: expected list or string.")


_SettingsCacheKey = tuple[
    tuple[tuple[str, str], ...],
    str,
    tuple[int, int] | None,
]
_SETTINGS_LOCK = threading.RLock()
_SETTINGS_CACHE: tuple[_SettingsCacheKey, NormifySettings] | None = None
# (environ size, normify pairs). Same size re-reads those keys only.
# shortcut: a new NORMIFY_* name added while another env var is removed in the
# same step keeps the size and is noticed on the next size change.
_ENV_SNAPSHOT: tuple[int, tuple[tuple[str, str], ...]] | None = None


def _dotenv_sig() -> tuple[int, int] | None:
    try:
        st = Path(".env").stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def _scan_normify_env() -> tuple[tuple[str, str], ...]:
    # shortcut: CPython stores os.environ as bytes in _data. Decoding every value
    # (PATH and the rest) on each get_settings() call dominated normalize().
    raw = getattr(os.environ, "_data", None)
    if isinstance(raw, dict):
        prefix = b"normify_"
        items: list[tuple[str, str]] = []
        for key, value in raw.items():
            if (
                isinstance(key, bytes)
                and isinstance(value, bytes)
                and key.lower().startswith(prefix)
            ):
                items.append((os.fsdecode(key), os.fsdecode(value)))
        return tuple(sorted(items))
    return tuple(
        sorted(
            (key, value) for key, value in os.environ.items() if key.lower().startswith("normify_")
        )
    )


def _normify_env_items() -> tuple[tuple[str, str], ...]:
    global _ENV_SNAPSHOT
    raw = getattr(os.environ, "_data", None)
    if isinstance(raw, dict):
        size = len(raw)
        snap = _ENV_SNAPSHOT
        if snap is not None and snap[0] == size:
            items: list[tuple[str, str]] = []
            for key, _previous in snap[1]:
                value = os.environ.get(key)
                if value is None:
                    break
                items.append((key, value))
            else:
                found = tuple(items)
                _ENV_SNAPSHOT = (size, found)
                return found
        found = _scan_normify_env()
        _ENV_SNAPSHOT = (size, found)
        return found
    return _scan_normify_env()


def _settings_cache_key() -> _SettingsCacheKey:
    return (_normify_env_items(), os.getcwd(), _dotenv_sig())


def clear_settings_cache() -> None:
    """Clear the cached ``NormifySettings`` instance."""
    global _SETTINGS_CACHE
    with _SETTINGS_LOCK:
        _SETTINGS_CACHE = None


def get_settings() -> NormifySettings:
    """Load current settings from the environment and optional ``.env`` file (cached).

    Callers must treat the returned ``NormifySettings`` instance as read-only.
    """
    global _SETTINGS_CACHE
    key = _settings_cache_key()
    with _SETTINGS_LOCK:
        cached = _SETTINGS_CACHE
        if cached is not None and cached[0] == key:
            return cached[1]
    settings = NormifySettings()
    # Rebuild the key after construction so a concurrent env change is not stored
    # under the pre-build fingerprint.
    key_after = _settings_cache_key()
    with _SETTINGS_LOCK:
        cached = _SETTINGS_CACHE
        if cached is not None and cached[0] == key_after:
            return cached[1]
        _SETTINGS_CACHE = (key_after, settings)
    return settings
