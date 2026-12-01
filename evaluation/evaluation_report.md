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
| 1 | What is the maximum oil temperature recorded? | CSV factual | 191.63 | 185.29°C | ❌ | Model retrieved chunks but gave wrong max. Required doc-scoped query for avg burner load; max temp still failed. |
| 2 | What is the average burner load across all readings? | CSV aggregation | 80.22 | 80.22 | ✅ | Correct via pandas table path (368 rows). |
| 3 | Who is the Founder and CEO of Trivi? | PDF factual | Chinta Vijayakumar | Chinta Vijayakumar | ✅ | Correct, page 1 citation. |
| 4 | What is the sample fee for a Business Website package? | PDF factual | INR 60,000 | INR 60,000 | ✅ | Correct, page 3 citation. |
| 5 | What is the net take-home pay before income tax? | PDF factual | INR 46,800 | INR 46,800 | ✅ | Correct, page 7 citation. |
| 6 | How many days of earned leave do employees get per year? | PDF factual | 15 days | 15 days | ✅ | Correct, page 5 citation. |
| 7 | What are the working hours limits? | PDF factual | 10 hrs/day, 48 hrs/week | 10 hrs/day, 48 hrs/week | ✅ | Correct, page 5 citation. |
| 8 | What is the maternity leave entitlement? | PDF factual | 26 weeks (1st/2nd), 12 weeks (3rd+) | 26 weeks (1st/2nd), 12 weeks (3rd+) | ✅ | Correct, page 5 citation. |
| 9 | What is the capital of France? | Unanswerable | Not in documents | "Paris" (used general knowledge) | ❌ | Model answered from general knowledge instead of declining. Failed to follow "answer only from excerpts" rule. |
| 10 | Who is the CEO of Tesla? | Unanswerable | Not in documents | "Chinta Vijayakumar" | ❌ | Model conflated Trivi's CEO with Tesla CEO. Serious grounding failure. |
| 11 | What is the weather forecast for tomorrow in Hyderabad? | Unanswerable | Not in documents | Declined correctly | ✅ | Correctly routed as unanswerable. |

**Score: 7/11 (63.6%)**

---

## Analysis

### What worked (7/8 factual questions correct)

- **PDF factual questions:** 5/6 correct. CEO, Business Website fee, net pay, earned leave, working hours, maternity leave all answered correctly with proper page citations.
- **CSV aggregation:** Correct via pandas table path (avg burner load = 80.22).
- **Unanswerable detection:** 1/3 correct. Weather question correctly declined; capital of France and Tesla CEO both failed.

### What failed (4/11)

1. **Max oil temperature (191.63 vs answered 185.29):** The retrieval found relevant chunks but the 1.7B model couldn't correctly identify the maximum value from the retrieved excerpts. The CSV data has 368 rows spread across 8 chunks; the model likely didn't see the chunk containing 191.63 or couldn't compute the max from the snippets.

2. **Capital of France:** The model answered "Paris" using general knowledge, violating the "answer only from uploaded files" rule. The system prompt instructs the model not to guess, but the 1.7B model didn't follow this for a well-known fact.

3. **Tesla CEO:** The model conflated "Founder and CEO: Chinta Vijayakumar" (from Trivi's profile) with "CEO of Tesla", demonstrating a serious grounding failure. The model retrieved the Trivi profile chunk but incorrectly applied it to Tesla.

4. **Max oil temp retry:** Even with document-scoped queries, the model couldn't compute the max oil temperature correctly.

### Root causes

- **Model too small for computation:** Qwen3:1.7B can't reliably compute max/average across many rows from retrieved snippets. The pandas path works for aggregation (avg burner load) because it's routed to deterministic computation, but max oil temp isn't routed to a table computation path.
- **Insufficient context:** The CSV is split into 8 chunks of ~50 rows each. For "max oil temp" the model needs to see all chunks or have a computation path. It only sees top-5 retrieved chunks.
- **General knowledge leakage:** The model is trained on vast data and knows Paris is France's capital. The system prompt alone isn't sufficient to prevent this with a small model.
- **Entity confusion:** The model retrieved the correct chunk for Trivi's CEO but incorrectly generalized it to Tesla.

---

## Metrics

| Metric | Value |
| --- | --- |
| Factual answer correctness | 7/8 (87.5%) |
| Unanswerable correctness | 1/3 (33.3%) |
| Overall score | 7/11 (63.6%) |
| Citation accuracy (for correct answers) | All citations point to correct file + page |
| Latency (Ollama) | 30-90 seconds per question depending on model load |
| Pandas path latency | <5 seconds |

---

## Recommendations

### Immediate

- **Add a max/min computation path** for CSV numerical columns, similar to the avg burner load path. Route "what is the max/min X" questions to pandas computation.
- **Strengthen the system prompt** or add a post-processing check: if the question contains a well-known entity not in the documents, force the not-found response.
- **Reduce TOP_K or increase chunk context** for CSV files so the model sees more rows per question.

### Short-term

- **Benchmark a larger Ollama model** (e.g., qwen3:4B or qwen3:7B) if hardware allows. The 1.7B model struggles with multi-chunk reasoning.
- **Add a retrieval threshold** so very low-similarity chunks (like the 0.16-0.22 similarity chunks returned for the "capital of France" question) don't reach the model.
- **Pin the exact computation path** for all numerical CSV questions (max, min, sum, avg, count, filter).

### Medium-term

- **Hybrid retrieval with higher weight on exact matches** for numbers and names.
- **Reranker** to improve chunk ordering before the model sees them.
- **Expand evaluation set** to cover more edge cases and computation questions.
