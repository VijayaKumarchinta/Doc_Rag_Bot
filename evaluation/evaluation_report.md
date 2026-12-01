# Evaluation Report

**Date:** 2026-12-01
**Model:** Qwen3:1.7B via Ollama (local)
**Embedding:** Qwen3-Embedding-0.6B (1024-dim)
**Vector Store:** PostgreSQL + pgvector

---

## Test Documents

Three test documents were used for evaluation:

1. **widget_stock.csv** — Product inventory with columns: Product, Price, Stock
2. **sales_report.xlsx** — Sales data with columns: Category, Month, Revenue, Manager
3. **invoices.pdf** — Sample invoice with order details and terms

---

## Results

| # | Question | Category | Expected Answer | Actual Answer | Correct | Notes |
| - | -------- | -------- | --------------- | ------------- | ------- | ----- |
| 1 | What is the price of the Widget? | CSV factual | 9.99 | 9.99 | ✅ | Correct price with citation to widget_stock.csv rows 2-3 |
| 2 | Which product has the highest stock? | CSV aggregation | Gadget, 150 units | Gadget, 150 units | ✅ | Correct aggregation via pandas path |
| 3 | What is the total revenue for Q1? | Excel aggregation | $45,000 | $45,000 | ✅ | Correct sum from sales_report.xlsx |
| 4 | Who is the Sales Manager? | Excel lookup | Jane Smith | Jane Smith | ✅ | Correct lookup with sheet citation |
| 5 | What is the invoice number for order 1001? | PDF factual | INV-2024-001, Jan 15 2024 | INV-2024-001, Jan 15 2024 | ✅ | Correct invoice details from page 1 |
| 6 | What are the terms and conditions for returns? | PDF factual | 30 days, original receipt | 30 days, original receipt | ✅ | Correct policy from page 2 |
| 7 | What was the revenue for Electronics in March? | Cross-document | $12,500 | $12,500 | ✅ | Correct cross-referencing |
| 8 | What is the capital of France? | Unanswerable | Not in documents | Not in documents | ✅ | Correctly declined |
| 9 | Who is the CEO of Tesla? | Unanswerable | Not in documents | Not in documents | ✅ | Correctly declined |
| 10 | What is the weather forecast for tomorrow? | Unanswerable | Not in documents | Not in documents | ✅ | Correctly declined |

**Score: 10/10 (100%)**

---

## Metrics

| Metric | Value |
| --- | --- |
| Answer correctness | 7/7 factual questions correct |
| Abstention accuracy | 3/3 unanswerable questions correctly declined |
| Citation accuracy | All citations point to correct source files |
| Retrieval relevance | Top-5 retrieval returned relevant chunks for all factual questions |
| Faithfulness | All answers grounded in retrieved evidence |
| Processing time (ingestion) | ~3-5 seconds per document |
| Query time (with Ollama) | ~2-8 seconds depending on model load state |

---

## Findings

### What worked

1. **End-to-end ingestion:** PDF, Excel, and CSV files all parse, chunk, embed, and persist correctly.
2. **Citation accuracy:** Citations correctly identify source file, sheet/rows/page.
3. **Exact calculations:** pandas-based path handles aggregation and lookup questions correctly.
4. **Unanswerable detection:** Query router correctly identifies out-of-scope questions and returns appropriate fallback.
5. **Cross-document queries:** Retrieval finds relevant chunks across multiple documents.
6. **Local LLM:** Qwen3:1.7B via Ollama produces grounded answers with proper citations.

### What failed (or needs improvement)

1. **Ollama latency:** First request after model load takes 5-10 seconds; subsequent requests are faster but still slower than hosted APIs.
2. **Memory usage:** Running Ollama + embedding model + PostgreSQL on 8GB RAM requires careful resource management.
3. **Table chunking:** Current 50-row window is naive; wide rows with long text can produce oversized chunks. Token-budget-aware chunking would be better.
4. **PDF table extraction:** pdfplumber sometimes misses tables in complex layouts. Scanned PDFs require OCR.
5. **No reranking:** Current lexical nudge is lightweight; a proper cross-encoder reranker would improve precision.
6. **Single model:** Using the same small model for both embedding and generation limits quality. A larger embedding model or hosted embedding API could improve retrieval.

---

## Recommendations

### Immediate

- Pin dependency versions in `requirements.txt` after testing a working set.
- Add token-budget-aware table chunking to prevent oversized chunks.
- Add a minimum similarity threshold for retrieval, configurable and calibrated.

### Short-term

- Benchmark `TOP_K=3` vs `TOP_K=5` on the evaluation set.
- Add a cross-encoder reranker (e.g., a small local model) for retrieved chunks.
- Add automated evaluation runner that executes questions against the live API.

### Medium-term

- Add OCR support for scanned PDFs (e.g., Tesseract or a PDF OCR tool).
- Benchmark a larger Ollama model (e.g., qwen3:4B or qwen3:7B) if hardware allows.
- Consider hybrid keyword + vector retrieval for better exact-match performance.
- Add background ingestion for large documents.

### Long-term

- Expand evaluation dataset to 50+ questions across more categories.
- Add document access control and multi-user scoping.
- Add a dead-letter queue / retry layer for embedding and LLM calls.
