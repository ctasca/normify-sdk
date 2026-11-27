# Normify Developer & Extensibility Guide (`DEVELOPER_GUIDE.md`)

A practical, code-first guide to extending `normify` with custom normalizers, UI display labels, new BCP-47 locales, presets, sequence rules, Stage-2 learned memory, and plug-and-play FastAPI embedding.

> **Wire Contract Rule:** All CLI flags (`-n advanced_math`, `-p dev`, `--sequences meeting_slot`), Python SDK calls, REST payloads, and WebSocket messages always use canonical `snake_case` IDs. UI display labels (`"Advanced Math"`, `"Emails & URLs"`, `"Meeting Slot"`) are purely for presentation in the Workbench and `GET /api/normify/v1/normalizers`.

---

## 0. Installation

> **License Notice:** Free for non-commercial evaluation, study, and research under [LICENSE.md](./LICENSE.md). Production and commercial/SaaS use requires a separate commercial license.

```bash
# CLI tool (globally available as `normify`)
uv tool install --extra-index-url https://releases.normify.dev/simple/ normify

# Project virtualenv (core engine)
uv pip install --extra-index-url https://releases.normify.dev/simple/ normify

# With FastAPI + WebSocket server extras
uv pip install --extra-index-url https://releases.normify.dev/simple/ "normify[api]"

# Or with standard pip
pip install --extra-index-url https://releases.normify.dev/simple/ "normify[api]"

# Verify published SHA-256 checksums
curl -fsSL https://releases.normify.dev/SHA256SUMS.txt
```

From a local source checkout (development): `uv sync --all-extras`.

---

## 1. Writing a Custom Normalizer

### Option A: Typed Span Normalizer + In-Memory Corpus + UI Label

Subclass `BaseSpan` so your normalizer emits structured, offset-aligned spans alongside normalized text:

```python
import re
from typing import Literal

import normify
from normify import Normalizer
from normify.normalizers.schemas import BaseSpan


class TicketSpan(BaseSpan):
    kind: Literal["ticket"] = "ticket"
    ticket_id: str

    def format(self) -> str:
        return f"JIRA-{self.ticket_id}"


class TicketNormalizer:
    _RE = re.compile(r"\bticket\s+(\d+)\b", re.IGNORECASE)

    def extract_spans(self, text: str) -> list[TicketSpan]:
        return [
            TicketSpan(start=m.start(), end=m.end(), ticket_id=m.group(1))
            for m in self._RE.finditer(text)
        ]

    def __call__(self, text: str) -> str:
        return self._RE.sub(r"JIRA-\1", text)


normify.register_normalizer(
    Normalizer(
        "ticket",
        TicketNormalizer(),
        corpus=(("prod db", "Production DB"),),
        label="Jira Tickets",
    )
)

res = normify.normalize_with_spans(
    "fix ticket 404 on prod db",
    locale="en-US",
    normalizers=["ticket"],
    fallback_mode="memory",
)
# res.normalized -> "fix JIRA-404 on Production DB"
```

### Option B: Standalone File Module (`-n path/to/my_norm.py`) + Sidecar Corpus

Any Python file exporting `normalize(text)` (or `normalizer`) can be loaded via CLI (`-n path/to/acme.py`) or custom locale packages. Export `LABEL` for a friendly UI label and place a sibling `.corpus.jsonl` for automatic Stage-2 memory:

```python
# acme_custom.py
LABEL = "Acme Codes"


def normalize(text: str) -> str:
    return text.replace("acme zero", "ACME-0")
```

```json
// acme_custom.corpus.jsonl
{"raw": "project phoenix", "normalized": "PRJ-PHX"}
```

```bash
uv run normify -l en-US -n acme_custom.py --fallback memory "acme zero and project phoenix"
# -> ACME-0 and PRJ-PHX
```

See [recipes/jira/README.md](./recipes/jira/README.md) for a complete multi-file recipe (`jira.py`, `jira.corpus.jsonl`, `jira.sequences.json`).

### Option C: Locale-Scoped Override

Override a normalizer for a single BCP-47 locale without affecting other locales:

```python
import normify
from normify import Normalizer
from normify.normalizers import BaseMoneyNormalizer
from normify.normalizers.en_gb.money import CONFIG as EN_GB_MONEY_CONFIG

gb_money = BaseMoneyNormalizer(
    EN_GB_MONEY_CONFIG.model_copy(
        update={
            "plain_currency_map": {
                **EN_GB_MONEY_CONFIG.plain_currency_map,
                "notes": "£",
            }
        }
    )
)

# Applies ONLY to en-GB (and locales inheriting from en-GB), never en-US
normify.register_normalizer(Normalizer("money", gb_money), locale="en-GB")
```

---

## 2. Customizing UI Display Labels

Every built-in normalizer, sequence rule, and preset ships with a curated UI label (e.g., `advanced_math` → `"Advanced Math"`, `email_url` → `"Emails & URLs"`, `meeting_slot` → `"Meeting Slot"`, `dev` → `"Developer"`). Custom items without an explicit `label` automatically humanize (`billing_codes` → `"Billing Codes"`).

```python
import normify
from normify import Normalizer, SequenceRule, SequenceStep

# Set labels at registration time
normify.register_normalizer(Normalizer("billing_codes", billing_fn, label="Billing Codes"))
normify.register_preset("legal_ops", ["money", "billing_codes"], label="Legal Ops")
normify.register_sequence(
    "order_ref",
    SequenceRule(
        name="order_ref",
        anchors=("order",),
        steps=(SequenceStep(role="id", normalizers=("math",), span_kinds=("integer",)),),
        label="Order Reference",
    ),
)

# Override any built-in or custom label at runtime
normify.set_normalizer_label("email_url", "Emails & Links")
normify.set_sequence_label("dims", "Box Dimensions")
normify.set_preset_label("dev", "Engineering")

# Inspect live label maps (also returned by GET /api/normify/v1/normalizers)
print(normify.normalizer_labels())
print(normify.sequence_labels())
print(normify.preset_labels())
```

---

## 3. Adding a New or Regional BCP-47 Locale

`normify` enforces strict BCP-47 regional locale tags (`en-US`, `en-GB`, `en-AU`, `pt-BR`, etc.).

### Multi-Hop Regional Inheritance (`en-AU` → `en-GB` → `en-US`)

Inherit DMY dates, 24-hour times, and UK units from `en-GB` (and shared domains from `en-US`) while overriding only Australian currency and Stage-2 slang:

```python
from pathlib import Path

import normify
from normify.normalizers import BaseMoneyNormalizer, CurrencyPair
from normify.normalizers.en_gb.money import CONFIG as EN_GB_MONEY_CONFIG

au_money = BaseMoneyNormalizer(
    EN_GB_MONEY_CONFIG.model_copy(
        update={
            "locale": "en-AU",
            "currency_pairs": (
                CurrencyPair(
                    symbol="A$",
                    major_words=("aussie dollars", "australian dollars"),
                    minor_words=("cents", "cent"),
                ),
                *EN_GB_MONEY_CONFIG.currency_pairs,
            ),
            "plain_currency_map": {
                **EN_GB_MONEY_CONFIG.plain_currency_map,
                "aussie dollars": "A$",
                "australian dollars": "A$",
            },
        }
    )
)

normify.register_locale(
    "en-AU",
    parent="en-GB",
    normalizers={"money": au_money},
    corpus_dir=Path("path/to/en-AU-corpus"),
    label="en-AU — English (Australia)",
    speech_lang="en-AU",
)

out = normify.normalize(
    "Pay fifty aussie dollars on March fifteenth twenty twenty six at three thirty pm",
    locale="en-AU",
    preset="dictation",
)
# -> "Pay A$50 on 15/03/2026 at 15:30"
```

### Brand-New Language Using Base Normalizer Configs (`pt-BR`)

Every built-in domain exports a Pydantic `*LocaleConfig` and `Base*Normalizer` class from `normify.normalizers`:

```python
import normify
from normify.normalizers import (
    BaseDataScienceNormalizer,
    BaseMoneyNormalizer,
    BaseScheduleNormalizer,
    CurrencyPair,
    DataScienceLocaleConfig,
    MoneyLocaleConfig,
    ScheduleLocaleConfig,
)

pt_money = BaseMoneyNormalizer(
    MoneyLocaleConfig(
        locale="pt-BR",
        currency_pairs=(
            CurrencyPair(
                symbol="R$",
                major_words=("reais", "real"),
                minor_words=("centavos", "centavo"),
            ),
        ),
        connectors=("e",),
        plain_currency_map={"reais": "R$", "real": "R$"},
    )
)

pt_ds = BaseDataScienceNormalizer(
    DataScienceLocaleConfig(
        locale="pt-BR",
        p_value_words=("valor p",),
        r_squared_words=("r quadrado",),
        chi_squared_words=("qui quadrado",),
        ci_words=("ic",),
        f1_words=("f1",),
        z_score_words=("z score",),
        comparison_map={"menor que": "<"},
        hyperparam_map={"taxa de aprendizado": "lr"},
    )
)

pt_sched = BaseScheduleNormalizer(
    ScheduleLocaleConfig(
        locale="pt-BR",
        phrase_map={"duas vezes ao dia": ("frequency", "BID")},
    )
)

normify.register_locale(
    "pt-BR",
    normalizers={"money": pt_money, "data_science": pt_ds, "schedule": pt_sched},
    label="pt-BR — Português (Brasil)",
    speech_lang="pt-BR",
)
```

---

## 4. Registering Custom Presets

Custom presets are automatically exposed across the Python SDK, CLI (`-p legal`), FastAPI (`GET /normalizers`, `POST /normalize`), and the Web Workbench dropdown:

```python
import normify

normify.register_preset(
    "legal",
    ["acoustic", "datetime", "money", "legal_case", "punctuation"],
    label="Legal",
)

# Use via SDK
normify.normalize("Invoice for fifty quid due March 15", locale="en-GB", preset="legal")

# Teardown (built-in presets cannot be unregistered)
normify.unregister_preset("legal")
```

---

## 5. Custom Sequence Rules (`SequenceRule`)

Compose multi-span structured extractions anchored by cue words using static `SequenceRule` objects, locale-aware builder callables, or JSON files:

```python
import normify
from normify import SequenceRule, SequenceStep


def build_invoice_due(locale: str) -> SequenceRule:
    return SequenceRule(
        name="invoice_due",
        label="Invoice Due",
        locale=locale,
        anchors=("invoice", "due"),
        steps=(
            SequenceStep(role="amount", normalizers=("money",), max_gap_words=6),
            SequenceStep(
                role="due_date",
                normalizers=("datetime",),
                span_kinds=("date",),
                max_gap_words=6,
            ),
        ),
        template=None,
        unordered_steps=True,
    )


normify.register_sequence("invoice_due", build_invoice_due, label="Invoice Due")

res = normify.normalize_with_spans(
    "Invoice for fifty quid due March fifteenth twenty twenty six",
    locale="en-GB",
    preset="dictation",
    sequences=["invoice_due"],
)
# Emits a SequenceMatchSpan with rule_name="invoice_due" and roles={"amount": "£50", "due_date": "15/03/2026"}
```

Named sequences registered via `register_sequence()` are allowed even when `NORMIFY_ALLOW_CUSTOM_SEQUENCES=false` in public deployments.

---

## 6. Stage-2 Learned Memory & Bracket Syntax

> **Demo Notice:** Teaching and Stage-2 learned-memory mutations are disabled on the public `normify.dev` demo (`NORMIFY_INCLUDE_LEARNED=false`) so the hosted demo stays stateless and read-only. You can use `teach`, `learned`, `induce`, and `forget` locally via the CLI, Python SDK, or your own self-hosted server with `include_learned=True` / `NORMIFY_INCLUDE_LEARNED=true`.

Teach custom phrases or ReDoS-safe literal bracket patterns at runtime (auto-inducing numeric templates on the fly):

```python
import normify

# Optional plural suffix: matches "20 head", "20 heads", and induces "{num_0} head[s?] -> £{num_0}"
normify.teach("20 head[s?]", "£20", locale="en-GB", normalizer="money")

# Optional separator choices: matches "eng 42", "eng-42", "eng dash 42"
normify.teach("eng [dash|-?] {num}", "ENG-{num}", locale="en-US", normalizer="identifiers")

# Update, induce, and forget
normify.update_learned("20 head[s?]", "20 head[s?]", "£20.00", locale="en-GB", normalizer="money")
normify.induce(locale="en-GB", normalizer="money")
normify.forget("20 head[s?]", locale="en-GB", normalizer="money")
```

See [CORPUS.md](./CORPUS.md) for the full Stage-2 matching rules and corpus expansion commands.

---

## 7. Plug-and-Play FastAPI & WebSocket Embedding

Mount `normify` into any existing FastAPI application with custom prefix, HTTP auth, WebSocket auth, and opt-in learned routes:

```python
import os
from fastapi import FastAPI, Header, HTTPException, WebSocket
from normify.api import get_normify_router, mount_normify

app = FastAPI()

EXPECTED_API_KEY = os.environ["MY_APP_API_KEY"]
EXPECTED_WS_TOKEN = os.environ["MY_APP_WS_TOKEN"]


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if x_api_key != EXPECTED_API_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")


def ws_auth(websocket: WebSocket) -> bool:
    return websocket.query_params.get("token") == EXPECTED_WS_TOKEN


# Option 1: mount_normify() (includes pre-body rate limit & payload guards)
mount_normify(
    app,
    prefix="/custom/normify",
    include_learned=False,  # set True only for authenticated/trusted users
    auth_dependency=require_api_key,
    protect_health=False,
    websocket_auth=ws_auth,
)

# Option 2: standalone APIRouter
# app.include_router(get_normify_router(prefix="/api/normify/v1"))
```

---

## 8. Self-Hosted REST, WebSocket & `NORMIFY_*` Configuration

Start a local server with `uv run normify serve --host 127.0.0.1 --port 8000` (all examples below target `localhost:8000`):

```bash
curl -sS -X POST http://localhost:8000/api/normify/v1/normalize \
  -H "Content-Type: application/json" \
  -d '{"text": "Pay forty two dollars and fifty cents.", "locale": "en-US", "preset": "dictation", "include_spans": true}'
```

- **Core routes:** `POST /api/normify/v1/normalize`, `WS /api/normify/v1/ws/stream` (`configure`, `chunk` with `is_final`, `flush`, `reset`), `GET /api/normify/v1/normalizers`, `GET /api/normify/v1/locales`, `GET /api/normify/v1/health`.
- **Opt-in learned routes (`include_learned=True`):** `POST /teach`, `GET/PUT/DELETE /learned`, `POST /induce`.
- **Recommended production hardening (`.env`):**

```bash
# Global + per-locale formatting overrides (comma-separated or JSON object)
NORMIFY_DEFAULT_LOCALE=en-US
NORMIFY_DATE_FORMAT=iso
NORMIFY_DATE_FORMATS=en-GB=dmy,de-DE=dmy_dot
# Or JSON object (also supports strftime patterns):
# NORMIFY_DATE_FORMATS='{"en-GB":"dmy","de-DE":"%d.%m.%Y"}'
NORMIFY_TIME_FORMATS=en-US=12h,en-GB=24h
NORMIFY_PHONE_FORMAT=e164
NORMIFY_PHONE_FORMATS='{"en-US":"e164","en-GB":"locale"}'

# Production hardening
NORMIFY_API_DOCS_ENABLED=false
NORMIFY_RATE_LIMIT_ENABLED=true
NORMIFY_ALLOW_CUSTOM_SEQUENCES=false
NORMIFY_INCLUDE_LEARNED=false
NORMIFY_CORS_ORIGINS=https://app.example.com
```

---

## 9. Real-Time Streaming (`StreamingBuffer`)

For live microphone or ASR chunk streams, use `StreamingBuffer` directly in Python (or over `WS /api/normify/v1/ws/stream`):

```python
from normify import StreamingBuffer

buf = StreamingBuffer(locale="en-US", preset="dictation")
for event in buf.feed("Please send forty two dollars.", is_final=True):
    print(event.event_type, event.normalized_text, event.spans)
for event in buf.flush():
    print(event.event_type, event.normalized_text)
```

---

## Reference Tests

Every pattern in this guide is continuously verified in [tests/test_extensibility_contracts.py](./tests/test_extensibility_contracts.py).
