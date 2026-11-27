"""Command-line interface for normify."""

import argparse
import difflib
import importlib.util
import json
import os
import re
import sys
from collections.abc import Callable, Iterator
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Any, Never

from normify._cli_banner import render_logo_banner as _render_logo_banner
from normify.api.settings import (
    get_settings,
    normalize_locale,
    supported_locales,
    supported_presets,
)
from normify.normalizer import (
    BUILTIN_NORMALIZERS,
    PIPELINE_PRESETS,
    Normalizer,
    apply_normalizers_with_spans,
    builtin_normalizer_names,
    extract_normalizer_from_module,
    get_normalizer,
    load_locale_normalizer,
    resolve_preset_specs,
)
from normify.normalizers._builtin_sequences import (
    builtin_sequence_names,
    resolve_sequence_rules,
)
from normify.normalizers._corpus_memory import (
    CorpusMemory,
    _confine_learned_path,
    _read_jsonl_entries,
    _read_jsonl_templates,
)
from normify.normalizers._sequence_matcher import SequenceRule
from normify.streaming import StreamingBuffer


def _build_epilog(color: bool) -> str:
    sub_hdr = "\033[1;36msubcommands:\033[0m" if color else "subcommands:"
    ex_hdr = "\033[1;36mexamples:\033[0m" if color else "examples:"
    list_cmd = "\033[33mnormify list\033[0m" if color else "normify list"
    learned_cmd = "\033[33mnormify learned\033[0m" if color else "normify learned"
    teach_cmd = "\033[33mnormify teach\033[0m" if color else "normify teach"
    edit_cmd = "\033[33mnormify edit\033[0m" if color else "normify edit"
    forget_cmd = "\033[33mnormify forget\033[0m" if color else "normify forget"
    induce_cmd = "\033[33mnormify induce\033[0m" if color else "normify induce"
    serve_cmd = "\033[33mnormify serve\033[0m" if color else "normify serve"
    return "\n".join(
        [
            sub_hdr,
            f"  {list_cmd} [presets|normalizers|locales|sequences] [-l LOCALE] [--json]",
            "      List supported locales, presets, built-in normalizers, or built-in sequence rules.",
            f"  {learned_cmd} -l LOCALE -n NORMALIZER [--json]",
            "      Inspect user-taught entries and induced templates for a normalizer.",
            f"  {teach_cmd} -l LOCALE -n NORMALIZER RAW NORMALIZED",
            "      Teach a phrase or template to a normalizer's corpus memory (run 'normify teach --help' for options).",
            f"  {edit_cmd} -l LOCALE -n NORMALIZER OLD_RAW NEW_RAW NEW_NORMALIZED",
            "      Edit an existing learned phrase in place and automatically re-induce user templates.",
            f"  {forget_cmd} -l LOCALE -n NORMALIZER RAW",
            "      Delete a learned phrase from a normalizer's corpus memory and re-induce user templates.",
            f"  {induce_cmd} [-l LOCALE] [-n NORMALIZER]",
            "      Induce generalized slot templates from learned pairs (run 'normify induce --help' for options).",
            f"  {serve_cmd} [--host HOST] [--port PORT] [--reload]",
            "      Start the standalone FastAPI HTTP & WebSocket server (requires the 'api' extra).",
            "",
            ex_hdr,
            '  normify "Hello world."',
            '  normify -p dictation "Call five five five zero one nine two"',
            "  normify -p dictation -i transcript.txt",
            '  normify -n math --json "twenty out of twenty"',
            '  normify -n units --sequences rules.json --spans "The triangle is 20 centimeters per 30 centimeters"',
            '  normify -l it-IT "Ciao mondo."',
            '  normify -l en-GB -p dictation "It costs fifty quid"',
            "  cat transcript.txt | normify -s",
            f"  {list_cmd} presets",
            f"  {learned_cmd} -l en-US -n money",
            f"  {teach_cmd} -l en-US -n money \"twenty smackers\" '$20'",
            f"  {induce_cmd} -l en-US -n money",
            f"  {serve_cmd} --host 127.0.0.1 --port 8000",
        ]
    )


def _validated_choice(valid: tuple[str, ...], label: str) -> Callable[[str], str]:
    def _validator(raw: str) -> str:
        val = raw.strip().lower()
        if val in valid:
            return val
        matches = difflib.get_close_matches(val, valid, n=1, cutoff=0.5)
        hint = f" Did you mean '{matches[0]}'?" if matches else ""
        allowed = ", ".join(valid)
        raise argparse.ArgumentTypeError(f"invalid {label}: {raw!r}.{hint} Choose from: {allowed}.")

    return _validator


def _is_tty(stream: Any) -> bool:
    isatty = getattr(stream, "isatty", None)
    return bool(isatty and isatty())


def _color_enabled(stream: Any) -> bool:
    if os.environ.get("NO_COLOR") is not None:
        return False
    return _is_tty(stream)


def _paint(text: str, code: str, stream: Any) -> str:
    if not _color_enabled(stream):
        return text
    return f"\033[{code}m{text}\033[0m"


def _formatter_class(color: bool) -> type[argparse.RawDescriptionHelpFormatter]:
    class Formatter(argparse.RawDescriptionHelpFormatter):
        def start_section(self, heading: str | None) -> None:
            if heading and color:
                heading = f"\033[1;36m{heading}\033[0m"
            super().start_section(heading)

        def _format_action_invocation(self, action: argparse.Action) -> str:
            text = super()._format_action_invocation(action)
            if not color or not action.option_strings:
                return text
            for option in sorted(action.option_strings, key=len, reverse=True):
                pattern = re.compile(rf"(?<![\w-]){re.escape(option)}(?![\w-])")
                text = pattern.sub(f"\033[33m{option}\033[0m", text)
            return text

    return Formatter


def _fail(message: str) -> Never:
    sys.stderr.write(f"{_paint('Error', '31', sys.stderr)}: {message}\n")
    sys.exit(1)


def _extract_normalizer_name(spec: str) -> str:
    return Path(spec).stem if spec.endswith(".py") else spec.split(":")[-1]


def _build_learned_subparser(
    prog: str,
    description: str,
    *,
    normalizer_help: str = "Target built-in normalizer name or path/to/custom.py",
) -> "_Parser":
    settings = get_settings()
    parser = _Parser(prog=prog, description=description)
    _add_locale_argument(
        parser,
        default=settings.default_locale,
        help_text=f"Target locale (default: {settings.default_locale})",
    )
    parser.add_argument("-n", "--normalizer", required=True, help=normalizer_help)
    return parser


class _Parser(argparse.ArgumentParser):
    def __init__(self, *args: Any, show_banner: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._show_banner = show_banner

    def format_help(self) -> str:
        body = super().format_help()
        if self._show_banner and _color_enabled(sys.stdout):
            return _render_logo_banner(package_version("normify")) + body
        return body

    def error(self, message: str) -> Never:
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: error: {_paint(message, '31', sys.stderr)}\n")


def _parse_cli_locale(allow_all: bool) -> Callable[[str], str]:
    def _parse(value: str) -> str:
        cleaned = value.strip()
        if allow_all and cleaned.lower() == "all":
            return "all"
        try:
            return normalize_locale(cleaned)
        except ValueError as exc:
            locs = supported_locales()
            choices = (*locs, "all") if allow_all else locs
            matches = difflib.get_close_matches(cleaned.replace("_", "-"), choices, n=1, cutoff=0.5)
            hint = f" Did you mean '{matches[0]}'?" if matches else ""
            raise argparse.ArgumentTypeError(f"{exc}{hint}") from exc

    return _parse


def _add_locale_argument(
    target: Any,
    *,
    default: str,
    help_text: str,
    allow_all: bool = False,
) -> None:
    locs = supported_locales()
    choices = (*locs, "all") if allow_all else locs
    target.add_argument(
        "-l",
        "--locale",
        type=_parse_cli_locale(allow_all),
        metavar="{" + ",".join(choices) + "}",
        default=default,
        help=help_text,
    )


def _build_parser() -> _Parser:
    settings = get_settings()
    names = ", ".join(builtin_normalizer_names()) or "none"
    color = _color_enabled(sys.stdout)
    parser = _Parser(
        prog="normify",
        description="Deterministic normalization for text, speech transcripts, and streams.",
        epilog=_build_epilog(color),
        formatter_class=_formatter_class(color),
        show_banner=True,
    )
    mode = parser.add_argument_group(
        "mode",
        "Optional normalizer pipeline (-n). Repeat -n to pipe multiple normalizers.",
    )
    mode.add_argument(
        "-n",
        "--normalizer",
        dest="normalizers",
        action="append",
        default=[],
        help=(
            f"Built-in normalizer ({names}), a custom normalizer file (-n path/to/module.py), "
            "Repeat to pipe"
        ),
    )
    presets = supported_presets()
    mode.add_argument(
        "-p",
        "--preset",
        type=_validated_choice(presets, "preset"),
        metavar="{" + ",".join(presets) + "}",
        default=None,
        help=(
            "Named pipeline preset in canonical order "
            f"({', '.join(presets)}; default: {settings.default_preset or 'none'})"
        ),
    )
    mode.add_argument(
        "-f",
        "--fallback",
        choices=("off", "memory"),
        default=None,
        help=(
            f"Stage 2 corpus memory fallback ('off' or 'memory', default: {settings.fallback_mode})"
        ),
    )
    mode.add_argument(
        "--spans",
        "--json",
        dest="json_output",
        action="store_true",
        help="Output structured JSON with normalized text and extracted Stage 1/Stage 2 spans",
    )
    mode.add_argument(
        "--sequences",
        dest="sequences",
        action="append",
        default=[],
        help=(
            "Built-in sequence rule name "
            f"({', '.join(builtin_sequence_names())}) or path to a SequenceRule JSON file (repeatable)"
        ),
    )
    input_group = parser.add_argument_group(
        "input",
        "The positional prompt is the text to process. "
        "With --stream, stdin is the transcript and the prompt is optional seed text.",
    )
    input_group.add_argument(
        "prompt",
        nargs="?",
        type=str,
        default=None,
        help="Text to process. With --stream this is optional seed text before stdin",
    )
    input_group.add_argument(
        "-i",
        "--input",
        dest="input_file",
        type=str,
        default=None,
        metavar="FILE",
        help="Read UTF-8 input text directly from FILE (incompatible with --stream or positional prompt)",
    )
    input_group.add_argument(
        "-s",
        "--stream",
        action="store_true",
        help=(
            "Read the transcript from stdin using StreamingBuffer. "
            "On a terminal, show a prompt; a pipe stays quiet."
        ),
    )
    _add_locale_argument(
        input_group,
        default=settings.default_locale,
        help_text=f"Language locale of the input text (default: {settings.default_locale})",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=package_version("normify"),
        help="Print the installed normify version and exit",
    )
    return parser


def parse_args(args: list[str] | None = None, stdin: Any = None) -> argparse.Namespace:
    """Parse CLI arguments. No arguments, or a lone ``help``, prints help and exits 0."""
    argv = sys.argv[1:] if args is None else args
    parser = _build_parser()
    if argv == [] or argv == ["help"]:
        parser.print_help()
        raise SystemExit(0)

    parsed = parser.parse_args(argv)
    in_stream = stdin if stdin is not None else sys.stdin

    if parsed.input_file and parsed.stream:
        parser.error("--input (-i) cannot be combined with --stream (-s).")
    if parsed.input_file and parsed.prompt is not None:
        parser.error("--input (-i) cannot be combined with a positional prompt.")
    if not parsed.stream and not parsed.prompt and not parsed.input_file and _is_tty(in_stream):
        parser.error(
            "A prompt is required unless --input (-i) or --stream (-s) is set or stdin is piped."
        )

    return parsed


_STREAM_EXIT_COMMANDS: frozenset[str] = frozenset({":q", ":d"})


def _write_stream_hint() -> None:
    line = "Reading from stdin. Type :q, :d, or Ctrl-D to quit."
    sys.stderr.write(_paint(line, "36", sys.stderr) + "\n")
    sys.stderr.flush()


def _prompted_chunks(input_stream: Any) -> Iterator[str]:
    while True:
        sys.stderr.write("> ")
        sys.stderr.flush()
        chunk = input_stream.readline()
        if not chunk or chunk.strip() in _STREAM_EXIT_COMMANDS:
            break
        yield chunk


def _import_file_module(file_path: Path) -> Any:
    spec_mod = importlib.util.spec_from_file_location(f"normify_cli_{file_path.stem}", file_path)
    if spec_mod is None or spec_mod.loader is None:
        raise ImportError(f"Could not load module specification from file '{file_path}'.")
    mod = importlib.util.module_from_spec(spec_mod)
    spec_mod.loader.exec_module(mod)
    return mod


def load_normalizer_from_spec(spec: str, locale: str | None = None) -> Normalizer:
    """Load a Normalizer by built-in name, '<locale>:<name>', or 'path/to/module.py'."""
    file_path = Path(spec)
    if spec.endswith(".py") or "/" in spec or "\\" in spec:
        if not file_path.is_file():
            raise FileNotFoundError(f"Normalizer file '{file_path}' does not exist.")
        mod = _import_file_module(file_path)
        return extract_normalizer_from_module(mod, file_path.stem)

    prefix, sep, name = spec.partition(":")
    if sep:
        try:
            canonical_prefix = normalize_locale(prefix)
        except ValueError:
            canonical_prefix = None
        if canonical_prefix is not None:
            return load_locale_normalizer(name, locale=canonical_prefix, fallback_to_en=False)

    if spec in BUILTIN_NORMALIZERS:
        return BUILTIN_NORMALIZERS[spec]

    return get_normalizer(spec, locale=locale)


def _load_cli_sequence_rules(parsed: argparse.Namespace) -> list[SequenceRule] | None:
    raw_specs = [str(p) for p in getattr(parsed, "sequences", [])]
    locale = str(getattr(parsed, "locale", get_settings().default_locale))
    resolved = resolve_sequence_rules(
        raw_specs if raw_specs else None,
        locale=locale,
        allow_file_paths=True,
    )
    return list(resolved) if resolved is not None else None


def _format_cli_output(
    raw_text: str,
    pipeline: list[Normalizer],
    *,
    locale: str,
    fallback_mode: str | None,
    json_output: bool,
    sequence_rules: list[SequenceRule] | None = None,
) -> str:
    normalized, spans = apply_normalizers_with_spans(
        raw_text,
        pipeline,
        locale=locale,
        fallback_mode=fallback_mode,
        sequence_rules=sequence_rules,
    )
    if not json_output:
        return normalized
    payload = {
        "input": raw_text,
        "normalized": normalized,
        "locale": locale,
        "spans": spans,
    }
    return json.dumps(payload, ensure_ascii=False) + "\n"


def stream_pipeline(
    input_stream: Any,
    output_stream: Any,
    parsed: argparse.Namespace,
    normalizers: list[Normalizer] | None = None,
    sequence_rules: list[SequenceRule] | None = None,
) -> None:
    """Stream text chunks from input_stream through StreamingBuffer and flush on EOF."""
    locale = getattr(parsed, "locale", "en-US")
    fallback_mode = getattr(parsed, "fallback", None)
    json_output = bool(getattr(parsed, "json_output", False))
    pipeline = normalizers or []
    rules = sequence_rules if sequence_rules is not None else _load_cli_sequence_rules(parsed)
    stream_buf = StreamingBuffer(
        locale=locale,
        fallback_mode=fallback_mode,
        sequences=rules,
        pipeline=pipeline,
    )

    committed_texts: list[str] = []

    def _emit_commits(events: list[Any]) -> None:
        for ev in events:
            if ev.event_type == "commit":
                committed_texts.append(ev.emitted_text)
                if not json_output:
                    output_stream.write(ev.emitted_text)
                else:
                    payload = {
                        "normalized": ev.emitted_text,
                        "locale": locale,
                        "spans": ev.spans,
                    }
                    output_stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
                output_stream.flush()
            elif (
                ev.event_type == "reconcile"
                and json_output
                and ev.emitted_text != "".join(committed_texts)
            ):
                payload = {
                    "event": "reconcile",
                    "normalized": ev.emitted_text,
                    "locale": locale,
                    "spans": ev.spans,
                }
                output_stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
                output_stream.flush()

    if parsed.prompt:
        _emit_commits(stream_buf.push(str(parsed.prompt), is_final=True))

    chunks: Any = _prompted_chunks(input_stream) if _is_tty(input_stream) else input_stream
    if chunks is not input_stream:
        _write_stream_hint()

    for chunk in chunks:
        if not chunk:
            continue
        _emit_commits(stream_buf.push(chunk, is_final=True))

    _emit_commits(stream_buf.flush(is_session_end=True))


def _run(parsed: argparse.Namespace, in_stream: Any, out_stream: Any) -> None:
    try:
        explicit_preset = getattr(parsed, "preset", None)
        effective_preset = (
            explicit_preset
            if explicit_preset is not None
            else (get_settings().default_preset if not parsed.normalizers else None)
        )
        specs = resolve_preset_specs(effective_preset, parsed.normalizers)
        loaded_normalizers = [
            load_normalizer_from_spec(spec, locale=parsed.locale) for spec in specs
        ]
        sequence_rules = _load_cli_sequence_rules(parsed)
        if parsed.stream:
            stream_pipeline(
                input_stream=in_stream,
                output_stream=out_stream,
                parsed=parsed,
                normalizers=loaded_normalizers,
                sequence_rules=sequence_rules,
            )
            return

        input_file = getattr(parsed, "input_file", None)
        if input_file is not None:
            input_path = Path(str(input_file))
            if not input_path.is_file():
                raise FileNotFoundError(f"Input file '{input_path}' does not exist.")
            prompt_text = input_path.read_text(encoding="utf-8").rstrip("\n")
        else:
            prompt_text = (
                str(parsed.prompt)
                if parsed.prompt is not None
                else str(in_stream.read()).rstrip("\n")
            )
        json_output = bool(getattr(parsed, "json_output", False))
        rendered = _format_cli_output(
            prompt_text,
            loaded_normalizers,
            locale=parsed.locale,
            fallback_mode=getattr(parsed, "fallback", None),
            json_output=json_output,
            sequence_rules=sequence_rules,
        )
        out_stream.write(rendered if json_output else f"{rendered}\n")
    except Exception as e:  # noqa: BLE001
        _fail(str(e))


def _run_teach(teach_args: list[str], out_stream: Any) -> None:
    parser = _build_learned_subparser(
        prog="normify teach",
        description="Teach a phrase to a normalizer's corpus memory.",
        normalizer_help="Built-in normalizer name or path/to/custom.py",
    )
    parser.add_argument("raw", help="Raw unnormalized phrase")
    parser.add_argument("normalized", help="Expected normalized output")
    parsed = parser.parse_args(teach_args)

    if not parsed.raw.strip():
        _fail("Raw phrase must not be empty.")
    if not parsed.normalized.strip():
        _fail(
            "Normalized output must not be empty "
            "(in zsh/bash, wrap values containing '$' in single quotes, e.g. '$20')."
        )

    try:
        norm_name = _extract_normalizer_name(str(parsed.normalizer))
        out_path = CorpusMemory.teach(
            parsed.raw,
            parsed.normalized,
            locale=parsed.locale,
            normalizer_name=norm_name,
        )
        out_stream.write(
            f"Learned [{parsed.locale}:{norm_name}] {parsed.raw!r} -> {parsed.normalized!r} ({out_path})\n"
        )
    except Exception as e:  # noqa: BLE001
        _fail(str(e))


def _run_forget(forget_args: list[str], out_stream: Any) -> None:
    parser = _build_learned_subparser(
        prog="normify forget",
        description="Delete a learned phrase from a normalizer's corpus memory.",
    )
    parser.add_argument("raw", type=str, help="Spoken phrase to remove")
    parsed = parser.parse_args(forget_args)

    if not parsed.raw.strip():
        _fail("Raw phrase must not be empty.")

    try:
        norm_name = _extract_normalizer_name(str(parsed.normalizer))
        removed, out_path = CorpusMemory.forget(
            parsed.raw,
            locale=parsed.locale,
            normalizer_name=norm_name,
        )
        out_stream.write(
            f"Forgot {removed} entry(s) for [{parsed.locale}:{norm_name}] {parsed.raw!r} ({out_path})\n"
        )
    except Exception as e:  # noqa: BLE001
        _fail(str(e))


def _run_edit(edit_args: list[str], out_stream: Any) -> None:
    parser = _build_learned_subparser(
        prog="normify edit",
        description="Edit an existing learned phrase in place and re-induce user templates.",
    )
    parser.add_argument("old_raw", type=str, help="Existing spoken phrase to replace")
    parser.add_argument("new_raw", type=str, help="Updated spoken phrase")
    parser.add_argument("new_normalized", type=str, help="Updated normalized output")
    parsed = parser.parse_args(edit_args)

    if not parsed.old_raw.strip() or not parsed.new_raw.strip():
        _fail("Raw phrase must not be empty.")
    if not parsed.new_normalized.strip():
        _fail(
            "Normalized output must not be empty "
            "(in zsh/bash, wrap values containing '$' in single quotes, e.g. '$20')."
        )

    try:
        norm_name = _extract_normalizer_name(str(parsed.normalizer))
        updated, induced_count, out_path = CorpusMemory.update(
            parsed.old_raw,
            parsed.new_raw,
            parsed.new_normalized,
            locale=parsed.locale,
            normalizer_name=norm_name,
        )
        out_stream.write(
            f"Updated {updated} entry(s) for [{parsed.locale}:{norm_name}] "
            f"{parsed.new_raw!r} -> {parsed.new_normalized!r} "
            f"({induced_count} template(s) induced, {out_path})\n"
        )
    except Exception as e:  # noqa: BLE001
        _fail(str(e))


def _load_negative_guards(locale: str) -> list[tuple[str, str]]:
    corpus_file = Path.cwd() / "tests" / "fixtures" / "corpus" / f"{locale}.json"
    if not corpus_file.is_file():
        return []
    try:
        data = json.loads(corpus_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    cases = data.get("cases", []) if isinstance(data, dict) else []
    guards: list[tuple[str, str]] = []
    for item in cases:
        if not isinstance(item, dict):
            continue
        cats = item.get("categories") or ()
        if "negative_guard" in cats:
            raw = str(item.get("input") or "")
            expected = str(item.get("expected") or "")
            if raw:
                guards.append((raw, expected))
    return guards


def _run_induce(induce_args: list[str], out_stream: Any) -> None:
    settings = get_settings()
    parser = _Parser(
        prog="normify induce",
        description="Induce generalized slot templates from corpus & learned entries.",
    )
    _add_locale_argument(
        parser,
        default=settings.default_locale,
        help_text=f"Target locale or 'all' (default: {settings.default_locale})",
        allow_all=True,
    )
    parser.add_argument(
        "-n",
        "--normalizer",
        default=None,
        help="Built-in normalizer name or path/to/custom.py (omit for all built-ins)",
    )
    parsed = parser.parse_args(induce_args)

    locales = list(supported_locales()) if parsed.locale == "all" else [str(parsed.locale)]
    if parsed.normalizer is None:
        norm_names = list(builtin_normalizer_names())
    else:
        spec = str(parsed.normalizer)
        norm_names = [Path(spec).stem if spec.endswith(".py") else spec.split(":")[-1]]

    total = 0
    for loc in locales:
        guards = _load_negative_guards(loc)
        for name in norm_names:
            templates, out_path = CorpusMemory.induce_for_normalizer(
                loc, name, negative_guards=guards
            )
            if templates:
                total += len(templates)
                out_stream.write(
                    f"Induced {len(templates)} template(s) for [{loc}:{name}] -> {out_path}\n"
                )
    if total == 0:
        out_stream.write("No new templates induced.\n")


def _run_serve(serve_args: list[str]) -> None:
    settings = get_settings()
    parser = _Parser(
        prog="normify serve",
        description="Start the standalone FastAPI HTTP & WebSocket server.",
    )
    parser.add_argument(
        "--host",
        default=settings.host,
        help=f"Bind host (default: {settings.host})",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=settings.port,
        help=f"Bind port (default: {settings.port})",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload for development",
    )
    parsed = parser.parse_args(serve_args)

    try:
        import uvicorn
    except ImportError as exc:
        sys.stderr.write(
            f"{_paint('Error', '31', sys.stderr)}: FastAPI/Uvicorn not installed. "
            "Install with 'uv sync --extra api' or 'pip install normify[api]'.\n"
        )
        raise SystemExit(1) from exc

    uvicorn.run(
        "normify.api.app:app",
        host=str(parsed.host),
        port=int(parsed.port),
        reload=bool(parsed.reload),
    )


def _run_list(list_args: list[str], out_stream: Any) -> None:
    settings = get_settings()
    parser = _Parser(
        prog="normify list",
        description="List supported locales, named presets, built-in normalizers, or built-in sequences.",
    )
    parser.add_argument(
        "kind",
        nargs="?",
        choices=("presets", "normalizers", "locales", "sequences"),
        default=None,
        help="What to list (omit to show locales, presets, normalizers, and sequences)",
    )
    _add_locale_argument(
        parser,
        default=settings.default_locale,
        help_text=f"Locale for normalizer listing (default: {settings.default_locale})",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Output structured JSON",
    )
    parsed = parser.parse_args(list_args)
    locale = str(parsed.locale)
    norms = builtin_normalizer_names(locale)
    seqs = builtin_sequence_names()

    locs = supported_locales()
    if parsed.json_output:
        if parsed.kind == "locales":
            payload: dict[str, Any] = {
                "locales": list(locs),
                "default_locale": settings.default_locale,
            }
        elif parsed.kind == "presets":
            payload = {"presets": {k: list(v) for k, v in PIPELINE_PRESETS.items()}}
        elif parsed.kind == "normalizers":
            payload = {"locale": locale, "normalizers": norms}
        elif parsed.kind == "sequences":
            payload = {"sequences": seqs}
        else:
            payload = {
                "locales": list(locs),
                "default_locale": settings.default_locale,
                "presets": {k: list(v) for k, v in PIPELINE_PRESETS.items()},
                "locale": locale,
                "normalizers": norms,
                "sequences": seqs,
            }
        out_stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return

    lines: list[str] = []
    if parsed.kind in (None, "locales"):
        if parsed.kind is None:
            lines.append("Locales:")
        for loc in locs:
            suffix = " (default)" if loc == settings.default_locale else ""
            prefix = "  " if parsed.kind is None else ""
            lines.append(f"{prefix}{loc}{suffix}")
    if parsed.kind in (None, "presets"):
        if parsed.kind is None:
            lines.append("Presets:")
        for name, chain in PIPELINE_PRESETS.items():
            prefix = "  " if parsed.kind is None else ""
            lines.append(f"{prefix}{name}: {', '.join(chain)}")
    if parsed.kind in (None, "normalizers"):
        if parsed.kind is None:
            lines.append(f"Normalizers ({locale}):")
        for norm_name in norms:
            prefix = "  " if parsed.kind is None else ""
            lines.append(f"{prefix}{norm_name}")
    if parsed.kind in (None, "sequences"):
        if parsed.kind is None:
            lines.append("Sequences:")
        for seq_name in seqs:
            prefix = "  " if parsed.kind is None else ""
            lines.append(f"{prefix}{seq_name}")
    out_stream.write("\n".join(lines) + "\n")


def _run_learned(learned_args: list[str], out_stream: Any) -> None:
    settings = get_settings()
    parser = _build_learned_subparser(
        prog="normify learned",
        description="Inspect user-taught entries and induced templates for a normalizer.",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Output structured JSON",
    )
    parsed = parser.parse_args(learned_args)

    try:
        norm_name = _extract_normalizer_name(str(parsed.normalizer))
        locale = str(parsed.locale)
        entries_path = _confine_learned_path(settings.learned_dir, locale, norm_name, ".jsonl")
        templates_path = _confine_learned_path(
            settings.learned_dir, locale, norm_name, ".templates.jsonl"
        )
        entries = _read_jsonl_entries(entries_path, "user")
        templates = _read_jsonl_templates(templates_path)
    except Exception as e:  # noqa: BLE001
        _fail(str(e))

    if parsed.json_output:
        payload = {
            "locale": locale,
            "normalizer": norm_name,
            "entries": [entry.model_dump() for entry in entries],
            "templates": [tmpl.model_dump() for tmpl in templates],
        }
        out_stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return

    if not entries and not templates:
        out_stream.write(f"No learned entries or templates for [{locale}:{norm_name}].\n")
        return

    lines: list[str] = []
    if entries:
        lines.append(f"Learned entries [{locale}:{norm_name}] ({len(entries)}):")
        for entry in entries:
            lines.append(f"  {entry.raw} -> {entry.normalized}")
    if templates:
        lines.append(f"Induced templates [{locale}:{norm_name}] ({len(templates)}):")
        for tmpl in templates:
            lines.append(f"  {tmpl.raw_template} -> {tmpl.normalized_template}")
    out_stream.write("\n".join(lines) + "\n")


def main(
    args: list[str] | None = None,
    stdin: Any = None,
    stdout: Any = None,
) -> None:
    """Main CLI entrypoint."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    argv = sys.argv[1:] if args is None else args
    if argv and argv[0] == "list":
        _run_list(argv[1:], out_stream)
        return
    if argv and argv[0] == "learned":
        _run_learned(argv[1:], out_stream)
        return
    if argv and argv[0] == "teach":
        _run_teach(argv[1:], out_stream)
        return
    if argv and argv[0] == "edit":
        _run_edit(argv[1:], out_stream)
        return
    if argv and argv[0] == "forget":
        _run_forget(argv[1:], out_stream)
        return
    if argv and argv[0] == "induce":
        _run_induce(argv[1:], out_stream)
        return
    if argv and argv[0] == "serve":
        _run_serve(argv[1:])
        return
    parsed = parse_args(args, stdin=in_stream)
    _run(parsed, in_stream, out_stream)


if __name__ == "__main__":
    main()
