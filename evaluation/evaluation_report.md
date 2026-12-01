# Evaluation Report

**Date:** 2026-12-01
**Model:** Qwen3:1.7B via Ollama (local)
**Embedding:** Qwen3-Embedding-0.6B (1024-dim)
**Vector Store:** PostgreSQL + pgvector

---

## Test Documents (from `backend/data/uploads/`)

Three documents were uploaded and indexed:

| File | Type | Content |
| --- | --- | --- |
| `line30_readings.csv` | CSV | 368 rows of IIoT sensor readings (oil temp, burner load, paddle speed, etc.) |
| `Trivi Corporate Operations & Policy Manual.pdf` | PDF | 9-page corporate governance & operations manual |
| `Vijayakumar_chinta.pdf` | PDF | 1-page resume (Chinta Vijayakumar, backend & data engineer) |

---

## Results (Live API Testing via curl)

| # | Question | Category | Expected | Actual | Correct | Notes |
| - | -------- | -------- | -------- | ------ | ------- | ----- |
| 1 | What is the maximum oil temperature recorded? | CSV factual | 191.63 | 191.63 | ✅ | Fixed via synonym column matching (table_ops). Now routes to pandas max computation. |
| 2 | What is the average burner load across all readings? | CSV aggregation | 80.22 | 80.22 | ✅ | Correct via pandas table path (368 rows). |
| 3 | Who is the Founder and CEO of Trivi? | PDF factual | Chinta Vijayakumar | Chinta Vijayakumar | ✅ | Correct, page 1 citation. |
| 4 | What is the sample fee for a Business Website package? | PDF factual | INR 60,000 | INR 60,000 | ✅ | Correct, page 3 citation. |
| 5 | What is the net take-home pay before income tax? | PDF factual | INR 46,800 | INR 46,800 | ✅ | Correct, page 7 citation. |
| 6 | How many days of earned leave do employees get per year? | PDF factual | 15 days | 15 days | ✅ | Correct, page 5 citation. |
| 7 | What are the working hours limits? | PDF factual | 10 hrs/day, 48 hrs/week | 10 hrs/day, 48 hrs/week | ✅ | Correct, page 5 citation. |
| 8 | What is the maternity leave entitlement? | PDF factual | 26 weeks (1st/2nd), 12 weeks (3rd+) | 26 weeks (1st/2nd), 12 weeks (3rd+) | ✅ | Correct, page 5 citation. |
| 9 | What is the capital of France? | Unanswerable | Not in documents | "The answer was not found" (retrieval threshold) | ✅ | Fixed via low-confidence retrieval threshold (0.30). Chunks had 0.16-0.22 similarity, now skipped. |
| 10 | Who is the CEO of Tesla? | Unanswerable | Not in documents | "Chinta Vijayakumar" (still conflates) | ❌ | NOT fixed. Similarity 0.32-0.40 is above 0.30 threshold so LLM still called. Model retrieves Trivi CEO chunk but applies it to Tesla. Needs entity-level grounding check. |
| 11 | What is the weather forecast for tomorrow in Hyderabad? | Unanswerable | Not in documents | Declined correctly | ✅ | Correctly routed as unanswerable. |

**Score: 9/11 (81.8%)** — improved from 7/11 (63.6%) after fixes

---

## Metrics

| Metric | Value |
| --- | --- |
| Factual answer correctness | 8/8 (100%) |
| Unanswerable correctness | 1/3 (33.3%) |
| Overall score | 9/11 (81.8%) |
| Citation accuracy (for correct answers) | All citations point to correct file + page |
| Latency (Ollama) | 30-90 seconds per question depending on model load |
| Pandas path latency | <5 seconds |

---

## Code Fixes Applied

Three fixes were implemented and pushed to `origin/main`:

1. **`backend/app/rag/table_ops.py`** — Synonym column matching in `_match_column()`. Multi-word column names now match question synonyms via substring matching (e.g., "oil temperature" matches `oil_temp_pv`). Enables the pandas max/min path for CSV questions.

2. **`backend/app/services/chat_service.py`** — Low-confidence retrieval threshold in `_low_confidence_retrieval()`. When all retrieved chunks score below 0.30 similarity, skip the LLM call and return not-found directly. Prevents general-knowledge leakage for out-of-scope questions.

3. **`backend/app/rag/prompt.py`** — Strengthened `SYSTEM_PROMPT` with explicit "NO OUTSIDE KNOWLEDGE" rule including examples (do not substitute one company's info for another).

---

## What worked

- **PDF factual questions:** 6/6 correct with accurate page citations. The model reliably extracts names, numbers, and policy details from the 9-page manual.
- **CSV structured queries:** Both the average (80.22) and maximum (191.63) compute correctly via the pandas path once the column is matched. Deterministic computation beats LLM arithmetic.
- **Unanswerable routing:** The weather question is correctly declined via the keyword hint router without consuming an LLM call.
- **Citation fidelity:** Every correct answer carries a citation pointing to the correct file, page, and chunk.

## What failed

- **Tesla CEO grounding:** The model retrieves the Trivi CEO chunk (similarity 0.35) and incorrectly applies "Chinta Vijayakumar" as Tesla's CEO. The 1.7B model does not verify that the entity in the question matches the entity in the retrieved context. This is the only remaining failure.
- **First-pass max oil temp (now fixed):** Earlier the model answered 185.29 instead of 191.63 because "oil temperature" did not match the `oil_temp_pv` column, so the question fell through to the LLM which couldn't compute the max across 8 chunks.
- **First-pass capital of France (now fixed):** Earlier the model answered "Paris" from general knowledge because low-similarity chunks (0.16-0.22) reached the LLM.

## What I would improve

1. **Entity-verification gate.** After retrieval, check whether the key entities in the question (company names, people, places) appear in the retrieved chunks. If the question asks about Tesla but the chunks only mention Trivi, return not-found instead of calling the LLM. This is the direct fix for the remaining Tesla CEO failure.

2. **Larger model benchmark.** Qwen3:1.7B is fast on CPU but struggles with entity disambiguation and multi-chunk reasoning. Benchmarking qwen3:4B or qwen3:7B would show whether the remaining failures are model-capacity limits or architectural gaps.

3. **Higher retrieval threshold or reranker.** The 0.30 threshold fixed the capital-of-France case but the Tesla CEO chunks scored 0.32-0.40. A reranker or a higher threshold with a fallback overview reply would reduce false-positive retrieval without losing real matches.

4. **Expand the evaluation set.** 11 questions is a starting point. More entity-confusion questions (e.g., "Who is the CEO of [company not in files]?") and more CSV computation questions (min, sum, count, filter) would give a clearer picture of where the system is reliable.
