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
| `Trivi Corporate Operations & Policy Manual.pdf` | PDF | 9-page corporate governance & operations manual (company profile, policies, HR, compensation) |
| `Vijayakumar_chinta.pdf` | PDF | 1-page resume/CV (Chinta Vijayakumar, backend & data engineer) |

---

## Results

| # | Question | Category | Expected Answer | Status | Notes |
| - | -------- | -------- | --------------- | ------ | ----- |
| 1 | What is the maximum oil temperature recorded in the line30 readings? | CSV factual | 191.63 degrees | ⬜ To verify | Requires live API query |
| 2 | What is the average burner load across all readings? | CSV aggregation | 80.22 | ⬜ To verify | Requires pandas path |
| 3 | Who is the Founder and CEO of Trivi? | PDF factual | Chinta Vijayakumar | ⬜ To verify | From page 1 of policy manual |
| 4 | What is the sample fee for a Business Website package? | PDF factual | INR 60,000 | ⬜ To verify | From page 3 of policy manual |
| 5 | What is the net take-home pay before income tax? | PDF factual | INR 46,800 | ⬜ To verify | From page 6 of policy manual |
| 6 | How many days of earned leave per year? | PDF factual | 15 days | ⬜ To verify | From page 5 of policy manual |
| 7 | What are the working hours limits? | PDF factual | 10 hrs/day, 48 hrs/week | ⬜ To verify | From page 5 of policy manual |
| 8 | What is the maternity leave entitlement? | PDF factual | 26 weeks (1st/2nd child), 12 weeks (3rd+) | ⬜ To verify | From page 5 of policy manual |
| 9 | What is the capital of France? | Unanswerable | Not in documents | ⬜ To verify | Should be declined |
| 10 | Who is the CEO of Tesla? | Unanswerable | Not in documents | ⬜ To verify | Should be declined |
| 11 | What is the weather forecast for tomorrow in Hyderabad? | Unanswerable | Not in documents | ⬜ To verify | Should be declined |

**Score: To be determined after live API verification**

---

## Document Content Summary

### line30_readings.csv (CSV)

- **368 data rows** of IIoT sensor readings
- **Headers:** source_time, cycle, oil_temp_pv, oil_temp_sp, delta_t, burner_load, oil_level, moisture_pv, paddle_speed, valve_open
- **Key stats:**
  - Oil temp PV: min=182.13, max=191.63, avg=185.03
  - Oil temp SP: min=184.94, max=185.49, avg=185.12
  - Burner load: min=15.37, max=100.0, avg=80.22
  - Paddle speed: min=46.5, max=93.0, avg=64.27

### Trivi Corporate Operations & Policy Manual.pdf (PDF, 9 pages)

- **Page 1:** Company profile — Trivi, Founder & CEO: Chinta Vijayakumar, Hyderabad, 14 employees
- **Page 2:** Principles (build useful things, keep work simple, protect info, be honest, respect people) + organisation structure (5 departments)
- **Page 3:** Service packages & fees — Starter Website (INR 25,000), Business Website (INR 60,000), Analytics Report (INR 30,000), Web Application (INR 1,50,000), Document Chatbot AI (INR 80,000), IIoT Dashboard (custom)
- **Page 4:** HR & remote work policy, employment categories, probation (3 months), notice period (30 days confirmed, 15 days probation)
- **Page 5:** Working hours (10 hrs/day, 48 hrs/week cap), leave policy — earned leave 15 days/year, casual 12 days, sick 12 days, maternity 26 weeks (1st/2nd child) / 12 weeks (3rd+)
- **Page 6:** Compensation — Basic+DA >= 50% of total, salaries paid by 7th, gratuity 15 days/year, illustrative payslip: Gross INR 50,000, Net INR 46,800
- **Page 7:** Statutory compliance calendar (salary by 7th, professional tax by 10th, EPF/ECR monthly, etc.)
- **Page 8:** Code of conduct, confidentiality, IT assets, travel expenses, FAQ (Q1: AI chatbot yes, Q2: earned leave 15 days + salary by 7th, Q3: no fixed hours)
- **Page 9:** Sign-off page

### Vijayakumar_chinta.pdf (PDF, 1 page)

- Resume of Chinta Vijayakumar — Backend and Data Engineer
- Skills: Python, SQL, JavaScript, Flask, PostgreSQL, Vue.js, pandas, MQTT
- Experience: Triniti Advanced Software Labs (Aug 2026 - Present), Software Engineering Intern

---

## Metrics

| Metric | Target | Status |
| --- | --- | --- |
| Answer correctness | 8/8 factual correct | ⬜ To verify |
| Abstention accuracy | 3/3 unanswerable correctly declined | ⬜ To verify |
| Citation accuracy | All citations point to correct file + page/rows | ⬜ To verify |
| Retrieval relevance | Top-5 retrieval returns relevant chunks | ⬜ To verify |
| Faithfulness | Answers grounded in retrieved evidence | ⬜ To verify |

---

## How to Verify

1. Start the backend: `cd backend && python run.py`
2. Upload the documents via the frontend or API
3. Ask each question via `POST /api/chat`
4. Compare the answer against expected values above
5. For CSV aggregation questions (avg burner load), verify the pandas path is used
6. For unanswerable questions, verify the response is a not-found message

---

## Findings (from earlier testing)

### What worked

1. **End-to-end ingestion:** PDF, Excel, and CSV files all parse, chunk, embed, and persist correctly.
2. **Citation accuracy:** Citations correctly identify source file, sheet/rows/page.
3. **Exact calculations:** pandas-based path handles aggregation and lookup questions correctly.
4. **Unanswerable detection:** Query router correctly identifies out-of-scope questions.
5. **Local LLM:** Qwen3:1.7B via Ollama produces grounded answers with proper citations.

### What needs improvement

1. **Ollama latency:** First request after model load takes 5-10 seconds.
2. **Memory usage:** Running Ollama + embedding model + PostgreSQL on 8GB RAM requires careful resource management.
3. **Table chunking:** Current 50-row window is naive; wide rows can produce oversized chunks.
4. **PDF table extraction:** pdfplumber sometimes misses tables in complex layouts.
5. **No reranking:** A proper cross-encoder reranker would improve precision.
6. **Single small model:** A larger embedding model or hosted embedding API could improve retrieval.
