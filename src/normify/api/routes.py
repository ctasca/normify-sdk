"""FastAPI router factory for standalone and plug-and-play normify deployments."""

from __future__ import annotations

import asyncio
import inspect
import json
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from importlib.metadata import version as package_version
from typing import Any

import anyio
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)

from normify.api.contact import (
    ContactRequest,
    ContactResponse,
    ContactTokenResponse,
    NonceCache,
    is_honeypot_triggered,
    resolve_hmac_secret,
    send_resend_email,
    sign_contact_token,
    verify_contact_token,
)
from normify.api.rate_limit import (
    SlidingWindowLimiter,
    WebSocketConnectionTracker,
    check_request_rate_limit,
    resolve_client_ip,
)
from normify.api.schemas import (
    ForgetResponse,
    HealthResponse,
    InduceRequest,
    InduceResponse,
    LearnedResponse,
    LocalesResponse,
    NormalizeRequest,
    NormalizeResponse,
    NormalizersResponse,
    TeachRequest,
    TeachResponse,
    UpdateLearnedRequest,
    UpdateLearnedResponse,
)
from normify.api.settings import get_settings, locale_metadata, supported_locales
from normify.normalizer import (
    PIPELINE_PRESETS,
    builtin_normalizer_names,
    normalizer_labels,
    preset_labels,
)
from normify.normalizers._builtin_sequences import (
    builtin_sequence_names,
    get_builtin_sequence,
    sequence_labels,
)
from normify.normalizers._corpus_memory import (
    LearnedFileLimitError,
    TeachValidationError,
    _read_jsonl_entries,
    _read_jsonl_templates,
)
from normify.normalizers._sequence_matcher import SequenceRule, validate_safe_regex
from normify.sdk import (
    _normalize_normalizer_name,
    _resolve_locale,
    forget,
    induce,
    normalize_with_spans,
    teach,
    update_learned,
)
from normify.streaming import StreamingBuffer

_MAX_WS_MESSAGE_CHARS = 65_536


class _CustomSequencesDisabledError(ValueError):
    """Raised when a client supplies a custom sequence while custom sequences are disabled."""


class _InvalidSequencesError(ValueError):
    """Raised when a client supplies an invalid or unsafe sequence configuration."""


def _validate_sequence_rule_regexes(rule: SequenceRule) -> SequenceRule:
    for step in rule.steps:
        validate_safe_regex(step.pattern)
        validate_safe_regex(step.format_filter)
    return rule


def _resolve_api_sequences(
    raw_sequences: Any,
    *,
    locale: str,
    allow_custom_sequences: bool,
    allowed_builtin_sequences: frozenset[str] | None = None,
) -> list[SequenceRule] | None:
    """Validate and resolve HTTP/WebSocket sequence payloads without reading filesystem paths."""
    if raw_sequences is None:
        return None
    if not isinstance(raw_sequences, list):
        raise _InvalidSequencesError("Invalid sequences configuration.")
    allowed_names = (
        allowed_builtin_sequences
        if allowed_builtin_sequences is not None
        else frozenset(builtin_sequence_names())
    )
    if not allow_custom_sequences and any(
        not isinstance(item, str) or item.strip().lower() not in allowed_names
        for item in raw_sequences
    ):
        raise _CustomSequencesDisabledError("Custom sequences are disabled.")
    resolved: list[SequenceRule] = []
    try:
        for item in raw_sequences:
            if isinstance(item, str):
                resolved.append(get_builtin_sequence(item, locale=locale))
            elif isinstance(item, SequenceRule):
                resolved.append(_validate_sequence_rule_regexes(item))
            elif isinstance(item, dict):
                resolved.append(_validate_sequence_rule_regexes(SequenceRule.model_validate(item)))
            else:
                raise _InvalidSequencesError("Invalid sequences configuration.")
    except (TypeError, ValueError) as exc:
        if isinstance(exc, _InvalidSequencesError):
            raise
        raise _InvalidSequencesError("Invalid sequences configuration.") from exc
    return resolved


def _enforce_http_rate_limit(
    request: Request,
    http_limiter: SlidingWindowLimiter,
) -> None:
    settings = get_settings()
    if settings.rate_limit_enabled and not getattr(request.state, "normify_rate_limited", False):
        allowed, retry_after = check_request_rate_limit(
            request,
            http_limiter,
            trust_cf_headers=settings.trust_cf_headers,
            limit=settings.rate_limit_requests,
            window_seconds=settings.rate_limit_window_seconds,
        )
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded.",
                headers={"Retry-After": str(retry_after)},
            )


@contextmanager
def _map_learned_errors() -> Generator[None, None, None]:
    """Translate corpus-memory domain exceptions into HTTP status codes."""
    try:
        yield
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learned entry not found.") from exc
    except LearnedFileLimitError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except TeachValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid request parameters.") from exc


def _resolve_learned_target(locale: str | None, normalizer: str) -> tuple[str, str]:
    return _resolve_locale(locale), _normalize_normalizer_name(normalizer)


async def _authenticate_ws(
    websocket: WebSocket,
    *,
    websocket_auth: Callable[..., Any] | None,
    has_http_deps: bool,
) -> bool:
    if websocket_auth is not None:
        try:
            auth_result = websocket_auth(websocket)
            if inspect.isawaitable(auth_result):
                auth_result = await auth_result
        except Exception:  # noqa: BLE001
            await websocket.close(code=1008)
            return False
        if not auth_result:
            await websocket.close(code=1008)
            return False
        return True
    if has_http_deps:
        await websocket.close(code=1008)
        return False
    return True


def _parse_ws_bool(value: Any, *, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("true", "1", "yes"):
            return True
        if lowered in ("false", "0", "no"):
            return False
        raise ValueError(f"Invalid boolean value: {value!r}")
    return bool(value)


def _normalize_prefix(prefix: str | None) -> str:
    if prefix is None:
        return get_settings().api_prefix
    cleaned = prefix.strip()
    if not cleaned or cleaned == "/":
        return ""
    return "/" + cleaned.strip("/")


def get_normify_router(
    *,
    prefix: str | None = None,
    tags: list[str] | None = None,
    include_learned: bool | None = None,
    include_contact: bool | None = None,
    auth_dependency: Callable[..., Any] | None = None,
    dependencies: Sequence[Any] | None = None,
    protect_health: bool = False,
    websocket_auth: Callable[..., Any] | None = None,
    http_limiter: SlidingWindowLimiter | None = None,
) -> APIRouter:
    """Build a configurable ``APIRouter`` exposing normify's HTTP & WebSocket endpoints.

    Supports plug-and-play mounting into third-party FastAPI apps without mutating
    ``app.dependency_overrides``. Pass ``auth_dependency`` and/or ``dependencies`` to
    protect HTTP routes with host authentication; ``GET .../health`` stays open unless
    ``protect_health=True``. If HTTP auth is configured without ``websocket_auth``,
    ``WS .../ws/stream`` closes with code ``1008``.
    """
    resolved_prefix = _normalize_prefix(prefix)
    resolved_tags: list[Any] = list(tags) if tags is not None else ["normify"]
    initial_settings = get_settings()
    learned_enabled = (
        initial_settings.include_learned if include_learned is None else include_learned
    )
    contact_enabled = (
        initial_settings.contact_enabled if include_contact is None else include_contact
    )
    resolved_http_limiter = http_limiter if http_limiter is not None else SlidingWindowLimiter()
    contact_limiter = SlidingWindowLimiter()
    contact_nonce_cache = NonceCache()
    ws_tracker = WebSocketConnectionTracker()

    http_deps: list[Any] = []
    if auth_dependency is not None:
        http_deps.append(Depends(auth_dependency))
    if dependencies:
        http_deps.extend(dependencies)

    health_deps = list(http_deps) if protect_health else []
    router = APIRouter(prefix=resolved_prefix, tags=resolved_tags)

    @router.get("/health", response_model=HealthResponse, dependencies=health_deps)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            version=package_version("normify"),
            api_prefix=resolved_prefix or "/",
            learned_enabled=learned_enabled,
            contact_enabled=contact_enabled,
        )

    @router.get("/normalizers", response_model=NormalizersResponse, dependencies=http_deps)
    def list_normalizers(locale: str | None = Query(default=None)) -> NormalizersResponse:
        settings = get_settings()
        try:
            resolved_locale = _resolve_locale(locale) if locale is not None else None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid locale parameter.") from exc
        return NormalizersResponse(
            normalizers=builtin_normalizer_names(resolved_locale),
            presets=dict(PIPELINE_PRESETS),
            sequences=builtin_sequence_names(),
            normalizer_labels=normalizer_labels(resolved_locale),
            sequence_labels=sequence_labels(),
            preset_labels=preset_labels(),
            learned_enabled=learned_enabled,
            max_text_chars=settings.max_text_chars,
            custom_sequences_enabled=settings.allow_custom_sequences,
        )

    @router.get("/locales", response_model=LocalesResponse, dependencies=http_deps)
    def list_locales() -> LocalesResponse:
        return LocalesResponse(
            locales=supported_locales(),
            default_locale=get_settings().default_locale,
            metadata=locale_metadata(),
        )

    @router.post("/normalize", response_model=NormalizeResponse, dependencies=http_deps)
    def normalize_endpoint(payload: NormalizeRequest, request: Request) -> NormalizeResponse:
        settings = get_settings()
        _enforce_http_rate_limit(request, resolved_http_limiter)

        if len(payload.text) > settings.max_text_chars:
            raise HTTPException(
                status_code=422,
                detail=f"Text exceeds maximum allowed length of {settings.max_text_chars} characters.",
            )

        try:
            resolved_locale = _resolve_locale(payload.locale)
            resolved_sequences = _resolve_api_sequences(
                payload.sequences,
                locale=resolved_locale,
                allow_custom_sequences=settings.allow_custom_sequences,
            )
        except (_CustomSequencesDisabledError, _InvalidSequencesError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=422, detail="Invalid normalization request parameters."
            ) from exc

        try:
            result = normalize_with_spans(
                payload.text,
                locale=resolved_locale,
                normalizers=payload.normalizers,
                preset=payload.preset,
                fallback_mode=payload.fallback_mode,
                sequences=resolved_sequences,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=422, detail="Invalid normalization request parameters."
            ) from exc
        return NormalizeResponse(
            original_text=result.original_text,
            normalized=result.normalized,
            locale=result.locale,
            spans=result.spans if payload.include_spans else [],
            latency_ms=result.latency_ms,
        )

    @router.websocket("/ws/stream")
    async def ws_stream(websocket: WebSocket) -> None:
        if not await _authenticate_ws(
            websocket,
            websocket_auth=websocket_auth,
            has_http_deps=bool(http_deps),
        ):
            return

        settings = get_settings()
        client_host = websocket.client.host if websocket.client else None
        client_ip = resolve_client_ip(
            websocket.headers,
            client_host,
            trust_cf_headers=settings.trust_cf_headers,
        )
        if not ws_tracker.try_acquire(
            client_ip,
            max_per_ip=settings.ws_max_connections_per_ip,
            max_total=settings.ws_max_total_connections,
        ):
            await websocket.close(code=1013)
            return

        ws_msg_limiter = SlidingWindowLimiter()
        stream_buffer: StreamingBuffer | None = None
        active_locale: str | None = None
        active_normalizers: tuple[str, ...] = ()
        active_preset: str | None = None
        active_fallback: Any = None
        active_sequences: list[SequenceRule] | None = None
        try:
            await websocket.accept()
            while True:
                loop_settings = get_settings()
                try:
                    raw_msg = await asyncio.wait_for(
                        websocket.receive_text(),
                        timeout=loop_settings.ws_idle_timeout_seconds,
                    )
                except TimeoutError:
                    await websocket.close(code=1000)
                    return

                allowed_frame, _retry = ws_msg_limiter.check(
                    "ws",
                    limit=loop_settings.ws_max_messages_per_second,
                    window_seconds=1.0,
                )
                if not allowed_frame:
                    await websocket.send_json({"error": "Rate limit exceeded."})
                    await websocket.close(code=1008)
                    return

                if len(raw_msg) > _MAX_WS_MESSAGE_CHARS:
                    await websocket.send_json({"error": "Message exceeds maximum allowed size."})
                    await websocket.close(code=1009)
                    return

                locale = active_locale
                normalizers = list(active_normalizers)
                preset = active_preset
                fallback_mode = active_fallback
                sequences = active_sequences
                is_final = True
                flush = False
                chunk = raw_msg
                config_changed = False

                try:
                    parsed = json.loads(raw_msg)
                except json.JSONDecodeError:
                    parsed = None

                if isinstance(parsed, dict):
                    raw_text_val = parsed.get("text")
                    if raw_text_val is None or not isinstance(raw_text_val, str):
                        await websocket.send_json({"error": "'text' must be a string."})
                        continue
                    chunk = raw_text_val
                    if "locale" in parsed and parsed.get("locale") != active_locale:
                        locale = parsed.get("locale")
                        config_changed = True
                    if "normalizers" in parsed:
                        new_norms = tuple(parsed.get("normalizers") or ())
                        if new_norms != active_normalizers:
                            normalizers = list(new_norms)
                            config_changed = True
                    if "preset" in parsed and parsed.get("preset") != active_preset:
                        preset = parsed.get("preset")
                        config_changed = True
                    if "fallback_mode" in parsed and parsed.get("fallback_mode") != active_fallback:
                        fallback_mode = parsed.get("fallback_mode")
                        config_changed = True
                    if "sequences" in parsed:
                        raw_seqs = parsed.get("sequences")
                        if raw_seqs is None:
                            if active_sequences is not None:
                                sequences = None
                                config_changed = True
                        else:
                            try:
                                ws_locale = locale or loop_settings.default_locale
                                sequences = _resolve_api_sequences(
                                    raw_seqs,
                                    locale=ws_locale,
                                    allow_custom_sequences=loop_settings.allow_custom_sequences,
                                )
                            except _CustomSequencesDisabledError as exc:
                                await websocket.send_json({"error": str(exc)})
                                continue
                            except (TypeError, ValueError):
                                await websocket.send_json(
                                    {"error": "Invalid sequences configuration."}
                                )
                                continue
                            if sequences != active_sequences:
                                config_changed = True
                    try:
                        is_final = _parse_ws_bool(parsed.get("is_final"), default=True)
                        flush = _parse_ws_bool(parsed.get("flush"), default=False)
                    except ValueError:
                        await websocket.send_json({"error": "Invalid boolean flag."})
                        continue

                if len(chunk) > loop_settings.max_text_chars:
                    await websocket.send_json({"error": "Text exceeds maximum allowed length."})
                    continue

                if stream_buffer is None or config_changed:
                    try:
                        new_buffer = StreamingBuffer(
                            locale=locale,
                            normalizers=normalizers,
                            preset=preset,
                            fallback_mode=fallback_mode,
                            sequences=sequences,
                        )
                    except ValueError:
                        await websocket.send_json({"error": "Invalid stream configuration."})
                        continue
                    if stream_buffer is not None:

                        def _flush_old(
                            buf: StreamingBuffer = stream_buffer,
                        ) -> list[dict[str, Any]]:
                            return [
                                ev.model_dump()
                                for ev in buf.flush(is_session_end=True)
                                if ev.event_type != "session_end"
                            ]

                        flushed = await anyio.to_thread.run_sync(_flush_old)
                        for ev_payload in flushed:
                            await websocket.send_json(ev_payload)
                    stream_buffer = new_buffer
                    active_locale = locale
                    active_normalizers = tuple(normalizers)
                    active_preset = preset
                    active_fallback = fallback_mode
                    active_sequences = sequences

                def _step(
                    buf: StreamingBuffer = stream_buffer,
                    text_chunk: str = chunk,
                    final_flag: bool = is_final,
                    flush_flag: bool = flush,
                ) -> list[dict[str, Any]]:
                    events = buf.push(text_chunk, is_final=final_flag)
                    if flush_flag:
                        events.extend(buf.flush(is_session_end=True))
                    return [ev.model_dump() for ev in events]

                try:
                    out_events = await anyio.to_thread.run_sync(_step)
                except ValueError:
                    await websocket.send_json({"error": "Failed to process stream chunk."})
                    continue

                for ev_payload in out_events:
                    await websocket.send_json(ev_payload)
        except WebSocketDisconnect:
            return
        finally:
            ws_tracker.release(client_ip)

    if learned_enabled:

        @router.post("/teach", response_model=TeachResponse, dependencies=http_deps)
        def teach_endpoint(payload: TeachRequest, request: Request) -> TeachResponse:
            _enforce_http_rate_limit(request, resolved_http_limiter)
            with _map_learned_errors():
                resolved_locale, norm_name = _resolve_learned_target(
                    payload.locale, payload.normalizer
                )
                out_path = teach(
                    payload.raw,
                    payload.normalized,
                    locale=resolved_locale,
                    normalizer=norm_name,
                )
            return TeachResponse(
                locale=resolved_locale,
                normalizer=norm_name,
                path=f"{resolved_locale}/{out_path.name}",
            )

        @router.get("/learned", response_model=LearnedResponse, dependencies=http_deps)
        def learned_endpoint(
            normalizer: str = Query(..., min_length=1),
            locale: str | None = Query(default=None),
        ) -> LearnedResponse:
            with _map_learned_errors():
                resolved_locale, norm_name = _resolve_learned_target(locale, normalizer)

            learned_dir = get_settings().learned_dir
            entries = _read_jsonl_entries(
                learned_dir / resolved_locale / f"{norm_name}.jsonl",
                "user",
            )
            templates = _read_jsonl_templates(
                learned_dir / resolved_locale / f"{norm_name}.templates.jsonl"
            )
            return LearnedResponse(
                locale=resolved_locale,
                normalizer=norm_name,
                entries=[entry.model_dump() for entry in entries],
                templates=[tmpl.model_dump() for tmpl in templates],
            )

        @router.delete("/learned", response_model=ForgetResponse, dependencies=http_deps)
        def forget_endpoint(
            request: Request,
            raw: str = Query(..., min_length=1, max_length=1000),
            normalizer: str = Query(..., min_length=1, max_length=100),
            locale: str | None = Query(default=None),
        ) -> ForgetResponse:
            _enforce_http_rate_limit(request, resolved_http_limiter)
            with _map_learned_errors():
                resolved_locale, norm_name = _resolve_learned_target(locale, normalizer)
                removed_count, out_path = forget(
                    raw,
                    locale=resolved_locale,
                    normalizer=norm_name,
                )
            return ForgetResponse(
                locale=resolved_locale,
                normalizer=norm_name,
                removed_count=removed_count,
                path=f"{resolved_locale}/{out_path.name}",
            )

        @router.put("/learned", response_model=UpdateLearnedResponse, dependencies=http_deps)
        def update_learned_endpoint(
            payload: UpdateLearnedRequest, request: Request
        ) -> UpdateLearnedResponse:
            _enforce_http_rate_limit(request, resolved_http_limiter)
            with _map_learned_errors():
                resolved_locale, norm_name = _resolve_learned_target(
                    payload.locale, payload.normalizer
                )
                updated_count, induced_count, out_path = update_learned(
                    payload.old_raw,
                    payload.raw,
                    payload.normalized,
                    locale=resolved_locale,
                    normalizer=norm_name,
                )
            return UpdateLearnedResponse(
                locale=resolved_locale,
                normalizer=norm_name,
                updated_count=updated_count,
                induced_count=induced_count,
                path=f"{resolved_locale}/{out_path.name}",
            )

        @router.post("/induce", response_model=InduceResponse, dependencies=http_deps)
        def induce_endpoint(payload: InduceRequest, request: Request) -> InduceResponse:
            _enforce_http_rate_limit(request, resolved_http_limiter)
            with _map_learned_errors():
                resolved_locale, norm_name = _resolve_learned_target(
                    payload.locale, payload.normalizer
                )
                templates, out_path = induce(
                    locale=resolved_locale,
                    normalizer=norm_name,
                )
            return InduceResponse(
                locale=resolved_locale,
                normalizer=norm_name,
                induced_count=len(templates),
                path=f"{resolved_locale}/{out_path.name}",
            )

    if contact_enabled:

        @router.get("/contact/token", response_model=ContactTokenResponse, dependencies=http_deps)
        def contact_token() -> ContactTokenResponse:
            settings = get_settings()
            secret = resolve_hmac_secret(settings.contact_hmac_secret)
            return sign_contact_token(secret)

        @router.post("/contact", response_model=ContactResponse, dependencies=http_deps)
        def submit_contact(payload: ContactRequest, request: Request) -> ContactResponse:
            settings = get_settings()
            allowed, retry_after = check_request_rate_limit(
                request,
                contact_limiter,
                trust_cf_headers=settings.trust_cf_headers,
                limit=settings.contact_rate_limit_requests,
                window_seconds=settings.contact_rate_limit_window_seconds,
            )
            if not allowed:
                raise HTTPException(
                    status_code=429,
                    detail="Too many contact requests. Please wait before trying again.",
                    headers={"Retry-After": str(retry_after)},
                )

            if is_honeypot_triggered(payload.contact_code):
                raise HTTPException(status_code=400, detail="Invalid submission.")

            secret = resolve_hmac_secret(settings.contact_hmac_secret)
            valid, error_msg = verify_contact_token(
                secret,
                nonce=payload.nonce,
                timestamp=payload.timestamp,
                signature=payload.signature,
            )
            if not valid:
                raise HTTPException(
                    status_code=400,
                    detail=error_msg or "Invalid contact verification token.",
                )

            if not contact_nonce_cache.consume(payload.nonce):
                raise HTTPException(
                    status_code=400,
                    detail="Contact form token already used. Please reopen the form and try again.",
                )

            api_key = settings.resend_api_key.strip()
            to_email = settings.contact_to_email.strip()
            if not api_key or not to_email:
                raise HTTPException(
                    status_code=503,
                    detail="Contact email delivery is not configured.",
                )

            try:
                send_resend_email(
                    api_key=api_key,
                    from_email=settings.contact_from_email.strip(),
                    to_email=to_email,
                    sender_name=payload.name,
                    sender_email=payload.email,
                    subject=payload.subject,
                    message=payload.message,
                )
            except RuntimeError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc

            return ContactResponse()

    return router
