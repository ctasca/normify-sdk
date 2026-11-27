# Jira Custom Normalizer & `SequenceRule` Recipe

A plug-and-play custom normalizer recipe for Jira / agile standup transcripts organized by BCP-47 locale (`recipes/jira/<locale>/`):
- `en-US/jira.py`: Stage 1 custom normalizer (`JiraTicketSpan`, `JiraMetricSpan`)
- `en-US/jira.corpus.jsonl`: Stage 2 sibling corpus memory (`--fallback memory`)
- `en-US/jira.sequences.json`: `SequenceRule` (`jira_triage`) extracting `{ticket, priority, points}`

To add another locale (e.g. French), mirror the `en-US/` folder under `recipes/jira/fr-FR/`.

## Prerequisites

Install `normify` from `releases.normify.dev` (`uv tool install --extra-index-url https://releases.normify.dev/simple/ normify`) or run inside a source checkout (`uv sync`).

## CLI Usage

```bash
# Stage 1 + SequenceRule structured span extraction
uv run normify -l en-US -n math -n recipes/jira/en-US/jira.py --sequences recipes/jira/en-US/jira.sequences.json --spans \
  "ticket eng dash forty two priority one with five story points"

# With Stage 2 sibling corpus memory
uv run normify -l en-US -n recipes/jira/en-US/jira.py --fallback memory "ready for qa"
```

## Python SDK & Workbench Registration (with UI Labels)

```python
from pathlib import Path
import normify
from normify import Normalizer, SequenceMatcher

# Register the Jira normalizer & sequence with custom UI display labels
from recipes.jira.en_us.jira import JiraNormalizer  # or import via importlib

normify.register_normalizer(
    Normalizer("jira", JiraNormalizer(), label="Jira & Agile"),
)
triage_rule = SequenceMatcher.from_json(Path("recipes/jira/en-US/jira.sequences.json")).rules[0]
normify.register_sequence("jira_triage", triage_rule, label="Jira Triage")
```

The Workbench and `GET /api/normify/v1/normalizers` will display **Jira & Agile** and **Jira Triage**, while CLI/API calls continue to use the canonical IDs `jira` and `jira_triage`.
