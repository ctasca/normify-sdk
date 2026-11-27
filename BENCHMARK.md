# normify Benchmark Guide

`make benchmark` runs [scripts/benchmark.py](scripts/benchmark.py) to measure how fast `normify` normalizes realistic spoken phrases across all **7 supported BCP-47 locales** (`en-US`, `en-GB`, `it-IT`, `fr-FR`, `de-DE`, `es-ES`, `zh-CN`).

---

## How to Run

```bash
# Full benchmark across all 7 locales (default: 30 iterations per phrase)
make benchmark

# Quick run or single-locale check
uv run python scripts/benchmark.py --iterations 10 --locale en-US

# Machine-readable JSON output (for CI or tracking over time)
uv run python scripts/benchmark.py --json
```

Before timing starts, each scenario runs a short **warmup pass** so one-time regex compilation and corpus loading are excluded from steady-state measurements.

---

## Sample Output

```text
Scenario                Samples   Mean ms    p50 ms    p95 ms    p99 ms   Phrases/s
-----------------------------------------------------------------------------------
dictation (stage1)          630     1.470     1.453     2.342     2.547       680.0
clinical (stage1)           630     1.199     1.158     2.062     2.144       834.2
all (stage1)                630     2.182     2.188     3.684     4.043       458.3
dictation (memory)          630    10.026     7.690    24.480    25.084        99.7
```

---

## What Each Column Means

| Column | Plain-English Meaning |
| :--- | :--- |
| **Scenario** | Which preset and fallback mode are being tested (see below). |
| **Samples** | Total number of `normalize()` calls measured (`7 locales × 3 phrases × 30 iterations = 630`). |
| **Mean ms** | Average time per phrase in milliseconds. Good for overall comparison, though sensitive to occasional spikes. |
| **p50 ms** | **Median** latency — half of all phrases finish faster than this number. This is what a "typical" request feels like. |
| **p95 ms** | **95th percentile** — 95% of phrases finish faster than this (only 1 in 20 is slower). Captures heavier phrases and longer locales. |
| **p99 ms** | **99th percentile** — 99% of phrases finish faster than this (worst-case tail latency, e.g., garbage-collection pauses or complex phrases). |
| **Phrases/s** | Single-threaded throughput: how many phrases one Python worker can normalize per second (`Samples / total_seconds`). |

---

## What Each Scenario Measures

1. **`dictation (stage1)`** (`preset="dictation"`, `fallback_mode="off"`)
   - Everyday speech-to-text pipeline (acoustic cleanup, punctuation, numbers, money, dates/times, units, ranges, emails/URLs, phone numbers, ordinals).
   - Pure deterministic Stage-1 rules only.
   - **Reading the result (`1.47 ms` mean / `680 phrases/s`)**: imperceptible for live voice dictation (human speech pauses are ~200–500 ms).

2. **`clinical (stage1)`** (`preset="clinical"`, `fallback_mode="off"`)
   - Medical/clinical preset (clinical dosages, schedules, vitals, dates, units, numbers).
   - **Reading the result (`1.20 ms` mean / `834 phrases/s`)**: ~1.2 ms per clinical utterance on a single CPU thread.

3. **`all (stage1)`** (`preset="all"`, `fallback_mode="off"`)
   - Runs **all 19 normalizers** sequentially on every phrase (worst-case Stage-1 cost).
   - **Reading the result (`2.18 ms` mean / `458 phrases/s`)**: even with every domain normalizer enabled, typical latency stays well under 3 ms.

4. **`dictation (memory)`** (`preset="dictation"`, `fallback_mode="memory"`)
   - Runs Stage-1 **plus** Stage-2 Corpus Memory (built-in phrase lookup, induced `{slot}` templates, and bounded fuzzy matching across unmatched gaps).
   - **Reading the result (`10.03 ms` mean / `7.69 ms` median / `99.7 phrases/s`)**: slower than Stage-1 because it scans compiled corpus & fuzzy tables on gaps, but still ~10 ms — well below real-time dictation budgets.

---

## How to Spot a Regression

- Compare **p50 ms** and **p95 ms** before and after a change on the same machine (avoid comparing numbers across different laptops or when heavy background apps are running).
- A sudden jump in **p95 / p99** on a Stage-1 scenario usually points to regex backtracking or an uncached per-call lookup.
- A sudden jump in **`dictation (memory)`** usually points to corpus cache invalidation or an overly broad fuzzy/template scan.
