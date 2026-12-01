# Multi-Format Document RAG Chatbot

A document-based Retrieval-Augmented Generation (RAG) application that allows users to upload PDF, Excel (`.xlsx`, `.xls`) and CSV files, then ask questions about their contents.

The application extracts and normalizes document content, preserves source locations, creates chunks and embeddings, and stores them in **PostgreSQL with pgvector**. When a user asks a question, the system retrieves relevant evidence and uses a **locally hosted Ollama model (`qwen3:1.7b`)** to generate a human-readable, evidence-grounded answer with source citations.

> **Model separation:** `Qwen/Qwen3-Embedding-0.6B` remains the embedding model. `qwen3:1.7b` through Ollama is the generation LLM. They perform different tasks. Replacing Gemini with Ollama does not require re-embedding existing documents.

---

## 1. Project Overview

The application contains two primary RAG pipelines and a structured-data path.

### Pipeline 1: Document ingestion

```text
Upload document
      |
      v
File validation
      |
      v
Document parsing
(PDF / Excel / CSV)
      |
      v
Content normalization
+ source metadata
      |
      v
Document-type-aware chunking
      |
      v
Qwen3-Embedding-0.6B
      |
      v
PostgreSQL + pgvector
```

Supported input formats:

- PDF (`.pdf`)
- Excel (`.xlsx`)
- Excel 97-2003 (`.xls`, read with `xlrd`)
- CSV (`.csv`)

### Pipeline 2: Retrieval and generation

```text
User question
      |
      v
Query processing
      |
      v
Qwen3 query embedding
      |
      v
LlamaIndex retriever
      |
      v
PostgreSQL + pgvector search
      |
      v
Relevant chunks + source metadata
      |
      v
Evidence/context assembly
      |
      v
Ollama (Qwen3:1.7B)
      |
      v
Grounded answer
      |
      v
Backend-generated citations
```

### Structured-data path

Numerical questions such as totals, averages, counts, minimums, maximums, filters and groupings must be handled with deterministic pandas operations over the relevant spreadsheet records. Vector similarity and LLM arithmetic are not substitutes for exact calculations. The query service should route these questions to a controlled tabular operation and return the contributing source rows.

---

## 2. Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | Vue.js 3 |
| Build tool | Vite |
| Backend | Python + Flask |
| PDF text extraction | PyMuPDF |
| PDF table extraction | pdfplumber |
| Excel processing | pandas + openpyxl |
| Legacy Excel processing | xlrd |
| CSV processing | pandas |
| Chunking | LlamaIndex SentenceSplitter + table-aware chunking |
| Embedding model | `Qwen/Qwen3-Embedding-0.6B` |
| Vector database | PostgreSQL + pgvector |
| Local LLM runtime | Ollama |
| Generation model | `qwen3:1.7b` |
| RAG orchestration | LlamaIndex |

### Why Ollama?

Ollama runs the generation model locally and exposes it through a local HTTP API. This removes the application's dependency on the hosted Gemini API and avoids per-request LLM API charges.

The trade-off is that local inference uses the computer's CPU/RAM (and a supported GPU if available). Response speed and answer quality depend on the hardware and selected model. Ollama itself is free to use; local compute and electricity are not literally cost-free.

### Why keep the existing embedding model?

- **Qwen3-Embedding-0.6B** converts document chunks and user questions into vectors used for semantic retrieval.
- **Qwen3:1.7B through Ollama** reads retrieved evidence and generates the natural-language response.

Changing only the generation LLM does not require re-embedding documents. Existing vectors can remain in PostgreSQL as long as the embedding model, embedding dimensions and embedding configuration remain unchanged.

---

## 3. Technology Research and Selection

The following stack is selected for this document-based RAG application:

- **Vue.js + Vite:** component-based frontend with reactive state management and fast development.
- **Python + Flask:** lightweight backend framework for REST APIs and application services.
- **PyMuPDF + pdfplumber:** PyMuPDF for page-wise PDF text extraction and pdfplumber for PDF table extraction.
- **pandas + openpyxl:** structured Excel/CSV parsing and deterministic numerical calculations.
- **LlamaIndex SentenceSplitter:** sentence-aware chunking for prose, with configurable chunk size and overlap.
- **Table-aware chunking:** preserves spreadsheet headers and source row ranges; large tables should be divided into bounded row groups rather than stored as one oversized chunk.
- **Qwen3-Embedding-0.6B:** multilingual, instruction-aware embedding model for semantic retrieval.
- **PostgreSQL + pgvector:** persistent storage for application data, document metadata, embeddings and vector similarity search.
- **Ollama + Qwen3:1.7B:** local LLM runtime and generation model. Ollama serves the model through a local API, so the application does not need a Gemini API key.
- **LlamaIndex:** coordinates embedding, vector-store and LLM integrations in the RAG workflow.

---

## 4. System Architecture

### Document ingestion

```text
Vue frontend
    -> Flask REST API
    -> File validation
    -> PDF / Excel / CSV parsing
    -> Content normalization + source metadata
    -> Document-type-aware chunking
    -> Qwen3-Embedding-0.6B
    -> PostgreSQL + pgvector
```

### Retrieval and generation

```text
Vue frontend
    -> Flask REST API
    -> Query validation
    -> Qwen3 query embedding
    -> PostgreSQL + pgvector similarity search
    -> Evidence/context assembly
    -> Ollama local API
    -> Qwen3:1.7B answer generation
    -> Citation construction from retrieved metadata
    -> Response to Vue frontend
```

The LLM must not invent citations. The backend builds citations from metadata attached to the retrieved chunks.

---

## 5. Data and Source Metadata Design

The application must retain enough metadata to identify the exact source of every retrieved chunk.

| Entity | Important fields | Purpose |
| --- | --- | --- |
| `documents` | `id`, `filename`, `file_hash`, `file_type`, `status`, `uploaded_at` | Track uploaded files and ingestion state |
| Vector-store records | `id`, `document_id`, `content`, `embedding`, `metadata` | Store searchable chunks, vectors and source metadata |
| `chat_sessions` | `id`, `created_at` | Track conversations |
| `chat_messages` | `id`, `session_id`, `role`, `content`, `created_at` | Preserve chat history |

The LlamaIndex PostgreSQL vector-store table must use an embedding dimension matching the selected embedding model's output. Keep application document records separate from vector-store implementation details.

### Required metadata

**PDF**

```json
{
  "document_id": "doc_123",
  "source_file": "report.pdf",
  "file_type": "pdf",
  "page_number": 4,
  "chunk_index": 2,
  "chunk_part": 1
}
```

**Excel**

```json
{
  "document_id": "doc_456",
  "source_file": "sales.xlsx",
  "file_type": "excel",
  "sheet_name": "Sales",
  "row_start": 2,
  "row_end": 51,
  "headers": ["Order ID", "Product", "Amount"],
  "chunk_index": 0
}
```

**CSV**

```json
{
  "document_id": "doc_789",
  "source_file": "customers.csv",
  "file_type": "csv",
  "row_start": 2,
  "row_end": 51,
  "headers": ["Customer ID", "Name", "City"],
  "chunk_index": 0
}
```

The row numbers above are examples. The parser must preserve the actual source row numbering, including whether the header row is counted.

Citations must be generated by the backend from retrieved metadata, not guessed by the LLM. If multiple chunks come from the same PDF page, retain the individual chunk identity internally while displaying a page-level citation where appropriate. For spreadsheets, citations should identify the file, sheet (for Excel) and contributing row range.

---

## 6. Chunking Strategy

Chunking is document-type-aware. Do not apply one sentence-splitting strategy blindly to prose, spreadsheets and extracted PDF tables.

### 6.1 PDF prose

Use LlamaIndex `SentenceSplitter` for prose segments. The configured chunk size is a token-oriented target, not a guarantee that every chunk contains exactly one sentence. The splitter attempts to preserve sentence and paragraph boundaries while respecting the configured token budget and overlap.

Initial configuration:

```env
CHUNK_SIZE=512
CHUNK_OVERLAP=50
```

- `CHUNK_SIZE` controls the target chunk length.
- `CHUNK_OVERLAP` retains a small amount of context between adjacent prose chunks.
- Preserve `document_id`, filename, page number, segment index and chunk-part index in metadata.
- Do not combine unrelated pages merely to fill a chunk.

### 6.2 Excel and CSV tables

Treat spreadsheets as structured records rather than ordinary prose.

- Retain the column headers with every row-window chunk.
- Store a bounded group of rows per chunk.
- Preserve the exact source `row_start` and `row_end`.
- For Excel, preserve `sheet_name`.
- Avoid splitting a single row across chunks.
- For a table with fewer rows than the configured window, create one table chunk.
- For a large table, create multiple chunks with a configurable row window.

A starting row window of 50 rows may be used, but it must be validated against the actual table width and serialized token length. Fifty very wide rows may exceed the model's useful context budget.

### 6.3 PDF tables

- Keep each detected table associated with its source page.
- Preserve table headers and page metadata.
- If a table is too large, split it into row groups and repeat the headers in each group.
- Preserve table/row identity so citations can identify the page and, where available, table or row range.

### 6.4 Chunk validation

Before embedding, validate each chunk:

1. It contains non-empty content.
2. Its metadata identifies the source document.
3. It has a valid source location: PDF page, spreadsheet sheet and row range, or equivalent parser location.
4. Its content is within the configured embedding input limit.
5. Its chunk identifiers are unique within the document.
6. It has not silently lost headers or source rows.

Do not silently truncate an oversized chunk. Split it deterministically and preserve source metadata.

> **Important:** The current parser/chunker implementation must be checked against this documented target. The settings above describe the intended strategy; they do not prove that every validation or table-splitting safeguard is already implemented.

---

## 7. Project Structure

```text
document-rag-chatbot/
|
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── views/
│   │   ├── stores/
│   │   ├── router/
│   │   ├── App.vue
│   │   └── main.js
│   ├── package.json
│   └── vite.config.js
|
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── extensions.py
│   │   ├── api/
│   │   │   ├── document_routes.py
│   │   │   ├── chat_routes.py
│   │   │   └── health_routes.py
│   │   ├── ingestion/
│   │   │   ├── pdf_parser.py
│   │   │   ├── pdf_table_parser.py
│   │   │   ├── spreadsheet_parser.py
│   │   │   ├── normalizer.py
│   │   │   └── ingestion_service.py
│   │   ├── rag/
│   │   │   ├── chunker.py
│   │   │   ├── embedding_model.py
│   │   │   ├── vector_store.py
│   │   │   ├── retriever.py
│   │   │   ├── query_router.py
│   │   │   ├── prompt.py
│   │   │   └── answer_service.py
│   │   ├── services/
│   │   │   ├── document_service.py
│   │   │   └── chat_service.py
│   │   └── utils/
│   │       ├── file_validation.py
│   │       ├── file_hash.py
│   │       └── citation_builder.py
│   ├── sql/
│   │   └── schema.sql
│   ├── tests/
│   ├── data/
│   │   └── uploads/
│   ├── requirements.txt
│   ├── .env.example
│   └── run.py
|
├── evaluation/
│   ├── test_questions.csv
│   └── evaluation_report.md
|
├── docs/
│   ├── engineering_decisions.md
│   └── suggested_changes.md
|
├── .gitignore
└── README.md
```

---

## 8. Installation and Setup

### Prerequisites

- Python version supported by the pinned project dependencies.
- Node.js and npm.
- PostgreSQL.
- pgvector extension installed for the PostgreSQL server.
- Ollama for local LLM inference.
- Git.

### 8.1 Install Ollama and download the model

1. Download Ollama for Windows: <https://ollama.com/download>.
2. Install and start Ollama.
3. Open PowerShell and download the model:

```powershell
ollama pull qwen3:1.7b
```

4. Confirm that the model is available:

```powershell
ollama list
```

5. Test it directly:

```powershell
ollama run qwen3:1.7b
```

Enter a prompt, then use `/bye` to leave the interactive session.

Ollama normally exposes its local API at:

```text
http://localhost:11434
```

Check that the service responds:

```powershell
Invoke-RestMethod http://localhost:11434/api/tags
```

Keep Ollama running while using the RAG application. The first model run may take longer because the model needs to load into memory.

### 8.2 Clone the repository

```powershell
git clone <your-github-repository-url>
Set-Location document-rag-chatbot
```

### 8.3 PostgreSQL setup

The schema file creates the database itself, so one command sets up everything:

```powershell
psql -U postgres -d postgres -f backend/sql/schema.sql
```

It creates `document_rag_db` if it is missing, connects to it, enables pgvector and creates the `rag` tables. Pass `-v db_name=<name>` to use another database name.

If `psql` is not on `PATH`, call it by full path:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d postgres -f backend/sql/schema.sql
```

To recreate the database from scratch, drop it first and run the setup command again:

```sql
DROP DATABASE document_rag_db WITH (FORCE);
```

The vector column dimension must match the configured embedding output (`EMBEDDING_DIMENSION`, 1024 for the selected Qwen3 embedding configuration).

### 8.4 Backend setup

Open PowerShell:

```powershell
Set-Location document-rag-chatbot
py -3.14 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1

Set-Location backend
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Use a Python version supported by all pinned dependencies. Do not assume a version is supported until the environment has been tested.

### 8.5 Backend dependencies

The following is the intended dependency set. Validate compatible versions together and pin the working versions in `requirements.txt`.

```text
Flask
Flask-Cors
python-dotenv

PyMuPDF
pdfplumber
pandas
openpyxl
xlrd

llama-index-core
llama-index-vector-stores-postgres
llama-index-embeddings-huggingface
llama-index-llms-ollama

psycopg2-binary>=2.9
pgvector

pytest
```

Use `llama-index-llms-ollama` for the LlamaIndex Ollama integration. Do not include the Gemini-specific `llama-index-llms-google-genai` dependency for this Ollama-only configuration. Do not install ChromaDB or `llama-index-vector-stores-chroma`.

### 8.6 Environment configuration

Create `backend/.env` from `backend/.env.example`.

```env
FLASK_ENV=development
SECRET_KEY=replace_with_a_secure_random_value

DATABASE_URL=postgresql://postgres:postgres@localhost:5432/document_rag_db

# Local generation model
LLM_PROVIDER=ollama
OLLAMA_MODEL=qwen3:1.7b
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_REQUEST_TIMEOUT=120

# Embedding model — separate from the generation LLM
EMBEDDING_MODEL=Qwen/Qwen3-Embedding-0.6B
EMBEDDING_DIMENSION=1024

UPLOAD_DIR=data/uploads
MAX_CONTENT_LENGTH=26214400

CHUNK_SIZE=512
CHUNK_OVERLAP=50
TABLE_CHUNK_ROWS=50
TOP_K=5
```

Do not add `GOOGLE_API_KEY` or `GEMINI_MODEL` to this configuration. Remove Gemini-specific configuration reads and initialization from the application code when implementing the migration.

Never commit `.env`, API credentials or uploaded private documents to GitHub.

### 8.7 Configure the LlamaIndex Ollama LLM

The generation component should initialize the Ollama integration using the configured model and base URL. Example:

```python
from llama_index.llms.ollama import Ollama

llm = Ollama(
    model="qwen3:1.7b",
    base_url="http://localhost:11434",
    request_timeout=120.0,
)
```

Use environment configuration rather than hard-coding values in application code. Pass this `llm` instance to the LlamaIndex query engine or response-generation component.

Keep embedding-model initialization separate. Do not use the Ollama generation model as the embedding model.

### 8.8 Run the backend

Make sure Ollama is running and the model has been downloaded. From the `backend` directory:

```powershell
python run.py
```

Operational notes:

- Ingestion is synchronous: the upload request returns after parsing, chunking, embedding, and storing are complete. For large files this may take some time.
- Application logs are written to `backend/logs/app.log` (git-ignored).
- The embedding model is loaded and primed at backend startup. First startup takes longer while the model loads into memory.
- The Werkzeug reloader may load large ML dependencies more than once on Windows. Disable the reloader if it causes duplicate model initialization or memory pressure.
- If Ollama is stopped or the configured model is missing, generation requests will fail. Start Ollama and run `ollama pull qwen3:1.7b`.
- If the local model is slow, increase the request timeout based on measured response time rather than setting it arbitrarily high.
- PostgreSQL must be running before starting the backend. Start it with `pg_ctl -D "C:\Program Files\PostgreSQL\18\data" start`.

### 8.9 Frontend setup

Open another PowerShell terminal:

```powershell
Set-Location document-rag-chatbot
npm create vite@latest frontend -- --template vue

Set-Location frontend
npm install
npm install axios
npm run dev
```

If the frontend directory already exists, do not run `npm create vite` again. Install its dependencies with `npm install`.

Configure the frontend API base URL to point to the Flask backend.

---

## 9. API Endpoints

| Method | Endpoint | Responsibility |
| --- | --- | --- |
| `POST` | `/api/documents/upload` | Upload and register a document |
| `GET` | `/api/documents` | List uploaded documents |
| `GET` | `/api/documents/<id>` | Get document details and ingestion status |
| `DELETE` | `/api/documents/<id>` | Delete a document and its indexed chunks |
| `POST` | `/api/chat` | Ask a question about selected documents |
| `GET` | `/api/sessions/<id>/messages` | Retrieve conversation history |
| `GET` | `/api/health` | Check application and database health |

For the first version, synchronous ingestion is acceptable for small files. Add a background job system only if measured processing time or file size makes synchronous processing unsuitable.

---

## 10. Grounding, Retrieval and Reliability

The chatbot must follow these rules:

1. Answer factual questions using retrieved document evidence.
2. Do not invent facts that are absent from the uploaded documents.
3. Return an insufficient-evidence response when relevant evidence cannot be found.
4. Include source references for factual claims.
5. Filter retrieval by the selected document IDs and the appropriate user/session scope.
6. Use pandas for exact spreadsheet calculations.
7. Handle parsing, embedding, database, Ollama connectivity and model-generation failures explicitly.
8. Do not execute arbitrary Python or SQL generated by the LLM.

A prompt instruction alone does not guarantee that an answer is grounded. The backend should inspect retrieval results, apply a tested retrieval threshold or evidence policy, and construct citations from actual retrieved metadata.

### Ollama-specific checks

- Check that the Ollama service is reachable before generation.
- Check that the configured model tag exists.
- Set a request timeout appropriate for local CPU inference.
- Return a clear service error if Ollama is unavailable; do not fabricate an answer.
- Keep retrieved context within the model's context capacity.
- Log model and latency metadata without logging secrets or unnecessarily exposing document contents.

---

## 11. Testing and Evaluation

The project evaluation sheet should contain 10 questions.

| Test category | Number of questions |
| --- | ---: |
| PDF factual questions | 2 |
| PDF table question | 1 |
| Excel lookup question | 1 |
| Excel aggregation question | 1 |
| CSV question | 1 |
| Cross-document question | 1 |
| Unanswerable questions | 3 |
| **Total** | **10** |

Expected answers must be verified against the actual uploaded test documents. Do not invent expected answers before selecting the test files.

Evaluation criteria:

- **Extraction accuracy:** whether text, tables and rows are extracted correctly.
- **Retrieval relevance:** whether retrieved chunks support the question.
- **Answer correctness:** whether the generated answer matches the source evidence.
- **Citation accuracy:** whether citations point to the correct file, page, sheet or rows.
- **Faithfulness:** whether answer claims are supported by retrieved evidence.
- **Abstention accuracy:** whether the chatbot correctly declines unsupported questions.
- **Processing time:** time taken for ingestion and query processing.
- **Local generation performance:** Ollama response latency, memory usage and timeout/failure rate.
- **Chunking quality:** whether chunks preserve context, table headers and source boundaries.

Unit and integration tests should cover parsers, metadata preservation, chunking, embedding dimensions, vector persistence, retrieval, Ollama connectivity, answer generation, API validation and deletion.

---

## 12. Implementation Phases

| Phase | Work | Completion criteria |
| --- | --- | --- |
| 1. Foundation | Vue, Flask, PostgreSQL, pgvector and configuration | Frontend, backend and database communicate |
| 2. Upload | File validation, hashing and document records | Valid files upload; invalid files are rejected |
| 3. Extraction | PDF text/tables, Excel and CSV parsing | Content and source locations are preserved |
| 4. Chunking and embeddings | Prose/table-aware chunking and Qwen embeddings | Chunks have valid vectors and source metadata |
| 5. Vector persistence | LlamaIndex PostgreSQL vector store | Data persists across backend restarts |
| 6. Retrieval and generation | Retrieval, context assembly and Ollama | Answers include valid source citations | ✅ Done |
| 7. Structured questions | pandas-based calculation path | Exact calculations return contributing rows | ✅ Done |
| 8. Frontend integration | Upload, status, chat and citations | End-to-end user flow works | ✅ Done |
| 9. Evaluation | Eleven-question test set and automated tests | Results and failures are documented | ✅ Done (9/11 = 81.8%) |
| 10. Delivery | README, engineering note and clean setup | Another developer can run the project | ✅ Done |

---

## 13. Limitations and Future Improvements

### Known limitations

- Scanned PDFs may require OCR.
- Complex PDF layouts and borderless tables may need extraction tuning.
- Local embedding generation may be slow on CPU-only systems.
- Local LLM generation can be slower than hosted inference, especially on CPU-only hardware.
- A small local model may produce less detailed or less reliable answers than a larger model.
- Semantic retrieval alone is unsuitable for exact numerical calculations.
- Retrieval can fail when extraction or chunk boundaries lose important context.
- Ollama must be installed and running on the machine hosting the application.
- A small evaluation dataset cannot establish production-level reliability.

### Potential improvements

- OCR support for scanned PDFs.
- Hybrid keyword and vector retrieval.
- Reranking of retrieved chunks.
- More robust table-aware chunking.
- Token-budget-aware spreadsheet row windows.
- Background ingestion for large documents.
- Larger and more representative evaluation datasets.
- Improved document lifecycle and access control.
- Benchmark a larger Ollama model if the deployment machine has sufficient memory and compute resources.

Prioritize improvements only after the baseline implementation is tested.

---

## 14. Security and Engineering Requirements

- Validate file extension, MIME type and file size.
- Generate a SHA-256 hash to detect duplicate files.
- Use parameterized database operations.
- Keep database credentials in environment variables.
- Exclude `.env`, uploaded files, local databases and model caches from Git.
- Scope retrieval to the documents the user is authorized to access.
- Delete associated vector records when a document is deleted.
- Record ingestion failures and expose processing status.
- Avoid logging passwords or document contents unnecessarily.
- Keep the Ollama API bound to a trusted local interface unless remote access is deliberately secured.

---

## 15. Deliverables

- [x] Project repository and README documentation.
- [x] Vue.js and Flask application structure.
- [x] PDF, Excel and CSV upload functionality.
- [x] Document extraction with page/sheet/row metadata.
- [x] LlamaIndex chunking and Qwen3 embeddings.
- [x] PostgreSQL + pgvector storage.
- [x] Ollama-powered grounded answers with source citations.
- [x] pandas-based structured calculations for spreadsheet questions.
- [x] Evaluation sheet with 11 questions (8 factual + 3 unanswerable), verified against actual documents.
- [x] Automated regression tests (`backend/tests/test_rag_core.py`, 16 tests).
- [x] Implementation note (`docs/engineering_decisions.md`) describing choices, what worked, what failed and improvements.

---

## 16. Tool Selection Rationale

### Why Ollama + Qwen3:1.7B for generation?

- Runs locally, no API key or hosted LLM dependency.
- Qwen3:1.7B is small enough for an 8GB RAM Windows laptop while still producing coherent, grounded answers.
- Free to use; cost is local compute and electricity only.
- Trade-off: slower and less capable than larger hosted models. On CPU, first request after model load takes 5-10 seconds.

### Why Qwen3-Embedding-0.6B for embeddings?

- Local, CPU-safe, no hosted embedding API dependency.
- 1024-dim output matches pgvector schema.
- Multilingual and instruction-aware, good for semantic retrieval.
- Kept separate from the generation LLM so changing the LLM does not require re-embedding.

### Why PostgreSQL + pgvector?

- Persistent storage for documents, embeddings, and chat history in one database.
- HNSW cosine index (`vector_cosine_ops`) for efficient similarity search.
- No separate vector database service to operate.
- Standard SQL tooling for backups, migrations, and inspection.

### Why LlamaIndex?

- Coordinates embedding, vector store, and LLM integrations.
- Provides `SentenceSplitter` for prose chunking.
- PostgreSQL vector store integration is available through `llama-index-vector-stores-postgres`.

### Why pandas for spreadsheet calculations?

- Exact arithmetic (totals, averages, counts, min/max, filters) cannot be reliably done by an LLM or by vector similarity.
- pandas gives deterministic results over the parsed spreadsheet records.
- The query router classifies numerical questions and routes them to the pandas path, returning the contributing rows.

### Why PyMuPDF + pdfplumber?

- PyMuPDF is fast for page-wise PDF text extraction.
- pdfplumber is effective for table detection and extraction with header preservation.

### Why Vue 3 + Vite?

- Small, coherent reactive frontend stack.
- Vite proxy forwards `/api` to Flask, so frontend and backend share one development workflow.

---

## 17. Evaluation

See [`evaluation/test_questions.csv`](evaluation/test_questions.csv) for the 10-question test set and [`evaluation/evaluation_report.md`](evaluation/evaluation_report.md) for results.

**Score: 9/11 (81.8%)** — 8/8 factual questions correct, 1/3 unanswerable correct. See [evaluation report](evaluation/evaluation_report.md) for details.

---

## 18. Official Documentation

- Vue.js: <https://vuejs.org/guide/introduction.html>
- Vite: <https://vite.dev/guide/>
- Flask: <https://flask.palletsprojects.com/>
- PyMuPDF: <https://pymupdf.readthedocs.io/>
- pdfplumber: <https://github.com/jsvine/pdfplumber>
- pandas: <https://pandas.pydata.org/docs/>
- openpyxl: <https://openpyxl.readthedocs.io/>
- LlamaIndex: <https://developers.llamaindex.ai/python/framework/>
- LlamaIndex PostgreSQL vector store: <https://developers.llamaindex.ai/python/examples/vector_stores/postgres/>
- LlamaIndex Ollama integration: <https://developers.llamaindex.ai/python/framework/module_guides/models/llms/llm_integrations/ollama/>
- Ollama: <https://ollama.com/>
- Ollama Qwen3 model library: <https://ollama.com/library/qwen3>
- Qwen3 Embedding: <https://huggingface.co/Qwen/Qwen3-Embedding-0.6B>
- pgvector: <https://github.com/pgvector/pgvector>

---

**Project status:** Fully implemented and tested. The backend runs on Flask + Ollama + PostgreSQL/pgvector; the frontend runs on Vue 3 + Vite. Evaluation shows 9/11 (81.8%) correctness across 11 questions (8 factual + 3 unanswerable). 16 automated regression tests pass. The remaining failure is entity confusion (Tesla CEO question conflates Trivi's CEO with Tesla's); see `evaluation/evaluation_report.md` for details.
