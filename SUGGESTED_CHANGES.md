# Suggested Changes and Implementation Notes

This file accompanies `README.md`. It separates the requested Gemini-to-Ollama migration from additional engineering recommendations for chunking, retrieval and evaluation.

**Important:** These are implementation recommendations, not claims that the codebase has already been modified. The uploaded source was a README, not the full backend repository, so code-level completion cannot be verified from that file alone.

---

## 1. LLM migration: Gemini to Ollama

### Current target

| Component | Before | After |
| --- | --- | --- |
| Generation LLM | Google Gemini (`gemini-3.8-flash`, as written in the source README) | Ollama `qwen3:1.7b` |
| LLM runtime | Hosted Gemini API | Local Ollama service |
| LlamaIndex integration | `llama-index-llms-google-genai` | `llama-index-llms-ollama` |
| Credentials | `GOOGLE_API_KEY` | No Gemini API key; local Ollama endpoint |
| Embedding model | Qwen3-Embedding-0.6B | Keep unchanged |
| Vector store | PostgreSQL + pgvector | Keep unchanged |

### Required code/configuration changes

1. Install Ollama on the machine that runs the backend.
2. Pull the model with `ollama pull qwen3:1.7b`.
3. Replace the Gemini LlamaIndex package with `llama-index-llms-ollama`.
4. Remove Gemini imports, client initialization, `GOOGLE_API_KEY` reads and `GEMINI_MODEL` configuration.
5. Initialize `Ollama` with the configured model, local base URL and request timeout.
6. Inject the Ollama LLM into the existing LlamaIndex query/response pipeline.
7. Keep the embedding model initialization independent.
8. Add explicit handling for Ollama unavailable, model missing, timeout and generation errors.
9. Test the chat endpoint and citation generation end to end.

### Suggested environment variables

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3:1.7b
OLLAMA_REQUEST_TIMEOUT=120

EMBEDDING_MODEL=Qwen/Qwen3-Embedding-0.6B
EMBEDDING_DIMENSION=1024
```

Remove these Gemini-only variables from the new `.env.example`:

```env
GOOGLE_API_KEY=...
GEMINI_MODEL=...
```

### Example LlamaIndex initialization

```python
from llama_index.llms.ollama import Ollama

llm = Ollama(
    model="qwen3:1.7b",
    base_url="http://localhost:11434",
    request_timeout=120.0,
)
```

Use application configuration values rather than hard-coding them. Confirm the installed LlamaIndex integration version and constructor arguments against its documentation.

### What does not need to change for an LLM-only migration

- Existing PDF, Excel and CSV parsing.
- Existing chunk text and source metadata.
- Qwen3-Embedding-0.6B.
- Existing vectors in PostgreSQL, provided the embedding model and its configuration remain exactly the same.
- pgvector schema and embedding dimension.

Do not re-embed the corpus just because the generation LLM changes. Re-embedding is needed if the embedding model, dimensions, or embedding preprocessing changes.

---

## 2. Chunking recommendations

The source implementation notes available during the project discussion described this behavior:

- A LlamaIndex `SentenceSplitter` is created with `chunk_size=512` and `chunk_overlap=50`.
- Prose segments are passed through the sentence splitter.
- Segments recognized as tables using metadata such as `headers`, `row_start` or `sheet_name` bypass sentence splitting.
- CSV and Excel content is represented as header-plus-row windows, with a starting window of 50 rows.
- Excel is processed sheet by sheet.
- PDF tables are emitted as table segments.
- Parser segment identity and chunk-part identity are separate concepts.

The following improvements are recommended.

### 2.1 Keep prose chunking sentence-aware

Start with:

```env
CHUNK_SIZE=512
CHUNK_OVERLAP=50
```

Do not assume 512 means 512 characters or one sentence. It is a token-oriented target controlled by the splitter's tokenizer. Check tokenizer compatibility with the embedding model rather than assuming the default tokenizer is identical to Qwen3's tokenizer.

Recommended behavior:

- Split prose at paragraph/sentence boundaries where possible.
- Keep page/source metadata on every resulting chunk.
- Keep a distinct `chunk_part` or unique chunk ID for chunks split from the same parser segment.
- Avoid merging unrelated pages simply to fill a token budget.
- Do not truncate oversized text silently.

### 2.2 Make spreadsheet chunking token-aware

A fixed 50-row window is simple, but row count does not reliably predict token count. A wide spreadsheet with long text cells can produce an oversized chunk.

Recommended behavior:

1. Start each chunk with the original column headers.
2. Add complete rows until either the row limit or token budget is reached.
3. If the next complete row would exceed the budget, close the current chunk and start another.
4. Repeat the headers in the next chunk.
5. Preserve exact source row numbers.
6. Never split a row across chunks.
7. Handle a single exceptionally large row explicitly; do not silently truncate it.

A configurable row limit can remain as a secondary guard:

```env
TABLE_CHUNK_ROWS=50
```

The token budget should be the primary size guard for embedding input.

### 2.3 Split oversized PDF tables

One chunk per detected PDF table may work for small tables, but large tables can exceed the embedding model's input limit.

Recommended behavior:

- Preserve the table's page number and table identifier.
- Preserve the table header.
- Split large tables into row groups.
- Repeat the header for each row group.
- Record the source page and row/record range when available.
- Keep the table's chunks linked through a common table identifier.

### 2.4 Make chunk identifiers and citations unambiguous

Use separate identifiers for:

- `segment_index`: parser-level source segment.
- `chunk_index`: unique chunk sequence within a document.
- `chunk_part`: part number when a single source segment is split.
- Source locator: page number, or sheet name and row range.

Do not use a parser segment index as the unique vector-chunk ID if one parser segment can produce multiple chunks.

For PDF citations, the user-facing citation can show the page number while the backend retains the exact chunk ID. For spreadsheets, cite the filename, sheet name and actual source row range. Deduplicate displayed citations only after retaining all evidence chunk IDs used to support the answer.

---

## 3. Chunking validation and test cases

Add tests for each supported content type.

| Test | Input condition | Expected result |
| --- | --- | --- |
| PDF prose | Short paragraph | One non-empty chunk with page metadata |
| PDF prose | Long page with multiple paragraphs | Multiple chunks with page metadata and unique chunk IDs |
| PDF boundary | Text near page boundary | Page references remain correct; unrelated pages are not merged accidentally |
| PDF table | Small detected table | Table content and headers retained |
| PDF table | Large detected table | Split into bounded row groups with repeated headers |
| Excel | Multiple sheets | Each chunk has the correct sheet name |
| Excel | More than one row window | Correct row ranges and repeated headers |
| CSV | Wide rows / long cell values | Chunks respect token budget without losing rows |
| Empty input | Blank page or empty sheet | No invalid empty embedding record |
| Metadata | Same source segment creates multiple chunks | Each chunk has a unique identity and correct part number |
| Oversized row | One row exceeds the token budget | Explicit handling/error; no silent truncation |

For every generated chunk, assert:

- Non-empty text.
- Valid document ID and filename.
- Valid source locator.
- Unique chunk ID.
- Content length within the configured embedding input limit.
- Table headers present in table chunks.
- Row ranges match the original source.

---

## 4. Retrieval and answer-quality recommendations

1. Keep `TOP_K=5` as an initial baseline, not a permanently optimal value.
2. Evaluate `TOP_K=3` against `TOP_K=5` using the same questions and source documents.
3. Keep any minimum similarity threshold configurable and calibrate it against relevant and irrelevant retrieval examples. Do not treat an arbitrary threshold as universally correct.
4. Ensure retrieval is filtered to the selected document IDs and authorized scope.
5. Assemble context with source labels so the model can distinguish documents, pages, sheets and row ranges.
6. Require the model to answer only from the supplied evidence and explicitly say when evidence is insufficient.
7. Generate citations in backend code from retrieved metadata; do not rely on the LLM to invent citation references.
8. Route exact spreadsheet arithmetic to deterministic pandas operations and return the rows used in the calculation.

---

## 5. Evaluation plan for the local model

Run the same evaluation questions against the old and new generation paths if the old Gemini implementation is still available. Otherwise, record the Ollama baseline before further tuning.

Measure:

- Answer correctness.
- Evidence faithfulness.
- Citation precision (correct source locator).
- Citation completeness (all relevant supporting sources shown).
- Correct abstention for unanswerable questions.
- Retrieval relevance.
- Time to first token and total response time.
- Peak RAM usage and model-load time.
- Timeout and service-failure rate.

Use the existing 10-question evaluation plan as a smoke test, but expand it before making a strong quality claim. Include PDF prose, PDF tables, Excel lookup, Excel aggregation, CSV, cross-document and unanswerable questions.

---

## 6. Hardware note

The user's laptop configuration previously discussed was an 8 GB RAM Windows laptop. A 1.7B quantized model is a more realistic local starting point than a larger model, but the model shares memory with Windows, the embedding model, Flask, PostgreSQL and the frontend.

Recommendations:

- Close memory-heavy applications while testing.
- Avoid loading duplicate embedding-model instances.
- Run one generation request at a time initially.
- Monitor memory and response latency.
- Keep the Ollama timeout configurable.
- If performance is poor, consider a hosted free-tier LLM or a machine with more RAM rather than assuming a local model will be faster.

---

## 7. Implementation order

1. Update dependencies and `.env.example` for Ollama.
2. Add the Ollama LLM initialization module or replace the Gemini initialization in the existing LLM service.
3. Inject the Ollama instance into the existing LlamaIndex response-generation path.
4. Add Ollama availability/model checks and error handling.
5. Run one end-to-end PDF question and verify the answer and page citation.
6. Run the full 10-question evaluation.
7. Add chunking validation tests.
8. Improve table chunking with token-budget-aware row grouping.
9. Compare retrieval settings (`TOP_K=3` and `TOP_K=5`) and record results.
10. Update project status only after tests pass.

---

## 8. Acceptance checklist

- [ ] No Gemini package imports remain in the active generation code.
- [ ] No `GOOGLE_API_KEY` or `GEMINI_MODEL` dependency remains in runtime configuration.
- [ ] Ollama is reachable from the backend.
- [ ] `qwen3:1.7b` is present in `ollama list`.
- [ ] A user question reaches Ollama through the LlamaIndex integration.
- [ ] The response uses retrieved document context.
- [ ] Citations are built from actual retrieved metadata.
- [ ] Unsupported questions receive an insufficient-evidence response.
- [ ] Existing Qwen3 embedding vectors still retrieve correctly.
- [ ] PDF, Excel and CSV chunking tests pass.
- [ ] Structured spreadsheet calculations use pandas and identify contributing rows.
- [ ] The 10-question evaluation results are recorded.

