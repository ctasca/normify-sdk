<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="media/logo-dark.svg">
    <img src="media/logo-light.svg" alt="normify" width="420">
  </picture>
</div>

# Deterministic Normalization Engine for Text, Speech Transcripts, and Streams

[![Python 3.11](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
![Version](https://img.shields.io/badge/version-0.69.1-6366f1)
![Tests](https://img.shields.io/badge/tests-14741%20passed-22c55e)
[![Code style: ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Type checked: mypy](https://img.shields.io/badge/type--checked-mypy-blue?style=flat-square&logo=python)](https://mypy-lang.org/)   

## What is `normify`?

`normify` is a **deterministic-first, pure-Python text, speech-transcript, and stream normalization engine** across **7 locales** (`en-US`, `en-GB`, `it-IT`, `fr-FR`, `de-DE`, `es-ES`, `zh-CN`) with **19 built-in domain normalizers**. It converts spoken or raw transcripts into clean, canonical written form (`"twenty out of twenty"` -> `"20/20"`, `"plus one five five five zero one nine two extension four"` -> `"+1 555-0192 ext. 4"`, `"five molar sulfuric acid"` -> `"5 M H2SO4"`, `"snake case user id"` -> `"user_id"`).

### Why `normify`?

- **Zero-ML by Default & Sub-Millisecond**: The core engine and Stage 2 `CorpusMemory` run in pure Python with zero GPU/LLM dependencies out of the box — ideal for real-time ASR post-processing, CLI pipes, and edge services (with room for an optional, opt-in SLM fallback on unclaimed gaps).
- **Prose-Safe Determinism**: Every domain includes `negative_guard` context rules so everyday prose (`"glass of water"`, `"alpha version"`, `"walking down the street"`, `"nikola tesla"`) is never mangled.
- **Full Span Auditability (`--spans` / `--json`)**: Every normalizer and Stage 2 fallback emits typed Pydantic `BaseSpan` objects (`kind`, `start`, `end`, `stage`, `source`, `confidence`) for downstream inspection.
- **Real-Time Streaming (`-s`, `StreamingBuffer`, `WS /ws/stream`)**: Delimiter-free sliding-window buffering with interim previews, natural sentence commits, and end-of-turn reconciliation.
- **Self-Learning Without Re-Training (`teach` & `induce`)**: Optional **Stage 2 `CorpusMemory`** fills gaps unclaimed by Stage 1 rules using shipped JSONL corpora, user-taught phrases (`normify teach`), and **Tier B automatic slot-template induction** (`"twenty smackers" -> "$20"` automatically generalizes to `"thirty smackers" -> "$30"`).

### Two-Stage Architecture

1. **Stage 1 — Deterministic Engine**: Locale-parameterized `Base*Normalizer` + `<Locale>Config` rules claim exact `BaseSpan` intervals with 100% precision.
2. **Stage 2 — Gap-Only `CorpusMemory` (`--fallback memory`)**: Runs *only* on intervals unclaimed by Stage 1, applying exact matches, auto-induced `{num}` / `{slot}` templates, and bounded fuzzy matching.

## Installation

> **License Notice:** `normify` is source-available under the **normify Evaluation License** ([LICENSE.md](./LICENSE.md)) for non-commercial evaluation, study, and research. Production deployments, commercial products, and hosted/SaaS services require a separate commercial license.

### Install from `releases.normify.dev` (PEP 503 Wheel Repository)

```bash
# Core engine + CLI tool
uv tool install --extra-index-url https://releases.normify.dev/simple/ normify

# Or into a project virtualenv (with optional FastAPI/WebSocket server extras)
uv pip install --extra-index-url https://releases.normify.dev/simple/ "normify[api]"
```

Verify checksums against `https://releases.normify.dev/SHA256SUMS.txt` (or per-wheel `https://releases.normify.dev/wheels/normify-<version>-py3-none-any.whl.sha256`).

### Install from Source (Development)

```bash
uv sync --all-extras
```

## CLI Usage

```bash
# Show help or version
uv run normify --help
uv run normify -V

# 1. Named Presets (-p / --preset) in canonical specificity order
uv run normify -p dictation "call five five five oh one nine two comma please"
# -> call 555-0192, please

uv run normify -p clinical "blood pressure 120 over 80 twice a day"
# -> BP 120/80 mmHg BID

uv run normify -p dev "open src slash cli dot py with snake case user id for pull request 142"
# -> open src/cli.py with user_id for PR #142

uv run normify -p stem "five molar sulfuric acid at p h seven point four and nine point eight one meters per second squared"
# -> 5 M H2SO4 at pH 7.4 and 9.81 m/s^2

# 2. Single Normalizers & Multi-Locale Support (-l / <locale>:<name>)
uv run normify -n math "20 out of 20 and twenty point five"
# -> 20/20 and 20.5

uv run normify -l it-IT -n math "venti su venti e due virgola cinque"
# -> 20/20 e 2.5

uv run normify -n zh:math "二十点五和二十比二十"
# -> 20.5和20/20

uv run normify -l fr-FR -n phone "plus trente-trois un deux trois quatre cinq six sept huit neuf"
# -> +33 1 23 45 67 89

uv run normify -l de-DE -n address "hauptstraße 12 wohnung 4"
# -> Hauptstr. 12 Whg. 4

uv run normify -l es-ES -n identifiers "código a b c guion uno dos tres"
# -> código ABC-123

uv run normify -n advanced_math "three point two times ten to the negative six and square root of x"
# -> 3.2e-6 and √(x)

uv run normify -n chemistry "H two O, carbon dioxide, Fe 3 plus at standard temperature and pressure"
# -> H2O, CO2, Fe3+ at STP

uv run normify -n data_science "p-value less than zero point zero five, learning rate 1 e minus 4 for llm"
# -> p < 0.05, lr=1e-4 for LLM

# 3. Custom Pipelines (-n order preserved) & Preset Composition (-p + -n)
uv run normify -l it-IT -n acoustic -n math "venti su diciamo forse venti e due virgola cinque"
# -> 20/20 e 2.5

uv run normify -n math -n path/to/custom.py "minus twenty"

# 4. Real-Time Streaming (-s via StreamingBuffer; :q or :d or Ctrl-D to quit TTY)
cat transcript.txt | uv run normify -s -p dictation
uv run normify -s -n math

# 5. Structured JSON Audit Output (--spans / --json) for Batch & Streaming NDJSON
uv run normify -n math --json "twenty out of twenty"
# -> {"input": "twenty out of twenty", "normalized": "20/20", "locale": "en", "spans": [{"kind": "ratio", ..., "normalizer": "math", "stage": "stage1", "formatted": "20/20"}]}
cat transcript.txt | uv run normify -s -p dictation --spans

# 6. Sequence Normalizer Matcher (--sequences: built-in names or JSON file)
uv run normify -p dictation --sequences dims --spans "The box is 20 centimeters by 30 centimeters"
# -> normalized: "The box is 20 cm by 30 cm" + SequenceMatchSpan roles {"width": "20 cm", "height": "30 cm"}
uv run normify -n units --sequences rules.json --spans "The triangle is 20 centimeters per 30 centimeters"
# -> normalized: "The triangle is 20 cm per 30 cm" + SequenceMatchSpan roles {"base": "20 cm", "sides": "30 cm"}

# 7. Stage 2 Corpus Memory, Template Generalization & Self-Learning
uv run normify teach -l en-US -n money "twenty smackers" '$20'
uv run normify learned -l en-US -n money
uv run normify edit -l en-US -n money "twenty smackers" "twenty smackers" '£20'
uv run normify forget -l en-US -n money "twenty smackers"
uv run normify -n money --fallback memory --json "costs thirty smackers"
# -> normalized: "costs $30" (Stage 2 template "{num_0} smackers", confidence: 0.95)
uv run normify induce -l en-US -n money

# 8. CLI Discovery & Direct File Input
uv run normify list presets
uv run normify list normalizers -l en-US
uv run normify list locales --json
uv run normify -p dictation -i transcript.txt
```

## Pipeline Presets (`-p` / `--preset`)

Presets expand in **`CANONICAL_NORMALIZER_ORDER`** (highest contextual specificity -> general `math` -> `punctuation`) so normalizers never collide. Explicit `-n` flags *without* `-p` preserve your exact user-specified order; combining `-p` with extra `-n` merges built-ins in canonical order and appends custom `.py` modules at the end.

| Preset | Included Normalizers (Canonical Order) | Intended Use |
| :--- | :--- | :--- |
| `dictation` | `acoustic`, `email_url`, `phone`, `address`, `datetime`, `ranges`, `money`, `units`, `ordinals`, `math`, `punctuation` | General voice-to-text & meeting transcripts (excludes domain-heavy `software_engineer`/`advanced_math`/`physics`/`chemistry` to avoid prose false positives) |
| `clinical` | `acoustic`, `clinical`, `schedule`, `datetime`, `ranges`, `units`, `math`, `punctuation` | Medical notes, vitals, anatomical levels & dosing schedules |
| `dev` | `acoustic`, `email_url`, `identifiers`, `software_engineer`, `data_science`, `ranges`, `math`, `punctuation` | Developer dictation, code reviews & technical standups |
| `stem` | `acoustic`, `data_science`, `advanced_math`, `physics`, `chemistry`, `ranges`, `units`, `math`, `punctuation` | Scientific, data science, math, physics & chemistry lectures/notes |
| `all` | All 19 built-ins (`acoustic`, `email_url`, `phone`, `address`, `datetime`, `clinical`, `schedule`, `ranges`, `money`, `units`, `ordinals`, `identifiers`, `software_engineer`, `data_science`, `advanced_math`, `physics`, `chemistry`, `math`, `punctuation`) | Full-coverage normalization |

Set `NORMIFY_DEFAULT_PRESET=dictation` (or any preset) in `.env` to apply a preset automatically when neither `-n` nor `-p` is passed.

## Creating a Custom Normalizer

> See [recipes/jira/](recipes/jira/README.md) for a complete, ready-to-run custom normalizer + sibling `.corpus.jsonl` + `SequenceRule` (`jira.sequences.json`) recipe.

### 1. Minimal Custom Module (`-n path/to/my_norm.py`)

Any Python file exporting `normalize(text: str) -> str` (or a `Normalizer` instance) works directly with `-n` and automatically inherits Stage 2 `CorpusMemory` + `normify teach` when `--fallback memory` is enabled:

```python
# my_norm.py
def normalize(text: str) -> str:
    return text.replace("k8s", "Kubernetes")
```

```bash
uv run normify -n my_norm.py "deploying to k8s"
# -> deploying to Kubernetes

uv run normify teach -l en-US -n my_norm.py "argo cd" "Argo CD"
uv run normify -n my_norm.py --fallback memory "deploying to k8s with argo cd"
# -> deploying to Kubernetes with Argo CD
```

### 2. Custom Module with Declared `corpus` & `extract_spans()`

Export `corpus` (or a sibling `my_norm.corpus.json` / `CORPUS_PATH`) to seed Stage 2 memory, and implement `extract_spans(text)` on a `BaseSpan`-compatible normalizer class to participate in `--spans` / `--json` audit output:

```python
# my_domain.py
import re
from typing import Literal
from normify.normalizer import Normalizer
from normify.normalizers import BaseSpan


class TicketSpan(BaseSpan):
    kind: Literal["ticket"] = "ticket"
    ticket_id: str

    def format(self) -> str:
        return f"JIRA-{self.ticket_id}"


class TicketNormalizer:
    def extract_spans(self, text: str) -> list[TicketSpan]:
        return [
            TicketSpan(start=m.start(), end=m.end(), ticket_id=m.group(1))
            for m in re.finditer(r"\bticket\s+(\d+)\b", text, re.IGNORECASE)
        ]

    def __call__(self, text: str) -> str:
        return re.sub(r"\bticket\s+(\d+)\b", r"JIRA-\1", text, flags=re.IGNORECASE)


corpus = [("prod db", "Production DB")]
normalizer = Normalizer("ticket", TicketNormalizer(), corpus=corpus, label="Jira Tickets")
```

```bash
uv run normify -n my_domain.py --fallback memory --json "fix ticket 404 on prod db"
```

### Supported Locales

`en-US` (default), `en-GB`, `it-IT`, `fr-FR`, `de-DE`, `es-ES`, `zh-CN`.

## Built-in Math Normalizers

Each locale under `src/normify/normalizers/<locale>/math.py` is powered by `BaseMathNormalizer` and `MathLocaleConfig` (exported from `normify.normalizers`):

- **Spoken & compound numbers**: `"two hundred and forty five"` -> `245`, `"ventuno"` -> `21`, `"quatre-vingt-dix"` -> `90`, `"einundzwanzig"` -> `21`, `"一万两千三百四十五"` -> `12345`
- **Decimals (spoken, mixed & compound)**: `"twenty point five"`, `"20 point five"`, `"20 point 5"` -> `20.5`, `"due virgola venticinque"` / `"two point twenty five"` -> `2.25`, `"二十点五"` -> `20.5`
- **Ratios, percentages & exponentials**: `"20 out of 20"`, `"twenty slash twenty"`, `"venti su venti"`, `"二十比二十"` -> `20/20`; `"twenty percent"` / `"due virgola cinque per cento"` / `"百分之二十"` -> `20%` / `2.5%`; `"two to the power of three"` / `"ten to the minus two"` / `"three squared"` / `"十的负二次方"` -> `2^3` / `10^-2` / `3^2`
- **Signs (prose-safe)**: `"minus one eighty"` -> `-180`, `"meno venti"` -> `-20`, `"负二十五"` -> `-25` (while `"plus shipping"`, `"più tardi"`, `"más tarde"` stay untouched)

### Extending `BaseMathNormalizer`

Locale configs (`MathLocaleConfig`, `FractionConfig`, `AcousticLocaleConfig`) are validated Pydantic models, and `BaseMathNormalizer` exposes `extract_spans()` and `format_span()` over typed span schemas (`RatioSpan`, `DecimalSpan`, `IntegerSpan`, `SignedSpan`):

```python
from normify.normalizers import BaseMathNormalizer, NormalizedSpan, RatioSpan
from normify.normalizers.en_us.math import CONFIG as EN_CONFIG


class CustomMathNormalizer(BaseMathNormalizer):
    def format_span(self, span: NormalizedSpan) -> str:
        if isinstance(span, RatioSpan):
            return f"{span.numerator} per {span.denominator}"
        return super().format_span(span)
```

## Built-in Acoustic Repair Normalizers

Each locale under `src/normify/normalizers/<locale>/acoustic.py` is powered by `BaseAcousticNormalizer` and `AcousticLocaleConfig` (exported from `normify.normalizers`) with 20+ `fillers`, `hedges`, `correction_markers`, and context-anchored `homophone_rules` per locale, and can be piped before any downstream normalizer (`-n acoustic -n math`):

- **Elongations & partial stutters**: `"ehhhm"` -> stripped, `"v- venti"` -> `"venti"`, `"嗯嗯嗯"` -> `"嗯"` -> stripped
- **Self-corrections / backtracking**: `"venti, no scusa, trenta"` -> `"trenta"`, `"twenty, wait no, thirty"` -> `"thirty"`, `"二十，不对，三十"` -> `"三十"`
- **Filled pauses & discourse hedges**: `"venti su diciamo forse venti e due virgola cinque"` -> `"venti su venti e due virgola cinque"` (and `20/20 e 2.5` when piped to `math`)
- **Word stutter collapse (number-safe)**: `"su su"` -> `"su"`, while preserving `"twenty twenty"` for `math`
- **Context-anchored ASR homophones**: `"minus to"` -> `"minus two"`, `"deux sans"` -> `"deux cents"`, `"zwo"` -> `"zwei"`, `"二十电五"` -> `"二十点五"`

### Extending `BaseAcousticNormalizer`

```python
from normify.normalizers import AcousticLocaleConfig, BaseAcousticNormalizer
from normify.normalizers.it_it.acoustic import CONFIG as IT_ACOUSTIC_CONFIG


class StrictAcousticNormalizer(BaseAcousticNormalizer):
    def normalize(self, text: str) -> str:
        return super().normalize(text).replace("...", "").strip()
```

### Dynamic Runtime Registries (Locales, Normalizers, Presets & Sequences)

Every core registry in `normify` is dynamic and thread-safe, so Python apps and plug-and-play FastAPI hosts (`mount_normify`) can extend locales (including multi-hop regional inheritance), locale-scoped normalizers, custom presets, and named sequences at startup:

```python
import normify
from normify import Normalizer, SequenceRule, SequenceStep

# 1. Register a regional locale (inherits en-GB -> en-US) or a brand-new BCP-47 locale
normify.register_locale(
    "en-AU",
    parent="en-GB",
    normalizers={"money": au_money},
    label="en-AU — English (Australia)",
)

# 2. Register a global or locale-scoped normalizer override (with optional UI display label)
normify.register_normalizer(Normalizer("legal_case", legal_case_fn, label="Legal Cases"))
normify.register_normalizer(Normalizer("money", custom_gb_money), locale="en-GB")

# 3. Register a custom preset & named sequence (auto-exposed with labels on FastAPI & Workbench)
normify.register_preset(
    "legal",
    ["acoustic", "datetime", "money", "legal_case", "punctuation"],
    label="Legal",
)
normify.register_sequence("invoice_due", build_invoice_due, label="Invoice Due")

# 4. Optional: override any built-in UI label without changing canonical CLI/API IDs
normify.set_normalizer_label("email_url", "Emails & Links")
normify.set_sequence_label("dims", "Box Dimensions")
normify.set_preset_label("dev", "Engineering")
```

Matching teardown helpers (`unregister_locale`, `unregister_normalizer`, `unregister_preset`, `unregister_sequence`), label readers (`normalizer_labels`, `preset_labels`, `sequence_labels`), and live introspection (`supported_locales`, `supported_presets`, `builtin_sequence_names`) are also exported from top-level `normify`. Canonical `snake_case` IDs always remain the wire contract for CLI flags, REST/WebSocket payloads, and Python SDK calls.

For complete, copy-pasteable extensibility recipes (custom normalizers, UI display labels, multi-hop regional locales, new languages, custom presets & sequences, learned memory, FastAPI/WebSocket auth embedding, and streaming), see **[DEVELOPER_GUIDE.md](./DEVELOPER_GUIDE.md)**.

## Built-in Units & Currencies Normalizers

Each locale under `src/normify/normalizers/<locale>/units.py` is powered by `BaseUnitsNormalizer`, `UnitsLocaleConfig`, and `UnitSpan(BaseSpan)` (exported from `normify.normalizers`) and pipes cleanly after `math` (`-n math -n units`):

- **Currencies**: `"100 dollars"` -> `"$100"`, `"50 euro"` -> `"€50"`, `"100美元"` -> `"$100"` (`$`, `€`, `£`, `¥`, `CHF`, `₹`, `₩`, `₿`)
- **Speed, Length, Area, Volume, Mass, Time**: `"100 kilometers per hour"` -> `"100 km/h"`, `"200 square meters"` -> `"200 m²"`, `"500 milliliters"` -> `"500 mL"`, `"75 kilograms"` -> `"75 kg"`, `"15 minutes"` -> `"15 min"`
- **Temperature, Digital, Energy/Power, Pressure, Frequency, Electrical & Clinical**: `"37 degrees celsius"` -> `"37°C"`, `"16 gigabytes"` -> `"16 GB"`, `"500 kilowatt hours"` -> `"500 kWh"`, `"32 pounds per square inch"` -> `"32 psi"`, `"2.4 gigahertz"` -> `"2.4 GHz"`, `"220 volts"` -> `"220 V"`, `"72 beats per minute"` -> `"72 bpm"`

## Built-in Money Normalizers

Each locale under `src/normify/normalizers/<locale>/money.py` is powered by `BaseMoneyNormalizer`, `MoneyLocaleConfig`, and `MoneySpan(BaseSpan)` (exported from `normify.normalizers`) and pipes cleanly after `math` (`-n math -n money`):

- **Major + minor**: `"2 dollars and 5 cents"` -> `"$2.05"`, `"2 euro e 5 centesimi"` -> `"€2.05"`, `"2 euros et 5 centimes"` -> `"€2.05"`, `"2 euro und 5 cent"` -> `"€2.05"`, `"2 dólares y 5 centavos"` -> `"$2.05"`, `"2元5角3分"` / `"2块5毛"` -> `"¥2.53"` / `"¥2.50"`
- **Standalone minor & plain/signed currencies**: `"50 cents"` -> `"$0.50"`, `"50 centesimi"` -> `"€0.50"`, `"-20 euros"` -> `"-€20"`

## Built-in Datetime Normalizers

Each locale under `src/normify/normalizers/<locale>/datetime.py` is powered by `BaseDatetimeNormalizer`, `DatetimeLocaleConfig`, `DateSpan(BaseSpan)`, and `TimeSpan(BaseSpan)` (exported from `normify.normalizers`) and pipes cleanly after `math` (`-n math -n datetime`):

- **Locale-native defaults**:
  - `en`: `MM/DD/YYYY` + `12h` (`"November 6th, 2026"` -> `"11/06/2026"`, `"quarter past 4 pm"` -> `"4:15 PM"`)
  - `it` / `fr` / `es`: `DD/MM/YYYY` + `24h` (`"6 novembre 2026"` -> `"06/11/2026"`, `"16 e mezza"` -> `"16:30"`, `"5 heures moins le quart"` -> `"04:45"`)
  - `de`: `DD.MM.YYYY` + `24h` (`"6. November 2026"` -> `"06.11.2026"`, `"halb 5"` -> `"04:30"`)
  - `zh`: `YYYY-MM-DD` + `24h` (`"2026年11月6日"` -> `"2026-11-06"`, `"下午4点15分"` -> `"16:15"`)
- **Configurable formatting**: Override globally via `NORMIFY_DATE_FORMAT` / `NORMIFY_TIME_FORMAT` or per locale via `NORMIFY_DATE_FORMATS` / `NORMIFY_TIME_FORMATS` (`locale`, `iso`, `dmy`, `mdy`, `dmy_dot`, `12h`, `24h`, or `strftime`).

## Built-in Schedule Normalizers

Each locale under `src/normify/normalizers/<locale>/schedule.py` is powered by `BaseScheduleNormalizer`, `ScheduleLocaleConfig`, and `ScheduleSpan(BaseSpan)` (exported from `normify.normalizers`) and pipes cleanly after `math` / `units` (`-n math -n units -n schedule`):

- **Frequencies**: `"once a day"` / `"una volta al giorno"` / `"每日一次"` -> `"QD"`, `"twice a day"` -> `"BID"`, `"three times a day"` -> `"TID"`, `"four times a day"` -> `"QID"`, `"as needed"` -> `"PRN"`, `"at bedtime"` -> `"QHS"`
- **Intervals**: `"every 8 hours"` / `"ogni 8 ore"` / `"toutes les 8 heures"` / `"alle 8 Stunden"` / `"cada 8 horas"` / `"每8小时"` -> `"q8h"`
- **Routes**: `"by mouth"` / `"orally"` -> `"PO"`, `"intravenously"` -> `"IV"`, `"intramuscularly"` -> `"IM"`, `"subcutaneously"` -> `"SC"`, `"sublingually"` -> `"SL"`

## Built-in Punctuation Normalizers

Each locale under `src/normify/normalizers/<locale>/punctuation.py` is powered by `BasePunctuationNormalizer`, `PunctuationLocaleConfig`, and `PunctuationSpan(BaseSpan)` (exported from `normify.normalizers`) and pipes cleanly at the end of a pipeline (`-n math -n money -n punctuation`):

- **Attach-left & compound marks**: `"hello comma world question mark"` -> `"hello, world?"`, `"ciao virgola come stai punto interrogativo"` -> `"ciao, come stai?"`, `"uno punto e virgola due"` -> `"uno; due"`, `"你好 逗号 谢谢 句号"` -> `"你好，谢谢。"`
- **Brackets, quotes & line breaks**: `"open parenthesis test close parenthesis"` -> `"(test)"`, `"open quote hi close quote"` -> `'"hi"'`, `"new line"` / `"a capo"` -> `"\n"`, `"new paragraph"` / `"nuovo paragrafo"` -> `"\n\n"`

## Built-in Email & URL Normalizers

Each locale under `src/normify/normalizers/<locale>/email_url.py` is powered by `BaseEmailUrlNormalizer`, `EmailUrlLocaleConfig`, `EmailSpan(BaseSpan)`, and `UrlSpan(BaseSpan)` (exported from `normify.normalizers`):

- **Spoken emails**: `"john dot smith at gmail dot com"` -> `"john.smith@gmail.com"`, `"mario trattino rossi chiocciola azienda punto it"` -> `"mario-rossi@azienda.it"`, `"jean underscore dupont arobase exemple point fr"` -> `"jean_dupont@exemple.fr"`
- **Spoken URLs & domains**: `"h t t p s colon slash slash example dot org slash docs"` -> `"https://example.org/docs"`, `"www dot example dot com slash api"` -> `"www.example.com/api"`, `"docs dot python dot org"` -> `"docs.python.org"`

## Built-in Ordinals Normalizers

Each locale under `src/normify/normalizers/<locale>/ordinals.py` is powered by `BaseOrdinalsNormalizer`, `OrdinalsLocaleConfig`, and `OrdinalSpan(BaseSpan)` (exported from `normify.normalizers`) and composes cleanly with `datetime` (`-n ordinals -n datetime`):

- **English & European**: `"twenty-first century"` -> `"21st century"`, `"il primo piano"` / `"la prima volta"` -> `"il 1° piano"` / `"la 1ª volta"`, `"le premier jour"` / `"la première fois"` -> `"le 1er jour"` / `"la 1re fois"`, `"der erste Tag"` -> `"der 1. Tag"`, `"el vigésimo primero"` -> `"el 21°"`
- **Chinese**: `"第一名"` -> `"第1名"`, `"第二十一次"` -> `"第21次"`, `"第一百页"` -> `"第100页"`

## Built-in Clinical & Vitals Normalizers

Each locale under `src/normify/normalizers/<locale>/clinical.py` is powered by `BaseClinicalNormalizer`, `ClinicalLocaleConfig`, `VitalSpan`, `AnatomyLevelSpan`, and `ClinicalTermSpan` (exported from `normify.normalizers`):

- **Vitals**: `"blood pressure 120 over 80"` -> `"BP 120/80 mmHg"`, `"oxygen saturation 98%"` -> `"SpO2 98%"`, `"heart rate 72 bpm"` -> `"HR 72 bpm"`, `"respiratory rate 16"` -> `"RR 16/min"`, `"temp 38.5°C"` -> `"Temp 38.5°C"`
- **Spinal levels & clinical terms**: `"L4 to L5"` -> `"L4-L5"`, `"C5 à C6"` -> `"C5-C6"`, `"complete blood count"` / `"emocromo completo"` / `"血常规"` -> `"CBC"`, `"electrocardiogram"` -> `"ECG"`, `"magnetic resonance imaging"` -> `"MRI"`

## Built-in Ranges Normalizers

Each locale under `src/normify/normalizers/<locale>/ranges.py` is powered by `BaseRangesNormalizer`, `RangesLocaleConfig`, and `RangeSpan(BaseSpan)` (exported from `normify.normalizers`):

- **Numeric, currency & unit ranges**: `"from 10 to 20"` / `"between 5 and 10"` -> `"10-20"` / `"5-10"`, `"it costs about 10 to $20"` -> `"it costs about $10-$20"`, `"from 10 to 20 kg"` -> `"10-20 kg"`, `"between 10 and 20%"` -> `"10-20%"`, `"from 37 to 39°C"` -> `"37-39°C"`
- **Weekday & time ranges**: `"Monday through Friday"` -> `"Mon-Fri"`, `"da lunedì a venerdì"` -> `"Lun-Ven"`, `"Montag bis Freitag"` -> `"Mo-Fr"`, `"周一到周五"` -> `"周一-周五"`, `"from 09:00 to 17:00"` -> `"09:00-17:00"`

## Built-in Advanced Math Normalizers

Each locale under `src/normify/normalizers/<locale>/advanced_math.py` is powered by `BaseAdvancedMathNormalizer`, `AdvancedMathLocaleConfig`, `ScientificNotationSpan`, `MathOperatorSpan`, `MathFunctionSpan`, `GreekSymbolSpan`, and `CalculusSpan` (exported from `normify.normalizers`):

- **Scientific notation & operators**: `"three point two times ten to the negative six"` -> `"3.2e-6"`, `"ten to the negative nine"` -> `"10^-9"`, `"x greater than or equal to five"` -> `"x ≥ 5"`, `"pi approximately equal to 3.14"` -> `"π ≈ 3.14"`
- **Roots, logs, trig, calculus & Greek**: `"square root of x"` -> `"√(x)"`, `"natural log of x"` -> `"ln(x)"`, `"sine of theta"` -> `"sin(θ)"`, `"integral from zero to pi"` -> `"∫_0^π"`, with `non_math_contexts` negative guards so prose (`"alpha version"`, `"root cause"`, `"log in"`) stays untouched

## Built-in Software Engineer Normalizers

Each locale under `src/normify/normalizers/<locale>/software_engineer.py` is powered by `BaseSoftwareEngineerNormalizer`, `SoftwareEngineerLocaleConfig`, `IdentifierCaseSpan`, `FilePathSpan`, `CliFlagSpan`, `DevRefSpan`, `CodeOperatorSpan`, and `TechAcronymSpan` (exported from `normify.normalizers`):

- **Casing & paths**: `"snake case user id"` -> `"user_id"`, `"camel case get user name"` -> `"getUserName"`, `"pascal case corpus memory"` -> `"CorpusMemory"`, `"kebab case advanced math"` -> `"advanced-math"`, `"src slash normify slash cli dot py"` -> `"src/normify/cli.py"`, `"dot env"` -> `".env"`
- **CLI flags, refs, operators & acronyms**: `"dash dash fallback"` -> `"--fallback"`, `"localhost colon 8000"` -> `"localhost:8000"`, `"version 0 dot 26 dot 0"` -> `"v0.26.0"`, `"pull request 142"` -> `"PR #142"`, `"double equals"` -> `"=="`, `"a p i"` -> `"API"`, `"g r p c"` -> `"gRPC"`

## Built-in Phone Normalizers

Each locale under `src/normify/normalizers/<locale>/phone.py` is powered by `BasePhoneNormalizer`, `PhoneLocaleConfig`, and `PhoneSpan(BaseSpan)` (exported from `normify.normalizers`):

- **Spoken digits, multipliers, country codes & extensions**: `"plus one five five five zero one nine two extension four"` -> `"+1 555-0192 ext. 4"`, `"più trentanove zero due uno due tre quattro cinque sei sette otto"` -> `"+39 02 1234 5678"`, `"double five five zero one nine two"` -> `"555-0192"`
- **Per-locale formatting**: Controlled via `PhoneLocaleConfig.format_style`, `NORMIFY_PHONE_FORMAT`, and `NORMIFY_PHONE_FORMATS` (e.g. `en=e164,it=locale`)

## Built-in Physics Normalizers

Each locale under `src/normify/normalizers/<locale>/physics.py` is powered by `BasePhysicsNormalizer`, `PhysicsLocaleConfig`, `CompoundUnitSpan`, `PrefixedUnitSpan`, and `PhysicsConstantSpan` (exported from `normify.normalizers`):

- **Compound & prefixed SI units**: `"nine point eight one meters per second squared"` -> `"9.81 m/s^2"`, `"five newtons per square meter"` -> `"5 N/m^2"`, `"five megaelectronvolts"` -> `"5 MeV"`, `"ten microcoulombs"` -> `"10 µC"`, `"twenty nanotesla"` -> `"20 nT"`, `"fifty ohms"` -> `"50 Ω"`
- **Physical constants**: `"speed of light"` -> `"c"`, `"planck's constant"` -> `"h"`, `"boltzmann constant"` -> `"k_B"`, `"avogadro's number"` -> `"N_A"` with `non_physics_contexts` guards (`"nikola tesla"`, `"tesla model 3"`, `"second place"`)

## Built-in Address Normalizers

Each locale under `src/normify/normalizers/<locale>/address.py` is powered by `BaseAddressNormalizer`, `AddressLocaleConfig`, `AddressSpan`, and `StreetUnitSpan` (exported from `normify.normalizers`):

- **Street types, compass & units**: `"123 north main street apartment 4b"` -> `"123 N Main St Apt 4B"`, `"via roma 12 interno 3"` -> `"Via Roma 12 Int. 3"`, `"15 rue de la paix bâtiment a"` -> `"15 Rue de la Paix Bât. A"`, `"hauptstraße 12 wohnung 4"` -> `"Hauptstr. 12 Whg. 4"`, `"calle mayor 8 piso 2"` -> `"C/ Mayor 8 Piso 2"`, `"建国路 88 号 3 单元 402 室"` -> `"建国路88号 3单元402室"`

## Built-in Identifiers Normalizers

Each locale under `src/normify/normalizers/<locale>/identifiers.py` is powered by `BaseIdentifiersNormalizer`, `IdentifiersLocaleConfig`, `AcronymSpan`, and `SerialCodeSpan` (exported from `normify.normalizers`):

- **Acronyms, NATO codes & serials**: `"p d f"` -> `"PDF"`, `"u s a"` -> `"USA"`, `"alpha bravo three"` -> `"AB3"`, `"a b c dash one two three"` -> `"ABC-123"` with `non_identifier_contexts` guards (`"i see a cat"`, `"alpha version"`, `"delta airlines"`)

## Built-in Chemistry Normalizers

Each locale under `src/normify/normalizers/<locale>/chemistry.py` is powered by `BaseChemistryNormalizer`, `ChemistryLocaleConfig`, `ChemicalFormulaSpan`, `ConcentrationSpan`, and `IonIsotopeSpan` (exported from `normify.normalizers`):

- **Formulas, concentrations, ions & isotopes**: `"H two O"` -> `"H2O"`, `"carbon dioxide"` -> `"CO2"`, `"sulfuric acid"` -> `"H2SO4"`, `"five molar"` -> `"5 M"`, `"p h seven point four"` -> `"pH 7.4"`, `"Fe 3 plus"` -> `"Fe3+"`, `"carbon fourteen at standard temperature and pressure"` -> `"C-14 at STP"` with `non_chemistry_contexts` guards (`"glass of water"`, `"table salt"`, `"molar tooth"`)

## Built-in Data Science Normalizers

Each locale under `src/normify/normalizers/<locale>/data_science.py` is powered by `BaseDataScienceNormalizer`, `DataScienceLocaleConfig`, `StatMetricSpan`, `HyperparamSpan`, and `MlAcronymSpan` (exported from `normify.normalizers`):

- **Statistics, hyperparameters & ML acronyms**: `"p-value less than zero point zero five"` -> `"p < 0.05"`, `"r squared equals 0.94"` -> `"R² = 0.94"`, `"95% confidence interval"` -> `"95% CI"`, `"learning rate 1 e minus 4 batch size 32"` -> `"lr=1e-4 batch_size=32"`, `"llm with lora and fp16"` -> `"LLM with LoRA and FP16"` with `non_data_science_contexts` guards (`"a fresh batch of cookies"`, `"high precision Swiss watch"`, `"recall the meeting"`)

## Configuration (`NORMIFY_*`)

Environment settings are managed via `pydantic-settings` (`NormifySettings` / `get_settings()` in `src/normify/api/settings.py`) and can be set in `.env` (see [.env.example](.env.example)):

| Variable | Default | Description |
| :--- | :--- | :--- |
| `NORMIFY_DEFAULT_LOCALE` | `en-US` | Default BCP-47 locale (`en-US`, `en-GB`, `it-IT`, `fr-FR`, `de-DE`, `es-ES`, `zh-CN`) |
| `NORMIFY_DEFAULT_PRESET` | `unset` | Optional default pipeline preset (`dictation`, `clinical`, `dev`, `stem`, `all`) |
| `NORMIFY_LOGGING_ENABLED` | `true` | Enable or disable `NormifyLogger` (`1/0/true/false/yes/no`) |
| `NORMIFY_LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |
| `NORMIFY_LOG_FORMAT` | `%(asctime)s [%(levelname)s] %(name)s: %(message)s` | Python `logging.Formatter` format string |
| `NORMIFY_DATE_FORMAT` | `locale` | Global date format override (`locale`, `iso`, `dmy`, `mdy`, `dmy_dot`, or `strftime`) |
| `NORMIFY_TIME_FORMAT` | `locale` | Global time format override (`locale`, `12h`, `24h`, or `strftime`) |
| `NORMIFY_DATE_FORMATS` | `{}` | Per-locale date overrides (JSON or `en=dmy,zh=iso`) |
| `NORMIFY_TIME_FORMATS` | `{}` | Per-locale time overrides (JSON or `en=24h`) |
| `NORMIFY_PHONE_FORMAT` | `unset` | Global phone format override (`locale` or `e164`) |
| `NORMIFY_PHONE_FORMATS` | `{}` | Per-locale phone overrides (JSON or `en=e164,it=locale`) |
| `NORMIFY_FALLBACK_MODE` | `off` | Adaptive Stage 2 corpus memory fallback (`off` or `memory`) |
| `NORMIFY_LEARNED_DIR` | `~/.normify/learned` | User-learned JSONL directory for `normify teach` |
| `NORMIFY_MAX_LEARNED_FILE_BYTES` | `1048576` | Maximum byte size per user-learned JSONL file (`1024`–`100000000`) |
| `NORMIFY_FALLBACK_FUZZY_THRESHOLD` | `0.88` | Minimum fuzzy similarity ratio in `[0.5, 1.0]` for `CorpusMemory` |
| `NORMIFY_SEQUENCES_FILE` | `unset` | Optional default JSON file of `SequenceRule` patterns |
| `NORMIFY_API_NAMESPACE` | `normify` | FastAPI route namespace (`/api/<namespace>/<version>/...`) |
| `NORMIFY_API_VERSION` | `v1` | FastAPI route version (`/api/<namespace>/<version>/...`) |
| `NORMIFY_HOST` | `127.0.0.1` | Bind host for `normify serve` |
| `NORMIFY_PORT` | `8000` | Bind port for `normify serve` |
| `NORMIFY_CORS_ORIGINS` | `[]` | Allowed CORS origins (comma-separated or JSON list; empty = disabled) |
| `NORMIFY_INCLUDE_LEARNED` | `true` | Expose `/teach`, `/induce`, and `/learned` routes (`false` in public mode) |
| `NORMIFY_ALLOW_CUSTOM_SEQUENCES` | `true` | Allow inline client `SequenceRule` regexes (`false` allows built-in names only) |
| `NORMIFY_MAX_TEXT_CHARS` | `100000` | Maximum input text length for `/normalize` and `/ws/stream` (`10000` in public bundle) |
| `NORMIFY_RATE_LIMIT_ENABLED` | `false` | Enable in-app sliding-window rate limiting on `/normalize`, `/teach`, `/learned`, and `/induce` (`429` + `Retry-After`) |
| `NORMIFY_RATE_LIMIT_REQUESTS` | `60` | Maximum rate-limited requests per IP within `NORMIFY_RATE_LIMIT_WINDOW_SECONDS` |
| `NORMIFY_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding rate-limit window duration in seconds |
| `NORMIFY_WS_MAX_CONNECTIONS_PER_IP` | `3` | Maximum concurrent `/ws/stream` connections per client IP |
| `NORMIFY_WS_MAX_TOTAL_CONNECTIONS` | `50` | Maximum global concurrent `/ws/stream` connections |
| `NORMIFY_WS_IDLE_TIMEOUT_SECONDS` | `60` | Idle receive timeout in seconds before closing `/ws/stream` |
| `NORMIFY_WS_MAX_MESSAGES_PER_SECOND` | `15` | Per-socket frame rate cap on `/ws/stream` |
| `NORMIFY_TRUST_CF_HEADERS` | `false` | Read `CF-Connecting-IP` for rate-limit keying when behind Cloudflare |
| `NORMIFY_API_DOCS_ENABLED` | `true` | Expose FastAPI `/docs`, `/redoc`, and `/openapi.json` (set `false` in production containers) |
| `NORMIFY_SERVE_STATIC_DIR` | `unset` | Optional built Vite directory served on the same origin with SPA fallback |
| `NORMIFY_CONTACT_ENABLED` | `false` | Opt-in Contact Modal endpoints (`GET /contact/token`, `POST /contact`) |
| `NORMIFY_RESEND_API_KEY` | `""` | Resend API key for dispatching Contact Modal emails |
| `NORMIFY_CONTACT_TO_EMAIL` | `""` | Recipient email address for Contact Modal submissions |
| `NORMIFY_CONTACT_FROM_EMAIL` | `normify.dev <noreply@normify.dev>` | Verified Resend sender address for Contact Modal emails |
| `NORMIFY_CONTACT_HMAC_SECRET` | ephemeral | HMAC-SHA256 secret signing Contact Modal nonces |
| `NORMIFY_CONTACT_RATE_LIMIT_REQUESTS` | `5` | Max Contact Modal submissions per IP per window |
| `NORMIFY_CONTACT_RATE_LIMIT_WINDOW_SECONDS` | `900` | Sliding rate-limit window (seconds) for Contact Modal submissions |

### Python SDK & Plug-and-Play FastAPI Service

Use the in-process Python SDK directly (zero FastAPI dependency required):

```python
import normify

text = normify.normalize("twenty out of twenty", normalizers=("math",))
result = normify.normalize_with_spans("Call five five five zero one nine two", preset="dictation")
```

Or expose HTTP & WebSocket endpoints (default prefix `/api/normify/v1`) standalone or mounted into an existing FastAPI app with your own auth:

```bash
# Install with FastAPI + WebSocket extras from releases.normify.dev
uv pip install --extra-index-url https://releases.normify.dev/simple/ "normify[api]"
normify serve --host 127.0.0.1 --port 8000

# Or from a local source checkout:
# uv sync --extra api && uv run normify serve --host 127.0.0.1 --port 8000
```

```python
from fastapi import FastAPI
from normify.api import mount_normify

app = FastAPI()
mount_normify(app, auth_dependency=my_auth_check, websocket_auth=my_ws_auth)
```

### Sequence Normalizer Matcher (`--sequences`, `SequenceRule`)

Compose built-in normalizers with cue-anchored, ordered `SequenceRule` definitions to extract role-labeled multi-span structures (extract-only by default when `template=None`, or inline rewrite when `template` is set):

```python
import normify

rule = normify.SequenceRule(
    name="triangle_dimensions",
    anchors=("triangle",),
    steps=(
        normify.SequenceStep(role="base", normalizers=("units",)),
        normify.SequenceStep(role="sides", normalizers=("units",), connector_before=("per",)),
    ),
)
res = normify.normalize_with_spans(
    "The triangle is 20 centimeters per 30 centimeters",
    normalizers=("units",),
    sequences=[rule],
)
# res.normalized -> "The triangle is 20 cm per 30 cm"
# sequence_match span roles -> {"base": "20 cm", "sides": "30 cm"}
```

Pass `--sequences rules.json` (repeatable across multiple files) on the CLI, set `NORMIFY_SEQUENCES_FILE=rules.json` in `.env`, or send inline `sequences` objects in `POST /api/normify/v1/normalize` and `WS /api/normify/v1/ws/stream`.

> **Note on execution order:** All loaded rules are evaluated together in a **single** `SequenceMatcher` pass (using longest-match-first overlap tie-breaking), rather than sequential multi-pass chaining where one rule's templated output feeds into a second rule. If you need true multi-stage chaining, wrap steps sequentially with `with_sequence_rules`:

```python
from normify.normalizers import SequenceRule, SequenceStep, with_sequence_rules

stage1_rule = SequenceRule(
    name="dims",
    anchors=("dims",),
    steps=(
        SequenceStep(role="w", pattern=r"\b\d+\b"),
        SequenceStep(role="h", pattern=r"\b\d+\b", connector_before=("x",)),
    ),
    template="dims({w}x{h})",
)
normalize = with_sequence_rules(lambda text: text, rules=[stage1_rule])
# normalize("dims 10 x 20") -> "dims(10x20)"
```

### Corpus Memory, Template Induction & `normify teach`

> See [CORPUS.md](CORPUS.md) for a plain-English guide to how the corpus works and checklists for adding new built-in or custom normalizers.

Enable `NORMIFY_FALLBACK_MODE=memory` (or pass `--fallback memory`) to run Stage 2 `CorpusMemory` (exact, auto-induced numeric/slot templates, and bounded fuzzy matching) strictly on gaps unclaimed by Stage 1 rules, seeded from `src/normify/corpus/<locale>/<normalizer>.jsonl` (regenerated via `make distill-corpus` / `make expand-corpus`) plus `NORMIFY_LEARNED_DIR` (defaults to `~/.normify/learned`, falling back to `.normify/learned` or system tempdir if unwritable):

```bash
normify teach -l en-US -n money "twenty smackers" '$20'
uv run normify -n money --fallback memory "costs thirty smackers"   # -> costs $30 (auto-induced {num} template)
uv run normify teach -l en-US -n money "{num} smackers" '${num}'        # explicit template
uv run normify induce -l en-US -n money                                 # induce & validate templates against negative_guard
```

### Logging

`NormifyLogger` (`normify.logger.get_logger`) wraps Python's `logging.Logger` and checks `get_settings().logging_enabled`, `log_level`, and `log_format` on every log call.

## Local Docker Compose (`normify-api` + `normify-web`)

Run both the FastAPI backend (`:8000`) and the React/Nginx frontend (`:3000`) locally with Docker Compose:

```bash
make docker-build-and-up  # Build normify-api + normify-web images and start in background
make docker-logs          # Follow container logs
make docker-down          # Stop and remove containers
```

## Development

```bash
make check         # Run ruff, mypy, pytest, web oxlint, web Vitest, and verify-wheel
make lint          # Run ruff check and ruff format --check
make format        # Auto-fix lint issues and format code with ruff
make typecheck     # Run mypy on src/normify
make test          # Run pytest
make verify-wheel  # Build dist/wheels/normify-*.whl and verify archive + isolated venv smoke tests
make benchmark     # Run Stage-1 and Stage-2 latency/throughput benchmarks across all 7 locales
make api           # Start FastAPI dev server on http://127.0.0.1:8000
make web-dev       # Start React/Vite frontend dev server on http://localhost:3000
make web-build     # Sync projectMetrics.json and build web/dist
make web-lint      # Run oxlint on web/
make web-test      # Run Vitest unit tests in web/
make e2e           # Build web/dist and run Playwright E2E tests against live FastAPI (one-time: npx --prefix web playwright install chromium)
make bump-version  # Bump SemVer across manifests (PART=patch|minor|major)
make distill-corpus  # Distill built-in corpus JSONL files from test fixtures
make expand-corpus   # Expand Stage 2 corpus & shipped templates to 3x tier floors
```
