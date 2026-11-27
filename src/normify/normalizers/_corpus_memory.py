"""Tier A/B pure-Python corpus phrase memory, template induction, and gap-only fallback."""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import threading
from collections import OrderedDict
from collections.abc import Callable, Generator, Iterable, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Literal

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]

from pydantic import BaseModel, ConfigDict, Field

from normify.api.settings import (
    get_settings,
    locale_corpus_dir,
    locale_parent_chain,
    normalize_locale,
)
from normify.normalizers._base import overlaps as _overlaps
from normify.normalizers._scoped_prepass import get_locale_math_fn
from normify.normalizers.schemas import BaseSpan

logger = logging.getLogger(__name__)

_BUILTIN_CORPUS_ROOT = Path(__file__).resolve().parent.parent / "corpus"
_CORPUS_MEMORY_CACHE_MAX = 256
_CORPUS_MEMORY_LOCK = threading.RLock()
_LEARNED_LOCKS_GUARD = threading.Lock()
_LEARNED_PATH_LOCKS: dict[Path, threading.Lock] = {}
_CORPUS_MEMORY_CACHE: OrderedDict[Any, CorpusMemory] = OrderedDict()


class LearnedFileLimitError(ValueError):
    """Raised when a learned JSONL write would exceed ``max_learned_file_bytes``."""


def _get_learned_path_lock(lock_anchor: Path) -> threading.Lock:
    key = lock_anchor.resolve()
    with _LEARNED_LOCKS_GUARD:
        lock = _LEARNED_PATH_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _LEARNED_PATH_LOCKS[key] = lock
        return lock


@contextmanager
def _locked_learned_store(
    lock_anchor: Path, *, create_dir: bool = True
) -> Generator[None, None, None]:
    """Serialize multi-thread and multi-process writes for a learned normalizer store."""
    path_lock = _get_learned_path_lock(lock_anchor)
    with path_lock:
        if fcntl is None or (not create_dir and not lock_anchor.parent.is_dir()):
            yield
            return
        if create_dir:
            lock_anchor.parent.mkdir(parents=True, exist_ok=True)
        lock_path = lock_anchor.with_name(f".{lock_anchor.stem}.lock")
        with lock_path.open("a+", encoding="utf-8") as lock_fh:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def _check_learned_file_limit(new_size: int, max_bytes: int, path: Path) -> None:
    if new_size > max_bytes:
        raise LearnedFileLimitError(
            f"Learned file {path.name!r} would exceed maximum size of {max_bytes} bytes."
        )


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_fh:
            tmp_path = Path(tmp_fh.name)
            tmp_fh.write(content)
            tmp_fh.flush()
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise


def _commit_entries_and_templates(
    entries_path: Path,
    entries_payload: str | None,
    templates_path: Path,
    templates_payload: str | None,
    previous_entries_text: str | None,
) -> None:
    """Replace entries then templates; restore entries if template write fails."""
    if entries_payload is not None:
        _atomic_write_text(entries_path, entries_payload)
    else:
        entries_path.unlink(missing_ok=True)
    try:
        if templates_payload is not None:
            _atomic_write_text(templates_path, templates_payload)
        elif templates_path.is_file():
            templates_path.unlink()
    except OSError as exc:
        if previous_entries_text is not None:
            try:
                _atomic_write_text(entries_path, previous_entries_text)
            except OSError as restore_exc:
                raise RuntimeError(
                    f"Failed to update {templates_path.name!r} and failed to restore "
                    f"{entries_path.name!r}."
                ) from restore_exc
        raise exc


def _file_sig(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


_BUILTIN_STOPWORDS: frozenset[str] = frozenset(
    {
        # English function words, prepositions, conjunctions, bare numbers, months, prose cues
        "a",
        "an",
        "the",
        "at",
        "to",
        "and",
        "or",
        "of",
        "in",
        "on",
        "for",
        "by",
        "from",
        "with",
        "over",
        "under",
        "through",
        "about",
        "after",
        "before",
        "every",
        "once",
        "twice",
        "not",
        "is",
        "are",
        "as",
        "be",
        "it",
        "its",
        "per",
        "no",
        "yes",
        "all",
        "any",
        "zero",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
        "eleven",
        "twelve",
        "thirteen",
        "fourteen",
        "fifteen",
        "sixteen",
        "seventeen",
        "eighteen",
        "nineteen",
        "twenty",
        "thirty",
        "forty",
        "fifty",
        "sixty",
        "seventy",
        "eighty",
        "ninety",
        "hundred",
        "thousand",
        "million",
        "billion",
        "first",
        "second",
        "third",
        "fourth",
        "fifth",
        "sixth",
        "seventh",
        "eighth",
        "ninth",
        "tenth",
        "eleventh",
        "twelfth",
        "january",
        "february",
        "march",
        "april",
        "may",
        "june",
        "july",
        "august",
        "september",
        "october",
        "november",
        "december",
        "dot",
        "dash",
        "slash",
        "colon",
        "comma",
        "period",
        "point",
        "plus",
        "minus",
        "times",
        "less",
        "more",
        "base",
        "am",
        "pm",
        "a.m.",
        "p.m.",
        # Italian / French / German / Spanish common function words & connectors
        "e",
        "o",
        "di",
        "da",
        "del",
        "al",
        "il",
        "la",
        "le",
        "lo",
        "un",
        "una",
        "uno",
        "con",
        "su",
        "tra",
        "fra",
        "et",
        "ou",
        "de",
        "du",
        "des",
        "au",
        "aux",
        "en",
        "dans",
        "sur",
        "par",
        "pour",
        "avec",
        "les",
        "une",
        "und",
        "oder",
        "der",
        "die",
        "das",
        "den",
        "dem",
        "ein",
        "eine",
        "mit",
        "von",
        "zu",
        "zum",
        "zur",
        "im",
        "bis",
        "auf",
        "für",
        "y",
        "el",
        "los",
        "las",
        "por",
        "para",
        "sin",
        "hasta",
        "entre",
        "sobre",
    }
)

_HAS_WORD_CHAR_RE = re.compile(r"[\w\u4e00-\u9fff]", re.UNICODE)
_HAS_ALNUM_CHAR_RE = re.compile(r"[A-Za-z0-9\u4e00-\u9fff]")
_PARTIAL_SLASH_RE = re.compile(r"^/|/$|^\d{1,2}/\d?$")


def is_safe_builtin_entry(raw: str, normalized: str, *, locale: str = "en-US") -> bool:
    """Return True if a ``source='builtin'`` corpus entry is safe for Stage-2 gap fallback.

    Rejects character-diff fragments, single-character keys, punctuation-only keys,
    bare stopwords/connectors, partial date/slash fragments, and contextless 1-word
    symbol/single-letter rewrites that can corrupt everyday prose.
    """
    r = raw.strip()
    n = normalized.strip()
    if not r or not n or r == n:
        return False

    # Must contain at least one word/CJK character
    if not _HAS_WORD_CHAR_RE.search(r):
        return False

    # Reject dangling punctuation/diff-boundary artifacts on raw
    if r[0] in "-_,.;:/()[]" or r[-1] in "-_,;:/":
        return False

    # Reject keys of 2 characters or fewer (ASCII or CJK) — far too ambiguous for gap fallback
    if len(r) <= 2:
        return False

    # Reject normalized values that are bare symbols/punctuation with no alphanumeric
    # or CJK content (e.g. "dollars and"->".", "下划线"->"_", "fino a"->"-", "值小于"->"<").
    if not _HAS_ALNUM_CHAR_RE.search(n):
        return False

    # Reject normalized values that are partial slash/date/time/decimal/range fragments
    # or dangling operators/open-parens (e.g. "16:", ":15", ".0", "-V", "lr=", "cos(", "J/(").
    if (
        _PARTIAL_SLASH_RE.search(n)
        or n.endswith(("=", "("))
        or n.startswith(("=", ":", ".", ","))
        or (n.startswith("-") and not n.startswith("--") and not (len(n) > 1 and n[1].isdigit()))
        or (n.endswith(":") and not re.search(r"[A-Za-z\u4e00-\u9fff]:$", n))
    ):
        return False

    tokens = r.split()
    if len(tokens) == 1:
        # Reject single-character normalized outputs for any 1-token key (including zh,
        # e.g. "特斯拉"->"T", "点三刻"->"5").
        if len(n) <= 1:
            return False
        if not locale.startswith("zh") or r.isascii():
            # Only full URLs/emails are safe as 1-token non-CJK built-in keys; single-word
            # domain acronyms/units are owned by Stage 1, while single-word diff fragments
            # (e.g. "nin"->"9.8", "ins"->"xt. 1", "half"->"4:30", "dos"->"BID") corrupt prose.
            if "://" not in r and "@" not in r:
                return False

    return True


_SLOT_TOKEN_RE = re.compile(r"\{[^}]+\}")


def is_safe_builtin_template(tmpl: CorpusTemplate) -> bool:
    """Return True if an induced built-in template has a non-stopword domain literal anchor."""
    stripped = _SLOT_TOKEN_RE.sub(" ", tmpl.raw_template)
    literal_tokens = [tok.strip(".,;:!?()[]\"'") for tok in stripped.split()]
    literal_tokens = [tok for tok in literal_tokens if tok and _HAS_WORD_CHAR_RE.search(tok)]
    if not literal_tokens:
        return False
    return any(tok.lower() not in _BUILTIN_STOPWORDS and len(tok) >= 2 for tok in literal_tokens)


_WORD_SPAN_RE = re.compile(r"\S+")
_NUMERIC_STR_RE = re.compile(r"-?\d+(?:\.\d+)?")
_SLOT_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
_VALID_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
_CONFINED_PATHS: dict[tuple[str, str, str, str, str], Path] = {}

_MAX_BRACKET_GROUPS = 8
_MAX_BRACKET_ALTERNATIVES = 32
_MAX_BRACKET_ALT_LEN = 100


class TeachValidationError(ValueError):
    """Raised when a taught phrase or template fails syntax or safety validation."""


@dataclass(frozen=True)
class _BracketGroup:
    start: int
    end: int
    alternatives: tuple[str, ...]
    optional: bool
    raw_text: str


def _parse_bracket_groups(text: str) -> list[_BracketGroup]:
    """Parse and validate literal ``[...]`` optional/alternation groups in ``text``."""
    groups: list[_BracketGroup] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "]":
            raise TeachValidationError(
                f"Unmatched ']' at position {i} in {text!r}. Wrap options in '[...]'."
            )
        if ch != "[":
            i += 1
            continue

        start = i
        j = i + 1
        while j < n and text[j] != "]":
            if text[j] == "[":
                raise TeachValidationError(
                    f"Nested brackets are not allowed in {text!r}. Use separate '[...]' groups."
                )
            j += 1
        if j >= n:
            raise TeachValidationError(f"Unclosed '[' at position {start} in {text!r}.")

        inner = text[start + 1 : j]
        trailing_q = j + 1 < n and text[j + 1] == "?"
        end = j + 2 if trailing_q else j + 1
        raw_group = text[start:end]

        inner_q = inner.endswith("?")
        if inner_q and trailing_q:
            raise TeachValidationError(
                f"Redundant optional marker in {raw_group!r} — use a single '?' either inside "
                "(e.g. '[s?]') or right after ']' (e.g. '[s]?'), not both."
            )
        optional = inner_q or trailing_q
        body = inner[:-1] if inner_q else inner

        if not body.strip():
            raise TeachValidationError(
                f"Empty bracket group {raw_group!r} is not allowed. "
                "Provide at least one literal option, e.g. '[s?]' or '[a|b]'."
            )

        raw_branches = body.split("|")
        branches: list[str] = []
        seen_lower: set[str] = set()
        for raw_branch in raw_branches:
            branch = raw_branch.strip()
            if not branch:
                raise TeachValidationError(
                    f"Empty alternative in {raw_group!r} — remove the empty '|' or use '?' "
                    "for an optional group (e.g. '[a|b?]')."
                )
            if branch.endswith("?"):
                raise TeachValidationError(
                    f"Mid-group '?' in {raw_group!r} — in an OR group, '?' makes the entire "
                    "group optional; place a single '?' at the end (e.g. '[a|b|c?]' or '[a|b|c]?')."
                )
            if len(branch) > _MAX_BRACKET_ALT_LEN:
                raise TeachValidationError(
                    f"Alternative {branch!r} in {raw_group!r} exceeds maximum length "
                    f"of {_MAX_BRACKET_ALT_LEN} characters."
                )
            key = branch.lower()
            if key in seen_lower:
                raise TeachValidationError(
                    f"Duplicate alternative {branch!r} in bracket group {raw_group!r}."
                )
            seen_lower.add(key)
            branches.append(branch)

        if len(branches) > _MAX_BRACKET_ALTERNATIVES:
            raise TeachValidationError(
                f"Bracket group {raw_group!r} has {len(branches)} alternatives "
                f"(maximum allowed: {_MAX_BRACKET_ALTERNATIVES})."
            )
        if not optional and len(branches) == 1:
            raise TeachValidationError(
                f"Single-item bracket group {raw_group!r} has no alternatives; "
                f"did you mean '[{branches[0]}?]' for an optional segment?"
            )

        groups.append(
            _BracketGroup(
                start=start,
                end=end,
                alternatives=tuple(branches),
                optional=optional,
                raw_text=raw_group,
            )
        )
        if len(groups) > _MAX_BRACKET_GROUPS:
            raise TeachValidationError(
                f"Phrase {text!r} contains more than {_MAX_BRACKET_GROUPS} bracket groups."
            )
        i = end
    return groups


def _validate_brace_slots(text: str, label: str) -> list[str]:
    """Validate balanced ``{slot}`` placeholders in ``text`` and return slot names."""
    slots: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "}":
            raise TeachValidationError(f"Unmatched '}}' at position {i} in {label} {text!r}.")
        if ch != "{":
            i += 1
            continue
        j = text.find("}", i + 1)
        if j == -1:
            raise TeachValidationError(f"Unclosed '{{' at position {i} in {label} {text!r}.")
        inner = text[i + 1 : j]
        if "{" in inner:
            raise TeachValidationError(f"Nested '{{' in {label} {text!r} is not allowed.")
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", inner):
            raise TeachValidationError(
                f"Invalid slot placeholder '{{{inner}}}' in {label} {text!r}: "
                "slot names must match ^[a-zA-Z_][a-zA-Z0-9_]*$."
            )
        slots.append(inner)
        i = j + 1
    return slots


def _expand_first_bracket_sample(text: str) -> str:
    """Replace each ``[...]`` group with its first alternative for self-validation."""
    groups = _parse_bracket_groups(text)
    if not groups:
        return text
    parts: list[str] = []
    cursor = 0
    for grp in groups:
        parts.append(text[cursor : grp.start])
        parts.append(grp.alternatives[0])
        cursor = grp.end
    parts.append(text[cursor:])
    return "".join(parts)


def validate_teach_phrase(raw: str, normalized: str, *, locale: str = "en-US") -> None:
    """Strictly validate a taught phrase or template before persisting or inducing."""
    clean_raw = raw.strip()
    clean_norm = normalized.strip()
    if not clean_raw or not clean_norm:
        raise TeachValidationError("Taught phrase and normalized output must not be empty.")

    groups = _parse_bracket_groups(clean_raw)
    raw_slots = _validate_brace_slots(clean_raw, "raw phrase")
    norm_slots = _validate_brace_slots(clean_norm, "normalized output")

    missing_slots = [s for s in norm_slots if s not in raw_slots]
    if missing_slots:
        missing = ", ".join(f"{{{s}}}" for s in dict.fromkeys(missing_slots))
        raise TeachValidationError(
            f"Normalized output references slot(s) {missing} not present in raw phrase {clean_raw!r}."
        )

    if not groups and not raw_slots and clean_raw == clean_norm:
        raise TeachValidationError(
            "Taught phrase and normalized output are identical; provide a different normalized form."
        )

    if groups or raw_slots:
        probe = CorpusTemplate(
            raw_template=clean_raw,
            normalized_template=clean_norm,
            slots=tuple(dict.fromkeys(raw_slots)),
            source="user",
        )
        compiled = _compile_template_regex(probe, is_cjk=locale.startswith("zh"))
        if (
            compiled is None
            or compiled.fullmatch("") is not None
            or compiled.fullmatch(" ") is not None
        ):
            raise TeachValidationError(
                f"Pattern {clean_raw!r} can match empty text; add a required word or slot anchor."
            )


def _confine_learned_path(base_dir: Path, locale: str, normalizer_name: str, suffix: str) -> Path:
    loc = normalize_locale(locale)
    if not _VALID_NAME_RE.fullmatch(normalizer_name):
        raise ValueError(
            f"Invalid normalizer name {normalizer_name!r}: must match ^[A-Za-z][A-Za-z0-9_]*$."
        )
    cwd = "" if base_dir.is_absolute() else os.getcwd()
    cache_key = (str(base_dir), cwd, loc, normalizer_name, suffix)
    cached = _CONFINED_PATHS.get(cache_key)
    if cached is not None:
        return cached
    locale_dir = (base_dir / loc).resolve()
    target = (locale_dir / f"{normalizer_name}{suffix}").resolve()
    if not target.is_relative_to(locale_dir):
        raise ValueError("Refusing path outside target directory.")
    _CONFINED_PATHS[cache_key] = target
    return target


def _render_template_safe(template: str, values: dict[str, str]) -> str:
    return _SLOT_PLACEHOLDER_RE.sub(
        lambda m: values.get(m.group(1), m.group(0)),
        template,
    )


class LearnedSpan(BaseSpan):
    """Structured span resolved from corpus phrase memory or induced templates."""

    kind: Literal["learned"] = "learned"
    normalized: str = Field(min_length=1)
    source: Literal["corpus_memory", "template"] = "corpus_memory"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    template_id: str | None = None

    def format(self) -> str:
        """Render the learned normalized replacement."""
        return self.normalized


class CorpusEntry(BaseModel):
    """Single ``raw -> normalized`` phrase entry in corpus memory."""

    model_config = ConfigDict(frozen=True)

    raw: str = Field(min_length=1)
    normalized: str = Field(min_length=1)
    source: Literal["builtin", "user"] = "user"


class CorpusTemplate(BaseModel):
    """Generalized slot template induced from corpus entries or taught explicitly."""

    model_config = ConfigDict(frozen=True)

    raw_template: str = Field(min_length=1)
    normalized_template: str = Field(min_length=1)
    slots: tuple[str, ...] = ()
    source: Literal["induced", "user"] = "induced"

    @property
    def has_numeric_slots(self) -> bool:
        return any(s == "num" or s.startswith("num_") for s in self.slots)


def _read_jsonl_entries(
    path: Path, default_source: Literal["builtin", "user"]
) -> list[CorpusEntry]:
    try:
        if not path.is_file():
            return []
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    entries: list[CorpusEntry] = []
    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            data: dict[str, Any] = json.loads(stripped)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.warning("Skipping malformed JSONL line %s:%d (%s)", path, line_no, exc)
            continue
        if not isinstance(data, dict):
            continue
        raw = str(data.get("raw") or data.get("input") or "").strip()
        norm = str(data.get("normalized") or data.get("expected") or "").strip()
        if not raw or not norm or raw == norm:
            continue
        src: Literal["builtin", "user"] = (
            "builtin" if data.get("source") == "builtin" else default_source
        )
        entries.append(CorpusEntry(raw=raw, normalized=norm, source=src))
    return entries


def _read_jsonl_templates(path: Path) -> list[CorpusTemplate]:
    try:
        if not path.is_file():
            return []
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    templates: list[CorpusTemplate] = []
    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            data: dict[str, Any] = json.loads(stripped)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.warning("Skipping malformed template JSONL line %s:%d (%s)", path, line_no, exc)
            continue
        if not isinstance(data, dict):
            continue
        raw_t = str(data.get("raw_template") or "").strip()
        norm_t = str(data.get("normalized_template") or "").strip()
        if not raw_t or not norm_t:
            continue
        slots = tuple(str(s) for s in data.get("slots", _SLOT_PLACEHOLDER_RE.findall(raw_t)))
        src: Literal["induced", "user"] = "user" if data.get("source") == "user" else "induced"
        templates.append(
            CorpusTemplate(
                raw_template=raw_t,
                normalized_template=norm_t,
                slots=slots,
                source=src,
            )
        )
    return templates


def _read_corpus_file(path: Path) -> list[CorpusEntry]:
    if not path.is_file():
        return []
    if path.suffix.lower() == ".jsonl":
        return _read_jsonl_entries(path, "user")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        return []
    entries: list[CorpusEntry] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        raw = str(item.get("raw") or item.get("input") or "").strip()
        norm = str(item.get("normalized") or item.get("expected") or "").strip()
        if raw and norm and raw != norm:
            entries.append(CorpusEntry(raw=raw, normalized=norm, source="user"))
    return entries


def _template_from_explicit_pair(
    raw: str, normalized: str, *, source: Literal["induced", "user"] = "user"
) -> CorpusTemplate | None:
    raw_slots = _SLOT_PLACEHOLDER_RE.findall(raw)
    norm_slots = _SLOT_PLACEHOLDER_RE.findall(normalized)
    if not raw_slots or not set(raw_slots).issuperset(norm_slots):
        return None
    stripped_anchor = _SLOT_PLACEHOLDER_RE.sub("", raw).strip()
    if not stripped_anchor:
        return None
    return CorpusTemplate(
        raw_template=raw,
        normalized_template=normalized,
        slots=tuple(dict.fromkeys(raw_slots)),
        source=source,
    )


def _find_numeric_replacements(
    raw: str, math_fn: Callable[[str], str] | None
) -> list[tuple[int, int, str]]:
    """Locate ``(start, end, normalized_number)`` spans inside ``raw``."""
    found: list[tuple[int, int, str]] = []
    if math_fn is not None:
        math_out = math_fn(raw)
        if math_out != raw:
            matcher = SequenceMatcher(None, raw, math_out, autojunk=False)
            for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                if tag != "replace":
                    continue
                candidate = math_out[j1:j2].strip()
                if _NUMERIC_STR_RE.fullmatch(candidate):
                    found.append((i1, i2, candidate))
    if not found:
        for m in re.finditer(r"(?<!\w)-?\d+(?:\.\d+)?(?!\w)", raw):
            found.append((m.start(), m.end(), m.group(0)))
    return found


def _induce_numeric_template(
    entry: CorpusEntry, math_fn: Callable[[str], str] | None
) -> CorpusTemplate | None:
    """Induce a ``{num_k}`` template from a single entry when numbers map 1-to-1."""
    num_spans = _find_numeric_replacements(entry.raw, math_fn)
    if not num_spans:
        return None

    raw_parts: list[str] = []
    norm_template = entry.normalized
    slots: list[str] = []
    cursor = 0
    for idx, (start, end, num_val) in enumerate(num_spans):
        num_pat = re.compile(rf"(?<!\d){re.escape(num_val)}(?!\d)")
        if len(num_pat.findall(norm_template)) != 1:
            return None
        slot = f"num_{idx}"
        raw_parts.append(entry.raw[cursor:start])
        raw_parts.append(f"{{{slot}}}")
        norm_template = num_pat.sub(f"{{{slot}}}", norm_template, count=1)
        slots.append(slot)
        cursor = end
    raw_parts.append(entry.raw[cursor:])
    raw_template = "".join(raw_parts).strip()
    if not _SLOT_PLACEHOLDER_RE.sub("", raw_template).strip():
        return None
    return CorpusTemplate(
        raw_template=raw_template,
        normalized_template=norm_template,
        slots=tuple(slots),
        source="induced",
    )


def _escape_literal_chunk(chunk: str) -> str:
    return re.sub(r"\\ +", r"\\s+", re.escape(chunk))


def _compile_template_regex(template: CorpusTemplate, *, is_cjk: bool) -> re.Pattern[str] | None:
    raw = template.raw_template
    try:
        bracket_groups = _parse_bracket_groups(raw)
    except TeachValidationError:
        return None

    # Build an ordered list of special tokens: ("slot", start, end, slot_name) | ("bracket", start, end, grp)
    tokens: list[tuple[str, int, int, Any]] = []
    for grp in bracket_groups:
        tokens.append(("bracket", grp.start, grp.end, grp))
    for m in _SLOT_PLACEHOLDER_RE.finditer(raw):
        # Ignore any braces inside a bracket group (escaped literally)
        if any(grp.start <= m.start() < grp.end for grp in bracket_groups):
            continue
        tokens.append(("slot", m.start(), m.end(), m.group(1)))
    tokens.sort(key=lambda item: item[1])

    parts: list[str] = []
    pos = 0
    seen: set[str] = set()
    for idx, (kind, start, end, payload) in enumerate(tokens):
        if kind == "bracket":
            b_grp: _BracketGroup = payload
            sorted_alts = sorted(b_grp.alternatives, key=len, reverse=True)
            alt_expr = "|".join(_escape_literal_chunk(alt) for alt in sorted_alts)
            has_space_before = start > pos and raw[start - 1].isspace()
            has_space_after = end < len(raw) and raw[end].isspace()

            if has_space_before and has_space_after:
                # Separator position between two tokens: collapse surrounding spaces cleanly
                lit = raw[pos:start].rstrip()
                if lit:
                    parts.append(_escape_literal_chunk(lit))
                if b_grp.optional:
                    parts.append(rf"(?:\s*(?:{alt_expr})\s*|\s+)")
                else:
                    parts.append(rf"\s*(?:{alt_expr})\s*")
                # Consume trailing whitespace after the separator group
                next_pos = end
                while next_pos < len(raw) and raw[next_pos].isspace():
                    next_pos += 1
                pos = next_pos
            else:
                lit = raw[pos:start]
                if lit:
                    parts.append(_escape_literal_chunk(lit))
                parts.append(rf"(?:{alt_expr})?" if b_grp.optional else rf"(?:{alt_expr})")
                pos = end
        else:
            lit = raw[pos:start]
            if lit:
                parts.append(_escape_literal_chunk(lit))
            slot: str = payload
            if slot in seen:
                parts.append(f"(?P={slot})")
            else:
                seen.add(slot)
                if slot == "num" or slot.startswith("num_"):
                    parts.append(f"(?P<{slot}>-?\\d+(?:\\.\\d+)?)")
                else:
                    parts.append(f"(?P<{slot}>\\S+?)")
            pos = end
        _ = idx

    tail = raw[pos:]
    if tail:
        parts.append(_escape_literal_chunk(tail))
    body = "".join(parts)
    if not body:
        return None
    if is_cjk:
        return re.compile(body)
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


def _map_transformed_span(
    orig: str, transformed: str, t_start: int, t_end: int
) -> tuple[int, int] | None:
    """Map ``[t_start, t_end)`` in ``transformed`` back to ``orig``."""
    opcodes = SequenceMatcher(None, orig, transformed, autojunk=False).get_opcodes()
    o_start: int | None = None
    o_end: int | None = None
    for tag, i1, i2, j1, j2 in opcodes:
        if j2 < t_start or j1 > t_end:
            continue
        if o_start is None and j1 <= t_start <= j2:
            if tag == "equal":
                o_start = i1 + (t_start - j1)
            elif t_start == j1:
                o_start = i1
            elif t_start == j2:
                o_start = i2
            else:
                return None
        if j1 <= t_end <= j2:
            if tag == "equal":
                o_end = i1 + (t_end - j1)
            elif t_end == j2:
                o_end = i2
            elif t_end == j1:
                o_end = i1
            else:
                return None
    if o_start is None or o_end is None or o_end <= o_start:
        return None
    return (o_start, o_end)


def _merge_optional_template_variants(
    candidates: dict[tuple[str, str], tuple[CorpusTemplate, list[CorpusEntry]]],
) -> None:
    """Merge induced templates differing only by an optional suffix or interior separator."""
    by_norm_slots: dict[tuple[str, tuple[str, ...]], list[tuple[str, str]]] = {}
    for key, (tmpl, _) in list(candidates.items()):
        if "[" in tmpl.raw_template or "]" in tmpl.raw_template:
            continue
        by_norm_slots.setdefault((tmpl.normalized_template, tmpl.slots), []).append(key)

    for (norm_t, slots), keys in by_norm_slots.items():
        if len(keys) < 2:
            continue
        merged_keys: set[tuple[str, str]] = set()
        for i in range(len(keys)):
            k1 = keys[i]
            if k1 in merged_keys or k1 not in candidates:
                continue
            t1, s1 = candidates[k1]
            toks1 = t1.raw_template.split()
            for j in range(i + 1, len(keys)):
                k2 = keys[j]
                if k2 in merged_keys or k2 not in candidates:
                    continue
                t2, s2 = candidates[k2]
                toks2 = t2.raw_template.split()
                merged_raw: str | None = None

                # Case A: Optional suffix on one literal token (e.g. head / heads -> head[s?])
                if len(toks1) == len(toks2):
                    diffs = [
                        idx for idx in range(len(toks1)) if toks1[idx].lower() != toks2[idx].lower()
                    ]
                    if len(diffs) == 1:
                        idx = diffs[0]
                        a, b = toks1[idx], toks2[idx]
                        if not _SLOT_PLACEHOLDER_RE.search(a) and not _SLOT_PLACEHOLDER_RE.search(
                            b
                        ):
                            short_tok, long_tok = (a, b) if len(a) < len(b) else (b, a)
                            suffix = long_tok[len(short_tok) :]
                            if (
                                len(short_tok) >= 2
                                and 1 <= len(suffix) <= 4
                                and suffix.isalpha()
                                and long_tok.lower().startswith(short_tok.lower())
                            ):
                                out_toks = list(toks1)
                                out_toks[idx] = f"{short_tok}[{suffix}?]"
                                merged_raw = " ".join(out_toks)

                # Case B: Optional interior separator token (e.g. eng {num_0} / eng dash {num_0})
                elif abs(len(toks1) - len(toks2)) == 1:
                    short_t, long_t = (toks1, toks2) if len(toks1) < len(toks2) else (toks2, toks1)
                    if len(short_t) >= 2:
                        for ins_idx in range(1, len(long_t) - 1):
                            sep_tok = long_t[ins_idx]
                            if _SLOT_PLACEHOLDER_RE.search(sep_tok):
                                continue
                            without = long_t[:ins_idx] + long_t[ins_idx + 1 :]
                            if [x.lower() for x in without] == [x.lower() for x in short_t]:
                                out_toks = list(long_t)
                                out_toks[ins_idx] = f"[{sep_tok}?]"
                                merged_raw = " ".join(out_toks)
                                break

                if merged_raw is not None:
                    merged_tmpl = CorpusTemplate(
                        raw_template=merged_raw,
                        normalized_template=norm_t,
                        slots=slots,
                        source="induced",
                    )
                    m_key = (merged_raw.lower(), norm_t)
                    combined_support = [*s1, *s2]
                    candidates.pop(k1, None)
                    candidates.pop(k2, None)
                    candidates[m_key] = (merged_tmpl, combined_support)
                    merged_keys.add(k1)
                    merged_keys.add(k2)
                    break


class CorpusMemory:
    """Two-stage gap-only corpus phrase & template memory for Stage 2 fallback."""

    def __init__(
        self,
        entries: Iterable[CorpusEntry],
        *,
        is_cjk: bool = False,
        fuzzy_threshold: float | None = None,
        locale: str = "en-US",
        templates: Iterable[CorpusTemplate] = (),
        auto_induce_numeric: bool = True,
    ) -> None:
        self.is_cjk = is_cjk
        self.locale = locale
        self.fuzzy_threshold = (
            fuzzy_threshold
            if fuzzy_threshold is not None
            else get_settings().fallback_fuzzy_threshold
        )

        merged: dict[str, CorpusEntry] = {}
        explicit_templates: list[CorpusTemplate] = list(templates)
        bracket_entries: list[CorpusEntry] = []
        for entry in entries:
            explicit = _template_from_explicit_pair(
                entry.raw,
                entry.normalized,
                source="user" if entry.source == "user" else "induced",
            )
            if explicit is not None:
                explicit_templates.append(explicit)
            elif "[" in entry.raw and "]" in entry.raw:
                try:
                    if _parse_bracket_groups(entry.raw):
                        explicit_templates.append(
                            CorpusTemplate(
                                raw_template=entry.raw,
                                normalized_template=entry.normalized,
                                slots=(),
                                source="user" if entry.source == "user" else "induced",
                            )
                        )
                        bracket_entries.append(entry)
                        continue
                except TeachValidationError:
                    pass
                merged[entry.raw.lower()] = entry
            else:
                merged[entry.raw.lower()] = entry
        self._entries = merged

        self._exact_re: re.Pattern[str] | None = None
        if self._entries:
            alt = "|".join(re.escape(k) for k in sorted(self._entries, key=len, reverse=True))
            if is_cjk:
                self._exact_re = re.compile(rf"(?:{alt})")
            else:
                self._exact_re = re.compile(rf"(?<!\w)(?:{alt})(?!\w)", re.IGNORECASE)

        self._fuzzy_by_wc: dict[int, list[CorpusEntry]] = {}
        for entry in self._entries.values():
            if len(entry.raw) < 6:
                continue
            wc = 1 if is_cjk else len(entry.raw.split())
            self._fuzzy_by_wc.setdefault(wc, []).append(entry)

        self._math_fn = get_locale_math_fn(locale)
        dedup_templates: dict[tuple[str, str], CorpusTemplate] = {}
        for tmpl in explicit_templates:
            dedup_templates[(tmpl.raw_template.lower(), tmpl.normalized_template)] = tmpl
        if auto_induce_numeric:
            for entry in (*self._entries.values(), *bracket_entries):
                if entry.source == "user":
                    induced = _induce_numeric_template(entry, self._math_fn)
                    if induced is not None:
                        dedup_templates.setdefault(
                            (induced.raw_template.lower(), induced.normalized_template), induced
                        )

        self._compiled_templates: list[tuple[CorpusTemplate, re.Pattern[str]]] = []
        for tmpl in sorted(
            dedup_templates.values(),
            key=lambda t: (t.has_numeric_slots, len(t.raw_template)),
            reverse=True,
        ):
            pattern = _compile_template_regex(tmpl, is_cjk=is_cjk)
            if pattern is not None:
                self._compiled_templates.append((tmpl, pattern))

    @classmethod
    def clear_cache(cls) -> None:
        """Drop all cached ``CorpusMemory`` references without mutating returned instances."""
        with _CORPUS_MEMORY_LOCK:
            _CORPUS_MEMORY_CACHE.clear()

    @classmethod
    def for_normalizer(
        cls,
        locale: str,
        normalizer_name: str,
        *,
        corpus_path: Path | None = None,
        extra_entries: Iterable[tuple[str, str]] = (),
        fuzzy_threshold: float | None = None,
    ) -> CorpusMemory:
        """Load built-in, module-declared, and user-learned corpus entries & templates (cached).

        Callers must treat the returned ``CorpusMemory`` instance as read-only.
        """
        settings = get_settings()
        resolved_fuzzy = (
            fuzzy_threshold if fuzzy_threshold is not None else settings.fallback_fuzzy_threshold
        )
        extra_entries_tuple = tuple(extra_entries)
        resolved_corpus_path = corpus_path.resolve() if corpus_path is not None else None

        canonical_locale = normalize_locale(locale)
        builtin_entries_path = _confine_learned_path(
            _BUILTIN_CORPUS_ROOT, canonical_locale, normalizer_name, ".jsonl"
        )
        builtin_templates_path = _confine_learned_path(
            _BUILTIN_CORPUS_ROOT, canonical_locale, normalizer_name, ".templates.jsonl"
        )
        for loc in locale_parent_chain(canonical_locale):
            custom_dir = locale_corpus_dir(loc)
            if custom_dir is not None and custom_dir.is_dir():
                cand_entries = (custom_dir / f"{normalizer_name}.jsonl").resolve()
                cand_tmpls = (custom_dir / f"{normalizer_name}.templates.jsonl").resolve()
                if cand_entries.is_file() or cand_tmpls.is_file():
                    builtin_entries_path = cand_entries
                    builtin_templates_path = cand_tmpls
                    break
            if (_BUILTIN_CORPUS_ROOT / loc).is_dir():
                builtin_entries_path = _confine_learned_path(
                    _BUILTIN_CORPUS_ROOT, loc, normalizer_name, ".jsonl"
                )
                builtin_templates_path = _confine_learned_path(
                    _BUILTIN_CORPUS_ROOT, loc, normalizer_name, ".templates.jsonl"
                )
                break

        learned_entries_path = _confine_learned_path(
            settings.learned_dir, canonical_locale, normalizer_name, ".jsonl"
        )
        learned_templates_path = _confine_learned_path(
            settings.learned_dir, canonical_locale, normalizer_name, ".templates.jsonl"
        )

        cache_key = (
            canonical_locale,
            normalizer_name,
            resolved_fuzzy,
            str(resolved_corpus_path) if resolved_corpus_path is not None else None,
            extra_entries_tuple,
            str(settings.learned_dir),
            (
                _file_sig(builtin_entries_path),
                _file_sig(builtin_templates_path),
                _file_sig(learned_entries_path),
                _file_sig(learned_templates_path),
                _file_sig(resolved_corpus_path) if resolved_corpus_path is not None else None,
            ),
        )
        with _CORPUS_MEMORY_LOCK:
            cached = _CORPUS_MEMORY_CACHE.get(cache_key)
            if cached is not None:
                _CORPUS_MEMORY_CACHE.move_to_end(cache_key)
                return cached

        entries: list[CorpusEntry] = []
        entries.extend(
            entry
            for entry in _read_jsonl_entries(builtin_entries_path, "builtin")
            if is_safe_builtin_entry(entry.raw, entry.normalized, locale=locale)
        )
        if resolved_corpus_path is not None:
            entries.extend(_read_corpus_file(resolved_corpus_path))
        for raw, norm in extra_entries_tuple:
            if raw and norm and raw != norm:
                entries.append(CorpusEntry(raw=raw, normalized=norm, source="user"))
        entries.extend(_read_jsonl_entries(learned_entries_path, "user"))
        templates = [
            t for t in _read_jsonl_templates(builtin_templates_path) if is_safe_builtin_template(t)
        ]
        templates.extend(_read_jsonl_templates(learned_templates_path))
        memory = cls(
            entries,
            is_cjk=locale.startswith("zh"),
            fuzzy_threshold=resolved_fuzzy,
            locale=locale,
            templates=templates,
        )
        with _CORPUS_MEMORY_LOCK:
            _CORPUS_MEMORY_CACHE[cache_key] = memory
            _CORPUS_MEMORY_CACHE.move_to_end(cache_key)
            while len(_CORPUS_MEMORY_CACHE) > _CORPUS_MEMORY_CACHE_MAX:
                _CORPUS_MEMORY_CACHE.popitem(last=False)
        return memory

    @classmethod
    def for_normalizer_user_only(
        cls,
        locale: str,
        normalizer_name: str,
        *,
        extra_entries: Iterable[tuple[str, str]] = (),
        fuzzy_threshold: float | None = None,
    ) -> CorpusMemory:
        """Load only user-learned entries, module-declared extra entries, and user templates."""
        settings = get_settings()
        learned_entries_path = _confine_learned_path(
            settings.learned_dir, locale, normalizer_name, ".jsonl"
        )
        learned_templates_path = _confine_learned_path(
            settings.learned_dir, locale, normalizer_name, ".templates.jsonl"
        )
        entries: list[CorpusEntry] = []
        for raw, norm in extra_entries:
            if raw and norm and raw != norm:
                entries.append(CorpusEntry(raw=raw, normalized=norm, source="user"))
        entries.extend(_read_jsonl_entries(learned_entries_path, "user"))
        templates = _read_jsonl_templates(learned_templates_path)
        return cls(
            entries,
            is_cjk=locale.startswith("zh"),
            fuzzy_threshold=fuzzy_threshold,
            locale=locale,
            templates=templates,
        )

    @property
    def is_empty(self) -> bool:
        """Return True when this memory holds no entries and no compiled templates."""
        return not self._entries and not self._compiled_templates

    @staticmethod
    def teach(
        raw: str,
        normalized: str,
        *,
        locale: str,
        normalizer_name: str,
        learned_dir: Path | None = None,
    ) -> Path:
        """Persist a new phrase or explicit ``{slot}`` template to the learned store."""
        settings = get_settings()
        target_dir = learned_dir if learned_dir is not None else settings.learned_dir
        max_bytes = settings.max_learned_file_bytes
        clean_raw = raw.strip()
        clean_norm = normalized.strip()
        validate_teach_phrase(clean_raw, clean_norm, locale=locale)
        lock_anchor = _confine_learned_path(target_dir, locale, normalizer_name, ".jsonl")
        tmpl = _template_from_explicit_pair(clean_raw, clean_norm, source="user")
        if tmpl is not None:
            out_path = _confine_learned_path(
                target_dir, locale, normalizer_name, ".templates.jsonl"
            )
            line = tmpl.model_dump_json() + "\n"
        else:
            out_path = lock_anchor
            entry = CorpusEntry(raw=clean_raw, normalized=clean_norm, source="user")
            line = entry.model_dump_json() + "\n"

        with _locked_learned_store(lock_anchor):
            out_path.parent.mkdir(parents=True, exist_ok=True)
            existing_text = out_path.read_text(encoding="utf-8") if out_path.is_file() else ""
            if existing_text and not existing_text.endswith("\n"):
                existing_text += "\n"
            new_content = existing_text + line
            _check_learned_file_limit(len(new_content.encode("utf-8")), max_bytes, out_path)
            _atomic_write_text(out_path, new_content)
        CorpusMemory.clear_cache()
        return out_path

    @classmethod
    def forget(
        cls,
        raw: str,
        *,
        locale: str,
        normalizer_name: str,
        learned_dir: Path | None = None,
    ) -> tuple[int, Path]:
        """Delete matching user-learned entries (case-insensitive) and rewrite user templates."""
        settings = get_settings()
        target_dir = learned_dir if learned_dir is not None else settings.learned_dir
        max_bytes = settings.max_learned_file_bytes
        clean_raw = raw.strip()
        if not clean_raw:
            raise ValueError("Raw phrase must not be empty.")
        entries_path = _confine_learned_path(target_dir, locale, normalizer_name, ".jsonl")
        templates_path = _confine_learned_path(
            target_dir, locale, normalizer_name, ".templates.jsonl"
        )

        with _locked_learned_store(entries_path, create_dir=False):
            if not entries_path.is_file():
                raise KeyError(
                    f"Learned entry {clean_raw!r} not found for [{locale}:{normalizer_name}]."
                )

            previous_entries_text = entries_path.read_text(encoding="utf-8")
            existing = _read_jsonl_entries(entries_path, "user")
            target_lower = clean_raw.lower()
            kept = [entry for entry in existing if entry.raw.strip().lower() != target_lower]
            removed_count = len(existing) - len(kept)
            if removed_count == 0:
                raise KeyError(
                    f"Learned entry {clean_raw!r} not found for [{locale}:{normalizer_name}]."
                )

            cls._reinduce_and_commit(
                kept,
                locale=locale,
                entries_path=entries_path,
                templates_path=templates_path,
                previous_entries_text=previous_entries_text,
                max_bytes=max_bytes,
            )
        cls.clear_cache()
        return removed_count, entries_path

    @classmethod
    def _reinduce_and_commit(
        cls,
        entries: list[CorpusEntry],
        *,
        locale: str,
        entries_path: Path,
        templates_path: Path,
        previous_entries_text: str,
        max_bytes: int,
    ) -> list[CorpusTemplate]:
        entries_payload = (
            "\n".join(entry.model_dump_json() for entry in entries) + "\n" if entries else None
        )
        templates = cls.induce_from_entries(entries, locale=locale)
        templates_payload = (
            "\n".join(tmpl.model_dump_json() for tmpl in templates) + "\n" if templates else None
        )
        if entries_payload is not None:
            _check_learned_file_limit(len(entries_payload.encode("utf-8")), max_bytes, entries_path)
        if templates_payload is not None:
            _check_learned_file_limit(
                len(templates_payload.encode("utf-8")), max_bytes, templates_path
            )
        _commit_entries_and_templates(
            entries_path,
            entries_payload,
            templates_path,
            templates_payload,
            previous_entries_text,
        )
        return templates

    @classmethod
    def update(
        cls,
        old_raw: str,
        new_raw: str,
        new_normalized: str,
        *,
        locale: str,
        normalizer_name: str,
        learned_dir: Path | None = None,
    ) -> tuple[int, int, Path]:
        """Update matching user-learned entry in place and re-induce user templates."""
        settings = get_settings()
        target_dir = learned_dir if learned_dir is not None else settings.learned_dir
        max_bytes = settings.max_learned_file_bytes
        clean_old = old_raw.strip()
        clean_new_raw = new_raw.strip()
        clean_new_norm = new_normalized.strip()
        if not clean_old or not clean_new_raw or not clean_new_norm:
            raise ValueError(
                "Old raw phrase, new raw phrase, and normalized output must not be empty."
            )
        validate_teach_phrase(clean_new_raw, clean_new_norm, locale=locale)
        entries_path = _confine_learned_path(target_dir, locale, normalizer_name, ".jsonl")
        templates_path = _confine_learned_path(
            target_dir, locale, normalizer_name, ".templates.jsonl"
        )

        with _locked_learned_store(entries_path, create_dir=False):
            if not entries_path.is_file():
                raise KeyError(
                    f"Learned entry {clean_old!r} not found for [{locale}:{normalizer_name}]."
                )

            previous_entries_text = entries_path.read_text(encoding="utf-8")
            existing = _read_jsonl_entries(entries_path, "user")
            old_lower = clean_old.lower()
            new_lower = clean_new_raw.lower()
            updated_entries: list[CorpusEntry] = []
            matched = 0
            inserted = False
            for entry in existing:
                key = entry.raw.strip().lower()
                if key == old_lower:
                    matched += 1
                    if not inserted:
                        updated_entries.append(
                            CorpusEntry(raw=clean_new_raw, normalized=clean_new_norm, source="user")
                        )
                        inserted = True
                elif key == new_lower:
                    continue
                else:
                    updated_entries.append(entry)

            if matched == 0:
                raise KeyError(
                    f"Learned entry {clean_old!r} not found for [{locale}:{normalizer_name}]."
                )

            templates = cls._reinduce_and_commit(
                updated_entries,
                locale=locale,
                entries_path=entries_path,
                templates_path=templates_path,
                previous_entries_text=previous_entries_text,
                max_bytes=max_bytes,
            )
        cls.clear_cache()
        return matched, len(templates), entries_path

    @classmethod
    def induce_from_entries(
        cls,
        entries: Iterable[CorpusEntry],
        *,
        locale: str = "en-US",
        negative_guards: Iterable[tuple[str, str]] = (),
    ) -> list[CorpusTemplate]:
        """Induce single-entry numeric and multi-pair structural templates with guard validation."""
        entry_list = list(entries)
        math_fn = get_locale_math_fn(locale)
        candidates: dict[tuple[str, str], tuple[CorpusTemplate, list[CorpusEntry]]] = {}

        for entry in entry_list:
            num_tmpl = _induce_numeric_template(entry, math_fn)
            if num_tmpl is not None:
                key = (num_tmpl.raw_template.lower(), num_tmpl.normalized_template)
                candidates.setdefault(key, (num_tmpl, []))[1].append(entry)

        by_len: dict[int, list[CorpusEntry]] = {}
        for entry in entry_list:
            toks = entry.raw.split()
            if len(toks) >= 2:
                by_len.setdefault(len(toks), []).append(entry)

        for tok_len, group in by_len.items():
            if len(group) < 2:
                continue
            for i in range(len(group)):
                t1 = group[i].raw.split()
                for j in range(i + 1, len(group)):
                    t2 = group[j].raw.split()
                    same_positions = [k for k in range(tok_len) if t1[k].lower() == t2[k].lower()]
                    diff_positions = [k for k in range(tok_len) if t1[k].lower() != t2[k].lower()]
                    if not same_positions or not diff_positions:
                        continue
                    raw_tokens: list[str] = []
                    slot_names: list[str] = []
                    norm1 = group[i].normalized
                    norm2 = group[j].normalized
                    ok = True
                    slot_idx = 0
                    for k in range(tok_len):
                        if k in same_positions:
                            raw_tokens.append(t1[k])
                            continue
                        v1, v2 = t1[k], t2[k]
                        if norm1.count(v1) != 1 or norm2.count(v2) != 1:
                            ok = False
                            break
                        slot = f"slot_{slot_idx}"
                        slot_idx += 1
                        slot_names.append(slot)
                        raw_tokens.append(f"{{{slot}}}")
                        norm1 = norm1.replace(v1, f"{{{slot}}}", 1)
                        norm2 = norm2.replace(v2, f"{{{slot}}}", 1)
                    if not ok or norm1 != norm2 or not slot_names:
                        continue
                    tmpl = CorpusTemplate(
                        raw_template=" ".join(raw_tokens),
                        normalized_template=norm1,
                        slots=tuple(slot_names),
                        source="induced",
                    )
                    key = (tmpl.raw_template.lower(), tmpl.normalized_template)
                    bucket = candidates.setdefault(key, (tmpl, []))[1]
                    bucket.extend((group[i], group[j]))

        # Auto-merge induced templates sharing (normalized_template, slots) that differ
        # only by an optional suffix (head / heads -> head[s?]) or optional separator
        # (eng {num_0} / eng dash {num_0} -> eng [dash?] {num_0}).
        _merge_optional_template_variants(candidates)

        guards = list(negative_guards)
        validated: list[CorpusTemplate] = []
        for tmpl, supporting in candidates.values():
            if all(s.source == "builtin" for s in supporting) and not is_safe_builtin_template(
                tmpl
            ):
                continue
            mem = cls(
                (),
                is_cjk=locale.startswith("zh"),
                locale=locale,
                templates=[tmpl],
                auto_induce_numeric=False,
            )
            if not all(
                mem.apply_with_fallback(_expand_first_bracket_sample(s.raw), lambda x: x)
                == s.normalized
                for s in supporting
            ):
                continue
            if any(
                mem.apply_with_fallback(g_raw, lambda x: x) != g_expected
                for g_raw, g_expected in guards
            ):
                continue
            validated.append(tmpl)
        return validated

    @classmethod
    def induce_for_normalizer(
        cls,
        locale: str,
        normalizer_name: str,
        *,
        negative_guards: Iterable[tuple[str, str]] = (),
        learned_dir: Path | None = None,
    ) -> tuple[list[CorpusTemplate], Path]:
        """Induce validated templates from user-learned entries and persist them."""
        settings = get_settings()
        target_dir = learned_dir if learned_dir is not None else settings.learned_dir
        max_bytes = settings.max_learned_file_bytes
        lock_anchor = _confine_learned_path(target_dir, locale, normalizer_name, ".jsonl")
        out_path = _confine_learned_path(target_dir, locale, normalizer_name, ".templates.jsonl")
        with _locked_learned_store(lock_anchor, create_dir=False):
            entries = _read_jsonl_entries(lock_anchor, "user")
            templates = cls.induce_from_entries(
                entries, locale=locale, negative_guards=negative_guards
            )
            if templates:
                payload = "\n".join(tmpl.model_dump_json() for tmpl in templates) + "\n"
                _check_learned_file_limit(len(payload.encode("utf-8")), max_bytes, out_path)
                _atomic_write_text(out_path, payload)
            elif out_path.is_file():
                out_path.unlink()
        cls.clear_cache()
        return templates, out_path

    def extract_spans(
        self, text: str, *, allow_ranges: list[tuple[int, int]] | None = None
    ) -> list[LearnedSpan]:
        """Extract exact, template-induced, and bounded-fuzzy ``LearnedSpan``s."""
        if (not self._entries and not self._compiled_templates) or not text:
            return []

        ranges = allow_ranges if allow_ranges is not None else [(0, len(text))]
        accepted: list[LearnedSpan] = []
        occupied: list[tuple[int, int]] = []

        for r_start, r_end in ranges:
            segment = text[r_start:r_end]
            if not segment.strip():
                continue

            # Collect exact and template candidates: exact & numeric-slot templates
            # take priority over generic {slot_k} templates; within each tier,
            # longest span wins (ties broken by exact before template, then start).
            candidates: list[tuple[int, int, int, int, LearnedSpan]] = []
            if self._exact_re is not None:
                for m in self._exact_re.finditer(segment):
                    g_start, g_end = r_start + m.start(), r_start + m.end()
                    entry = self._entries[m.group(0).lower()]
                    candidates.append(
                        (
                            0,
                            -(g_end - g_start),
                            0,
                            g_start,
                            LearnedSpan(
                                start=g_start,
                                end=g_end,
                                normalized=entry.normalized,
                                source="corpus_memory",
                                confidence=1.0,
                            ),
                        )
                    )

            if self._compiled_templates:
                math_seg = self._math_fn(segment) if self._math_fn is not None else segment
                for tmpl, pattern in self._compiled_templates:
                    search_target = math_seg if tmpl.has_numeric_slots else segment
                    tier = 0 if tmpl.has_numeric_slots else 1
                    for m in pattern.finditer(search_target):
                        if search_target is segment:
                            s_start, s_end = m.start(), m.end()
                        else:
                            mapped = _map_transformed_span(segment, math_seg, m.start(), m.end())
                            if mapped is None:
                                continue
                            s_start, s_end = mapped
                        g_start, g_end = r_start + s_start, r_start + s_end
                        rendered = _render_template_safe(tmpl.normalized_template, m.groupdict())
                        candidates.append(
                            (
                                tier,
                                -(g_end - g_start),
                                1,
                                g_start,
                                LearnedSpan(
                                    start=g_start,
                                    end=g_end,
                                    normalized=rendered,
                                    source="template",
                                    confidence=0.95,
                                    template_id=tmpl.raw_template,
                                ),
                            )
                        )

            candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
            for _tier, _neg_len, _prio, _start, span in candidates:
                if _overlaps(span.start, span.end, occupied):
                    continue
                accepted.append(span)
                occupied.append((span.start, span.end))

            if not self.is_cjk and self._fuzzy_by_wc:
                tokens = list(_WORD_SPAN_RE.finditer(segment))
                for wc, wc_entries in self._fuzzy_by_wc.items():
                    if wc > len(tokens):
                        continue
                    for idx in range(len(tokens) - wc + 1):
                        g_start = r_start + tokens[idx].start()
                        g_end = r_start + tokens[idx + wc - 1].end()
                        if _overlaps(g_start, g_end, occupied):
                            continue
                        window = segment[tokens[idx].start() : tokens[idx + wc - 1].end()]
                        if len(window) < 6:
                            continue
                        best_entry: CorpusEntry | None = None
                        best_score = 0.0
                        w_lower = window.lower()
                        w_len = len(w_lower)
                        min_threshold = max(self.fuzzy_threshold, best_score)
                        for entry in wc_entries:
                            e_lower = entry.raw.lower()
                            e_len = len(e_lower)
                            if (2.0 * min(w_len, e_len) / (w_len + e_len)) < min_threshold:
                                continue
                            sm = SequenceMatcher(None, w_lower, e_lower)
                            if sm.quick_ratio() < min_threshold:
                                continue
                            score = sm.ratio()
                            if score >= self.fuzzy_threshold and score > best_score:
                                best_score = score
                                min_threshold = score
                                best_entry = entry
                        if best_entry is not None:
                            accepted.append(
                                LearnedSpan(
                                    start=g_start,
                                    end=g_end,
                                    normalized=best_entry.normalized,
                                    source="corpus_memory",
                                    confidence=round(best_score, 4),
                                )
                            )
                            occupied.append((g_start, g_end))

        accepted.sort(key=lambda s: s.start)
        return accepted

    def apply_on_ranges_with_spans(
        self, text: str, allow_ranges: Sequence[tuple[int, int]]
    ) -> tuple[str, list[LearnedSpan]]:
        """Apply corpus memory strictly inside ``allow_ranges`` and return output-aligned spans."""
        if not text or not allow_ranges or (not self._entries and not self._compiled_templates):
            return text, []

        spans = self.extract_spans(text, allow_ranges=list(allow_ranges))
        if not spans:
            return text, []

        parts: list[str] = []
        out_spans: list[LearnedSpan] = []
        cursor = 0
        out_cursor = 0
        for span in spans:
            prefix = text[cursor : span.start]
            parts.append(prefix)
            out_cursor += len(prefix)
            formatted = span.format()
            parts.append(formatted)
            out_spans.append(
                span.model_copy(update={"start": out_cursor, "end": out_cursor + len(formatted)})
            )
            out_cursor += len(formatted)
            cursor = span.end
        parts.append(text[cursor:])
        return "".join(parts), out_spans

    def apply_with_fallback_and_spans(
        self, text: str, stage1_fn: Callable[[str], str]
    ) -> tuple[str, list[LearnedSpan]]:
        """Run ``stage1_fn(text)`` first, then apply corpus memory on gaps and return spans."""
        stage1_out = stage1_fn(text)
        if not self._entries and not self._compiled_templates:
            return stage1_out, []

        matcher = SequenceMatcher(None, text, stage1_out, autojunk=False)
        unclaimed = [
            (j1, j2)
            for tag, _i1, _i2, j1, j2 in matcher.get_opcodes()
            if tag == "equal" and j2 > j1
        ]
        if not unclaimed:
            return stage1_out, []

        return self.apply_on_ranges_with_spans(stage1_out, unclaimed)

    def apply_with_fallback(self, text: str, stage1_fn: Callable[[str], str]) -> str:
        """Run ``stage1_fn(text)`` first, then apply corpus memory strictly on unclaimed gaps."""
        return self.apply_with_fallback_and_spans(text, stage1_fn)[0]


def with_corpus_fallback(
    fn: Callable[[str], str],
    *,
    name: str,
    locale: str | None = None,
    corpus_path: Path | None = None,
    extra_entries: Iterable[tuple[str, str]] = (),
    fuzzy_threshold: float | None = None,
) -> Callable[[str], str]:
    """Wrap a custom normalization function with Stage 2 ``CorpusMemory`` fallback."""

    def _wrapped(text: str) -> str:
        settings = get_settings()
        if settings.fallback_mode != "memory":
            return fn(text)
        resolved_locale = locale if locale is not None else settings.default_locale
        memory = CorpusMemory.for_normalizer(
            resolved_locale,
            name,
            corpus_path=corpus_path,
            extra_entries=extra_entries,
            fuzzy_threshold=fuzzy_threshold,
        )
        return memory.apply_with_fallback(text, fn)

    return _wrapped
