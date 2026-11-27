# Normify Corpus Guide (`CORPUS.md`)

A plain-English guide to how `normify`'s Stage 2 corpus works, how phrases and templates are stored and matched, and what to do when adding a **new built-in normalizer** or a **custom normalizer**.

---

## 1. What Is the Corpus (in Simple Terms)?

`normify` works in **two stages**:

1. **Stage 1 (Deterministic Rules)**: Fast, exact regex/config rules in `src/normify/normalizers/<locale>/<normalizer>.py`. Stage 1 always runs first and always wins on any text it recognizes.
2. **Stage 2 (`CorpusMemory`, enabled via `--fallback memory` or `NORMIFY_FALLBACK_MODE=memory`)**: Runs **only on gaps unclaimed by Stage 1** to catch slang, ASR misrecognitions, typos, and regional phrasings.

There are three corpus locations:

| Location | Purpose | Tracked in Git? |
| :--- | :--- | :--- |
| `tests/fixtures/corpus/<locale>.json` | Test & regression cases for all normalizers (including `negative_guard` prose) | Yes |
| `src/normify/corpus/<locale>/<normalizer>.jsonl` (+ `.templates.jsonl`) | Built-in Stage 2 phrase & template memory shipped inside the package | Yes |
| `NORMIFY_LEARNED_DIR/<locale>/<normalizer>.jsonl` (+ `.templates.jsonl`) | User-taught phrases (`normify teach`) & user-induced templates (`normify induce`) | No (runtime user store; defaults to `~/.normify/learned`, falling back to `.normify/learned` or system tempdir) |

---

## 2. How Stage 2 Matching Works

Inside an unclaimed gap, `CorpusMemory` checks in priority order:

1. **Exact Phrase Match (`source="corpus_memory"`)**: Case-insensitive longest-match lookup from `.jsonl`.
2. **Slot Templates & Optional Segments (`source="template"`)**:
   - **Auto-induced numeric templates (`{num_k}`)**: Teaching `"twenty smackers" -> "$20"` automatically induces `{num_0} smackers -> ${num_0}`, so `"thirty smackers"` becomes `"$30"` and `"fifty-five smackers"` becomes `"$55"`.
   - **Optional segments, choices & separators (`[...]`)**: Literal, ReDoS-safe bracket groups work in both taught phrases and induced templates:
     - Optional suffix/segment (`[s?]` or `[s]?`): `20 head[s?] -> £20` matches `"20 head"`, `"20 heads"`, and auto-induces `{num_0} head[s?] -> £{num_0}` (`"50 heads"` → `"£50"`).
     - Required choice (`[a|b|...]`): `20 eur[o|i] -> €20` matches `"20 euro"` and `"20 euri"` (up to 32 literal or multi-word alternatives).
     - Optional separator (`[dash|-?]` or `[dash|-]?`): `eng [dash|-?] {num} -> ENG-{num}` matches `"eng 42"`, `"eng-42"`, and `"eng dash 42"`.
   - **Multi-pair structural templates (`{slot_i}`)**: Induced from aligned pairs (e.g. `{slot_0} at {slot_1} -> {slot_0}@{slot_1}`) and validated against `negative_guard` cases so everyday prose isn't broken. Plain pairs differing only by an optional suffix or separator auto-merge during `induce`.
   - **Explicit templates**: Taught directly via `normify teach -l en-US -n money "{num} smacker[s?]" '${num}'`.
3. **Fast Pre-Filtered Fuzzy Match (`source="corpus_memory"`)**: Bounded `SequenceMatcher` (`>= 0.88` by default) accelerated by a lossless length-bound and `quick_ratio()` pre-filter.

### Why Stage-1-Gap Filtering Matters
Adding pairs that Stage 1 *already* normalizes adds zero accuracy and slows down matching. `scripts/expand_corpus.py` runs every candidate `raw` through Stage 1 (`get_normalizer(name, locale)(raw)`) and keeps **only genuine Stage 1 misses** (`stage1_out != expected`).

---

## 3. Built-in Corpus Scale & Commands

Every built-in `(locale, normalizer)` file in `src/normify/corpus/` (`7` locales × `19` normalizers = `133` `.jsonl` files, **42,420 entries** and **8,304 shipped templates**) meets a 3× tier floor:

- **Compact tier (`>= 180` / locale)**: `punctuation`, `ranges`, `email_url`, `money`, `ordinals`, `schedule`
- **Medium tier (`>= 300` / locale)**: `acoustic`, `clinical`, `datetime`, `units`, `phone`, `address`, `identifiers`
- **Rich tier (`>= 480` / locale)**: `math`, `advanced_math`, `physics`, `chemistry`, `software_engineer`, `data_science`

Useful commands:

```bash
# 1. Distill pairs from tests/fixtures/corpus/*.json into src/normify/corpus/
make distill-corpus

# 2. Distill + expand all 133 files to 3x tier floors + induce validated .templates.jsonl
make expand-corpus

# 3. Teach a phrase or explicit template at runtime
uv run normify teach -l en-US -n money "twenty smackers" '$20'
uv run normify -l en-US -n money --fallback memory "thirty smackers"   # -> $30

# 4. Induce & validate templates from built-in + learned entries
uv run normify induce -l en-US -n money
```

---

## 4. Checklist: Adding a New Built-in Normalizer

Whenever you add a new built-in normalizer `<name>` across `src/normify/normalizers/<locale>/<name>.py`:

1. **Add test fixtures (`tests/fixtures/corpus/<locale>.json`)**:
   - Add `>= 60` test cases per base locale (`en-US`, `it-IT`, `fr-FR`, `de-DE`, `es-ES`, `zh-CN`; regional overrides like `en-GB` inherit parent corpus entries), including `negative_guard` cases (`categories: ["negative_guard"]` where `input == expected`).
   - Enforce `>= 60` coverage in `tests/test_corpus.py` and add `<name>` to `tests/test_normalizers_package.py`.
2. **Register its 3× tier floor (`scripts/expand_corpus.py` & `tests/test_corpus_memory.py`)**:
   - Add `<name>` to `COMPACT_NORMS` (`180`), `MEDIUM_NORMS` (`300`), or `RICH_NORMS` (`480`) in `scripts/expand_corpus.py` and `test_builtin_corpus_meets_3x_tier_floors` in `tests/test_corpus_memory.py`.
   - Add Stage-1-miss candidate generators in `_gen_candidates()` inside `scripts/expand_corpus.py` (colloquialisms, ASR slips, regional variants).
3. **Generate & verify**:
   - Run `make expand-corpus` to generate `src/normify/corpus/<locale>/<name>.jsonl` and `.templates.jsonl` (validated against `negative_guard`).
   - Run `make check` (`ruff`, `mypy`, `pytest`) and commit the generated `src/normify/corpus/<locale>/<name>.*` files.

---

## 5. Checklist: Using a Corpus with a Custom Normalizer (`-n path/to/my_norm.py`)

Custom normalizers get the exact same Stage 2 `CorpusMemory`, Tier B templates, and `normify teach` / `normify induce` support with zero boilerplate:

1. **Runtime teaching (no code changes needed)**:
   ```bash
   uv run normify teach -l en-US -n path/to/my_norm.py "argo cd" "Argo CD"
   uv run normify -l en-US -n path/to/my_norm.py --fallback memory "deploy argo cd"
   ```
   *(Entries are saved to `<NORMIFY_LEARNED_DIR>/<locale>/my_norm.jsonl`.)*
2. **Ship a corpus alongside your module** *(any of these are auto-discovered)*:
   - Export `corpus = [("raw phrase", "normalized phrase"), ...]` in `my_norm.py`, **or**
   - Export `CORPUS_PATH = Path(__file__).with_name("my_norm.corpus.jsonl")`, **or**
   - Place a sibling `my_norm.corpus.json` or `my_norm.corpus.jsonl` file next to `my_norm.py`.
3. **Induce templates for your custom normalizer**:
   ```bash
   uv run normify induce -l en-US -n path/to/my_norm.py
   ```
