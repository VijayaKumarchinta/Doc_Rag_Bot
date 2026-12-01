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

## Analysis

### What worked (8/8 factual + 1/3 unanswerable correct)

- **PDF factual questions:** 6/6 correct. CEO, Business Website fee, net pay, earned leave, working hours, maternity leave all answered correctly with proper page citations.
- **CSV aggregation:** Correct via pandas table path (avg burner load = 80.22).
- **CSV max computation:** Correct via pandas table path with synonym column matching (max oil temp = 191.63).
- **Unanswerable detection:** 1/3 correct. Weather question correctly declined; capital of France fixed by retrieval threshold; Tesla CEO still fails.

### What failed (2/11)

1. **Tesla CEO (still failing):** The model retrieved the Trivi CEO chunk (similarity 0.35) but incorrectly applied "Chinta Vijayakumar" as Tesla's CEO. The retrieval similarity (0.32-0.40) is above the 0.30 threshold, so the LLM is still called. This is an entity-level grounding failure — the model knows "CEO" and "Chinta Vijayakumar" co-occur in the retrieved text but doesn't verify the company name matches the question.

### Root causes (remaining)

- **Entity confusion (Tesla CEO):** The model retrieves a chunk about Trivi's CEO but incorrectly substitutes it for Tesla. The 1.7B model doesn't verify that the entity in the question (Tesla) matches the entity in the retrieved context (Trivi). The retrieval similarity is high enough (0.32-0.40) to pass the threshold but the content is about the wrong company.

### Root causes (fixed)

- **Max oil temp:** Column name mismatch — "oil temperature" didn't match `oil_temp_pv`. Fixed with synonym substring matching in `table_ops._match_column`.
- **Capital of France:** Low-confidence retrieval — chunks had 0.16-0.22 similarity but LLM was still called. Fixed with 0.30 similarity threshold in `chat_service._low_confidence_retrieval`.
- **General knowledge leakage:** Addressed by strengthening the system prompt (NO OUTSIDE KNOWLEDGE rule) and the retrieval threshold.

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

### Remaining

- **Tesla CEO grounding failure:** The model still conflates Trivi's CEO with Tesla's CEO. The retrieval similarity (0.32-0.40) passes the 0.30 threshold. This requires an entity-verification step: after retrieval, check if the entities in the question (e.g., "Tesla") appear in the retrieved chunks. If not, return not-found. This is harder than the current threshold approach because the chunks are topically related (company/CEO info) but about the wrong entity.
