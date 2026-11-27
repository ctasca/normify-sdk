"""Built-in cross-locale SequenceRule registry for SDK, CLI, FastAPI, and Workbench."""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from difflib import get_close_matches
from pathlib import Path

from normify.api.settings import (
    SUPPORTED_LOCALES,
    get_settings,
    locale_parent_chain,
    normalize_locale,
)
from normify.normalizers._sequence_matcher import SequenceMatcher, SequenceRule, SequenceStep

BUILTIN_SEQUENCE_NAMES: tuple[str, ...] = ("dims", "meeting_slot", "payment_request")
BUILTIN_SEQUENCE_LABELS: dict[str, str] = {
    "dims": "Dimensions",
    "meeting_slot": "Meeting Slot",
    "payment_request": "Payment Request",
}
_BUILTIN_SEQUENCE_SET: frozenset[str] = frozenset(BUILTIN_SEQUENCE_NAMES)
_BUILTIN_CUE_LOCALES: frozenset[str] = frozenset(SUPPORTED_LOCALES) - {"en-GB"}
_SEQUENCE_LOCK = threading.RLock()
_SEQUENCE_LABELS: dict[str, str] = dict(BUILTIN_SEQUENCE_LABELS)


def _humanize_sequence_name(name: str) -> str:
    return name.replace("_", " ").strip().title()


_DIMS_ANCHORS: dict[str, tuple[str, ...]] = {
    "en-US": (
        "box",
        "room",
        "package",
        "parcel",
        "triangle",
        "rectangle",
        "dimensions",
        "dimension",
        "measures",
        "measuring",
    ),
    "it-IT": (
        "scatola",
        "stanza",
        "pacco",
        "triangolo",
        "rettangolo",
        "dimensioni",
        "dimensione",
        "misura",
        "misure",
    ),
    "fr-FR": (
        "boîte",
        "boite",
        "pièce",
        "piece",
        "colis",
        "triangle",
        "rectangle",
        "dimensions",
        "dimension",
        "mesure",
    ),
    "de-DE": (
        "karton",
        "box",
        "raum",
        "zimmer",
        "paket",
        "dreieck",
        "rechteck",
        "maße",
        "abmessungen",
        "misst",
    ),
    "es-ES": (
        "caja",
        "habitación",
        "habitacion",
        "paquete",
        "triángulo",
        "triangulo",
        "rectángulo",
        "rectangulo",
        "dimensiones",
        "mide",
    ),
    "zh-CN": (
        "盒子",
        "箱子",
        "房间",
        "包裹",
        "三角形",
        "长方形",
        "尺寸",
        "规格",
    ),
}

_DIMS_CONNECTORS: dict[str, tuple[str, ...]] = {
    "en-US": ("by", "per", "x", "×"),
    "it-IT": ("per", "x", "×"),
    "fr-FR": ("par", "sur", "x", "×"),
    "de-DE": ("mal", "auf", "x", "×"),
    "es-ES": ("por", "x", "×"),
    "zh-CN": ("乘以", "乘", "x", "×"),
}

_DIMS_NEGATIONS: dict[str, tuple[str, ...]] = {
    "en-US": ("not", "never", "exclude", "ignore"),
    "it-IT": ("non", "mai", "escludi"),
    "fr-FR": ("ne", "jamais", "exclure"),
    "de-DE": ("nicht", "kein", "keine"),
    "es-ES": ("no", "nunca", "excluir"),
    "zh-CN": ("不是", "不要", "排除"),
}

_MEETING_ANCHORS: dict[str, tuple[str, ...]] = {
    "en-US": (
        "meeting",
        "call",
        "appointment",
        "schedule",
        "scheduled",
        "sync",
        "interview",
        "session",
    ),
    "it-IT": ("riunione", "chiamata", "appuntamento", "incontro", "fissa", "pianifica"),
    "fr-FR": ("réunion", "reunion", "appel", "rendez-vous", "planifier", "séance"),
    "de-DE": ("besprechung", "termin", "meeting", "anruf", "treffen", "planen"),
    "es-ES": ("reunión", "reunion", "llamada", "cita", "programar", "sesión"),
    "zh-CN": ("会议", "通话", "预约", "安排", "面谈", "会面"),
}

_MEETING_NEGATIONS: dict[str, tuple[str, ...]] = {
    "en-US": ("cancel", "cancelled", "canceled", "skip", "not"),
    "it-IT": ("annulla", "annullata", "cancella", "non"),
    "fr-FR": ("annuler", "annulée", "annulee", "ne"),
    "de-DE": ("absagen", "abgesagt", "stornieren", "nicht"),
    "es-ES": ("cancelar", "cancelada", "no"),
    "zh-CN": ("取消", "不要", "不安排"),
}

_PAYMENT_ANCHORS: dict[str, tuple[str, ...]] = {
    "en-US": ("send", "pay", "transfer", "wire", "invoice", "bill", "remit"),
    "it-IT": ("invia", "paga", "pagare", "bonifico", "trasferisci", "fattura"),
    "fr-FR": ("envoyer", "envoyez", "payer", "payez", "virement", "facture", "transférer"),
    "de-DE": ("senden", "sende", "zahlen", "bezahlen", "überweisen", "rechnung"),
    "es-ES": ("enviar", "envía", "pagar", "paga", "transferir", "factura"),
    "zh-CN": ("支付", "付款", "转账", "汇款", "发送", "发票"),
}

_PAYMENT_NEGATIONS: dict[str, tuple[str, ...]] = {
    "en-US": ("do not", "don't", "never", "cancel", "void"),
    "it-IT": ("non", "mai", "annulla"),
    "fr-FR": ("ne", "jamais", "annuler"),
    "de-DE": ("nicht", "niemals", "stornieren"),
    "es-ES": ("no", "nunca", "cancelar"),
    "zh-CN": ("不要", "勿", "取消", "不支付"),
}


def _build_dims_rule(locale: str) -> SequenceRule:
    connectors = _DIMS_CONNECTORS.get(locale, _DIMS_CONNECTORS["en-US"])
    anchors = _DIMS_ANCHORS.get(locale, _DIMS_ANCHORS["en-US"])
    negations = _DIMS_NEGATIONS.get(locale, _DIMS_NEGATIONS["en-US"])
    return SequenceRule(
        name="dims",
        anchors=anchors,
        negation_cues=negations,
        steps=(
            SequenceStep(
                role="width",
                normalizers=("units", "math"),
                max_gap_words=5,
            ),
            SequenceStep(
                role="height",
                normalizers=("units", "math"),
                connector_before=connectors,
                max_gap_words=3,
            ),
            SequenceStep(
                role="depth",
                normalizers=("units", "math"),
                connector_before=connectors,
                max_gap_words=3,
                optional=True,
            ),
        ),
        template=None,
        locale=locale,
    )


def _build_meeting_slot_rule(locale: str) -> SequenceRule:
    anchors = _MEETING_ANCHORS.get(locale, _MEETING_ANCHORS["en-US"])
    negations = _MEETING_NEGATIONS.get(locale, _MEETING_NEGATIONS["en-US"])
    return SequenceRule(
        name="meeting_slot",
        anchors=anchors,
        negation_cues=negations,
        steps=(
            SequenceStep(
                role="date",
                normalizers=("datetime",),
                span_kinds=("date",),
                max_gap_words=8,
            ),
            SequenceStep(
                role="time",
                normalizers=("datetime",),
                span_kinds=("time",),
                max_gap_words=6,
            ),
        ),
        template=None,
        locale=locale,
        unordered_steps=True,
    )


def _build_payment_request_rule(locale: str) -> SequenceRule:
    anchors = _PAYMENT_ANCHORS.get(locale, _PAYMENT_ANCHORS["en-US"])
    negations = _PAYMENT_NEGATIONS.get(locale, _PAYMENT_NEGATIONS["en-US"])
    return SequenceRule(
        name="payment_request",
        anchors=anchors,
        negation_cues=negations,
        steps=(
            SequenceStep(
                role="amount",
                normalizers=("money",),
                max_gap_words=6,
            ),
            SequenceStep(
                role="recipient",
                normalizers=("email_url",),
                span_kinds=("email",),
                max_gap_words=6,
            ),
            SequenceStep(
                role="date",
                normalizers=("datetime",),
                span_kinds=("date",),
                max_gap_words=6,
                optional=True,
            ),
            SequenceStep(
                role="time",
                normalizers=("datetime",),
                span_kinds=("time",),
                max_gap_words=6,
                optional=True,
            ),
        ),
        template=None,
        locale=locale,
        unordered_steps=True,
    )


_BUILDERS: dict[str, SequenceRule | Callable[[str], SequenceRule]] = {
    "dims": _build_dims_rule,
    "meeting_slot": _build_meeting_slot_rule,
    "payment_request": _build_payment_request_rule,
}


def register_sequence(
    name: str,
    rule_or_builder: SequenceRule | Callable[[str], SequenceRule],
    *,
    label: str | None = None,
) -> None:
    """Register a named static :class:`SequenceRule` or locale-aware builder ``(locale) -> SequenceRule``."""
    cleaned = name.strip().lower()
    if not cleaned:
        raise ValueError("Sequence name must not be empty.")
    if not isinstance(rule_or_builder, SequenceRule) and not callable(rule_or_builder):
        raise TypeError(
            f"Expected SequenceRule or callable builder for {name!r}, got {type(rule_or_builder).__name__}."
        )
    explicit_label = label.strip() if isinstance(label, str) and label.strip() else None
    if (
        explicit_label is None
        and isinstance(rule_or_builder, SequenceRule)
        and rule_or_builder.label
    ):
        stripped = rule_or_builder.label.strip()
        if stripped:
            explicit_label = stripped
    with _SEQUENCE_LOCK:
        _BUILDERS[cleaned] = rule_or_builder
        if explicit_label is not None:
            _SEQUENCE_LABELS[cleaned] = explicit_label
        elif cleaned not in _SEQUENCE_LABELS:
            _SEQUENCE_LABELS[cleaned] = _humanize_sequence_name(cleaned)


def unregister_sequence(name: str) -> None:
    """Remove a custom-registered sequence rule (built-in sequences cannot be unregistered)."""
    cleaned = name.strip().lower()
    if cleaned in _BUILTIN_SEQUENCE_SET:
        raise ValueError(f"Cannot unregister built-in sequence rule {cleaned!r}.")
    with _SEQUENCE_LOCK:
        if cleaned not in _BUILDERS:
            raise ValueError(f"Unknown sequence rule {name!r}.")
        _BUILDERS.pop(cleaned, None)
        _SEQUENCE_LABELS.pop(cleaned, None)


def set_sequence_label(name: str, label: str) -> None:
    """Set or override the UI display label for a built-in or custom sequence rule."""
    cleaned = name.strip().lower()
    cleaned_label = label.strip()
    if not cleaned:
        raise ValueError("Sequence name must not be empty.")
    if not cleaned_label:
        raise ValueError("Sequence label must not be empty.")
    with _SEQUENCE_LOCK:
        _SEQUENCE_LABELS[cleaned] = cleaned_label


def sequence_labels() -> dict[str, str]:
    """Return a ``{name: label}`` mapping for all built-in and registered sequence rules."""
    with _SEQUENCE_LOCK:
        return {
            name: _SEQUENCE_LABELS.get(name, _humanize_sequence_name(name)) for name in _BUILDERS
        }


def builtin_sequence_names() -> list[str]:
    """Return built-in and registered sequence rule names in registration order."""
    with _SEQUENCE_LOCK:
        return list(_BUILDERS)


def get_builtin_sequence(name: str, locale: str = "en-US") -> SequenceRule:
    """Return a localized built-in or registered :class:`SequenceRule` by name or raise ``ValueError``."""
    cleaned = name.strip().lower()
    with _SEQUENCE_LOCK:
        entry = _BUILDERS.get(cleaned)
        names = tuple(_BUILDERS)
    if entry is None:
        matches = get_close_matches(cleaned, names, n=1, cutoff=0.5)
        hint = f" Did you mean '{matches[0]}'?" if matches else ""
        available = ", ".join(names)
        raise ValueError(f"Unknown built-in sequence rule {name!r}.{hint} Available: {available}.")

    canonical = normalize_locale(locale)
    if isinstance(entry, SequenceRule):
        return (
            entry if entry.locale == canonical else entry.model_copy(update={"locale": canonical})
        )

    if cleaned in _BUILTIN_SEQUENCE_SET:
        resolved_loc = next(
            (loc for loc in locale_parent_chain(canonical) if loc in _BUILTIN_CUE_LOCALES),
            "en-US",
        )
        rule = entry(resolved_loc)
    else:
        rule = entry(canonical)
    return rule if rule.locale == canonical else rule.model_copy(update={"locale": canonical})


def resolve_sequence_rules(
    sequences: Sequence[str | SequenceRule | Path] | Path | None,
    *,
    locale: str = "en-US",
    allow_file_paths: bool = False,
) -> tuple[SequenceRule, ...] | None:
    """Resolve built-in sequence names, ``SequenceRule`` objects, or explicit JSON paths.

    File paths (``Path`` or path strings) are rejected unless ``allow_file_paths=True``.
    """
    if sequences is None:
        default_file = get_settings().sequences_file
        if default_file is None:
            return None
        if not default_file.is_file():
            raise ValueError(f"Sequence rules file '{default_file}' does not exist.")
        return SequenceMatcher.from_json(default_file).rules
    if isinstance(sequences, Path):
        if not allow_file_paths:
            raise ValueError("Sequence file paths are not allowed.")
        if not sequences.is_file():
            raise ValueError(f"Sequence rules file '{sequences}' does not exist.")
        return SequenceMatcher.from_json(sequences).rules
    if len(sequences) == 0:
        return None
    resolved: list[SequenceRule] = []
    for item in sequences:
        if isinstance(item, SequenceRule):
            resolved.append(item)
        elif isinstance(item, Path):
            if not allow_file_paths:
                raise ValueError("Sequence file paths are not allowed.")
            if not item.is_file():
                raise ValueError(f"Sequence rules file '{item}' does not exist.")
            resolved.extend(SequenceMatcher.from_json(item).rules)
        elif isinstance(item, str):
            if item.strip().lower() in builtin_sequence_names() or not allow_file_paths:
                resolved.append(get_builtin_sequence(item, locale=locale))
            else:
                path = Path(item)
                if path.is_file():
                    resolved.extend(SequenceMatcher.from_json(path).rules)
                elif "/" in item or "\\" in item or item.endswith(".json"):
                    raise ValueError(f"Sequence rules file '{path}' does not exist.")
                else:
                    resolved.append(get_builtin_sequence(item, locale=locale))
        else:
            raise ValueError(f"Unsupported sequence specification: {item!r}.")
    return tuple(resolved) if resolved else None
